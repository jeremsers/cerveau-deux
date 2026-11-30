# Concaténation Tests & Logs — Sprint 02 (`sprint_02_compression_recursive_k3`)

- **Date (UTC) :** `2026-11-30T04:44:58+00:00` | **Commit :** `7b72b55` | **Mode :** `0 Mo VRAM`

## 1. Sortie brute `scripts/check_boundaries.py`

```text
[BOUNDARIES OK] 0 violation d'import détectée (packages/, apps/, src/).
```

## 2. Sortie brute `pyflakes`

```text
(0 warning / 0 erreur)
```

## 3. Sortie brute `pytest`

```text
============================= test session starts =============================
platform win32 -- Python 3.11.4, pytest-8.3.5, pluggy-1.5.0 -- C:\Python311\python.exe
cachedir: .pytest_cache
metadata: {'Python': '3.11.4', 'Platform': 'Windows-10-10.0.19044-SP0', 'Packages': {'pytest': '8.3.5', 'pluggy': '1.5.0'}, 'Plugins': {'anyio': '4.7.0', 'html': '4.0.2', 'metadata': '3.1.1', 'ordering': '0.6', 'rerunfailures': '15.0', 'xdist': '3.6.1', 'seleniumbase': '4.36.5'}}
rootdir: C:\Users\Jijax\projets\cerveau-deux
plugins: anyio-4.7.0, html-4.0.2, metadata-3.1.1, ordering-0.6, rerunfailures-15.0, xdist-3.6.1, seleniumbase-4.36.5
collecting ... collected 44 items

tests/packages/test_s2_t01_bipolar_projection.py::test_bipolar_formula_exactness_scalar_and_batch PASSED [  2%]
tests/packages/test_s2_t01_bipolar_projection.py::test_project_batch_1000_x_20_under_5ms_cpu PASSED [  4%]
tests/packages/test_s2_t01_bipolar_projection.py::test_shared_vocabulary_opposite_polarity_and_domain_mask PASSED [  6%]
tests/packages/test_s2_t01_bipolar_projection.py::test_assert_axis_cross_polarity_pass_and_fail_on_inverted_axis PASSED [  9%]
tests/packages/test_s2_t01_bipolar_projection.py::test_sonde_1_frozen_polarity_pairs_dataset_passes_gate PASSED [ 11%]
tests/packages/test_s2_t01_bipolar_projection.py::test_cognitive_core_boundaries_and_zero_gpu_imports PASSED [ 13%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_non_smoothing_symmetric_tension_unfolds_while_neutral_stays_folded PASSED [ 15%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_situated_resolution_monotonicity_and_regime_budgets PASSED [ 18%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_hard_budget_k_cap_with_20_meta_axes_and_80_sub_axes PASSED [ 20%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_exocortex_stage2_stage3_routing_and_sonde_2_gate PASSED [ 22%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_pipeline_stages_boundaries_and_zero_gpu_imports PASSED [ 25%]
tests/packages/test_s2_t03_satiety_subspace.py::test_contextual_weighting_frequency_floor_noise_floor_and_validation PASSED [ 27%]
tests/packages/test_s2_t03_satiety_subspace.py::test_exocortex_belief_weighting_filters_private_topics_upstream PASSED [ 29%]
tests/packages/test_s2_t03_satiety_subspace.py::test_satiety_bounds_decay_and_10_turn_adjacent_emergence PASSED [ 31%]
tests/packages/test_s2_t03_satiety_subspace.py::test_select_active_subspace_deterministic_tie_breaking_and_sonde_2 PASSED [ 34%]
tests/packages/test_s2_t04_dual_integral_seams.py::test_dual_integral_formula_and_hot_dissonance_non_smoothing PASSED [ 36%]
tests/packages/test_s2_t04_dual_integral_seams.py::test_decision_stakes_shifts_theta_eff_and_all_four_qualifications PASSED [ 38%]
tests/packages/test_s2_t04_dual_integral_seams.py::test_exocortex_seams_privacy_filter_and_non_blocking_seams_log PASSED [ 40%]
tests/packages/test_s2_t04_dual_integral_seams.py::test_stages_1_to_5_pipeline_and_realistic_ofat_grid_2d PASSED [ 43%]
tests/packages/test_s1_t01_socle_contrats.py::test_hyperparams_defaults_and_bounds PASSED [ 45%]
tests/packages/test_s1_t01_socle_contrats.py::test_bipolar_axis_short_label_rules PASSED [ 47%]
tests/packages/test_s1_t01_socle_contrats.py::test_compiled_cognitive_frame_budget_k_and_json_roundtrip PASSED [ 50%]
tests/packages/test_s1_t01_socle_contrats.py::test_supporting_records_roundtrip PASSED [ 52%]
tests/packages/test_s1_t01_socle_contrats.py::test_schemas_has_zero_forbidden_imports PASSED [ 54%]
tests/packages/test_s1_t01_socle_contrats.py::test_deterministic_mock_bridge_contract_and_reproducibility PASSED [ 56%]
tests/packages/test_s1_t01_socle_contrats.py::test_l2_normalize_handles_zero_vector PASSED [ 59%]
tests/packages/test_s1_t01_socle_contrats.py::test_onnx_bridge_missing_file_fails_explicitly PASSED [ 61%]
tests/packages/test_s1_t01_socle_contrats.py::test_onnx_bridge_forces_cpu_execution_provider_only PASSED [ 63%]
tests/packages/test_s1_t01_socle_contrats.py::test_embedding_bridge_has_zero_gpu_imports PASSED [ 65%]
tests/packages/test_s1_t01_socle_contrats.py::test_repo_boundaries_are_clean PASSED [ 68%]
tests/packages/test_s1_t01_socle_contrats.py::test_boundaries_transition_rules_and_forbidden_imports PASSED [ 70%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_fresh_db_initializes_at_v15_with_29_tables PASSED [ 72%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_migration_from_v13_and_v14_preserves_data_and_is_idempotent PASSED [ 75%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_foreign_keys_check_and_unique_constraints_enforced PASSED [ 77%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_pack_unpack_vector_f32_strict_validation_and_size PASSED [ 79%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_snapshot_storage_footprint_under_500kb_for_100_nodes PASSED [ 81%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_typed_neighbors_1_and_2_hops_with_cycle_protection PASSED [ 84%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_cognitive_axes_and_seams_privacy_filter PASSED [ 86%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_single_source_of_truth_and_boundaries PASSED [ 88%]
tests/apps/test_s1_t03_snapshot_manager.py::test_create_snapshot_levels_cohesion_polarity_and_empty_branch_safety PASSED [ 90%]
tests/apps/test_s1_t03_snapshot_manager.py::test_select_reference_snapshot_lookback_and_single_snapshot PASSED [ 93%]
tests/apps/test_s1_t03_snapshot_manager.py::test_reproducibility_and_500_docs_50_branches_benchmark PASSED [ 95%]
tests/apps/test_s1_t03_snapshot_manager.py::test_lancedb_adapter_query_excludes_branch_and_private_topics PASSED [ 97%]
tests/apps/test_s1_t03_snapshot_manager.py::test_hooks_in_taxonomy_consolidator_and_graph_defragmenter PASSED [100%]

============================= 44 passed in 6.97s ==============================
```

