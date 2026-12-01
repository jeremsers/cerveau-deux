"""
Générateur et gestionnaire de snapshots taxonomiques (t1 -> t2) — Étape 2 (S1_T03).

Fige l'état de l'arbre d'actualisation (niveau 1 : macro_topic, niveau 2 : macro_topic/sub_topic)
dans `snapshot_runs` et `tree_snapshots` en pur CPU (0 Mo VRAM) :
- Centroïde bge-m3 float32[1024] normalisé L2 et compressé (`pack_vector_f32`)
- `polarity_map` par axe bipolaire actif (`{"axis_id": {"mu": ..., "var": ...}}`)
- `belief_count`, `entity_count` et `cohesion_score` (cosinus moyen vs centroïde)

Invariants :
- 0 Mo VRAM : réutilise les vecteurs LanceDB existants et n'appelle jamais Ollama/GPU.
- Horloge injectable (`now`) pour reproductibilité totale des tests et audits CRN.
- Gestion propre des branches vides ou sans vecteurs (aucune division par zéro).
- Filtrage confidentialité (`exclude_topics`) disponible sur toutes les lectures.
"""

from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Sequence, Set, Tuple

import numpy as np

from apps.exocortex.storage.lancedb_adapter import LanceDBAdapter
from packages.memory_topology.embedding_bridge import EmbeddingBridge, l2_normalize
from packages.memory_topology.sqlite_graph import (
    apply_migration_v15,
    get_cognitive_axes_conn,
    pack_vector_f32,
    unpack_vector_f32,
)
from packages.schemas.contracts import (
    SnapshotRunRecord,
    SnapshotSummary,
    TreeNodeSnapshot,
    TriggerType,
)


def _table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?;",
        (table_name,),
    ).fetchone()
    return row is not None


