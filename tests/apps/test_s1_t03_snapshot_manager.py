"""
Tests hermétiques du ticket S1_T03 — Générateur de snapshots taxonomiques (t1 -> t2),
adaptateur LanceDB pur CPU, hooks non bloquants (`graph_defragmenter`, `taxonomy_consolidator`),
confidentialité (`exclude_topics`), reproductibilité CRN et budget performance (< 2 s, < 500 Ko).
"""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import numpy as np

from apps.exocortex.storage import LanceDBAdapter, SnapshotManager
from packages.memory_topology import DeterministicMockBridge, SQLiteTopologyGraph
from packages.schemas import BipolarAxisSpec
from scripts.check_boundaries import verify_import_boundaries
from src.consolidators import taxonomy_consolidator as tc
from src.consolidators.graph_defragmenter import GraphDefragmenter
from src.database.db_manager import DBManager

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _seed_beliefs_and_taxonomy(db: DBManager, now: datetime) -> None:
    ts = now.strftime("%Y-%m-%d %H:%M:%S")
    with db.get_connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO sub_topics (macro_topic, sub_topic, description, status, created_at, last_seen) VALUES (?, ?, '', 'active', ?, ?);",
            ("IA_et_LLM_Local", "RAG_et_VectorDB", ts, ts),
        )
        conn.execute(
            "INSERT OR IGNORE INTO sub_topics (macro_topic, sub_topic, description, status, created_at, last_seen) VALUES (?, ?, '', 'active', ?, ?);",
            ("IA_et_LLM_Local", "Branche_Vide_Sans_Vecteur", ts, ts),
        )
        conn.execute(
            "INSERT OR IGNORE INTO sub_topics (macro_topic, sub_topic, description, status, created_at, last_seen) VALUES (?, ?, '', 'active', ?, ?);",
            ("Sante_et_Pharmacologie", "Sommeil", ts, ts),
        )
        conn.execute(
            "INSERT OR IGNORE INTO entities (entity_key, name, aliases_json, macro_topic, sub_topic, mention_count, first_seen, last_seen) VALUES (?, ?, '[]', ?, ?, 5, ?, ?);",
            ("lancedb", "LanceDB", "IA_et_LLM_Local", "RAG_et_VectorDB", ts, ts),
        )
        conn.execute(
            "INSERT INTO beliefs (statement, stance, semantic_topic, sub_topic, first_seen, last_seen, status) VALUES (?, 'pour', ?, ?, ?, ?, 'active');",
            ("Le compilateur CPU 0 Mo VRAM surpasse le RAG plat.", "IA_et_LLM_Local", "RAG_et_VectorDB", ts, ts),
        )
        conn.execute(
            "INSERT INTO beliefs (statement, stance, semantic_topic, sub_topic, first_seen, last_seen, status) VALUES (?, 'pour', ?, ?, ?, ?, 'active');",
            ("Les vecteurs bge-m3 sur CPU suffisent pour le routage.", "IA_et_LLM_Local", "RAG_et_VectorDB", ts, ts),
        )
        conn.execute(
            "INSERT INTO beliefs (statement, stance, semantic_topic, sub_topic, first_seen, last_seen, status) VALUES (?, 'pour', ?, ?, ?, ?, 'active');",
            ("Suivi médical privé hors export.", "Sante_et_Pharmacologie", "Sommeil", ts, ts),
        )