## 4. Code source des fichiers de tests du Sprint

### `tests/packages/test_s2_t01_bipolar_projection.py`

```python
"""
Tests hermétiques du ticket S2_T01 — Projection bipolaire hiérarchique (`bge-m3` CPU, 0 Mo VRAM),
exactitude de la formule, benchmark vectorisé (< 5 ms pour 1 000 × 20), `domain_mask`,
`assert_axis_cross_polarity`, Sonde 1 sur `polarity_pairs.jsonl` (>= 40 paires) et frontières.
"""

from __future__ import annotations

import ast
import time
from pathlib import Path

import numpy as np
import pytest

from apps.exocortex.compiler import (
    DEFAULT_EXOCORTEX_AXES,
    build_exocortex_stage1_projector,
    evaluate_polarity_dataset,
    load_polarity_pairs,
)
from packages.cognitive_core import (
    BipolarProjector,
    assert_axis_cross_polarity,
)
from packages.memory_topology import BGE_M3_DIM, DeterministicMockBridge, l2_normalize
from packages.schemas import BipolarAxisSpec
from scripts.check_boundaries import verify_import_boundaries

_REPO_ROOT = Path(__file__).resolve().parents[2]


# ==============================================================================
# 1. Exactitude mathématique de s_k^brut = clip(kappa * (cos(x, e+) - cos(x, e-)), -1, +1)
# ==============================================================================

def test_bipolar_formula_exactness_scalar_and_batch():
    bridge = DeterministicMockBridge(seed=101)
    axes = [
        BipolarAxisSpec(
            axis_id="ax_a",
            short_label="Axe alpha de référence",
            label_pole_neg="contrôle strict rigide",
            label_pole_pos="émergence libre souple",
        ),
        BipolarAxisSpec(
            axis_id="ax_b",
            short_label="Axe beta de référence",
            label_pole_neg="sobriété simple locale",
            label_pole_pos="complexité lourde distante",
        ),
    ]
    kappa = 3.25
    projector = BipolarProjector(axes=axes, embedder=bridge, kappa=kappa)

    texts = ["contrôle strict sur architecture", "émergence libre et complexité lourde", "texte neutre quelconque"]
    X = bridge.embed_batch(texts)

    # Calcul manuel de référence par cosinus exact
    e_pos = np.vstack([l2_normalize(bridge.embed_one(ax.label_pole_pos)) for ax in axes])
    e_neg = np.vstack([l2_normalize(bridge.embed_one(ax.label_pole_neg)) for ax in axes])

    expected = np.zeros((len(texts), len(axes)), dtype=np.float32)
    for i in range(len(texts)):
        xi = l2_normalize(X[i])
        for k in range(len(axes)):
            cos_pos = float(np.dot(xi, e_pos[k]))
            cos_neg = float(np.dot(xi, e_neg[k]))
            expected[i, k] = float(np.clip(kappa * (cos_pos - cos_neg), -1.0, 1.0))

    batch_out = projector.project_batch(X)
    assert batch_out.shape == (3, 2) and batch_out.dtype == np.float32
    np.testing.assert_allclose(batch_out, expected, atol=1e-6)

    # Cohérence scalaire == batch à 1e-6 près
    for i in range(len(texts)):
        scalar_out = projector.project_vector(X[i])
        assert abs(scalar_out["ax_a"] - float(expected[i, 0])) < 1e-6
        assert abs(scalar_out["ax_b"] - float(expected[i, 1])) < 1e-6


# ==============================================================================
# 2. Performance vectorisée CPU : 1 000 vecteurs × 20 axes < 5 ms
# ==============================================================================

def test_project_batch_1000_x_20_under_5ms_cpu():
    bridge = DeterministicMockBridge(seed=101)
    axes = [
        BipolarAxisSpec(
            axis_id=f"axis_{i:02d}",
            short_label=f"Axe performance numero {i:02d}",
            label_pole_neg=f"pôle négatif {i}",
            label_pole_pos=f"pôle positif {i}",
        )
        for i in range(20)
    ]
    projector = BipolarProjector(axes=axes, embedder=bridge, kappa=3.0)

    rng = np.random.default_rng(101)
    X = l2_normalize(rng.standard_normal((1000, BGE_M3_DIM)).astype(np.float32))

    # Warm-up BLAS
    _ = projector.project_batch(X[:10])

    t0 = time.perf_counter()
    out = projector.project_batch(X)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    assert out.shape == (1000, 20)
    assert float(out.min()) >= -1.0 and float(out.max()) <= 1.0
    assert elapsed_ms < 5.0, f"project_batch(1000x20) trop lent : {elapsed_ms:.2f} ms (>= 5 ms)"


# ==============================================================================
# 3. Lexique partagé / polarité opposée, domain_mask et hiérarchie
# ==============================================================================

def test_shared_vocabulary_opposite_polarity_and_domain_mask():
    projector = build_exocortex_stage1_projector(kappa=3.0, seed=101)

    shared_ctx = "architecture pipeline mémoire contexte vecteurs bge-m3"
    s_pos = projector.project_text(
        f"{shared_ctx} génération LLM probabiliste lourde GPU inférence coûteuse VRAM"
    )
    s_neg = projector.project_text(
        f"{shared_ctx} calcul CPU déterministe algèbre locale zéro VRAM rapide sobre"
    )
    assert s_pos["sub_cpu_vs_llm"] > 0.0
    assert s_neg["sub_cpu_vs_llm"] < 0.0

    # domain_mask : garde les axes globaux (linked_node=None) + IA_et_LLM_Local, exclut HomeLab / Philo
    x = projector.embedder.embed_one(shared_ctx)
    full_scores = projector.project_vector(x)
    masked_scores = projector.project_vector(x, domain_mask={"IA_et_LLM_Local"})

    assert "sub_cpu_vs_llm" in masked_scores
    assert "meta_controle_emergence" in masked_scores
    assert "sub_local_vs_cloud" not in masked_scores
    assert "sub_contradiction_vs_validation" not in masked_scores
    # Les scores des axes conservés sont strictement identiques
    for aid, val in masked_scores.items():
        assert abs(val - full_scores[aid]) < 1e-6

    # Hiérarchie méta-axes -> enfants
    hierarchy = projector.project_hierarchy(x)
    assert set(hierarchy.keys()) == {
        "meta_controle_emergence",
        "meta_sobriete_complexite",
        "meta_cristallisation_exploration",
    }
    assert {c.axis_id for c in hierarchy["meta_controle_emergence"].children} == {
        "sub_cpu_vs_llm",
        "sub_regles_vs_heuristiques",
    }


# ==============================================================================
# 4. assert_axis_cross_polarity (PASS sur axe sain, FAIL explicite sur axe inversé)
# ==============================================================================

def test_assert_axis_cross_polarity_pass_and_fail_on_inverted_axis():
    projector = build_exocortex_stage1_projector(kappa=3.0, seed=101)
    pairs = [p for p in load_polarity_pairs() if p["axis_id"] == "sub_cpu_vs_llm"]
    pro_texts = [p["text_pos"] for p in pairs]
    contra_texts = [p["text_neg"] for p in pairs]

    report = assert_axis_cross_polarity(
        projector,
        axis_id="sub_cpu_vs_llm",
        pro_texts=pro_texts,
        contra_texts=contra_texts,
        min_margin=0.60,
    )
    assert report.passed is True
    assert report.accuracy >= 0.90
    assert report.mean_separation >= 0.60

    # Axe volontairement inversé -> AssertionError explicite
    inverted_axis = BipolarAxisSpec(
        axis_id="sub_cpu_vs_llm_inverted",
        short_label="Axe inverse volontairement casse",
        label_pole_neg=DEFAULT_EXOCORTEX_AXES[1].label_pole_pos,
        label_pole_pos=DEFAULT_EXOCORTEX_AXES[1].label_pole_neg,
    )
    bad_projector = BipolarProjector(axes=[inverted_axis], embedder=projector.embedder, kappa=3.0)
    with pytest.raises(AssertionError, match="polarité croisée"):
        assert_axis_cross_polarity(
            bad_projector,
            axis_id="sub_cpu_vs_llm_inverted",
            pro_texts=pro_texts,
            contra_texts=contra_texts,
            min_margin=0.25,
        )


# ==============================================================================
# 5. Sonde 1 complète sur dataset figé polarity_pairs.jsonl (>= 40 paires) & Frontières
# ==============================================================================

def test_sonde_1_frozen_polarity_pairs_dataset_passes_gate():
    pairs = load_polarity_pairs()
    assert len(pairs) >= 40

    # Vérifie la stabilité sur les 5 graines CRN [101..105]
    for seed in (101, 202, 303, 404, 505):
        projector = build_exocortex_stage1_projector(kappa=3.0, seed=seed)
        res = evaluate_polarity_dataset(projector, min_accuracy=0.90, min_separation=0.60)
        assert res["passed"] is True, f"Sonde 1 échouée sur seed={seed} : {res}"
        assert res["accuracy"] >= 0.90
        assert res["mean_separation"] >= 0.60
        assert res["privacy_leaks"] == 0


def test_cognitive_core_boundaries_and_zero_gpu_imports():
    src_text = (_REPO_ROOT / "packages" / "cognitive_core" / "bipolar_projection.py").read_text(encoding="utf-8")
    tree = ast.parse(src_text)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported.isdisjoint({"src", "apps", "pynvml", "torch", "cuda", "ollama", "requests"})
    assert verify_import_boundaries(_REPO_ROOT) == []
```

### `tests/packages/test_s2_t02_meta_axes_k3.py`

```python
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
```

### `tests/packages/test_s2_t03_satiety_subspace.py`

```python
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
```

### `tests/packages/test_s2_t04_dual_integral_seams.py`

```python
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
```
