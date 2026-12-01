"""
Couche persistance topologique SQLite WAL (Migration v15 — source de vérité unique).

Gère les 5 tables de l'Étape 2 :
- `snapshot_runs` : en-têtes de captures temporelles de l'arbre taxonomique
- `tree_snapshots` : nœuds figés (centroïde bge-m3 compressé, polarity_map, cohésion)
- `cognitive_axes` : hiérarchie des axes bipolaires et leurs vecteurs d'ancres
- `seams_log` : journal des coutures, dissonances à chaud et transferts isomorphes
- `knowledge_edges` : graphe d'adjacence orienté typé (contredit, depend_de, prolonge, bloque)

Invariants :
- 0 Mo VRAM (100 % CPU : sqlite3 + numpy + zlib).
- Zéro import depuis `src/` ou `apps/*`.
- `PRAGMA foreign_keys = ON` et contraintes `CHECK` / `UNIQUE` strictes.
- Validation explicite `dtype == float32` et `shape == (1024,)` dans `pack_vector_f32` / `unpack_vector_f32`.
"""

from __future__ import annotations

import json
import sqlite3
import zlib
from collections import deque
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Sequence, Set, Tuple

import numpy as np

from packages.memory_topology.embedding_bridge import BGE_M3_DIM
from packages.schemas.contracts import (
    BipolarAxisSpec,
    EdgeType,
    SeamEventRecord,
    SeamStatus,
)

SCHEMA_VERSION_V15 = 15
MAX_PACKED_VECTOR_BYTES = 4608  # 4,5 Ko max par vecteur float32[1024]

V15_TABLES: Tuple[str, ...] = (
    "snapshot_runs",
    "tree_snapshots",
    "cognitive_axes",
    "seams_log",
    "knowledge_edges",
)

# ==============================================================================
# DDL SOURCE DE VÉRITÉ UNIQUE (MIGRATION v15)
# ==============================================================================

