"""
Tests hermétiques du ticket S2_T04 — Intégrale duale J_total, détection de dissonance à chaud
sans lissage, porte de décision sensible à `decision_stakes`, 4 qualifications distinctes,
confidentialité des `triggering_belief_ids`, journalisation `seams_log` non bloquante et
banc de calibration OFAT / Grille 2D à marges réalistes.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest

from apps.exocortex.compiler import (
    WeightedBelief,
    build_exocortex_stage1_projector,
    evaluate_exocortex_seams,
    run_sprint2_calibration_and_latency,
    run_stages_1_to_5_pipeline,
)
from packages.cognitive_core import (
    CognitiveLoadSignals,
    evaluate_dual_integral_and_gate,
)
from packages.memory_topology import DeterministicMockBridge, SQLiteTopologyGraph
from packages.schemas import AxisProjectionState, BipolarAxisSpec, CompilerHyperparams
from scripts.check_boundaries import verify_import_boundaries

_REPO_ROOT = Path(__file__).resolve().parents[2]


# ==============================================================================
# 1. Intégrale duale exacte & non-lissage d'une opposition franche (+0.75 vs -0.65)
# ==============================================================================

def test_dual_integral_formula_and_hot_dissonance_non_smoothing():
    params = CompilerHyperparams(hot_dissonance_delta=0.35, seam_margin_threshold=0.15)

    # Cas limites lambda_eff in {0.0, 0.5, 1.0}
    r0 = evaluate_dual_integral_and_gate("ax", 0.8, 0.2, 0.0, 0.7, 0.5, params=params, lambda_eff=0.0)
    r5 = evaluate_dual_integral_and_gate("ax", 0.8, 0.2, 0.0, 0.7, 0.5, params=params, lambda_eff=0.5)
    r1 = evaluate_dual_integral_and_gate("ax", 0.8, 0.2, 0.0, 0.7, 0.5, params=params, lambda_eff=1.0)
    assert r0.j_total == pytest.approx(0.8, abs=1e-6)
    assert r5.j_total == pytest.approx(0.5, abs=1e-6)
    assert r1.j_total == pytest.approx(0.2, abs=1e-6)
    assert r5.hot_dissonance is False  # même signe -> pas de dissonance à chaud

    # Opposition franche : j_global=+0.75, j_active=-0.65 -> j_total=+0.05 (proche de 0),
    # NE DOIT JAMAIS sortir en `stable` !
    opp = evaluate_dual_integral_and_gate(
        axis_id="meta_controle_emergence",
        j_global=0.75,
        j_active=-0.65,
        internal_variance=0.05,
        belief_anchor_strength=0.85,
        decision_stakes=0.50,
        params=params,
        lambda_eff=0.5,
        triggering_belief_ids=["b_101", "b_202"],
    )
    assert opp.j_total == pytest.approx(0.05, abs=1e-6)
    assert opp.hot_dissonance is True
    assert opp.dissonance_magnitude == pytest.approx(1.40, abs=1e-6)
    assert opp.seam_qualification == "hot_dissonance"
    assert opp.seam_qualification != "stable"
    assert opp.triggering_belief_ids == ["b_101", "b_202"]


# ==============================================================================
# 2. Sensibilité explicite à `decision_stakes` & 4 qualifications distinctes
# ==============================================================================

def test_decision_stakes_shifts_theta_eff_and_all_four_qualifications():
    params = CompilerHyperparams(
        unfold_variance_threshold=0.25,
        seam_margin_threshold=0.15,
        hot_dissonance_delta=0.35,
    )

    # j_total = 0.20 :
    # - à stakes=0.0 -> theta_eff = -0.15 -> delta_theta = +0.35 > 0.15 -> hors couture (`stable`)
    # - à stakes=1.0 -> theta_eff = +0.15 -> delta_theta = +0.05 <= 0.15 -> dans la couture (`is_seam=True`)
    low_stakes = evaluate_dual_integral_and_gate("ax", 0.20, 0.20, 0.05, 0.7, decision_stakes=0.0, params=params)
    high_stakes = evaluate_dual_integral_and_gate("ax", 0.20, 0.20, 0.05, 0.7, decision_stakes=1.0, params=params)
    assert high_stakes.theta_eff > low_stakes.theta_eff
    assert low_stakes.is_seam is False and low_stakes.seam_qualification == "stable"
    assert high_stakes.is_seam is True and high_stakes.seam_qualification == "dialectic_tension"

    # Qualification 1 : stable
    q_stable = evaluate_dual_integral_and_gate("a1", 0.70, 0.65, 0.05, 0.7, 0.5, params=params)
    # Qualification 2 : dialectic_tension (forte variance sans opposition frontale)
    q_dialectic = evaluate_dual_integral_and_gate("a2", 0.60, 0.55, 0.40, 0.7, 0.5, params=params)
    # Qualification 3 : hot_dissonance
    q_hot = evaluate_dual_integral_and_gate("a3", 0.75, -0.65, 0.05, 0.8, 0.5, params=params)
    # Qualification 4 : blind_spot (fort historiquement, absent du tour courant)
    q_blind = evaluate_dual_integral_and_gate("a4", 0.70, 0.02, 0.05, 0.8, 0.5, params=params)

    assert q_stable.seam_qualification == "stable"
    assert q_dialectic.seam_qualification == "dialectic_tension"
    assert q_hot.seam_qualification == "hot_dissonance"
    assert q_blind.seam_qualification == "blind_spot"


# ==============================================================================
# 3. Confidentialité des triggering_belief_ids & journalisation seams_log non bloquante
# ==============================================================================

def test_exocortex_seams_privacy_filter_and_non_blocking_seams_log(tmp_path):
    db_path = tmp_path / "seams.db"
    graph_rw = SQLiteTopologyGraph(db_path=db_path, read_only=False)
    bridge = DeterministicMockBridge(seed=101)
    graph_rw.upsert_cognitive_axis(
        BipolarAxisSpec(
            axis_id="meta_controle_emergence",
            short_label="Contrôle déterministe vs émergence",
            label_pole_neg="Contrôle",
            label_pole_pos="Émergence",
        ),
        bridge.embed_one("Contrôle"),
        bridge.embed_one("Émergence"),
    )
    graph_ro = SQLiteTopologyGraph(db_path=db_path, read_only=True)
    now = datetime(2026, 11, 30, 6, 30, tzinfo=timezone.utc)

    axes = [
        AxisProjectionState(axis_id="meta_controle_emergence", level=1, mu=-0.65, variance=0.10, delta_theta=0.0)
    ]
    weighted = [
        WeightedBelief(
            belief_id="b_public",
            statement="Calcul CPU déterministe",
            macro_topic="IA_et_LLM_Local",
            sub_topic="RAG",
            weight=0.80,
            age_days=1.0,
            frequency_norm=0.85,
        ),
        WeightedBelief(
            belief_id="b_private",
            statement="Traitement médical confidentiel",
            macro_topic="Sante_et_Pharmacologie",
            sub_topic="Sommeil",
            weight=0.90,
            age_days=1.0,
            frequency_norm=0.90,
        ),
    ]

    # Mode lecture-seule avec persist_seams=True -> ne doit JAMAIS bloquer ni lever d'erreur
    res_ro = evaluate_exocortex_seams(
        active_axes=axes,
        historical_mu_by_axis={"meta_controle_emergence": 0.75},
        weighted_beliefs=weighted,
        exclude_topics=["Sante_et_Pharmacologie"],
        source_branch="IA_et_LLM_Local/RAG",
        db=graph_ro,
        persist_seams=True,
        now=now,
    )
    assert len(res_ro) == 1
    assert res_ro[0].hot_dissonance is True
    assert res_ro[0].triggering_belief_ids == ["b_public"]
    assert graph_ro.list_seams() == []

    # Mode écriture -> journalise dans seams_log avec uniquement les belief_ids autorisés
    res_rw = evaluate_exocortex_seams(
        active_axes=axes,
        historical_mu_by_axis={"meta_controle_emergence": 0.75},
        weighted_beliefs=weighted,
        exclude_topics=["Sante_et_Pharmacologie"],
        source_branch="IA_et_LLM_Local/RAG",
        db=graph_rw,
        persist_seams=True,
        now=now,
    )
    assert res_rw[0].hot_dissonance is True
    stored = graph_rw.list_seams()
    assert len(stored) == 1
    assert stored[0].seam_type == "hot_dissonance"
    assert stored[0].evidence_ids == ["b_public"]


# ==============================================================================
# 4. Pipeline complet Étages 1–5, OFAT/Grille 2D non plat & frontières
# ==============================================================================

def test_stages_1_to_5_pipeline_and_realistic_ofat_grid_2d():
    projector = build_exocortex_stage1_projector(kappa=3.0, seed=101)
    q_vec = projector.embedder.embed_one(
        "architecture pipeline mémoire génération LLM lourde GPU inférence coûteuse"
    )
    now = datetime(2026, 11, 30, 6, 30, tzinfo=timezone.utc)
    beliefs = [
        {
            "id": "b_cpu",
            "statement": "Tout compiler sur CPU sans VRAM",
            "semantic_topic": "IA_et_LLM_Local",
            "sub_topic": "RAG",
            "last_seen": now,
            "evidence_count": 6,
        }
    ]
    frame, duals, next_sat = run_stages_1_to_5_pipeline(
        query_vec=q_vec,
        projector=projector,
        active_branch="IA_et_LLM_Local/RAG",
        beliefs=beliefs,
        belief_vectors=np.vstack([q_vec]),
        historical_mu_by_axis={"meta_controle_emergence": -0.80},
        now=now,
        load=CognitiveLoadSignals(concurrent_projects=3, query_ambiguity=0.6, decision_stakes=0.8),
    )
    assert len(frame.active_axes) <= frame.budget_k <= 3
    assert next_sat.turn_index == 1
    assert len(duals) == len(frame.active_axes)

    # Calibration OFAT + Grille 2D : kappa ne doit PAS être artificiellement plat
    cal = run_sprint2_calibration_and_latency(seeds=(101, 202))
    assert cal["hot_dissonance_recall"] >= 0.90
    assert cal["latency_p95_ms"] < 35.0
    assert cal["ofat_kappa_non_flat"] is True
    assert cal["best_2d_point"]["pareto_score"] >= 0.85
    assert verify_import_boundaries(_REPO_ROOT) == []
