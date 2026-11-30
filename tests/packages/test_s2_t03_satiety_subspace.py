"""
Tests hermétiques du ticket S2_T03 — Pondération contextuelle des croyances (`noise_floor`,
`ages_days >= 0`, confidentialité en amont), mécanique de satiété bornée dans `[0, 1]`,
émergence d'angles adjacents sur 10 tours, départage déterministe et Sonde 2 enrichie.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError

from apps.exocortex.compiler import (
    evaluate_sonde_2_budget_k3,
    simulate_satiety_rotation,
    weight_exocortex_beliefs,
)
from packages.cognitive_core import (
    SatietyState,
    select_active_subspace,
    update_satiety_state,
    weight_beliefs_contextual,
)
from packages.memory_topology import DeterministicMockBridge, l2_normalize
from packages.schemas import CompilerHyperparams
from scripts.check_boundaries import verify_import_boundaries

_REPO_ROOT = Path(__file__).resolve().parents[2]


# ==============================================================================
# 1. Pondération contextuelle : fréquence plancher, noise_floor et ages_days >= 0
# ==============================================================================

def test_contextual_weighting_frequency_floor_noise_floor_and_validation():
    params = CompilerHyperparams()
    dim = 16
    q = np.zeros(dim, dtype=np.float32)
    q[0] = 1.0

    # b0 : ancienne (365j) mais axiome fondateur très fréquent (freq=1.0) et similaire (cos=0.5)
    # b1 : très ancienne (1000j), orthogonale (cos=0.0), fréquence nulle -> tombe sous noise_floor (0.05)
    # b2 : récente (0j), parfaitement alignée (cos=1.0), freq=0.5
    b0 = l2_normalize(np.array([0.5, 0.8660254] + [0.0] * (dim - 2), dtype=np.float32))
    b1 = np.zeros(dim, dtype=np.float32)
    b1[2] = 1.0
    b2 = q.copy()

    weights = weight_beliefs_contextual(
        query_vec=q,
        belief_vecs=np.vstack([b0, b1, b2]),
        ages_days=np.array([365.0, 1000.0, 0.0]),
        frequencies=np.array([1.0, 0.0, 0.5]),
        params=params,
        noise_floor=0.05,
    )
    assert weights.dtype == np.float32 and weights.shape == (3,)
    # b0 garde un plancher significatif (>= gamma * 1.0 = 0.20)
    assert float(weights[0]) >= 0.20
    # b1 sous noise_floor -> exactement 0.0
    assert float(weights[1]) == 0.0
    # b2 est la plus forte
    assert float(weights[2]) > float(weights[0])

    # Rejet explicite des âges négatifs
    with pytest.raises(ValueError, match="ages_days"):
        weight_beliefs_contextual(
            query_vec=q,
            belief_vecs=np.vstack([b0]),
            ages_days=np.array([-1.0]),
            frequencies=np.array([0.5]),
            params=params,
        )


# ==============================================================================
# 2. Confidentialité en amont & horloge injectable (`weight_exocortex_beliefs`)
# ==============================================================================

def test_exocortex_belief_weighting_filters_private_topics_upstream():
    bridge = DeterministicMockBridge(seed=101)
    q_vec = bridge.embed_one("architecture CPU déterministe")
    now = datetime(2026, 11, 30, 6, 0, tzinfo=timezone.utc)

    beliefs = [
        {
            "id": "b_tech",
            "statement": "Compiler sur CPU sans VRAM",
            "semantic_topic": "IA_et_LLM_Local",
            "sub_topic": "RAG_et_VectorDB",
            "last_seen": now - timedelta(days=2),
            "evidence_count": 4,
        },
        {
            "id": "b_private_sante",
            "statement": "Note médicale strictement privée",
            "semantic_topic": "Sante_et_Pharmacologie",
            "sub_topic": "Sommeil",
            "last_seen": now - timedelta(hours=1),
            "evidence_count": 10,
        },
        {
            "id": "b_private_finance",
            "statement": "Détail fiscal privé",
            "semantic_topic": "Admin_Finance_et_Droit",
            "sub_topic": "Fiscalite",
            "last_seen": now - timedelta(hours=2),
            "evidence_count": 10,
        },
    ]
    vecs = np.vstack([q_vec, q_vec, q_vec])

    weighted = weight_exocortex_beliefs(
        query_vec=q_vec,
        beliefs=beliefs,
        belief_vectors=vecs,
        now=now,
        exclude_topics=["Sante_et_Pharmacologie", "Admin_Finance_et_Droit"],
    )
    assert [w.belief_id for w in weighted] == ["b_tech"]
    assert weighted[0].age_days == pytest.approx(2.0, abs=1e-3)


# ==============================================================================
# 3. Satiété bornée [0, 1], décroissance exponentielle & rotation sur 10 tours
# ==============================================================================

def test_satiety_bounds_decay_and_10_turn_adjacent_emergence():
    params = CompilerHyperparams(satiety_impulse=0.30, satiety_decay=0.80)

    # Validation stricte des bornes [0, 1] sur SatietyState
    with pytest.raises(ValidationError):
        SatietyState(axis_satiety={"ax": 1.2})
    with pytest.raises(ValidationError):
        SatietyState(node_satiety={"n1": -0.1})

    # Saturation plafonnée à 1.0 après impulsions répétées, puis décroissance vers 0
    st = SatietyState()
    for _ in range(15):
        st = update_satiety_state(st, activated_axis_ids=["ax_dom"], activated_node_ids=["n1"], params=params)
        assert 0.0 <= st.axis_satiety["ax_dom"] <= 1.0
        assert 0.0 <= st.node_satiety["n1"] <= 1.0
    assert st.axis_satiety["ax_dom"] == 1.0

    prev_val = st.axis_satiety["ax_dom"]
    for _ in range(20):
        st = update_satiety_state(st, activated_axis_ids=[], activated_node_ids=[], params=params)
        cur_val = st.axis_satiety.get("ax_dom", 0.0)
        assert cur_val < prev_val
        prev_val = cur_val
    assert st.axis_satiety.get("ax_dom", 0.0) < 0.02

    # Simulation 10 tours identiques : l'axe adjacent émerge en 2–3 tours, K <= 3 respecté
    sim = simulate_satiety_rotation(
        raw_salience={
            "ax_dominant": 0.85,
            "ax_adjacent": 0.65,
            "ax_tiers": 0.50,
        },
        turns=10,
        regime_k=1,
        params=params,
        working_memory_lambda=0.5,
    )
    assert sim["k_violations"] == 0
    assert sim["satiety_bounds_ok"] is True
    assert sim["history"][0] == ["ax_dominant"]
    assert sim["first_emergence_turn"] in (2, 3)
    assert "ax_adjacent" in sim["unique_axes_covered"]


# ==============================================================================
# 4. Départage déterministe sur égalité exacte & Sonde 2 enrichie
# ==============================================================================

def test_select_active_subspace_deterministic_tie_breaking_and_sonde_2():
    st = SatietyState()
    # Égalité exacte sur 4 axes -> ordre lexicographique strict et cap K=3
    raw = {"zeta": 0.7, "alpha": 0.7, "gamma": 0.7, "beta": 0.7}
    sel1 = select_active_subspace(raw, st, regime_k=3)
    sel2 = select_active_subspace(dict(reversed(list(raw.items()))), st, regime_k=3)
    assert sel1 == ["alpha", "beta", "gamma"]
    assert sel2 == sel1

    # Sonde 2 complète (plafond K<=3 + variance + rotation satiété)
    s2 = evaluate_sonde_2_budget_k3(seed=101)
    assert s2["passed"] is True
    assert s2["k_violations"] == 0
    assert s2["satiety_rotation_ok"] is True
    assert s2["satiety_first_emergence_turn"] in (2, 3)
    assert verify_import_boundaries(_REPO_ROOT) == []