_V15_DDL_STATEMENTS: Tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS snapshot_runs (
        snapshot_id   TEXT PRIMARY KEY,
        created_at    TIMESTAMP NOT NULL,
        trigger_type  TEXT NOT NULL CHECK (trigger_type IN ('weekly', 'consolidation', 'manual')),
        total_beliefs INTEGER NOT NULL CHECK (total_beliefs >= 0),
        notes         TEXT NOT NULL DEFAULT ''
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS tree_snapshots (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        snapshot_id     TEXT NOT NULL REFERENCES snapshot_runs(snapshot_id) ON DELETE CASCADE,
        node_level      INTEGER NOT NULL CHECK (node_level IN (1, 2)),
        node_path       TEXT NOT NULL,
        centroid_bge_m3 BLOB NOT NULL,
        polarity_map    JSON NOT NULL,
        belief_count    INTEGER NOT NULL CHECK (belief_count >= 0),
        entity_count    INTEGER NOT NULL DEFAULT 0 CHECK (entity_count >= 0),
        cohesion_score  REAL NOT NULL CHECK (cohesion_score >= -1.0 AND cohesion_score <= 1.0),
        UNIQUE(snapshot_id, node_path)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS cognitive_axes (
        axis_id        TEXT PRIMARY KEY,
        parent_axis_id TEXT REFERENCES cognitive_axes(axis_id) ON DELETE SET NULL,
        short_label    TEXT NOT NULL,
        label_pole_neg TEXT NOT NULL,
        label_pole_pos TEXT NOT NULL,
        anchor_neg_vec BLOB NOT NULL,
        anchor_pos_vec BLOB NOT NULL,
        linked_node    TEXT,
        is_active      BOOLEAN NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS seams_log (
        seam_id       TEXT PRIMARY KEY,
        detected_at   TIMESTAMP NOT NULL,
        seam_type     TEXT NOT NULL CHECK (seam_type IN ('micro_parallax', 'macro_delta', 'isomorphism', 'hot_dissonance')),
        source_branch TEXT NOT NULL,
        target_branch TEXT,
        axis_id       TEXT REFERENCES cognitive_axes(axis_id) ON DELETE SET NULL,
        delta_theta   REAL NOT NULL,
        evidence_ids  JSON NOT NULL,
        status        TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'acknowledged', 'resolved'))
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS knowledge_edges (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        source_id  TEXT NOT NULL,
        target_id  TEXT NOT NULL,
        edge_type  TEXT NOT NULL CHECK (edge_type IN ('contredit', 'depend_de', 'prolonge', 'bloque')),
        weight     REAL NOT NULL DEFAULT 1.0 CHECK (weight > 0.0),
        created_at TIMESTAMP NOT NULL,
        UNIQUE(source_id, target_id, edge_type)
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_tree_snapshots_path_snap ON tree_snapshots(node_path, snapshot_id);",
    "CREATE INDEX IF NOT EXISTS idx_tree_snapshots_snap_level ON tree_snapshots(snapshot_id, node_level);",
    "CREATE INDEX IF NOT EXISTS idx_seams_status_detected ON seams_log(status, detected_at);",
    "CREATE INDEX IF NOT EXISTS idx_seams_branch ON seams_log(source_branch);",
    "CREATE INDEX IF NOT EXISTS idx_edges_source_type ON knowledge_edges(source_id, edge_type);",
    "CREATE INDEX IF NOT EXISTS idx_edges_target_type ON knowledge_edges(target_id, edge_type);",
)


def apply_migration_v15(conn: sqlite3.Connection) -> None:
    """
    Applique de manière strictement additive et idempotente le schéma v15 (5 tables + index)
    et porte `PRAGMA user_version` à 15 (sans jamais rétrograder une version supérieure).
    """
    conn.execute("PRAGMA foreign_keys = ON;")
    for stmt in _V15_DDL_STATEMENTS:
        conn.execute(stmt)
    current_version = conn.execute("PRAGMA user_version;").fetchone()[0]
    if current_version < SCHEMA_VERSION_V15:
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION_V15};")


# ==============================================================================
# SÉRIALISATION VECTORIELLE STRICTE (float32[1024] + zlib)
# ==============================================================================

def pack_vector_f32(vec: np.ndarray, expected_dim: int = BGE_M3_DIM) -> bytes:
    """
    Sérialise et compresse (zlib) un vecteur float32 strictement de forme (1024,).
    Rejette explicitement tout autre dtype ou toute autre forme pour éviter toute corruption silencieuse.
    """
    if not isinstance(vec, np.ndarray):
        raise TypeError(f"pack_vector_f32 attend un numpy.ndarray, reçu {type(vec).__name__}.")
    if vec.dtype != np.float32:
        raise ValueError(f"pack_vector_f32 exige dtype=float32, reçu dtype={vec.dtype}.")
    if vec.shape != (expected_dim,):
        raise ValueError(f"pack_vector_f32 exige shape=({expected_dim},), reçu shape={vec.shape}.")
    if not np.all(np.isfinite(vec)):
        raise ValueError("pack_vector_f32 rejette les vecteurs contenant NaN ou Inf.")

    raw_bytes = np.ascontiguousarray(vec, dtype="<f4").tobytes()
    return zlib.compress(raw_bytes, level=6)


def unpack_vector_f32(blob: bytes, expected_dim: int = BGE_M3_DIM) -> np.ndarray:
    """
    Décompresse et reconstruit un vecteur float32 de forme (1024,) depuis un BLOB SQLite.
    Vérifie la taille exacte après décompression et la finitude des valeurs.
    """
    if not isinstance(blob, (bytes, bytearray, memoryview)) or len(blob) == 0:
        raise ValueError("unpack_vector_f32 attend un BLOB non vide.")
    try:
        raw_bytes = zlib.decompress(bytes(blob))
    except zlib.error as exc:
        raise ValueError(f"BLOB vectoriel corrompu (échec décompression zlib) : {exc}") from exc

    expected_bytes = expected_dim * 4
    if len(raw_bytes) != expected_bytes:
        raise ValueError(
            f"Taille de vecteur invalide après décompression : reçu {len(raw_bytes)} octets, "
            f"attendu {expected_bytes} octets (float32[{expected_dim}])."
        )

    vec = np.frombuffer(raw_bytes, dtype="<f4").astype(np.float32, copy=True)
    if vec.shape != (expected_dim,) or not np.all(np.isfinite(vec)):
        raise ValueError("Vecteur reconstruit invalide (shape ou valeurs non finies).")
    return vec


# ==============================================================================
# OPÉRATIONS RELATIONNELLES & GRAPHE D'ADJACENCE TYPÉ (FONCTIONS SUR CONNEXION)
# ==============================================================================

def _format_ts(ts: Optional[datetime]) -> str:
    dt = ts or datetime.now(timezone.utc)
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _branch_excluded(branch: Optional[str], exclude_set: Set[str]) -> bool:
    if not branch or not exclude_set:
        return False
    macro = branch.split("/", 1)[0].strip()
    return macro in exclude_set or branch.strip() in exclude_set


def upsert_knowledge_edge_conn(
    conn: sqlite3.Connection,
    source_id: str,
    target_id: str,
    edge_type: EdgeType,
    weight: float = 1.0,
    created_at: Optional[datetime] = None,
) -> None:
    """Insère ou met à jour une arête orientée typée dans `knowledge_edges`."""
    conn.execute(
        """
        INSERT INTO knowledge_edges (source_id, target_id, edge_type, weight, created_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(source_id, target_id, edge_type) DO UPDATE SET
            weight = excluded.weight,
            created_at = excluded.created_at;
        """,
        (source_id, target_id, edge_type, float(weight), _format_ts(created_at)),
    )


def get_typed_neighbors_conn(
    conn: sqlite3.Connection,
    seed_ids: Sequence[str],
    max_hops: int = 2,
    edge_types: Optional[Sequence[str]] = None,
    exclude_ids: Optional[Sequence[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Traversée BFS multi-sauts (1 à `max_hops`) sur `knowledge_edges` avec protection anti-cycles.
    Retourne les voisins découverts hors `seed_ids` et `exclude_ids`, triés par (hop, -weight, node_id).
    """
    if max_hops < 1 or not seed_ids:
        return []

    seeds = [s for s in seed_ids if s]
    if not seeds:
        return []

    blocked: Set[str] = set(seeds)
    if exclude_ids:
        blocked.update(exclude_ids)

    visited: Set[str] = set(seeds)
    discovered: Dict[str, Dict[str, Any]] = {}
    queue: deque[Tuple[str, int, List[str]]] = deque((s, 0, [s]) for s in seeds)

    type_filter = list(edge_types) if edge_types else None

    while queue:
        current_id, depth, path = queue.popleft()
        if depth >= max_hops:
            continue

        if type_filter:
            placeholders = ",".join("?" for _ in type_filter)
            sql = (
                f"SELECT target_id, edge_type, weight FROM knowledge_edges "
                f"WHERE source_id = ? AND edge_type IN ({placeholders}) "
                f"ORDER BY weight DESC, target_id ASC;"
            )
            rows = conn.execute(sql, [current_id, *type_filter]).fetchall()
        else:
            rows = conn.execute(
                "SELECT target_id, edge_type, weight FROM knowledge_edges "
                "WHERE source_id = ? ORDER BY weight DESC, target_id ASC;",
                (current_id,),
            ).fetchall()

        next_hop = depth + 1
        for row in rows:
            target_id = row["target_id"] if isinstance(row, sqlite3.Row) else row[0]
            e_type = row["edge_type"] if isinstance(row, sqlite3.Row) else row[1]
            weight = float(row["weight"] if isinstance(row, sqlite3.Row) else row[2])

            if target_id in blocked or target_id in visited:
                continue

            visited.add(target_id)
            next_path = [*path, target_id]
            discovered[target_id] = {
                "node_id": target_id,
                "hop": next_hop,
                "edge_type": e_type,
                "weight": weight,
                "via_source_id": current_id,
                "path": next_path,
            }
            if next_hop < max_hops:
                queue.append((target_id, next_hop, next_path))

    return sorted(
        discovered.values(),
        key=lambda item: (item["hop"], -item["weight"], item["node_id"]),
    )


def insert_seam_event_conn(conn: sqlite3.Connection, seam: SeamEventRecord) -> str:
    """Insère ou met à jour un événement dans `seams_log` et retourne son `seam_id`."""
    conn.execute(
        """
        INSERT INTO seams_log (
            seam_id, detected_at, seam_type, source_branch, target_branch,
            axis_id, delta_theta, evidence_ids, status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(seam_id) DO UPDATE SET
            detected_at = excluded.detected_at,
            seam_type = excluded.seam_type,
            source_branch = excluded.source_branch,
            target_branch = excluded.target_branch,
            axis_id = excluded.axis_id,
            delta_theta = excluded.delta_theta,
            evidence_ids = excluded.evidence_ids,
            status = excluded.status;
        """,
        (
            seam.seam_id,
            _format_ts(seam.detected_at),
            seam.seam_type,
            seam.source_branch,
            seam.target_branch,
            seam.axis_id,
            float(seam.delta_theta),
            json.dumps(list(seam.evidence_ids), ensure_ascii=False),
            seam.status,
        ),
    )
    return seam.seam_id


def list_seams_conn(
    conn: sqlite3.Connection,
    status: Optional[SeamStatus] = None,
    exclude_topics: Optional[Sequence[str]] = None,
    limit: int = 100,
) -> List[SeamEventRecord]:
    """Liste les événements de `seams_log` en appliquant éventuellement le filtre de confidentialité."""
    if status:
        rows = conn.execute(
            "SELECT * FROM seams_log WHERE status = ? ORDER BY detected_at DESC, seam_id ASC LIMIT ?;",
            (status, int(limit)),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM seams_log ORDER BY detected_at DESC, seam_id ASC LIMIT ?;",
            (int(limit),),
        ).fetchall()

    exclude_set = {t.strip() for t in (exclude_topics or ()) if t and t.strip()}
    results: List[SeamEventRecord] = []
    for row in rows:
        src_branch = row["source_branch"]
        tgt_branch = row["target_branch"]
        if _branch_excluded(src_branch, exclude_set) or _branch_excluded(tgt_branch, exclude_set):
            continue
        raw_ev = row["evidence_ids"]
        ev_ids = json.loads(raw_ev) if isinstance(raw_ev, str) else list(raw_ev or [])
        det = row["detected_at"]
        det_dt = det if isinstance(det, datetime) else datetime.fromisoformat(str(det))
        results.append(
            SeamEventRecord(
                seam_id=row["seam_id"],
                detected_at=det_dt,
                seam_type=row["seam_type"],
                source_branch=src_branch,
                target_branch=tgt_branch,
                axis_id=row["axis_id"],
                delta_theta=float(row["delta_theta"]),
                evidence_ids=ev_ids,
                status=row["status"],
                excluded_topics_applied=bool(exclude_set),
            )
        )
    return results


def upsert_cognitive_axis_conn(
    conn: sqlite3.Connection,
    spec: BipolarAxisSpec,
    anchor_neg_vec: np.ndarray,
    anchor_pos_vec: np.ndarray,
) -> None:
    """Persiste un axe bipolaire et ses vecteurs d'ancres compressés dans `cognitive_axes`."""
    neg_blob = pack_vector_f32(anchor_neg_vec)
    pos_blob = pack_vector_f32(anchor_pos_vec)
    conn.execute(
        """
        INSERT INTO cognitive_axes (
            axis_id, parent_axis_id, short_label, label_pole_neg, label_pole_pos,
            anchor_neg_vec, anchor_pos_vec, linked_node, is_active
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(axis_id) DO UPDATE SET
            parent_axis_id = excluded.parent_axis_id,
            short_label = excluded.short_label,
            label_pole_neg = excluded.label_pole_neg,
            label_pole_pos = excluded.label_pole_pos,
            anchor_neg_vec = excluded.anchor_neg_vec,
            anchor_pos_vec = excluded.anchor_pos_vec,
            linked_node = excluded.linked_node,
            is_active = excluded.is_active;
        """,
        (
            spec.axis_id,
            spec.parent_axis_id,
            spec.short_label,
            spec.label_pole_neg,
            spec.label_pole_pos,
            neg_blob,
            pos_blob,
            spec.linked_node,
            1 if spec.is_active else 0,
        ),
    )


def get_cognitive_axes_conn(
    conn: sqlite3.Connection,
    active_only: bool = True,
) -> List[Tuple[BipolarAxisSpec, np.ndarray, np.ndarray]]:
    """Charge les axes bipolaires et décompresse leurs vecteurs d'ancres float32[1024]."""
    sql = "SELECT * FROM cognitive_axes WHERE is_active = 1 ORDER BY axis_id ASC;" if active_only else (
        "SELECT * FROM cognitive_axes ORDER BY axis_id ASC;"
    )
    rows = conn.execute(sql).fetchall()
    out: List[Tuple[BipolarAxisSpec, np.ndarray, np.ndarray]] = []
    for row in rows:
        spec = BipolarAxisSpec(
            axis_id=row["axis_id"],
            parent_axis_id=row["parent_axis_id"],
            short_label=row["short_label"],
            label_pole_neg=row["label_pole_neg"],
            label_pole_pos=row["label_pole_pos"],
            linked_node=row["linked_node"],
            is_active=bool(row["is_active"]),
        )
        out.append((spec, unpack_vector_f32(row["anchor_neg_vec"]), unpack_vector_f32(row["anchor_pos_vec"])))
    return out


# ==============================================================================
# REPOSITORY AUTONOME SQLITE TOPOLOGY GRAPH (0 MO VRAM, ZÉRO DÉPENDANCE src/)
# ==============================================================================

class SQLiteTopologyGraph:
    """Accès autonome aux tables v15 (snapshots, axes bipolaires, coutures, graphe typé)."""

    def __init__(self, db_path: Path | str, read_only: bool = False) -> None:
        self.db_path = Path(db_path)
        self.read_only = read_only
        if not read_only:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self.ensure_schema()

    @contextmanager
    def connect_ro(self) -> Generator[sqlite3.Connection, None, None]:
        """Ouvre une connexion SQLite lecture seule rapide (sans réécriture WAL ni commit)."""
        uri = f"{self.db_path.resolve().as_uri()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=15.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA busy_timeout=5000;")
            yield conn
        finally:
            conn.close()

    @contextmanager
    def connect(self) -> Generator[sqlite3.Connection, None, None]:
        if self.read_only:
            with self.connect_ro() as conn:
                yield conn
            return

        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA busy_timeout=5000;")
            conn.execute("PRAGMA foreign_keys=ON;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def ensure_schema(self) -> None:
        with self.connect() as conn:
            apply_migration_v15(conn)

    def upsert_knowledge_edge(
        self,
        source_id: str,
        target_id: str,
        edge_type: EdgeType,
        weight: float = 1.0,
        created_at: Optional[datetime] = None,
    ) -> None:
        with self.connect() as conn:
            upsert_knowledge_edge_conn(conn, source_id, target_id, edge_type, weight=weight, created_at=created_at)

    def get_typed_neighbors(
        self,
        seed_ids: Sequence[str],
        max_hops: int = 2,
        edge_types: Optional[Sequence[str]] = None,
        exclude_ids: Optional[Sequence[str]] = None,
    ) -> List[Dict[str, Any]]:
        with self.connect() as conn:
            return get_typed_neighbors_conn(
                conn,
                seed_ids=seed_ids,
                max_hops=max_hops,
                edge_types=edge_types,
                exclude_ids=exclude_ids,
            )

    def insert_seam_event(self, seam: SeamEventRecord) -> str:
        with self.connect() as conn:
            return insert_seam_event_conn(conn, seam)

    def list_seams(
        self,
        status: Optional[SeamStatus] = None,
        exclude_topics: Optional[Sequence[str]] = None,
        limit: int = 100,
    ) -> List[SeamEventRecord]:
        with self.connect() as conn:
            return list_seams_conn(conn, status=status, exclude_topics=exclude_topics, limit=limit)

    def upsert_cognitive_axis(
        self,
        spec: BipolarAxisSpec,
        anchor_neg_vec: np.ndarray,
        anchor_pos_vec: np.ndarray,
    ) -> None:
        with self.connect() as conn:
            upsert_cognitive_axis_conn(conn, spec, anchor_neg_vec, anchor_pos_vec)

    def get_cognitive_axes(
        self,
        active_only: bool = True,
    ) -> List[Tuple[BipolarAxisSpec, np.ndarray, np.ndarray]]:
        with self.connect() as conn:
            return get_cognitive_axes_conn(conn, active_only=active_only)
