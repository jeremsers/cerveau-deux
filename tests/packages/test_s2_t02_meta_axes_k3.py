"""
Tests hermétiques du ticket S2_T02 — Méta-axes (mu_Z, sigma²_Z), non-lissage strict,
résolution située I_eff (régimes K in {1, 2, 3}), dépliage conditionnel sous plafond
dur K <= 3 (même avec 20 méta-axes / 80 sous-axes), Sonde 2 et frontières.
"""

from __future__ import annotations

import ast
from pathlib import Path

from apps.exocortex.compiler import (
    build_exocortex_stage1_projector,
    evaluate_sonde_2_budget_k3,
    run_stage2_stage3_budget_routing,
)
from packages.cognitive_core import (
    CognitiveLoadSignals,
    aggregate_meta_axes,
    compute_situated_resolution,
    compute_unfolding_variance_reduction,
    select_and_unfold_axes,
)
from packages.schemas import AxisProjectionState, CompilerHyperparams
from scripts.check_boundaries import verify_import_boundaries

_REPO_ROOT = Path(__file__).resolve().parents[2]


# ==============================================================================
# 1. Non-lissage strict : tension symétrique (-0.8, +0.8) vs neutre (0.0, 0.0)
# ==============================================================================

def test_non_smoothing_symmetric_tension_unfolds_while_neutral_stays_folded():
    params = CompilerHyperparams(unfold_variance_threshold=0.25)

    agg = aggregate_meta_axes(
        child_scores={"c_neg": -0.8, "c_pos": 0.8, "n_1": 0.0, "n_2": 0.0},
        hierarchy={"meta_tension": ["c_neg", "c_pos"], "meta_neutral": ["n_1", "n_2"]},
    )
    mu_t, var_t = agg["meta_tension"]
    mu_n, var_n = agg["meta_neutral"]

    # Tension symétrique : mu_Z ≈ 0.0 mais sigma²_Z == 0.64 > 0.25 !
    assert abs(mu_t) < 1e-6
    assert abs(var_t - 0.64) < 1e-6
    # Neutre homogène : mu_Z == 0.0 et sigma²_Z == 0.0
    assert abs(mu_n) < 1e-6 and abs(var_n) < 1e-6

    selected = select_and_unfold_axes(
        meta_states=[
            AxisProjectionState(axis_id="meta_tension", level=1, mu=mu_t, variance=var_t, delta_theta=0.0),
            AxisProjectionState(axis_id="meta_neutral", level=1, mu=mu_n, variance=var_n, delta_theta=0.0),
        ],
        child_states_by_parent={
            "meta_tension": [
                AxisProjectionState(axis_id="c_neg", level=2, mu=-0.8, variance=0.0, delta_theta=0.0),
                AxisProjectionState(axis_id="c_pos", level=2, mu=0.8, variance=0.0, delta_theta=0.0),
            ],
            "meta_neutral": [
                AxisProjectionState(axis_id="n_1", level=2, mu=0.0, variance=0.0, delta_theta=0.0),
                AxisProjectionState(axis_id="n_2", level=2, mu=0.0, variance=0.0, delta_theta=0.0),
            ],
        },
        regime_k=2,
        params=params,
    )
    by_id = {ax.axis_id: ax for ax in selected}
    assert by_id["meta_tension"].unfolded is True
    assert {c.axis_id for c in by_id["meta_tension"].children} == {"c_neg", "c_pos"}
    assert by_id["meta_neutral"].unfolded is False
    assert by_id["meta_neutral"].children == []
    assert compute_unfolding_variance_reduction(selected) == 1.0


# ==============================================================================
# 2. Résolution située I_eff & régimes K=1 (thinking=0, hops=0) -> K=3 (hops=2)
# ==============================================================================