def test_create_snapshot_levels_cohesion_polarity_and_empty_branch_safety(tmp_path):
    db = DBManager(db_path=tmp_path / "snap_core.db")
    t0 = datetime(2026, 11, 30, 5, 0, tzinfo=timezone.utc)
    _seed_beliefs_and_taxonomy(db, t0)

    bridge = DeterministicMockBridge(seed=101)
    graph = SQLiteTopologyGraph(db_path=db.db_path)
    axis = BipolarAxisSpec(
        axis_id="meta_det_emerge",
        short_label="Contrôle déterministe vs émergence",
        label_pole_neg="Contrôle strict",
        label_pole_pos="Émergence libre",
    )
    graph.upsert_cognitive_axis(axis, bridge.embed_one("Contrôle strict"), bridge.embed_one("Émergence libre"))

    # Vecteurs pré-calculés LanceDB (incluant une branche sans croyance SQLite)
    adapter = LanceDBAdapter(
        records=[
            {
                "id": "c1",
                "title": "LanceDB CPU",
                "semantic_topic": "IA_et_LLM_Local",
                "sub_topic": "RAG_et_VectorDB",
                "vector": bridge.embed_one("LanceDB CPU indexation"),
            }
        ]
    )
    mgr = SnapshotManager(db=db, vector_adapter=adapter, embedder=bridge)
    summary = mgr.create_snapshot(trigger_type="manual", snapshot_id="snap_t0", now=t0, notes="Initial")

    assert summary.snapshot_id == "snap_t0"
    assert summary.trigger_type == "manual"
    assert summary.total_beliefs == 3
    assert summary.node_count == 4  # 2 macros + 2 subs avec vecteurs (la branche vide est ignorée sans crash)

    # Lecture complète
    tree = mgr.get_snapshot_tree("snap_t0")
    assert set(tree.keys()) == {
        "IA_et_LLM_Local",
        "IA_et_LLM_Local/RAG_et_VectorDB",
        "Sante_et_Pharmacologie",
        "Sante_et_Pharmacologie/Sommeil",
    }
    assert "IA_et_LLM_Local/Branche_Vide_Sans_Vecteur" not in tree

    rag_node = tree["IA_et_LLM_Local/RAG_et_VectorDB"]
    assert rag_node.node_level == 2
    assert rag_node.belief_count == 2
    assert rag_node.entity_count == 1
    assert -1.0 <= rag_node.cohesion_score <= 1.0
    assert "meta_det_emerge" in rag_node.polarity_map
    assert -1.0 <= rag_node.polarity_map["meta_det_emerge"]["mu"] <= 1.0
    assert rag_node.polarity_map["meta_det_emerge"]["var"] >= 0.0

    # Filtrage confidentialité (exclude_topics)
    public_tree = mgr.get_snapshot_tree("snap_t0", exclude_topics=["Sante_et_Pharmacologie"])
    assert set(public_tree.keys()) == {"IA_et_LLM_Local", "IA_et_LLM_Local/RAG_et_VectorDB"}
    public_vecs = mgr.get_snapshot_vectors("snap_t0", exclude_topics=["Sante_et_Pharmacologie"])
    assert set(public_vecs.keys()) == {"IA_et_LLM_Local", "IA_et_LLM_Local/RAG_et_VectorDB"}
    for vec in public_vecs.values():
        assert vec.shape == (1024,) and vec.dtype == np.float32
        assert abs(float(np.linalg.norm(vec)) - 1.0) < 1e-5


def test_select_reference_snapshot_lookback_and_single_snapshot(tmp_path):
    db = DBManager(db_path=tmp_path / "snap_ref.db")
    bridge = DeterministicMockBridge(seed=101)
    adapter = LanceDBAdapter(
        records=[{"id": "c1", "semantic_topic": "IA_et_LLM_Local", "vector": bridge.embed_one("doc")}]
    )
    mgr = SnapshotManager(db=db, vector_adapter=adapter, embedder=bridge)

    t_now = datetime(2026, 11, 30, 5, 0, tzinfo=timezone.utc)
    mgr.create_snapshot(trigger_type="weekly", snapshot_id="snap_j90", now=t_now - timedelta(days=88))
    # Un seul snapshot -> aucun référent antérieur
    assert mgr.select_reference_snapshot("snap_j90", lookback_days=30) is None

    mgr.create_snapshot(trigger_type="weekly", snapshot_id="snap_j32", now=t_now - timedelta(days=32))
    mgr.create_snapshot(trigger_type="weekly", snapshot_id="snap_j7", now=t_now - timedelta(days=7))
    mgr.create_snapshot(trigger_type="weekly", snapshot_id="snap_now", now=t_now)

    assert mgr.select_reference_snapshot("snap_now", lookback_days=30) == "snap_j32"
    assert mgr.select_reference_snapshot("snap_now", lookback_days=90) == "snap_j90"
    assert mgr.select_reference_snapshot("snap_now", lookback_days=5) == "snap_j7"
    assert [r.snapshot_id for r in mgr.list_snapshots()] == ["snap_now", "snap_j7", "snap_j32", "snap_j90"]


