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