def test_situated_resolution_monotonicity_and_regime_budgets():
    params = CompilerHyperparams()

    # Basse tension + basse charge -> K = 1
    r1 = compute_situated_resolution(
        meta_scores={"m1": (0.10, 0.0), "m2": (0.05, 0.0), "m3": (0.0, 0.0)},
        load=CognitiveLoadSignals(concurrent_projects=1, context_switches_per_hour=2.0, query_ambiguity=0.1, decision_stakes=0.1),
        params=params,
    )
    assert r1.regime_k == 1
    assert r1.thinking_budget == 0
    assert r1.graph_hops == 0

    # Tension modérée + charge moyenne -> K = 2
    r2 = compute_situated_resolution(
        meta_scores={"m1": (0.55, 0.04), "m2": (0.45, 0.02), "m3": (0.30, 0.01)},
        load=CognitiveLoadSignals(concurrent_projects=2, context_switches_per_hour=10.0, query_ambiguity=0.45, decision_stakes=0.5),
        params=params,
    )
    assert r2.regime_k == 2
    assert r2.graph_hops == 1
    assert r2.thinking_budget > 0

    # Forte tension + haute charge -> K = 3
    r3 = compute_situated_resolution(
        meta_scores={"m1": (0.80, 0.36), "m2": (-0.75, 0.25), "m3": (0.65, 0.16)},
        load=CognitiveLoadSignals(concurrent_projects=5, context_switches_per_hour=28.0, query_ambiguity=0.9, decision_stakes=0.95),
        params=params,
    )
    assert r3.regime_k == 3
    assert r3.graph_hops == 2
    assert r3.thinking_budget > r2.thinking_budget
    assert r1.i_eff < r2.i_eff < r3.i_eff


# ==============================================================================
# 3. Plafond dur K <= 3 avec 20 méta-axes et 80 sous-axes en entrée
# ==============================================================================

def test_hard_budget_k_cap_with_20_meta_axes_and_80_sub_axes():
    params = CompilerHyperparams(budget_k_max=3, unfold_variance_threshold=0.20)
    meta_states = []
    child_states_by_parent = {}

    for m in range(20):
        m_id = f"meta_{m:02d}"
        meta_states.append(
            AxisProjectionState(
                axis_id=m_id,
                level=1,
                mu=0.05 * ((m % 5) - 2),
                variance=0.40 + 0.01 * m,  # tous éligibles au dépliage
                delta_theta=0.45,
            )
        )
        child_states_by_parent[m_id] = [
            AxisProjectionState(
                axis_id=f"{m_id}_c{c}",
                level=2,
                mu=0.7 if c % 2 == 0 else -0.7,
                variance=0.02,
                delta_theta=0.1 * c,
            )
            for c in range(4)  # 20 * 4 = 80 sous-axes
        ]

    for k in (1, 2, 3):
        selected = select_and_unfold_axes(
            meta_states=meta_states,
            child_states_by_parent=child_states_by_parent,
            regime_k=k,  # type: ignore[arg-type]
            params=params,
        )
        assert len(selected) <= k <= 3
        for ax in selected:
            assert ax.unfolded is True
            assert len(ax.children) <= 3


# ==============================================================================
# 4. Pipeline Stage 1 -> Stage 2/3 Exocortex, Sonde 2 & Frontières
# ==============================================================================

def test_exocortex_stage2_stage3_routing_and_sonde_2_gate():
    projector = build_exocortex_stage1_projector(kappa=3.0, seed=101)
    q_vec = projector.embedder.embed_one(
        "architecture compilateur CPU déterministe sobre vs génération LLM lourde GPU"
    )
    regime, axes = run_stage2_stage3_budget_routing(
        query_vec=q_vec,
        projector=projector,
        load=CognitiveLoadSignals(concurrent_projects=3, query_ambiguity=0.6, decision_stakes=0.7),
    )
    assert 1 <= regime.regime_k <= 3
    assert len(axes) <= regime.regime_k <= 3
    for ax in axes:
        assert len(ax.children) <= 3

    # Sonde 2 sur les 5 graines CRN [101..105]
    for seed in (101, 202, 303, 404, 505):
        s2 = evaluate_sonde_2_budget_k3(seed=seed)
        assert s2["passed"] is True
        assert s2["k_violations"] == 0
        assert s2["mean_variance_reduction"] >= 0.25
        assert s2["symmetric_unfolded_ok"] is True
        assert s2["neutral_folded_ok"] is True


def test_pipeline_stages_boundaries_and_zero_gpu_imports():
    src_text = (_REPO_ROOT / "packages" / "cognitive_core" / "pipeline_stages.py").read_text(encoding="utf-8")
    tree = ast.parse(src_text)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported.isdisjoint({"src", "apps", "pynvml", "torch", "cuda", "ollama", "requests"})
    assert verify_import_boundaries(_REPO_ROOT) == []