def test_reproducibility_and_500_docs_50_branches_benchmark(tmp_path):
    db_path = tmp_path / "bench_500.db"
    graph = SQLiteTopologyGraph(db_path=db_path)
    bridge = DeterministicMockBridge(seed=101)

    macros = [f"Macro_{i:02d}" for i in range(16)]
    sub_pairs = [(macros[i % 16], f"Sub_{i:02d}") for i in range(34)]
    records = [
        {
            "id": f"doc_{idx}",
            "semantic_topic": sub_pairs[idx % len(sub_pairs)][0],
            "sub_topic": sub_pairs[idx % len(sub_pairs)][1],
            "vector": bridge.embed_one(f"doc_{idx}"),
        }
        for idx in range(500)
    ]

    mgr = SnapshotManager(db=graph, vector_adapter=LanceDBAdapter(records=records), embedder=bridge)
    t0 = datetime(2026, 11, 30, 5, 0, tzinfo=timezone.utc)
    s1 = mgr.create_snapshot(trigger_type="weekly", snapshot_id="snap_a", now=t0)
    s2 = mgr.create_snapshot(trigger_type="weekly", snapshot_id="snap_b", now=t0 + timedelta(seconds=1))

    assert s1.node_count == 50  # 16 macros + 34 subs
    assert s2.node_count == 50
    assert s1.duration_ms < 2000.0  # < 2 s CPU

    # Reproductibilité stricte < 1e-6
    v1 = mgr.get_snapshot_vectors("snap_a")
    v2 = mgr.get_snapshot_vectors("snap_b")
    assert set(v1.keys()) == set(v2.keys())
    for k in v1:
        assert abs(1.0 - float(np.dot(v1[k], v2[k]))) < 1e-6

    # Taille SQLite pour 1 snapshot complet (< 500 Ko)
    with graph.connect() as conn:
        conn.execute("DELETE FROM snapshot_runs WHERE snapshot_id = 'snap_b';")
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("VACUUM;")
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
    finally:
        conn.close()
    assert db_path.stat().st_size < 500 * 1024


def test_lancedb_adapter_query_excludes_branch_and_private_topics():
    bridge = DeterministicMockBridge(seed=101)
    target_vec = bridge.embed_one("Compilateur topologique")
    adapter = LanceDBAdapter(
        records=[
            {"id": "1", "semantic_topic": "IA_et_LLM_Local", "sub_topic": "RAG", "vector": target_vec},
            {"id": "2", "semantic_topic": "Sante_et_Pharmacologie", "sub_topic": "Sommeil", "vector": target_vec},
            {"id": "3", "semantic_topic": "Dev_et_Architecture_Tech", "sub_topic": "API", "vector": target_vec},
        ]
    )
    hits = adapter.query_by_vector(
        target_vec,
        top_k=5,
        exclude_branch="IA_et_LLM_Local/RAG",
        exclude_topics=["Sante_et_Pharmacologie"],
    )
    assert [h["id"] for h in hits] == ["3"]


def test_hooks_in_taxonomy_consolidator_and_graph_defragmenter(exo_env):
    db = exo_env.db
    t0 = date(2026, 11, 30)

    # 1. Hook taxonomy_consolidator.maintain_taxonomy (trigger_type='consolidation')
    res = tc.maintain_taxonomy(db, use_embeddings=False, today=t0, force=True)
    assert res["consolidated"] is True
    assert res.get("snapshot_id") is not None

    # 2. Hook graph_defragmenter._run_defragmentation_cycle (trigger_type='weekly')
    fake_store = mock.MagicMock()
    fake_store._table = None
    defrag = GraphDefragmenter(db_manager=db, vector_store=fake_store)
    with mock.patch.object(defrag, "find_merge_and_contradiction_candidates", return_value=[]):
        defrag_res = defrag._run_defragmentation_cycle()
    assert defrag_res.get("snapshot_id") is not None

    runs = SnapshotManager(db=db).list_snapshots()
    assert {r.trigger_type for r in runs} >= {"consolidation", "weekly"}
    assert verify_import_boundaries(_REPO_ROOT) == []
