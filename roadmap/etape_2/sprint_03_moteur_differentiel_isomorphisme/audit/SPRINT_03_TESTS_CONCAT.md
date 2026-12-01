# Concaténation Tests & Logs — Sprint 03 (`sprint_03_moteur_differentiel_isomorphisme`)

- **Date (UTC) :** `2026-12-01T02:15:23+00:00` | **Commit :** `990c1b9` | **Mode :** `0 Mo VRAM`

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
collecting ... collected 34 items

tests/packages/test_s3_t01_micro_parallax.py::test_first_turn_previous_none_computes_blind_spots_only PASSED [  2%]
tests/packages/test_s3_t01_micro_parallax.py::test_identical_turns_produce_zero_shift_and_no_pivot PASSED [  5%]
tests/packages/test_s3_t01_micro_parallax.py::test_polarity_reversal_and_axis_rotation_trigger_pivot_and_blind_spot PASSED [  8%]
tests/packages/test_s3_t01_micro_parallax.py::test_exocortex_micro_parallax_privacy_blind_spots_and_non_blocking_seams_log PASSED [ 11%]
tests/apps/test_s3_t02_macro_parallax.py::test_identical_snapshots_return_exact_zero_drift_unit_cosine_and_no_drifted PASSED [ 14%]
tests/apps/test_s3_t02_macro_parallax.py::test_emerged_dormant_and_zero_vector_safety_no_crash PASSED [ 17%]
tests/apps/test_s3_t02_macro_parallax.py::test_exclude_topics_filters_private_branches_upstream_and_non_blocking_seams_log PASSED [ 20%]
tests/apps/test_s3_t02_macro_parallax.py::test_sonde_3_temporal_pivots_dataset_and_50_branches_latency PASSED [ 23%]
tests/apps/test_s3_t03_isomorphism.py::test_lineage_exclusion_threshold_and_max_alerts_cap PASSED [ 26%]
tests/apps/test_s3_t03_isomorphism.py::test_real_lancedb_disk_privacy_filtering_and_non_blocking_seams_log PASSED [ 29%]
tests/apps/test_s3_t03_isomorphism.py::test_sonde_4_frozen_dataset_and_ofat_2d_calibration PASSED [ 32%]
tests/packages/test_s3_t04_transmission_gbnf.py::test_gbnf_compilation_syntax_and_bounded_closure_for_critical_schemas PASSED [ 35%]
tests/packages/test_s3_t04_transmission_gbnf.py::test_additive_token_budget_and_split_thought_reply_with_unclosed_detection PASSED [ 38%]
tests/packages/test_s3_t04_transmission_gbnf.py::test_projector_enforces_cardinality_privacy_zero_quotes_and_zero_truncation PASSED [ 41%]
tests/packages/test_s3_t04_transmission_gbnf.py::test_sprint3_100_payloads_triage_and_200_req_7_stages_under_50ms PASSED [ 44%]
tests/packages/test_s2_t01_bipolar_projection.py::test_bipolar_formula_exactness_scalar_and_batch PASSED [ 47%]
tests/packages/test_s2_t01_bipolar_projection.py::test_project_batch_1000_x_20_under_5ms_cpu PASSED [ 50%]
tests/packages/test_s2_t01_bipolar_projection.py::test_shared_vocabulary_opposite_polarity_and_domain_mask PASSED [ 52%]
tests/packages/test_s2_t01_bipolar_projection.py::test_assert_axis_cross_polarity_pass_and_fail_on_inverted_axis PASSED [ 55%]
tests/packages/test_s2_t01_bipolar_projection.py::test_sonde_1_frozen_polarity_pairs_dataset_passes_gate PASSED [ 58%]
tests/packages/test_s2_t01_bipolar_projection.py::test_cognitive_core_boundaries_and_zero_gpu_imports PASSED [ 61%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_non_smoothing_symmetric_tension_unfolds_while_neutral_stays_folded PASSED [ 64%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_situated_resolution_monotonicity_and_regime_budgets PASSED [ 67%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_hard_budget_k_cap_with_20_meta_axes_and_80_sub_axes PASSED [ 70%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_exocortex_stage2_stage3_routing_and_sonde_2_gate PASSED [ 73%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_pipeline_stages_boundaries_and_zero_gpu_imports PASSED [ 76%]
tests/packages/test_s2_t03_satiety_subspace.py::test_contextual_weighting_frequency_floor_noise_floor_and_validation PASSED [ 79%]
tests/packages/test_s2_t03_satiety_subspace.py::test_exocortex_belief_weighting_filters_private_topics_upstream PASSED [ 82%]
tests/packages/test_s2_t03_satiety_subspace.py::test_satiety_bounds_decay_and_10_turn_adjacent_emergence PASSED [ 85%]
tests/packages/test_s2_t03_satiety_subspace.py::test_select_active_subspace_deterministic_tie_breaking_and_sonde_2 PASSED [ 88%]
tests/packages/test_s2_t04_dual_integral_seams.py::test_dual_integral_formula_and_hot_dissonance_non_smoothing PASSED [ 91%]
tests/packages/test_s2_t04_dual_integral_seams.py::test_decision_stakes_shifts_theta_eff_and_all_four_qualifications PASSED [ 94%]
tests/packages/test_s2_t04_dual_integral_seams.py::test_exocortex_seams_privacy_filter_and_non_blocking_seams_log PASSED [ 97%]
tests/packages/test_s2_t04_dual_integral_seams.py::test_stages_1_to_5_pipeline_and_realistic_ofat_grid_2d PASSED [100%]

============================= 34 passed in 9.67s ==============================
```

## 4. Code source des fichiers de tests du Sprint

### `tests/packages/test_s3_t01_micro_parallax.py`

```python
"""
Tests hermétiques du ticket S3_T01 — Micro-parallaxe de session (Delta P_session entre
S(T) et S(T-1)), premier tour (`previous_state is None`), stabilité, revirement de polarité
(+0.6 -> -0.5), détection d'angles morts filtrés contre `exclude_topics` et journalisation
non bloquante dans `seams_log`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from apps.exocortex.compiler import evaluate_exocortex_micro_parallax
from packages.cognitive_core import compute_micro_parallax
from packages.memory_topology import DeterministicMockBridge, SQLiteTopologyGraph
from packages.schemas import AxisProjectionState, BipolarAxisSpec, CompiledCognitiveFrame
from scripts.check_boundaries import verify_import_boundaries

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _make_frame(frame_id: str, axes: list[AxisProjectionState], branch: str = "IA_et_LLM_Local/RAG") -> CompiledCognitiveFrame:
    return CompiledCognitiveFrame(
        frame_id=frame_id,
        timestamp=datetime(2026, 11, 30, 6, 0, tzinfo=timezone.utc),
        active_branch=branch,
        budget_k=3,
        i_eff=0.75,
        active_axes=axes,
        evidence_belief_ids=["b_01"],
    )


def test_first_turn_previous_none_computes_blind_spots_only():
    cur = _make_frame(
        "frm_t1",
        [AxisProjectionState(axis_id="ax_active", level=1, mu=0.65, variance=0.05, delta_theta=0.0)],
    )
    hist = {
        "ax_active": 0.70,
        "ax_blind_absent": 0.80,
        "ax_weak_hist": 0.20,  # sous historical_salience_min (0.50) -> pas un angle mort
    }
    res = compute_micro_parallax(cur, previous_state=None, branch_historical_axes=hist)
    assert res.shift_magnitude == 0.0
    assert res.pivot_detected is False
    assert res.polarity_reversals == []
    assert res.entered_axes == [] and res.exited_axes == []
    assert res.blind_spots == ["ax_blind_absent"]


def test_identical_turns_produce_zero_shift_and_no_pivot():
    axes = [
        AxisProjectionState(axis_id="ax_a", level=1, mu=0.55, variance=0.04, delta_theta=0.0),
        AxisProjectionState(axis_id="ax_b", level=1, mu=-0.40, variance=0.02, delta_theta=0.0),
    ]
    f1 = _make_frame("frm_1", axes)
    f2 = _make_frame("frm_2", axes)
    res = compute_micro_parallax(f2, f1, branch_historical_axes={"ax_a": 0.55, "ax_b": -0.40})
    assert res.shift_magnitude == 0.0
    assert res.pivot_detected is False
    assert res.polarity_reversals == []
    assert res.entered_axes == [] and res.exited_axes == []
    assert res.blind_spots == []


def test_polarity_reversal_and_axis_rotation_trigger_pivot_and_blind_spot():
    prev = _make_frame(
        "frm_prev",
        [
            AxisProjectionState(axis_id="ax_flip", level=1, mu=0.60, variance=0.05, delta_theta=0.0),
            AxisProjectionState(axis_id="ax_exit", level=1, mu=0.50, variance=0.02, delta_theta=0.0),
        ],
    )
    cur = _make_frame(
        "frm_cur",
        [
            AxisProjectionState(axis_id="ax_flip", level=1, mu=-0.50, variance=0.05, delta_theta=0.0),
            AxisProjectionState(axis_id="ax_enter", level=1, mu=0.45, variance=0.02, delta_theta=0.0),
            AxisProjectionState(axis_id="ax_low_proj", level=1, mu=0.05, variance=0.01, delta_theta=0.0),
        ],
    )
    hist = {"ax_flip": 0.60, "ax_low_proj": 0.70, "ax_missing": -0.65}
    res = compute_micro_parallax(cur, prev, branch_historical_axes=hist, projection_threshold=0.15)

    assert res.pivot_detected is True
    assert res.polarity_reversals == ["ax_flip"]
    assert res.entered_axes == ["ax_enter", "ax_low_proj"]
    assert res.exited_axes == ["ax_exit"]
    assert res.blind_spots == ["ax_low_proj", "ax_missing"]
    assert res.shift_magnitude > 0.35


def test_exocortex_micro_parallax_privacy_blind_spots_and_non_blocking_seams_log(tmp_path):
    db_path = tmp_path / "micro_seams.db"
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

    prev = _make_frame(
        "frm_p1",
        [AxisProjectionState(axis_id="meta_controle_emergence", level=1, mu=0.60, variance=0.05, delta_theta=0.0)],
    )
    cur = _make_frame(
        "frm_p2",
        [AxisProjectionState(axis_id="meta_controle_emergence", level=1, mu=-0.50, variance=0.05, delta_theta=0.0)],
    )
    hist = {
        "meta_controle_emergence": 0.60,
        "ax_public_blind": 0.75,
        "ax_private_sante": 0.85,
    }
    linked_nodes = {
        "meta_controle_emergence": None,
        "ax_public_blind": "Dev_et_Architecture_Tech",
        "ax_private_sante": "Sante_et_Pharmacologie/Sommeil",
    }

    # Lecture seule : non bloquant + filtrage confidentialité des angles morts
    res_ro = evaluate_exocortex_micro_parallax(
        current_state=cur,
        previous_state=prev,
        branch_historical_axes=hist,
        axis_linked_nodes=linked_nodes,
        exclude_topics=["Sante_et_Pharmacologie"],
        db=graph_ro,
        persist_seams=True,
    )
    assert res_ro.pivot_detected is True
    assert res_ro.blind_spots == ["ax_public_blind"]
    assert "ax_private_sante" not in res_ro.blind_spots
    assert graph_ro.list_seams() == []

    # Écriture : enregistre dans seams_log avec seam_type='micro_parallax'
    res_rw = evaluate_exocortex_micro_parallax(
        current_state=cur,
        previous_state=prev,
        branch_historical_axes=hist,
        axis_linked_nodes=linked_nodes,
        exclude_topics=["Sante_et_Pharmacologie"],
        db=graph_rw,
        persist_seams=True,
    )
    assert res_rw.pivot_detected is True
    seams = graph_rw.list_seams()
    assert len(seams) == 1
    assert seams[0].seam_type == "micro_parallax"
    assert seams[0].axis_id == "meta_controle_emergence"
    assert verify_import_boundaries(_REPO_ROOT) == []
```

### `tests/apps/test_s3_t02_macro_parallax.py`

```python
"""
Tests hermétiques du ticket S3_T02 — Macro-parallaxe longitudinale (Delta P t1 -> t2 sur
`tree_snapshots`), robustesse topologique (`emerged_branches` / `dormant_branches` / snapshots
identiques), filtrage confidentialité `exclude_topics` en amont, conservation de `delta_vector`
pour S3_T03, journalisation optionnelle `seams_log` (`macro_delta`), et Sonde 3 sur le dataset
figé `temporal_pivots.jsonl` (`0 Mo VRAM`, latence 50 branches < 10 ms CPU).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import numpy as np

from apps.exocortex.compiler import (
    DEFAULT_EXOCORTEX_AXES,
    compute_branch_macro_delta,
    compute_macro_parallax,
    evaluate_sonde_3_macro_parallax,
    load_temporal_pivots_dataset,
)
from apps.exocortex.storage.snapshot_manager import SnapshotManager
from packages.memory_topology import DeterministicMockBridge, SQLiteTopologyGraph
from packages.schemas import TreeNodeSnapshot
from scripts.check_boundaries import verify_import_boundaries

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _seed_beliefs(graph: SQLiteTopologyGraph, rows: Sequence[Tuple[str, str, str]]) -> None:
    with graph.connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS beliefs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                statement TEXT NOT NULL,
                semantic_topic TEXT NOT NULL,
                sub_topic TEXT,
                status TEXT NOT NULL DEFAULT 'active'
            );
            """
        )
        conn.execute("DELETE FROM beliefs;")
        conn.executemany(
            "INSERT INTO beliefs (statement, semantic_topic, sub_topic, status) VALUES (?, ?, ?, 'active');",
            rows,
        )


def _setup_graph_and_manager(tmp_path: Path, seed: int = 101) -> Tuple[SQLiteTopologyGraph, SnapshotManager]:
    graph = SQLiteTopologyGraph(db_path=tmp_path / "macro_parallax.db", read_only=False)
    bridge = DeterministicMockBridge(seed=seed)
    for spec in DEFAULT_EXOCORTEX_AXES:
        graph.upsert_cognitive_axis(
            spec,
            bridge.embed_one(spec.label_pole_neg),
            bridge.embed_one(spec.label_pole_pos),
        )
    return graph, SnapshotManager(db=graph, embedder=bridge, kappa=3.0)


def test_identical_snapshots_return_exact_zero_drift_unit_cosine_and_no_drifted(tmp_path):
    graph, sm = _setup_graph_and_manager(tmp_path)
    t1 = datetime(2026, 10, 1, 8, 0, tzinfo=timezone.utc)
    t2 = t1 + timedelta(days=30)

    beliefs = [
        ("architecture compilateur contrôle déterministe rigide strict règles vérifiables", "IA_et_LLM_Local", "Compilateur"),
        ("pipeline tests unitaires sobriété pragmatique minimaliste simple direct léger", "Dev_et_Architecture_Tech", "Tests"),
    ]
    _seed_beliefs(graph, beliefs)
    sm.create_snapshot(trigger_type="manual", snapshot_id="snap_t1", now=t1)
    sm.create_snapshot(trigger_type="manual", snapshot_id="snap_t2", now=t2)

    report = compute_macro_parallax(sm, "snap_t1", "snap_t2", min_drift_norm=0.15)
    assert report.drifted_branches == []
    assert report.emerged_branches == []
    assert report.dormant_branches == []
    assert len(report.all_branch_deltas) == 4  # 2 niveau 1 + 2 niveau 2

    for delta in report.all_branch_deltas.values():
        assert delta.branch_drift_norm == 0.0
        assert delta.cosine_stability == 1.0
        assert delta.primary_shifted_axis is None
        assert delta.belief_count_delta == 0
        assert delta.delta_vector is not None
        assert len(delta.delta_vector) == 1024
        assert float(np.linalg.norm(np.asarray(delta.delta_vector, dtype=np.float32))) == 0.0


def test_emerged_dormant_and_zero_vector_safety_no_crash(tmp_path):
    graph, sm = _setup_graph_and_manager(tmp_path)
    t1 = datetime(2026, 10, 1, 8, 0, tzinfo=timezone.utc)
    t2 = t1 + timedelta(days=30)

    _seed_beliefs(
        graph,
        [
            ("pipeline stockage contrôle déterministe rigide strict règles vérifiables", "IA_et_LLM_Local", "RAG"),
            ("ancien script archivé migration legacy", "Operations_et_Infra", "Legacy"),
        ],
    )
    sm.create_snapshot(trigger_type="manual", snapshot_id="s_t1", now=t1)

    _seed_beliefs(
        graph,
        [
            ("pipeline stockage émergence exploratoire libre dynamique heuristique adaptatif", "IA_et_LLM_Local", "RAG"),
            ("nouveau tableau bord visualisation interactive", "Design_et_UX", "Graphes"),
        ],
    )
    sm.create_snapshot(trigger_type="manual", snapshot_id="s_t2", now=t2)

    report = compute_macro_parallax(sm, "s_t1", "s_t2", min_drift_norm=0.15)
    assert "Design_et_UX/Graphes" in report.emerged_branches
    assert "Design_et_UX" in report.emerged_branches
    assert "Operations_et_Infra/Legacy" in report.dormant_branches
    assert "Operations_et_Infra" in report.dormant_branches
    assert any(d.node_path == "IA_et_LLM_Local/RAG" for d in report.drifted_branches)

    # Garde explicite contre vecteurs nuls sans division par zéro ni NaN
    n1 = TreeNodeSnapshot(snapshot_id="s1", node_level=2, node_path="A/B", belief_count=1, cohesion_score=0.0)
    n2 = TreeNodeSnapshot(snapshot_id="s2", node_level=2, node_path="A/B", belief_count=2, cohesion_score=0.0)
    z = np.zeros(1024, dtype=np.float32)
    d_zero = compute_branch_macro_delta(n1, z, n2, z)
    assert d_zero.branch_drift_norm == 0.0
    assert d_zero.cosine_stability == 1.0
    assert d_zero.belief_count_delta == 1


def test_exclude_topics_filters_private_branches_upstream_and_non_blocking_seams_log(tmp_path):
    graph, sm = _setup_graph_and_manager(tmp_path)
    t1 = datetime(2026, 10, 1, 8, 0, tzinfo=timezone.utc)
    t2 = t1 + timedelta(days=30)

    _seed_beliefs(
        graph,
        [
            ("compilateur agents contrôle déterministe rigide strict règles vérifiables", "IA_et_LLM_Local", "Agents"),
            ("suivi sommeil protocole contrôle déterministe rigide strict règles vérifiables", "Sante_et_Pharmacologie", "Sommeil"),
            ("note ancienne privée archivée", "Introspection_et_Neuroatypie", "Journal"),
        ],
    )
    sm.create_snapshot(trigger_type="manual", snapshot_id="priv_t1", now=t1)

    _seed_beliefs(
        graph,
        [
            ("compilateur agents émergence exploratoire libre dynamique heuristique adaptatif", "IA_et_LLM_Local", "Agents"),
            ("suivi sommeil protocole émergence exploratoire libre dynamique heuristique adaptatif", "Sante_et_Pharmacologie", "Sommeil"),
            ("nouveau budget perso", "Admin_Finance_et_Droit", "Budget"),
        ],
    )
    sm.create_snapshot(trigger_type="manual", snapshot_id="priv_t2", now=t2)

    excluded = ["Sante_et_Pharmacologie", "Introspection_et_Neuroatypie", "Admin_Finance_et_Droit"]
    graph_ro = SQLiteTopologyGraph(db_path=tmp_path / "macro_parallax.db", read_only=True)

    # Lecture seule : non bloquant + filtrage amont strict
    report_ro = compute_macro_parallax(
        sm,
        "priv_t1",
        "priv_t2",
        min_drift_norm=0.15,
        exclude_topics=excluded,
        db=graph_ro,
        persist_seams=True,
    )
    all_exposed_paths: List[str] = (
        [d.node_path for d in report_ro.drifted_branches]
        + list(report_ro.emerged_branches)
        + list(report_ro.dormant_branches)
        + list(report_ro.all_branch_deltas.keys())
    )
    assert all(p.split("/", 1)[0] not in set(excluded) for p in all_exposed_paths)
    assert any(d.node_path == "IA_et_LLM_Local/Agents" for d in report_ro.drifted_branches)
    assert graph_ro.list_seams() == []

    # Vérification exacte de delta_vector == c_B(t2) - c_B(t1) (prêt pour S3_T03)
    v1 = sm.get_snapshot_vectors("priv_t1")["IA_et_LLM_Local/Agents"]
    v2 = sm.get_snapshot_vectors("priv_t2")["IA_et_LLM_Local/Agents"]
    delta_agents = report_ro.all_branch_deltas["IA_et_LLM_Local/Agents"]
    assert delta_agents.delta_vector is not None
    expected_delta = (v2.astype(np.float64) - v1.astype(np.float64)).astype(np.float32)
    assert np.allclose(np.asarray(delta_agents.delta_vector, dtype=np.float32), expected_delta, atol=1e-6)

    # Écriture : persistance dans seams_log (`seam_type='macro_delta'`)
    compute_macro_parallax(
        sm,
        "priv_t1",
        "priv_t2",
        min_drift_norm=0.15,
        exclude_topics=excluded,
        db=graph,
        persist_seams=True,
        now=t2,
    )
    seams = graph.list_seams()
    assert len(seams) >= 1
    assert all(s.seam_type == "macro_delta" for s in seams)
    assert all(s.source_branch.split("/", 1)[0] not in set(excluded) for s in seams)


def test_sonde_3_temporal_pivots_dataset_and_50_branches_latency():
    dataset = load_temporal_pivots_dataset()
    assert len(dataset) >= 15
    # Chaque trajectoire embarque aussi les cas isomorphisme & pièges lexicaux pour S3_T03
    assert all(len(item.get("true_isomorphisms", [])) >= 1 for item in dataset)
    assert all(len(item.get("false_isomorphism_traps", [])) >= 1 for item in dataset)

    res: Dict[str, object] = evaluate_sonde_3_macro_parallax(seed=101, min_drift_norm=0.15)
    assert res["privacy_leaks"] == 0
    assert float(res["precision"]) >= 0.85
    assert float(res["recall"]) >= 0.85
    assert float(res["f1"]) >= 0.85
    assert float(res["sign_accuracy"]) >= 0.90
    assert res["topology_emerged_dormant_ok"] is True
    assert res["passed"] is True

    bench = res["benchmark_50_branches"]
    assert isinstance(bench, dict)
    assert bench["node_count_compared"] >= 50
    assert float(bench["p95_ms"]) < 10.0
    assert verify_import_boundaries(_REPO_ROOT) == []
```

### `tests/apps/test_s3_t03_isomorphism.py`

```python
"""
Tests hermétiques du ticket S3_T03 — Transfert par isomorphisme inter-branches via LanceDB CPU
(`Iso(B -> B')`), auto-exclusion stricte (même branche / parent / enfant), rejet des pièges
lexicaux, qualification `high`/`medium` + plafond `max_alerts <= 3`, filtrage confidentialité
`exclude_topics`, persistance non bloquante `seams_log` (`seam_type = 'isomorphism'`),
Sonde 4 (`FPR < 15%`, `R >= 70%`, `< 15 ms` CPU) et calibration OFAT / Grille 2D (`0 Mo VRAM`).
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import numpy as np

from apps.exocortex.compiler import (
    BranchMacroDelta,
    detect_cross_branch_isomorphisms,
    evaluate_sonde_4_isomorphism,
    run_sprint3_isomorphism_calibration,
)
from apps.exocortex.storage.lancedb_adapter import LanceDBAdapter, is_same_taxonomic_lineage
from packages.memory_topology import DeterministicMockBridge, SQLiteTopologyGraph, l2_normalize
from packages.schemas import BipolarAxisSpec, CompilerHyperparams
from scripts.check_boundaries import verify_import_boundaries

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _make_delta(
    node_path: str,
    delta_vec: np.ndarray,
    axis_id: str = "meta_controle_emergence",
) -> BranchMacroDelta:
    return BranchMacroDelta(
        node_path=node_path,
        node_level=2 if "/" in node_path else 1,
        snapshot_t1="snap_t1",
        snapshot_t2="snap_t2",
        branch_drift_norm=round(float(np.linalg.norm(delta_vec)), 6),
        cosine_stability=0.5,
        primary_shifted_axis=axis_id,
        axis_polarity_deltas={axis_id: 0.75},
        axis_variance_deltas={axis_id: 0.0},
        belief_count_delta=1,
        delta_vector=delta_vec.astype(np.float32).tolist(),
    )


def test_lineage_exclusion_threshold_and_max_alerts_cap():
    rng = np.random.default_rng(101)
    base = l2_normalize(rng.normal(size=1024).astype(np.float32))
    orth = rng.normal(size=1024).astype(np.float32)
    orth = l2_normalize(orth - float(np.dot(orth, base)) * base)

    assert is_same_taxonomic_lineage("IA_et_LLM_Local/Agents", "IA_et_LLM_Local/Agents") is True
    assert is_same_taxonomic_lineage("IA_et_LLM_Local/Agents", "IA_et_LLM_Local") is True
    assert is_same_taxonomic_lineage("IA_et_LLM_Local", "IA_et_LLM_Local/Agents") is True
    assert is_same_taxonomic_lineage("IA_et_LLM_Local/Agents", "IA_et_LLM_Local/RAG") is False

    src_delta = _make_delta("IA_et_LLM_Local/Agents", 0.90 * base)

    # 1 même branche, 1 parent direct, 1 enfant direct, 1 sous le seuil, 1 trop faible en norme,
    # + 5 vrais candidats valides (dont certains 'high' >= 0.84 et certains 'medium' in [0.72, 0.84))
    def _mix(cos_val: float, scale: float = 0.80) -> np.ndarray:
        return scale * (cos_val * base + float(np.sqrt(max(0.0, 1.0 - cos_val * cos_val))) * orth)

    candidates: Dict[str, np.ndarray] = {
        "IA_et_LLM_Local/Agents": 0.90 * base,          # self -> exclu
        "IA_et_LLM_Local": 0.90 * base,                 # parent immédiat -> exclu
        "IA_et_LLM_Local/Agents/Sub": 0.90 * base,      # enfant immédiat -> exclu
        "Dev_et_Architecture_Tech/BelowThr": _mix(0.60),  # < tau_iso=0.72 -> exclu
        "Dev_et_Architecture_Tech/Static": 0.05 * base,   # norme < min_delta_norm -> exclu
        "Gaming_et_GameDesign/Sim_High1": _mix(0.95),
        "Philo_et_Epistemologie/Methode_High2": _mix(0.88),
        "Design_et_UX/Systemes_Med1": _mix(0.76),
        "Operations_et_Infra/CI_Med2": _mix(0.74),
        "Science_et_Systemes/Cyber_Med3": _mix(0.73),
    }

    alerts = detect_cross_branch_isomorphisms(
        source_delta=src_delta,
        candidate_branch_deltas=candidates,
        lancedb_adapter=None,
        params=CompilerHyperparams(isomorphism_min_sim=0.72),
        max_alerts=10,  # doit être plafonné à 3
    )

    assert len(alerts) == 3
    assert [a.target_branch for a in alerts] == [
        "Gaming_et_GameDesign/Sim_High1",
        "Philo_et_Epistemologie/Methode_High2",
        "Design_et_UX/Systemes_Med1",
    ]
    assert alerts[0].confidence == "high"
    assert alerts[1].confidence == "high"
    assert alerts[2].confidence == "medium"
    assert all(not is_same_taxonomic_lineage(src_delta.node_path, a.target_branch) for a in alerts)


def test_real_lancedb_disk_privacy_filtering_and_non_blocking_seams_log(tmp_path):
    import lancedb

    rng = np.random.default_rng(202)
    base = l2_normalize(rng.normal(size=1024).astype(np.float32))
    src_delta = _make_delta("IA_et_LLM_Local/Compilateur", 0.85 * base)

    # Table LanceDB réelle dans tmp_path (0 Mo VRAM, Vault_Data/ intact)
    db_dir = tmp_path / "lancedb_iso"
    ldb = lancedb.connect(str(db_dir))
    ldb.create_table(
        "concepts",
        data=[
            {
                "id": "ev_parent_leak",
                "title": "Parent",
                "semantic_topic": "IA_et_LLM_Local",
                "sub_topic": "",
                "vector": base.tolist(),
            },
            {
                "id": "ev_private_sante",
                "title": "Privé",
                "semantic_topic": "Sante_et_Pharmacologie",
                "sub_topic": "Sommeil",
                "vector": base.tolist(),
            },
            {
                "id": "ev_game_1",
                "title": "Preuve Jeu 1",
                "semantic_topic": "Gaming_et_GameDesign",
                "sub_topic": "Simulation",
                "vector": base.tolist(),
            },
            {
                "id": "ev_game_2",
                "title": "Preuve Jeu 2",
                "semantic_topic": "Gaming_et_GameDesign",
                "sub_topic": "Simulation",
                "vector": base.tolist(),
            },
        ],
        mode="overwrite",
    )
    adapter = LanceDBAdapter(store_dir=db_dir, table_name="concepts")

    # Vérifie que LanceDBAdapter.query_by_vector exclut aussi le parent direct
    raw_hits = adapter.query_by_vector(
        base,
        top_k=10,
        exclude_branch="IA_et_LLM_Local/Compilateur",
        exclude_topics=["Sante_et_Pharmacologie"],
    )
    hit_ids = [h["id"] for h in raw_hits]
    assert "ev_parent_leak" not in hit_ids
    assert "ev_private_sante" not in hit_ids
    assert "ev_game_1" in hit_ids

    # SQLite v15 en lecture seule vs écriture pour seams_log (`seam_type = 'isomorphism'`)
    graph_rw = SQLiteTopologyGraph(db_path=tmp_path / "iso_seams.db", read_only=False)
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
    graph_ro = SQLiteTopologyGraph(db_path=tmp_path / "iso_seams.db", read_only=True)

    cand_deltas = {
        "Sante_et_Pharmacologie/Sommeil": 0.95 * base,   # privé -> exclu
        "Gaming_et_GameDesign/Simulation": 0.90 * base,  # public -> détecté
    }

    # Source privée -> aucune alerte émise
    priv_src = _make_delta("Sante_et_Pharmacologie/Sommeil", 0.90 * base)
    assert detect_cross_branch_isomorphisms(
        source_delta=priv_src,
        candidate_branch_deltas=cand_deltas,
        lancedb_adapter=adapter,
        exclude_topics=["Sante_et_Pharmacologie"],
    ) == []

    # Appel lecture seule : non bloquant
    alerts_ro = detect_cross_branch_isomorphisms(
        source_delta=src_delta,
        candidate_branch_deltas=cand_deltas,
        lancedb_adapter=adapter,
        exclude_topics=["Sante_et_Pharmacologie"],
        db=graph_ro,
        persist_seams=True,
    )
    assert len(alerts_ro) == 1
    assert alerts_ro[0].target_branch == "Gaming_et_GameDesign/Simulation"
    assert set(alerts_ro[0].supporting_evidence_ids) == {"ev_game_1", "ev_game_2"}
    assert graph_ro.list_seams() == []

    # Appel écriture : enregistre dans seams_log (`seam_type = 'isomorphism'`)
    now_dt = datetime(2026, 12, 1, 2, 0, tzinfo=timezone.utc)
    alerts_rw = detect_cross_branch_isomorphisms(
        source_delta=src_delta,
        candidate_branch_deltas=cand_deltas,
        lancedb_adapter=adapter,
        exclude_topics=["Sante_et_Pharmacologie"],
        db=graph_rw,
        persist_seams=True,
        now=now_dt,
    )
    assert len(alerts_rw) == 1
    seams = graph_rw.list_seams()
    assert len(seams) == 1
    assert seams[0].seam_type == "isomorphism"
    assert seams[0].source_branch == "IA_et_LLM_Local/Compilateur"
    assert seams[0].target_branch == "Gaming_et_GameDesign/Simulation"
    assert set(seams[0].evidence_ids) == {"ev_game_1", "ev_game_2"}


def test_sonde_4_frozen_dataset_and_ofat_2d_calibration():
    res = evaluate_sonde_4_isomorphism(seed=101, isomorphism_min_sim=0.72, use_disk_lancedb=True)
    assert res["trajectory_count"] >= 15
    assert res["privacy_leaks"] == 0
    assert float(res["fpr"]) < 0.15
    assert float(res["recall"]) >= 0.70
    assert float(res["evidence_exact_rate"]) >= 0.90
    assert float(res["latency_p95_ms"]) < 15.0
    assert res["passed"] is True

    cal = run_sprint3_isomorphism_calibration(seeds=(101, 102, 103))
    ofat: List[Dict[str, object]] = cal["ofat_isomorphism_min_sim"]
    assert len(ofat) == 7
    assert cal["ofat_non_flat"] is True
    # À seuil bas (0.55), FPR élevé ; à seuil haut (0.90), rappel réduit
    assert float(ofat[0]["fpr"]) > float(ofat[-1]["fpr"])
    assert float(ofat[0]["recall"]) > float(ofat[-1]["recall"])
    best = cal["best_2d_point"]
    assert float(best["pareto_score"]) >= 0.85
    assert verify_import_boundaries(_REPO_ROOT) == []
```

### `tests/packages/test_s3_t04_transmission_gbnf.py`

```python
"""
Tests hermétiques du ticket S3_T04 — Projecteur de transmission (`ContextTransmissionProjector`),
grammaires GBNF bornées anti-troncature (`compile_pydantic_to_gbnf`), budget additif strict
(`compute_additive_token_budget`), split pensée/réponse (`split_thought_and_reply` + détection
`UNCLOSED_THOUGHT`), plafond de cardinalité (`max_alerts <= 3` / `K <= 3`), filtrage
`exclude_topics` avant sérialisation, batterie 100 payloads et latence 7 étages CPU < 50 ms
(`0 Mo VRAM`).
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from apps.exocortex.compiler import (
    CoherenceAuditFindingSchema,
    KanbanTaskExtractionSchema,
    NoteClassificationSchema,
    evaluate_sprint3_transmission_and_latency,
)
from packages.cognitive_core import (
    ContextTransmissionProjector,
    DualIntegralResult,
    MicroParallaxResult,
    RegimeAllocation,
    TransmissionRenderOptions,
)
from packages.llm_runtime import (
    audit_transmission_triage,
    compile_pydantic_to_gbnf,
    compute_additive_token_budget,
    estimate_gbnf_safe_reply_tokens,
    split_thought_and_reply,
    validate_gbnf_syntax,
)
from packages.schemas import AxisProjectionState, CompiledCognitiveFrame
from scripts.check_boundaries import verify_import_boundaries

_REPO_ROOT = Path(__file__).resolve().parents[2]


def test_gbnf_compilation_syntax_and_bounded_closure_for_critical_schemas():
    for cls in (KanbanTaskExtractionSchema, NoteClassificationSchema, CoherenceAuditFindingSchema):
        grammar = compile_pydantic_to_gbnf(cls, max_string_chars=120, max_array_items=3)
        assert grammar.startswith("root ::= ws ")
        assert validate_gbnf_syntax(grammar) == []
        # Vérifie que les répétitions sont bornées ({0,N}) pour empêcher une divergence infinie sous budget tokens
        assert "char{0,120}" in grammar or "char{" in grammar
        assert "{" in grammar and "}" in grammar
        floor_tokens = estimate_gbnf_safe_reply_tokens(cls, max_string_chars=120, max_array_items=3)
        assert floor_tokens >= 32
        # Un budget additif au-dessus du plancher garantit la fermeture syntaxique complète
        assert compute_additive_token_budget(floor_tokens, 200) == floor_tokens + 200

    # Vérifie que le validateur rejette les grammaires malformées
    assert validate_gbnf_syntax("") != []
    assert validate_gbnf_syntax('foo ::= "a"') != []  # root manquant
    assert validate_gbnf_syntax('root ::= unknown-rule') != []  # non-terminal inconnu


def test_additive_token_budget_and_split_thought_reply_with_unclosed_detection():
    # Régime K=1 (thinking_budget == 0) -> exactement reply_max_tokens
    assert compute_additive_token_budget(512, 0) == 512
    # Régime K=3 -> strictement additif
    assert compute_additive_token_budget(512, 300) == 812
    with pytest.raises(ValueError):
        compute_additive_token_budget(0, 100)
    with pytest.raises(ValueError):
        compute_additive_token_budget(256, -1)

    # Cas nominal Gemma-4
    th, rep, fl = split_thought_and_reply("<|channel>thought plan étape 1<channel|>Réponse claire.")
    assert th == "plan étape 1"
    assert rep == "Réponse claire."
    assert fl == []

    # Cas nominal <think>
    th2, rep2, fl2 = split_thought_and_reply("<think>analyse rapide</think>\nSortie JSON valide.")
    assert th2 == "analyse rapide"
    assert rep2 == "Sortie JSON valide."
    assert fl2 == []

    # Cas tronqués : UNCLOSED_THOUGHT obligatoire sur les deux formats
    th_u1, rep_u1, fl_u1 = split_thought_and_reply("<|channel>thought raisonnement coupé en cours")
    assert "UNCLOSED_THOUGHT" in fl_u1
    assert rep_u1 == ""
    assert "raisonnement coupé" in th_u1

    th_u2, rep_u2, fl_u2 = split_thought_and_reply("<think>raisonnement sans fermeture")
    assert "UNCLOSED_THOUGHT" in fl_u2
    assert rep_u2 == ""
    assert "sans fermeture" in th_u2


def test_projector_enforces_cardinality_privacy_zero_quotes_and_zero_truncation():
    now = datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc)
    regime = RegimeAllocation(i_eff=0.82, regime_k=3, rag_top_k=10, graph_hops=2, thinking_budget=300)
    axes = [
        AxisProjectionState(axis_id="meta_controle_emergence", level=1, mu=0.72, variance=0.31, delta_theta=0.40),
        AxisProjectionState(axis_id="meta_sobriete_complexite", level=1, mu=-0.55, variance=0.05, delta_theta=0.10),
        AxisProjectionState(axis_id="meta_cristallisation_exploration", level=1, mu=-0.45, variance=0.04, delta_theta=0.05),
        AxisProjectionState(axis_id="extra_4th_axis", level=1, mu=0.99, variance=0.01, delta_theta=0.0),
    ]
    duals = [
        DualIntegralResult(
            axis_id="meta_controle_emergence",
            j_global=0.75,
            j_active=-0.65,
            j_total=0.05,
            lambda_eff=0.5,
            hot_dissonance=True,
            dissonance_magnitude=1.40,
            theta_eff=0.10,
            delta_theta=-0.05,
            is_seam=True,
            seam_qualification="hot_dissonance",
            triggering_belief_ids=["b_pub_1"],
        )
    ]
    micro = MicroParallaxResult(
        shift_magnitude=0.80,
        pivot_detected=True,
        polarity_reversals=["meta_controle_emergence"],
        blind_spots=["ax_blind_public", "ax_blind_priv"],
    )
    # 5 isomorphismes dont 1 privé -> doit filtrer le privé ET plafonner à 3 avant sérialisation
    isos = [
        {"source_branch": "IA_et_LLM_Local/RAG", "target_branch": "Sante_et_Pharmacologie/Sommeil", "cosine_similarity": 0.99, "confidence": "high", "supporting_evidence_ids": ["b_priv"]},
        {"source_branch": "IA_et_LLM_Local/RAG", "target_branch": "Gaming_et_GameDesign/Sim", "cosine_similarity": 0.94, "confidence": "high", "supporting_evidence_ids": ["ev1"]},
        {"source_branch": "IA_et_LLM_Local/RAG", "target_branch": "Philo_et_Epistemologie/Critique", "cosine_similarity": 0.89, "confidence": "high", "supporting_evidence_ids": ["ev2"]},
        {"source_branch": "IA_et_LLM_Local/RAG", "target_branch": "Design_et_UX/Graphes", "cosine_similarity": 0.81, "confidence": "medium", "supporting_evidence_ids": ["ev3"]},
        {"source_branch": "IA_et_LLM_Local/RAG", "target_branch": "Operations_et_Infra/CI", "cosine_similarity": 0.75, "confidence": "medium", "supporting_evidence_ids": ["ev4"]},
    ]
    projector = ContextTransmissionProjector(
        axis_labels={
            "meta_controle_emergence": '"Contrôle déterministe" vs `émergence`',
            "meta_sobriete_complexite": "«Sobriété» vs 'complexité'",
        }
    )

    frame = projector.build_frame(
        active_branch="IA_et_LLM_Local/RAG",
        regime=regime,
        active_axes=axes,
        dual_results=duals,
        micro_parallax=micro,
        isomorphisms=isos,
        evidence_belief_ids=["b_pub_1", "b_priv_1"],
        now=now,
        exclude_topics=["Sante_et_Pharmacologie"],
        max_isomorphisms=3,
        belief_topics={"b_pub_1": "IA_et_LLM_Local/RAG", "b_priv_1": "Sante_et_Pharmacologie/Sommeil"},
        axis_linked_nodes={"ax_blind_priv": "Sante_et_Pharmacologie/Sommeil"},
    )

    # Validation JSON §5.1 + plafonds + confidentialité avant sérialisation
    roundtrip = CompiledCognitiveFrame.model_validate_json(frame.model_dump_json())
    assert len(roundtrip.active_axes) == 3
    assert "extra_4th_axis" not in [a.axis_id for a in roundtrip.active_axes]
    assert len(roundtrip.differential["isomorphisms"]) == 3
    assert "Sante_et_Pharmacologie" not in roundtrip.model_dump_json()
    assert "b_priv_1" not in roundtrip.evidence_belief_ids
    assert "ax_blind_priv" not in roundtrip.differential["micro_parallax"]["blind_spots"]

    # Rendu sous budgets serrés et larges : 0 QUOTE_LEAK, 0 TRUNCATED_SENTENCE, <= max_chars
    for max_c in (240, 500, 1200, 2400):
        rendered = projector.render_header_block(
            roundtrip,
            options=TransmissionRenderOptions(max_chars=max_c, exclude_topics=["Sante_et_Pharmacologie"]),
        )
        assert len(rendered) <= max_c
        assert "Sante_et_Pharmacologie" not in rendered
        assert audit_transmission_triage(rendered) == []


def test_sprint3_100_payloads_triage_and_200_req_7_stages_under_50ms():
    res = evaluate_sprint3_transmission_and_latency(
        seeds=(101, 102, 103),
        n_payloads=100,
        n_latency_requests=200,
    )
    assert res["truncated_sentence_count"] == 0
    assert res["quote_leak_count"] == 0
    assert res["privacy_leak_count"] == 0
    assert res["iso_cap_violations"] == 0
    assert res["max_chars_violations"] == 0
    assert res["unclosed_thought_detection_rate"] == 1.0
    assert res["unclosed_false_positives"] == 0
    assert res["gbnf_valid"] is True
    assert float(res["latency_7_stages_p95_ms"]) < 50.0
    assert res["passed"] is True
    assert verify_import_boundaries(_REPO_ROOT) == []
```
