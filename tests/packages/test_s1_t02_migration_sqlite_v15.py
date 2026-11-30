"""
Tests hermétiques du ticket S1_T02 — Migration SQLite v15 (source de vérité unique
dans packages/memory_topology/sqlite_graph.py), contraintes FK/CHECK/UNIQUE,
sérialisation vectorielle stricte float32[1024] et traversée de graphe typé 1–2 sauts.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest

from packages.memory_topology import (
    BGE_M3_DIM,
    MAX_PACKED_VECTOR_BYTES,
    SCHEMA_VERSION_V15,
    V15_TABLES,
    DeterministicMockBridge,
    SQLiteTopologyGraph,
    apply_migration_v15,
    pack_vector_f32,
    unpack_vector_f32,
)
from packages.schemas import BipolarAxisSpec, SeamEventRecord
from scripts.check_boundaries import verify_import_boundaries
from src.database.db_manager import DBManager, RawActivityRecord

_REPO_ROOT = Path(__file__).resolve().parents[2]


# ==============================================================================
# 1. Migration SQLite v15 (base neuve, v13 -> v15, v14 -> v15, idempotence)
# ==============================================================================

def test_fresh_db_initializes_at_v15_with_29_tables(tmp_path):
    db_path = tmp_path / "fresh_v15.db"
    DBManager(db_path=db_path)

    with sqlite3.connect(db_path) as conn:
        version = conn.execute("PRAGMA user_version;").fetchone()[0]
        tables = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"
            ).fetchall()
        }
    assert version == SCHEMA_VERSION_V15 == 15
    assert set(V15_TABLES).issubset(tables)
    assert len(tables) == 29


def test_migration_from_v13_and_v14_preserves_data_and_is_idempotent(tmp_path):
    db_path = tmp_path / "upgrade_test.db"
    db = DBManager(db_path=db_path)
    t0 = datetime(2026, 11, 20, 10, 0, 0)
    db.insert_raw_activities_batch(
        [
            RawActivityRecord(
                timestamp_start=t0,
                timestamp_end=t0,
                duration_sec=120,
                executable="Code.exe",
                window_title="sqlite_graph.py",
                semantic_topic="Dev_et_Architecture_Tech",
            )
        ]
    )

    # Simule une base restée en v13 sans les tables v15
    with sqlite3.connect(db_path) as conn:
        for tbl in reversed(V15_TABLES):
            conn.execute(f"DROP TABLE IF EXISTS {tbl};")
        conn.execute("PRAGMA user_version = 13;")
        conn.commit()

    # Rejeu migration v13 -> v15 via DBManager
    DBManager(db_path=db_path)
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("PRAGMA user_version;").fetchone()[0] == 15
        assert conn.execute("SELECT COUNT(*) FROM raw_activity;").fetchone()[0] == 1
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()}
        assert set(V15_TABLES).issubset(tables)

        # Simule une base en v14 sans tables v15, puis re-migre -> v15
        for tbl in reversed(V15_TABLES):
            conn.execute(f"DROP TABLE IF EXISTS {tbl};")
        conn.execute("PRAGMA user_version = 14;")
        conn.commit()

    DBManager(db_path=db_path)
    # Idempotence : rappeler apply_migration_v15 deux fois sur une base déjà en v15
    with sqlite3.connect(db_path) as conn:
        apply_migration_v15(conn)
        apply_migration_v15(conn)
        assert conn.execute("PRAGMA user_version;").fetchone()[0] == 15
        assert conn.execute("SELECT COUNT(*) FROM raw_activity;").fetchone()[0] == 1


# ==============================================================================
# 2. Contraintes strictes PRAGMA foreign_keys = ON, CHECK et UNIQUE
# ==============================================================================

def test_foreign_keys_check_and_unique_constraints_enforced(tmp_path):
    db_path = tmp_path / "constraints.db"
    graph = SQLiteTopologyGraph(db_path=db_path)
    bridge = DeterministicMockBridge(seed=101)
    blob = pack_vector_f32(bridge.embed_one("centroid"))
    now_iso = "2026-11-30T05:00:00+00:00"

    # 1. trigger_type invalide rejeté par CHECK
    with pytest.raises(sqlite3.IntegrityError):
        with graph.connect() as conn:
            conn.execute(
                "INSERT INTO snapshot_runs (snapshot_id, created_at, trigger_type, total_beliefs) VALUES (?, ?, ?, ?);",
                ("snap_bad", now_iso, "invalid_trigger", 5),
            )

    # Insertion valide d'un snapshot_run
    with graph.connect() as conn:
        assert conn.execute("PRAGMA foreign_keys;").fetchone()[0] == 1
        conn.execute(
            "INSERT INTO snapshot_runs (snapshot_id, created_at, trigger_type, total_beliefs) VALUES (?, ?, ?, ?);",
            ("snap_ok", now_iso, "weekly", 10),
        )

    # 2. Foreign key tree_snapshots -> snapshot_runs rejetée si snapshot_id inconnu
    with pytest.raises(sqlite3.IntegrityError):
        with graph.connect() as conn:
            conn.execute(
                """
                INSERT INTO tree_snapshots (snapshot_id, node_level, node_path, centroid_bge_m3, polarity_map, belief_count, cohesion_score)
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                ("snap_unknown", 1, "IA_et_LLM_Local", blob, "{}", 3, 0.8),
            )

    # 3. node_level hors (1, 2) rejeté par CHECK
    with pytest.raises(sqlite3.IntegrityError):
        with graph.connect() as conn:
            conn.execute(
                """
                INSERT INTO tree_snapshots (snapshot_id, node_level, node_path, centroid_bge_m3, polarity_map, belief_count, cohesion_score)
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                ("snap_ok", 3, "IA_et_LLM_Local/Sub/Entity", blob, "{}", 3, 0.8),
            )

    # 4. UNIQUE(snapshot_id, node_path)
    with graph.connect() as conn:
        conn.execute(
            """
            INSERT INTO tree_snapshots (snapshot_id, node_level, node_path, centroid_bge_m3, polarity_map, belief_count, cohesion_score)
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            ("snap_ok", 1, "IA_et_LLM_Local", blob, "{}", 3, 0.8),
        )
    with pytest.raises(sqlite3.IntegrityError):
        with graph.connect() as conn:
            conn.execute(
                """
                INSERT INTO tree_snapshots (snapshot_id, node_level, node_path, centroid_bge_m3, polarity_map, belief_count, cohesion_score)
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                ("snap_ok", 1, "IA_et_LLM_Local", blob, "{}", 4, 0.85),
            )

    # 5. seam_type invalide rejeté par CHECK
    with pytest.raises(sqlite3.IntegrityError):
        with graph.connect() as conn:
            conn.execute(
                """
                INSERT INTO seams_log (seam_id, detected_at, seam_type, source_branch, delta_theta, evidence_ids)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                ("seam_bad", now_iso, "bogus_type", "IA_et_LLM_Local", 0.4, "[]"),
            )

    # 6. seam status invalide rejeté par CHECK
    with pytest.raises(sqlite3.IntegrityError):
        with graph.connect() as conn:
            conn.execute(
                """
                INSERT INTO seams_log (seam_id, detected_at, seam_type, source_branch, delta_theta, evidence_ids, status)
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                ("seam_bad2", now_iso, "hot_dissonance", "IA_et_LLM_Local", 0.4, "[]", "archived"),
            )

    # 7. edge_type invalide et weight <= 0 rejetés par CHECK
    with pytest.raises(sqlite3.IntegrityError):
        with graph.connect() as conn:
            conn.execute(
                "INSERT INTO knowledge_edges (source_id, target_id, edge_type, weight, created_at) VALUES (?, ?, ?, ?, ?);",
                ("a", "b", "invented_edge", 1.0, now_iso),
            )
    with pytest.raises(sqlite3.IntegrityError):
        with graph.connect() as conn:
            conn.execute(
                "INSERT INTO knowledge_edges (source_id, target_id, edge_type, weight, created_at) VALUES (?, ?, ?, ?, ?);",
                ("a", "b", "contredit", 0.0, now_iso),
            )


# ==============================================================================
# 3. Blobs vectoriels stricts (dtype == float32, shape == (1024,), <= 4,5 Ko)
# ==============================================================================

def test_pack_unpack_vector_f32_strict_validation_and_size():
    bridge = DeterministicMockBridge(seed=77)
    vec = bridge.embed_one("vecteur bge-m3 de test")

    blob = pack_vector_f32(vec)
    assert isinstance(blob, bytes)
    assert len(blob) <= MAX_PACKED_VECTOR_BYTES  # <= 4,5 Ko

    restored = unpack_vector_f32(blob)
    assert restored.dtype == np.float32
    assert restored.shape == (BGE_M3_DIM,)
    assert float(np.max(np.abs(restored - vec))) < 1e-6

    # Rejet dtype != float32 (ex. float64, int32)
    with pytest.raises(ValueError, match="float32"):
        pack_vector_f32(vec.astype(np.float64))
    with pytest.raises(TypeError):
        pack_vector_f32([0.0] * BGE_M3_DIM)  # type: ignore[arg-type]

    # Rejet shape != (1024,)
    with pytest.raises(ValueError, match="shape"):
        pack_vector_f32(np.zeros(512, dtype=np.float32))
    with pytest.raises(ValueError, match="shape"):
        pack_vector_f32(np.zeros((1, BGE_M3_DIM), dtype=np.float32))

    # Rejet NaN / Inf
    bad = vec.copy()
    bad[0] = np.nan
    with pytest.raises(ValueError, match="NaN"):
        pack_vector_f32(bad)

    # Rejet blob corrompu ou tronqué
    with pytest.raises(ValueError):
        unpack_vector_f32(b"not-zlib-data")
    with pytest.raises(ValueError):
        unpack_vector_f32(b"")


def test_snapshot_storage_footprint_under_500kb_for_100_nodes(tmp_path):
    """Vérifie le critère d'audit S1_T02 : 100 nœuds complets < 500 Ko dans SQLite."""
    db_path = tmp_path / "footprint.db"
    graph = SQLiteTopologyGraph(db_path=db_path)
    bridge = DeterministicMockBridge(seed=101)
    now_iso = "2026-11-30T05:00:00+00:00"

    with graph.connect() as conn:
        conn.execute(
            "INSERT INTO snapshot_runs (snapshot_id, created_at, trigger_type, total_beliefs) VALUES (?, ?, ?, ?);",
            ("snap_100", now_iso, "weekly", 500),
        )
        for i in range(100):
            blob = pack_vector_f32(bridge.embed_one(f"branch_{i}"))
            pol = json.dumps({"ax1": {"mu": 0.25, "var": 0.12}, "ax2": {"mu": -0.4, "var": 0.08}})
            conn.execute(
                """
                INSERT INTO tree_snapshots
                (snapshot_id, node_level, node_path, centroid_bge_m3, polarity_map, belief_count, entity_count, cohesion_score)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """,
                ("snap_100", 1 if i < 16 else 2, f"Macro_{i % 16}/Sub_{i}", blob, pol, 5, 3, 0.78),
            )

    # Checkpoint WAL pour mesurer la taille réelle consolidée
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
    size_bytes = db_path.stat().st_size
    assert size_bytes < 500 * 1024, f"Empreinte 100 nœuds trop élevée : {size_bytes} octets"


# ==============================================================================
# 4. Graphe d'adjacence typé (1–2 sauts + anti-cycles), axes et coutures filtrées
# ==============================================================================

def test_typed_neighbors_1_and_2_hops_with_cycle_protection(tmp_path):
    graph = SQLiteTopologyGraph(db_path=tmp_path / "graph.db")

    # Graphe cyclique : A --depend_de--> B --contredit--> C --prolonge--> A ; B --bloque--> D
    graph.upsert_knowledge_edge("note_A", "note_B", "depend_de", weight=0.9)
    graph.upsert_knowledge_edge("note_B", "note_C", "contredit", weight=0.8)
    graph.upsert_knowledge_edge("note_C", "note_A", "prolonge", weight=0.7)  # cycle vers la graine
    graph.upsert_knowledge_edge("note_B", "note_D", "bloque", weight=0.6)
    graph.upsert_knowledge_edge("note_D", "note_E", "prolonge", weight=1.0)  # hop 3 (hors limite max_hops=2)

    # 1 saut
    hop1 = graph.get_typed_neighbors(["note_A"], max_hops=1)
    assert [n["node_id"] for n in hop1] == ["note_B"]
    assert hop1[0]["edge_type"] == "depend_de" and hop1[0]["hop"] == 1

    # 2 sauts (doit trouver B, C, D sans boucler sur A et sans atteindre E)
    hop2 = graph.get_typed_neighbors(["note_A"], max_hops=2)
    ids = [n["node_id"] for n in hop2]
    assert ids == ["note_B", "note_C", "note_D"]
    assert "note_A" not in ids and "note_E" not in ids

    # Filtrage par type d'arête
    only_dep_contra = graph.get_typed_neighbors(["note_A"], max_hops=2, edge_types=["depend_de", "contredit"])
    assert [n["node_id"] for n in only_dep_contra] == ["note_B", "note_C"]


def test_cognitive_axes_and_seams_privacy_filter(tmp_path):
    graph = SQLiteTopologyGraph(db_path=tmp_path / "axes_seams.db")
    bridge = DeterministicMockBridge(seed=101)

    axis = BipolarAxisSpec(
        axis_id="meta_det_emerge",
        short_label="Contrôle déterministe vs émergence",
        label_pole_neg="Contrôle",
        label_pole_pos="Émergence",
        linked_node="IA_et_LLM_Local",
    )
    neg_v = bridge.embed_one("Contrôle déterministe strict")
    pos_v = bridge.embed_one("Émergence exploratoire libre")
    graph.upsert_cognitive_axis(axis, neg_v, pos_v)

    loaded = graph.get_cognitive_axes()
    assert len(loaded) == 1
    assert loaded[0][0] == axis
    np.testing.assert_allclose(loaded[0][1], neg_v, atol=1e-6)
    np.testing.assert_allclose(loaded[0][2], pos_v, atol=1e-6)

    now = datetime(2026, 11, 30, 5, 10, tzinfo=timezone.utc)
    graph.insert_seam_event(
        SeamEventRecord(
            seam_id="seam_public",
            detected_at=now,
            seam_type="hot_dissonance",
            source_branch="IA_et_LLM_Local/RAG_et_VectorDB",
            axis_id="meta_det_emerge",
            delta_theta=0.45,
            evidence_ids=["b1"],
        )
    )
    graph.insert_seam_event(
        SeamEventRecord(
            seam_id="seam_private",
            detected_at=now,
            seam_type="isomorphism",
            source_branch="IA_et_LLM_Local/RAG_et_VectorDB",
            target_branch="Sante_et_Pharmacologie/Sommeil",
            axis_id="meta_det_emerge",
            delta_theta=0.51,
            evidence_ids=["b2"],
        )
    )

    all_seams = graph.list_seams()
    assert {s.seam_id for s in all_seams} == {"seam_public", "seam_private"}

    filtered = graph.list_seams(exclude_topics=["Sante_et_Pharmacologie"])
    assert [s.seam_id for s in filtered] == ["seam_public"]
    assert filtered[0].excluded_topics_applied is True


def test_single_source_of_truth_and_boundaries(tmp_path):
    """Vérifie qu'aucun DDL v15 n'est dupliqué dans db_manager.py, que DBManager délègue bien et que les frontières restent vertes."""
    db_mgr_src = (_REPO_ROOT / "src" / "database" / "db_manager.py").read_text(encoding="utf-8")
    assert "apply_migration_v15" in db_mgr_src
    for tbl in V15_TABLES:
        assert f"CREATE TABLE IF NOT EXISTS {tbl}" not in db_mgr_src
    assert verify_import_boundaries(_REPO_ROOT) == []

    # Vérifie la délégation DBManager -> packages/memory_topology/sqlite_graph.py
    db = DBManager(db_path=tmp_path / "delegation.db")
    db.upsert_knowledge_edge("n1", "n2", "contredit", weight=0.95)
    neighbors = db.get_typed_neighbors(["n1"], max_hops=1)
    assert len(neighbors) == 1 and neighbors[0]["node_id"] == "n2" and neighbors[0]["edge_type"] == "contredit"
    seam_id = db.insert_seam_event(
        SeamEventRecord(
            seam_id="seam_mgr_1",
            detected_at=datetime(2026, 11, 30, 5, 15, tzinfo=timezone.utc),
            seam_type="macro_delta",
            source_branch="IA_et_LLM_Local",
            delta_theta=0.33,
            evidence_ids=["b_10"],
        )
    )
    assert seam_id == "seam_mgr_1"