def _parse_iso_dt(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    dt = datetime.fromisoformat(str(value))
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _is_branch_excluded(node_path: str, exclude_set: Set[str]) -> bool:
    if not exclude_set:
        return False
    macro = node_path.split("/", 1)[0].strip()
    return macro in exclude_set or node_path.strip() in exclude_set


class SnapshotManager:
    """Capture, liste et interroge les snapshots temporels `tree_snapshots` (0 Mo VRAM)."""

    def __init__(
        self,
        db: Any,
        vector_adapter: Optional[LanceDBAdapter] = None,
        embedder: Optional[EmbeddingBridge] = None,
        kappa: float = 3.0,
    ) -> None:
        self._db = db
        self.vector_adapter = vector_adapter
        self.embedder = embedder
        self.kappa = float(kappa)
        # Cache borné (<= 8 snapshots) validé à chaque lecture par empreinte SQLite (COUNT, MAX(id))
        self._decoded_snapshot_cache: Dict[
            str, Tuple[Tuple[Any, ...], Dict[str, Tuple[TreeNodeSnapshot, np.ndarray]]]
        ] = {}

    @contextmanager
    def _write_conn(self) -> Generator[sqlite3.Connection, None, None]:
        if hasattr(self._db, "get_connection"):
            with self._db.get_connection() as conn:
                apply_migration_v15(conn)
                yield conn
            return
        if hasattr(self._db, "connect"):
            with self._db.connect() as conn:
                apply_migration_v15(conn)
                yield conn
            return
        db_path = Path(self._db)
        conn = sqlite3.connect(str(db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            apply_migration_v15(conn)
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @contextmanager
    def _read_conn(self) -> Generator[sqlite3.Connection, None, None]:
        if hasattr(self._db, "get_ro_connection"):
            with self._db.get_ro_connection() as conn:
                yield conn
            return
        if hasattr(self._db, "connect_ro"):
            with self._db.connect_ro() as conn:
                yield conn
            return
        if hasattr(self._db, "connect"):
            with self._db.connect() as conn:
                yield conn
            return
        with self._write_conn() as conn:
            yield conn

    def _compute_polarity_map(
        self,
        vectors: np.ndarray,
        axes_matrix: List[Tuple[str, np.ndarray, np.ndarray]],
    ) -> Dict[str, Dict[str, float]]:
        """Calcule {axis_id: {'mu': float, 'var': float}} pour une matrice (N, 1024) normalisée."""
        if not axes_matrix or vectors.shape[0] == 0:
            return {}
        pol_map: Dict[str, Dict[str, float]] = {}
        for axis_id, neg_vec, pos_vec in axes_matrix:
            scores = np.clip(self.kappa * ((vectors @ pos_vec) - (vectors @ neg_vec)), -1.0, 1.0)
            pol_map[axis_id] = {
                "mu": round(float(np.mean(scores)), 6),
                "var": round(float(np.var(scores)), 6),
            }
        return pol_map

    def create_snapshot(
        self,
        trigger_type: TriggerType = "manual",
        snapshot_id: Optional[str] = None,
        now: Optional[datetime] = None,
        notes: str = "",
    ) -> SnapshotSummary:
        """
        Capture l'état complet de l'arbre taxonomique (niveaux 1 et 2) dans `snapshot_runs`
        et `tree_snapshots` en pur CPU (0 Mo VRAM).
        """
        t_start = time.perf_counter()
        now_dt = now or datetime.now(timezone.utc)
        if now_dt.tzinfo is None:
            now_dt = now_dt.replace(tzinfo=timezone.utc)
        iso_year, iso_week, _ = now_dt.isocalendar()
        snap_id = snapshot_id or f"snap_{iso_year}_W{iso_week:02d}_{now_dt.strftime('%Y%m%dT%H%M%S')}"

        # 1. Lecture des vecteurs pré-calculés LanceDB (0 Mo VRAM)
        branch_vectors: Dict[str, List[np.ndarray]] = (
            self.vector_adapter.load_branch_vectors() if self.vector_adapter is not None else {}
        )

        # 2. Lecture SQLite : croyances actives, entités, sous-domaines et axes bipolaires
        belief_rows: List[Tuple[str, Optional[str], str]] = []
        entity_counts_l1: Dict[str, int] = {}
        entity_counts_l2: Dict[str, int] = {}
        belief_counts_l1: Dict[str, int] = {}
        belief_counts_l2: Dict[str, int] = {}
        known_macros: Set[str] = set()
        known_subs: Set[Tuple[str, str]] = set()
        axes_matrix: List[Tuple[str, np.ndarray, np.ndarray]] = []

        with self._write_conn() as conn:
            if _table_exists(conn, "sub_topics"):
                for row in conn.execute(
                    "SELECT macro_topic, sub_topic FROM sub_topics WHERE status = 'active';"
                ).fetchall():
                    macro = str(row["macro_topic"] or "").strip()
                    sub = str(row["sub_topic"] or "").strip()
                    if macro:
                        known_macros.add(macro)
                        if sub:
                            known_subs.add((macro, sub))

            if _table_exists(conn, "entities"):
                for row in conn.execute(
                    "SELECT macro_topic, sub_topic FROM entities WHERE macro_topic IS NOT NULL;"
                ).fetchall():
                    macro = str(row["macro_topic"] or "").strip()
                    sub = str(row["sub_topic"] or "").strip()
                    if not macro:
                        continue
                    known_macros.add(macro)
                    entity_counts_l1[macro] = entity_counts_l1.get(macro, 0) + 1
                    if sub:
                        known_subs.add((macro, sub))
                        key = f"{macro}/{sub}"
                        entity_counts_l2[key] = entity_counts_l2.get(key, 0) + 1

            if _table_exists(conn, "beliefs"):
                for row in conn.execute(
                    "SELECT statement, semantic_topic, sub_topic FROM beliefs WHERE status = 'active';"
                ).fetchall():
                    stmt = str(row["statement"] or "").strip()
                    macro = str(row["semantic_topic"] or "").strip()
                    sub = str(row["sub_topic"] or "").strip() or None
                    if not macro:
                        continue
                    known_macros.add(macro)
                    belief_counts_l1[macro] = belief_counts_l1.get(macro, 0) + 1
                    if sub:
                        known_subs.add((macro, sub))
                        key = f"{macro}/{sub}"
                        belief_counts_l2[key] = belief_counts_l2.get(key, 0) + 1
                    if stmt:
                        belief_rows.append((macro, sub, stmt))

            loaded_axes = get_cognitive_axes_conn(conn, active_only=True)
            axes_matrix = [
                (spec.axis_id, l2_normalize(neg_v), l2_normalize(pos_v))
                for spec, neg_v, pos_v in loaded_axes
            ]

            # 3. Embedding CPU en un lot pour les croyances actives si un embedder CPU est fourni
            if belief_rows and self.embedder is not None:
                statements = [stmt for _, _, stmt in belief_rows]
                embedded = self.embedder.embed_batch(statements)
                for idx, (macro, sub, _) in enumerate(belief_rows):
                    vec = l2_normalize(embedded[idx])
                    node_path = f"{macro}/{sub}" if sub else macro
                    branch_vectors.setdefault(node_path, []).append(vec)

            # Collecter les branches présentes uniquement dans LanceDB
            for path in list(branch_vectors.keys()):
                if "/" in path:
                    macro, sub = path.split("/", 1)
                    known_macros.add(macro)
                    known_subs.add((macro, sub))
                else:
                    known_macros.add(path)

            # 4. Assemblage des nœuds niveau 2 (macro/sub) et niveau 1 (macro)
            rows_to_insert: List[Tuple[str, int, str, bytes, str, int, int, float]] = []
            approx_bytes = 0

            # Niveau 2 : sub_topics
            l1_accum: Dict[str, List[np.ndarray]] = {m: list(branch_vectors.get(m, ())) for m in known_macros}
            for macro, sub in sorted(known_subs):
                node_path = f"{macro}/{sub}"
                vecs = branch_vectors.get(node_path, [])
                if not vecs:
                    # Branche vide ou sans vecteurs : ignorée proprement sans division par zéro
                    continue
                l1_accum.setdefault(macro, []).extend(vecs)
                mat = np.vstack(vecs).astype(np.float32, copy=False)
                centroid = l2_normalize(np.mean(mat, axis=0).astype(np.float32))
                cohesion = float(np.clip(np.mean(mat @ centroid), -1.0, 1.0))
                pol_json = json.dumps(self._compute_polarity_map(mat, axes_matrix), ensure_ascii=False)
                blob = pack_vector_f32(centroid)
                approx_bytes += len(blob) + len(pol_json.encode("utf-8")) + len(node_path.encode("utf-8")) + 48
                rows_to_insert.append(
                    (
                        snap_id,
                        2,
                        node_path,
                        blob,
                        pol_json,
                        belief_counts_l2.get(node_path, 0),
                        entity_counts_l2.get(node_path, 0),
                        round(cohesion, 6),
                    )
                )

            # Niveau 1 : macro_topics
            for macro in sorted(known_macros):
                vecs = l1_accum.get(macro, [])
                if not vecs:
                    continue
                mat = np.vstack(vecs).astype(np.float32, copy=False)
                centroid = l2_normalize(np.mean(mat, axis=0).astype(np.float32))
                cohesion = float(np.clip(np.mean(mat @ centroid), -1.0, 1.0))
                pol_json = json.dumps(self._compute_polarity_map(mat, axes_matrix), ensure_ascii=False)
                blob = pack_vector_f32(centroid)
                approx_bytes += len(blob) + len(pol_json.encode("utf-8")) + len(macro.encode("utf-8")) + 48
                rows_to_insert.append(
                    (
                        snap_id,
                        1,
                        macro,
                        blob,
                        pol_json,
                        belief_counts_l1.get(macro, 0),
                        entity_counts_l1.get(macro, 0),
                        round(cohesion, 6),
                    )
                )

            total_beliefs = sum(belief_counts_l1.values())
            created_iso = now_dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

            # 5. Persistance atomique idempotente
            conn.execute(
                """
                INSERT INTO snapshot_runs (snapshot_id, created_at, trigger_type, total_beliefs, notes)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(snapshot_id) DO UPDATE SET
                    created_at = excluded.created_at,
                    trigger_type = excluded.trigger_type,
                    total_beliefs = excluded.total_beliefs,
                    notes = excluded.notes;
                """,
                (snap_id, created_iso, trigger_type, total_beliefs, notes),
            )
            conn.execute("DELETE FROM tree_snapshots WHERE snapshot_id = ?;", (snap_id,))
            conn.executemany(
                """
                INSERT INTO tree_snapshots (
                    snapshot_id, node_level, node_path, centroid_bge_m3,
                    polarity_map, belief_count, entity_count, cohesion_score
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """,
                rows_to_insert,
            )

        self._decoded_snapshot_cache.pop(snap_id, None)
        duration_ms = (time.perf_counter() - t_start) * 1000.0
        return SnapshotSummary(
            snapshot_id=snap_id,
            created_at=now_dt,
            trigger_type=trigger_type,
            node_count=len(rows_to_insert),
            total_beliefs=total_beliefs,
            duration_ms=round(duration_ms, 3),
            approx_bytes=approx_bytes,
        )

    def list_snapshots(self, limit: int = 52) -> List[SnapshotRunRecord]:
        """Retourne les snapshots enregistrés du plus récent au plus ancien."""
        with self._read_conn() as conn:
            if not _table_exists(conn, "snapshot_runs"):
                return []
            rows = conn.execute(
                """
                SELECT snapshot_id, created_at, trigger_type, total_beliefs, notes
                FROM snapshot_runs
                ORDER BY created_at DESC, snapshot_id DESC
                LIMIT ?;
                """,
                (int(limit),),
            ).fetchall()
        return [
            SnapshotRunRecord(
                snapshot_id=row["snapshot_id"],
                created_at=_parse_iso_dt(row["created_at"]),
                trigger_type=row["trigger_type"],
                total_beliefs=int(row["total_beliefs"]),
                notes=str(row["notes"] or ""),
            )
            for row in rows
        ]

    def get_snapshot_tree(
        self,
        snapshot_id: str,
        exclude_topics: Optional[Sequence[str]] = None,
    ) -> Dict[str, TreeNodeSnapshot]:
        """Charge les nœuds d'un snapshot, en excluant les branches de `exclude_topics`."""
        exclude_set = {t.strip() for t in (exclude_topics or ()) if t and t.strip()}
        with self._read_conn() as conn:
            if not _table_exists(conn, "tree_snapshots"):
                return {}
            rows = conn.execute(
                """
                SELECT snapshot_id, node_level, node_path, polarity_map,
                       belief_count, entity_count, cohesion_score
                FROM tree_snapshots
                WHERE snapshot_id = ?
                ORDER BY node_level ASC, node_path ASC;
                """,
                (snapshot_id,),
            ).fetchall()

        tree: Dict[str, TreeNodeSnapshot] = {}
        for row in rows:
            node_path = str(row["node_path"])
            if _is_branch_excluded(node_path, exclude_set):
                continue
            raw_pol = row["polarity_map"]
            pol_map = json.loads(raw_pol) if isinstance(raw_pol, str) else dict(raw_pol or {})
            tree[node_path] = TreeNodeSnapshot(
                snapshot_id=str(row["snapshot_id"]),
                node_level=int(row["node_level"]),
                node_path=node_path,
                polarity_map=pol_map,
                belief_count=int(row["belief_count"]),
                entity_count=int(row["entity_count"]),
                cohesion_score=float(row["cohesion_score"]),
            )
        return tree

    def get_snapshot_vectors(
        self,
        snapshot_id: str,
        exclude_topics: Optional[Sequence[str]] = None,
    ) -> Dict[str, np.ndarray]:
        """Charge les centroïdes float32[1024] décompressés d'un snapshot (pour macro-delta / CRN)."""
        exclude_set = {t.strip() for t in (exclude_topics or ()) if t and t.strip()}
        with self._read_conn() as conn:
            if not _table_exists(conn, "tree_snapshots"):
                return {}
            rows = conn.execute(
                """
                SELECT node_path, centroid_bge_m3
                FROM tree_snapshots
                WHERE snapshot_id = ?
                ORDER BY node_level ASC, node_path ASC;
                """,
                (snapshot_id,),
            ).fetchall()

        vectors: Dict[str, np.ndarray] = {}
        for row in rows:
            node_path = str(row["node_path"])
            if _is_branch_excluded(node_path, exclude_set):
                continue
            vectors[node_path] = unpack_vector_f32(row["centroid_bge_m3"])
        return vectors

    def get_snapshot_nodes_with_vectors(
        self,
        snapshot_id: str,
        exclude_topics: Optional[Sequence[str]] = None,
    ) -> Dict[str, Tuple[TreeNodeSnapshot, np.ndarray]]:
        """
        Charge en une seule requête SQLite les métadonnées (`TreeNodeSnapshot`) et le
        centroïde décompressé `float32[1024]` de chaque branche d'un snapshot, en filtrant
        en amont `exclude_topics` (0 Mo VRAM).
        """
        exclude_set = {t.strip() for t in (exclude_topics or ()) if t and t.strip()}
        with self._read_conn() as conn:
            if not _table_exists(conn, "tree_snapshots"):
                return {}
            rows = conn.execute(
                """
                SELECT snapshot_id, node_level, node_path, centroid_bge_m3,
                       polarity_map, belief_count, entity_count, cohesion_score
                FROM tree_snapshots
                WHERE snapshot_id = ?
                ORDER BY node_level ASC, node_path ASC;
                """,
                (snapshot_id,),
            ).fetchall()

        nodes: Dict[str, Tuple[TreeNodeSnapshot, np.ndarray]] = {}
        for row in rows:
            node_path = str(row["node_path"])
            if _is_branch_excluded(node_path, exclude_set):
                continue
            raw_pol = row["polarity_map"]
            pol_map = json.loads(raw_pol) if isinstance(raw_pol, str) else dict(raw_pol or {})
            node = TreeNodeSnapshot(
                snapshot_id=str(row["snapshot_id"]),
                node_level=int(row["node_level"]),
                node_path=node_path,
                polarity_map=pol_map,
                belief_count=int(row["belief_count"]),
                entity_count=int(row["entity_count"]),
                cohesion_score=float(row["cohesion_score"]),
            )
            nodes[node_path] = (node, unpack_vector_f32(row["centroid_bge_m3"]))
        return nodes

    def get_snapshot_pair_nodes_with_vectors(
        self,
        snapshot_t1_id: str,
        snapshot_t2_id: str,
        exclude_topics: Optional[Sequence[str]] = None,
    ) -> Tuple[Dict[str, Tuple[TreeNodeSnapshot, np.ndarray]], Dict[str, Tuple[TreeNodeSnapshot, np.ndarray]]]:
        """
        Charge en une unique connexion SQLite lecture seule les nœuds et centroïdes
        de `snapshot_t1_id` et `snapshot_t2_id` (0 Mo VRAM, < 5 ms pour 50+ branches).
        Valide le cache borné en mémoire par empreinte SQLite `(created_at, total_beliefs, COUNT, MAX(id))`.
        """
        exclude_set = {t.strip() for t in (exclude_topics or ()) if t and t.strip()}
        requested_ids = (snapshot_t1_id,) if snapshot_t1_id == snapshot_t2_id else (snapshot_t1_id, snapshot_t2_id)
        fingerprints: Dict[str, Tuple[Any, ...]] = {}
        missing_ids: List[str] = []

        with self._read_conn() as conn:
            prev_factory = conn.row_factory
            conn.row_factory = None
            try:
                placeholders = ",".join("?" for _ in requested_ids)
                meta_rows = conn.execute(
                    f"""
                    SELECT r.snapshot_id, r.created_at, r.total_beliefs,
                           COUNT(t.id), COALESCE(MAX(t.id), 0)
                    FROM snapshot_runs r
                    LEFT JOIN tree_snapshots t ON t.snapshot_id = r.snapshot_id
                    WHERE r.snapshot_id IN ({placeholders})
                    GROUP BY r.snapshot_id;
                    """,
                    requested_ids,
                ).fetchall()
                for sid, created_at, total_beliefs, row_cnt, max_id in meta_rows:
                    fp = (str(created_at), int(total_beliefs), int(row_cnt), int(max_id))
                    fingerprints[str(sid)] = fp
                    cached = self._decoded_snapshot_cache.get(str(sid))
                    if cached is None or cached[0] != fp:
                        missing_ids.append(str(sid))

                rows: List[Tuple[Any, ...]] = []
                if missing_ids:
                    miss_ph = ",".join("?" for _ in missing_ids)
                    rows = conn.execute(
                        f"""
                        SELECT snapshot_id, node_level, node_path, centroid_bge_m3,
                               polarity_map, belief_count, entity_count, cohesion_score
                        FROM tree_snapshots
                        WHERE snapshot_id IN ({miss_ph});
                        """,
                        tuple(missing_ids),
                    ).fetchall()
            except sqlite3.OperationalError:
                return {}, {}
            finally:
                conn.row_factory = prev_factory

        if missing_ids:
            decoded_by_sid: Dict[str, Dict[str, Tuple[TreeNodeSnapshot, np.ndarray]]] = {
                sid: {} for sid in missing_ids
            }
            blob_cache: Dict[bytes, np.ndarray] = {}
            pol_cache: Dict[str, Dict[str, Dict[str, float]]] = {}
            for sid, nlevel, node_path, raw_blob, raw_pol, bcnt, ecnt, coh in rows:
                if isinstance(raw_pol, str):
                    pol_map = pol_cache.get(raw_pol)
                    if pol_map is None:
                        pol_map = json.loads(raw_pol)
                        pol_cache[raw_pol] = pol_map
                else:
                    pol_map = dict(raw_pol or {})
                node = TreeNodeSnapshot.model_construct(
                    snapshot_id=sid,
                    node_level=nlevel,
                    node_path=node_path,
                    polarity_map=pol_map,
                    belief_count=bcnt,
                    entity_count=ecnt,
                    cohesion_score=float(coh),
                )
                vec = blob_cache.get(raw_blob)
                if vec is None:
                    vec = unpack_vector_f32(raw_blob)
                    blob_cache[raw_blob] = vec
                decoded_by_sid[sid][node_path] = (node, vec)

            for sid, nodes_map in decoded_by_sid.items():
                fp = fingerprints.get(sid)
                if fp is not None:
                    self._decoded_snapshot_cache[sid] = (fp, nodes_map)
                    while len(self._decoded_snapshot_cache) > 8:
                        oldest_key = next(iter(self._decoded_snapshot_cache))
                        self._decoded_snapshot_cache.pop(oldest_key, None)

        raw_t1 = self._decoded_snapshot_cache[snapshot_t1_id][1] if snapshot_t1_id in fingerprints else {}
        raw_t2 = self._decoded_snapshot_cache[snapshot_t2_id][1] if snapshot_t2_id in fingerprints else {}

        if not exclude_set:
            return dict(raw_t1), dict(raw_t2)

        nodes_t1 = {p: v for p, v in raw_t1.items() if not _is_branch_excluded(p, exclude_set)}
        nodes_t2 = {p: v for p, v in raw_t2.items() if not _is_branch_excluded(p, exclude_set)}
        return nodes_t1, nodes_t2

    def select_reference_snapshot(
        self,
        current_snapshot_id: str,
        lookback_days: int = 30,
    ) -> Optional[str]:
        """
        Sélectionne le snapshot antérieur le plus proche de `current.created_at - lookback_days`.
        Retourne `None` s'il n'existe aucun snapshot antérieur.
        """
        all_runs = self.list_snapshots(limit=500)
        current = next((r for r in all_runs if r.snapshot_id == current_snapshot_id), None)
        if current is None:
            return None

        earlier = [
            r
            for r in all_runs
            if r.snapshot_id != current_snapshot_id and r.created_at < current.created_at
        ]
        if not earlier:
            return None

        target_dt = current.created_at - timedelta(days=int(lookback_days))
        best = min(
            earlier,
            key=lambda r: (abs((r.created_at - target_dt).total_seconds()), r.snapshot_id),
        )
        return best.snapshot_id
