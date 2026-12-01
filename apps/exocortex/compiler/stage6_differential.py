"""
Étage 6 — Moteur Différentiel Exocortex (0 Mo VRAM, pur CPU) :
- S3_T01 : Micro-parallaxe de session (`Delta P_session` entre `S(T)` et `S(T-1)`, pivots & angles morts)
- S3_T02 : Macro-parallaxe longitudinale (`Delta P t1 -> t2` sur `tree_snapshots`) & Sonde 3
- S3_T03 : Transfert par isomorphisme inter-branches (`Iso(B -> B')` sur LanceDB CPU) [à venir]

Invariants :
- 0 Mo VRAM (100 % CPU, lecture SQLite + algèbre numpy).
- Filtrage confidentialité (`exclude_topics`) appliqué en amont sur les branches, angles morts et journaux.
- Persistance `seams_log` strictement optionnelle et non bloquante en lecture seule.
"""

from __future__ import annotations

import json
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Sequence, Set, Tuple

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from apps.exocortex.compiler.stage1_projection import (
    DEFAULT_EXOCORTEX_AXES,
    FORBIDDEN_PUBLIC_TOPICS,
)
from apps.exocortex.storage.snapshot_manager import SnapshotManager
from packages.cognitive_core.pipeline_stages import (
    MicroParallaxResult,
    compute_micro_parallax,
)
from packages.memory_topology.embedding_bridge import DeterministicMockBridge, l2_normalize
from packages.memory_topology.sqlite_graph import (
    SQLiteTopologyGraph,
    insert_seam_event_conn,
)
from packages.schemas.contracts import (
    CompiledCognitiveFrame,
    SeamEventRecord,
    TreeNodeSnapshot,
)

DEFAULT_TEMPORAL_PIVOTS_DATASET_PATH = (
    Path(__file__).resolve().parent.parent / "probes" / "datasets" / "temporal_pivots.jsonl"
)


# ==============================================================================
# S3_T01 — MICRO-PARALLAXE DE SESSION EXOCORTEX
# ==============================================================================

def _resolve_excluded_axis_ids(
    axis_linked_nodes: Optional[Dict[str, Optional[str]]],
    exclude_topics: Optional[Sequence[str]],
) -> List[str]:
    if not axis_linked_nodes or not exclude_topics:
        return []
    excluded: Set[str] = {t.strip() for t in exclude_topics if t and t.strip()}
    blocked: List[str] = []
    for axis_id, linked_node in axis_linked_nodes.items():
        if not linked_node:
            continue
        macro = linked_node.split("/", 1)[0].strip()
        if macro in excluded or linked_node.strip() in excluded:
            blocked.append(axis_id)
    return blocked


def _persist_seam_non_blocking(db: Any, record: SeamEventRecord) -> None:
    """Enregistre un événement dans `seams_log` sans jamais bloquer un appel lecture seule."""
    if db is None or getattr(db, "read_only", False):
        return
    try:
        if hasattr(db, "insert_seam_event"):
            db.insert_seam_event(record)
        elif hasattr(db, "connect"):
            with db.connect() as conn:
                insert_seam_event_conn(conn, record)
        elif hasattr(db, "get_connection"):
            with db.get_connection() as conn:
                insert_seam_event_conn(conn, record)
    except Exception:
        # Non bloquant par invariant (ex. connexion lecture seule ou axe non enregistré)
        pass


def evaluate_exocortex_micro_parallax(
    current_state: CompiledCognitiveFrame,
    previous_state: Optional[CompiledCognitiveFrame],
    branch_historical_axes: Dict[str, float],
    axis_linked_nodes: Optional[Dict[str, Optional[str]]] = None,
    exclude_topics: Optional[Sequence[str]] = None,
    projection_threshold: float = 0.15,
    pivot_threshold: float = 0.35,
    historical_salience_min: float = 0.50,
    db: Any = None,
    persist_seams: bool = False,
    now: Optional[datetime] = None,
) -> MicroParallaxResult:
    """
    Calcule la micro-parallaxe de session Exocortex avec filtrage confidentialité sur les
    angles morts et journalisation optionnelle non bloquante dans `seams_log` (`micro_parallax`).
    """
    excluded_axes = _resolve_excluded_axis_ids(axis_linked_nodes, exclude_topics)
    result = compute_micro_parallax(
        current_state=current_state,
        previous_state=previous_state,
        branch_historical_axes=branch_historical_axes,
        projection_threshold=projection_threshold,
        pivot_threshold=pivot_threshold,
        historical_salience_min=historical_salience_min,
        excluded_axis_ids=excluded_axes,
    )

    if persist_seams and db is not None and result.pivot_detected:
        now_dt = now or current_state.timestamp or datetime.now(timezone.utc)
        primary_axis = result.polarity_reversals[0] if result.polarity_reversals else None
        seam_id = f"micro_{current_state.frame_id}_{primary_axis or 'shift'}"
        record = SeamEventRecord(
            seam_id=seam_id,
            detected_at=now_dt,
            seam_type="micro_parallax",
            source_branch=current_state.active_branch,
            axis_id=primary_axis,
            delta_theta=result.shift_magnitude,
            evidence_ids=list(current_state.evidence_belief_ids[:5]),
            status="open",
            excluded_topics_applied=bool(exclude_topics),
        )
        _persist_seam_non_blocking(db, record)

    return result


# ==============================================================================
# S3_T02 — MACRO-PARALLAXE LONGITUDINALE (Delta P t1 -> t2 SUR tree_snapshots)
# ==============================================================================

class BranchMacroDelta(BaseModel):
    """Déformation longitudinale d'une branche taxonomique entre `snapshot_t1` et `snapshot_t2`."""

    model_config = ConfigDict(extra="forbid")

    node_path: str
    node_level: Literal[1, 2]
    snapshot_t1: str
    snapshot_t2: str
    branch_drift_norm: float = Field(..., ge=0.0)
    cosine_stability: float = Field(..., ge=-1.0, le=1.0)
    primary_shifted_axis: Optional[str] = None
    axis_polarity_deltas: Dict[str, float] = Field(default_factory=dict)
    axis_variance_deltas: Dict[str, float] = Field(default_factory=dict)
    belief_count_delta: int = 0
    delta_vector: Optional[List[float]] = None


class MacroParallaxReport(BaseModel):
    """Rapport complet de macro-parallaxe entre deux snapshots taxonomiques."""

    model_config = ConfigDict(extra="forbid")

    snapshot_t1: str
    snapshot_t2: str
    drifted_branches: List[BranchMacroDelta] = Field(default_factory=list)
    emerged_branches: List[str] = Field(default_factory=list)
    dormant_branches: List[str] = Field(default_factory=list)
    all_branch_deltas: Dict[str, BranchMacroDelta] = Field(default_factory=dict)


def compute_branch_macro_delta(
    node_t1: TreeNodeSnapshot,
    vec_t1: np.ndarray,
    node_t2: TreeNodeSnapshot,
    vec_t2: np.ndarray,
    include_delta_vector: bool = True,
) -> BranchMacroDelta:
    """
    Calcule le delta géométrique et bipolaire d'une branche commune entre `t1` et `t2` :
      - `delta_vec = c_B(t2) - c_B(t1)`
      - `branch_drift_norm = ||delta_vec||_2` (exactement 0.0 si vecteurs identiques)
      - `cosine_stability = cos(c_B(t1), c_B(t2))` (exactement 1.0 si vecteurs identiques, sans NaN)
      - `axis_polarity_deltas`, `axis_variance_deltas`, `primary_shifted_axis`
    """
    if vec_t1 is vec_t2:
        drift_norm = 0.0
        cos_stability = 1.0
        delta_list = [0.0] * int(vec_t1.shape[0]) if include_delta_vector else None
    else:
        v1 = np.asarray(vec_t1, dtype=np.float32)
        v2 = np.asarray(vec_t2, dtype=np.float32)
        if v1.shape != v2.shape:
            raise ValueError(f"Dimensions incompatibles entre t1 {v1.shape} et t2 {v2.shape}.")

        diff = v2 - v1
        raw_norm = float(np.linalg.norm(diff))
        if raw_norm < 1e-7:
            drift_norm = 0.0
            cos_stability = 1.0
            delta_list = [0.0] * int(v1.shape[0]) if include_delta_vector else None
        else:
            drift_norm = round(raw_norm, 6)
            n1 = float(np.linalg.norm(v1))
            n2 = float(np.linalg.norm(v2))
            if n1 > 1e-12 and n2 > 1e-12:
                cos_stability = round(float(np.clip(float(np.dot(v1, v2)) / (n1 * n2), -1.0, 1.0)), 6)
            else:
                cos_stability = 1.0 if (n1 <= 1e-12 and n2 <= 1e-12) else 0.0
            delta_list = diff.tolist() if include_delta_vector else None

    if node_t1.polarity_map is node_t2.polarity_map:
        axis_pol_deltas = {axis_id: 0.0 for axis_id in sorted(node_t1.polarity_map.keys())}
        axis_var_deltas = {axis_id: 0.0 for axis_id in axis_pol_deltas}
        primary_axis = None
        best_abs_delta = 0.0
    else:
        all_axes = sorted(set(node_t1.polarity_map.keys()) | set(node_t2.polarity_map.keys()))
        axis_pol_deltas = {}
        axis_var_deltas = {}
        primary_axis = None
        best_abs_delta = 0.0

        for axis_id in all_axes:
            e1 = node_t1.polarity_map.get(axis_id) or {}
            e2 = node_t2.polarity_map.get(axis_id) or {}
            d_mu = round(float(e2.get("mu", 0.0)) - float(e1.get("mu", 0.0)), 6)
            d_var = round(float(e2.get("var", 0.0)) - float(e1.get("var", 0.0)), 6)
            axis_pol_deltas[axis_id] = d_mu
            axis_var_deltas[axis_id] = d_var
            if abs(d_mu) > best_abs_delta + 1e-12:
                best_abs_delta = abs(d_mu)
                primary_axis = axis_id

    return BranchMacroDelta.model_construct(
        node_path=node_t2.node_path,
        node_level=node_t2.node_level,
        snapshot_t1=node_t1.snapshot_id,
        snapshot_t2=node_t2.snapshot_id,
        branch_drift_norm=drift_norm,
        cosine_stability=cos_stability,
        primary_shifted_axis=primary_axis if best_abs_delta > 1e-9 else None,
        axis_polarity_deltas=axis_pol_deltas,
        axis_variance_deltas=axis_var_deltas,
        belief_count_delta=int(node_t2.belief_count) - int(node_t1.belief_count),
        delta_vector=delta_list,
    )


def compute_macro_parallax(
    snapshot_manager: SnapshotManager,
    snapshot_t1_id: str,
    snapshot_t2_id: str,
    min_drift_norm: float = 0.15,
    exclude_topics: Optional[Sequence[str]] = None,
    include_delta_vectors: bool = True,
    db: Any = None,
    persist_seams: bool = False,
    now: Optional[datetime] = None,
) -> MacroParallaxReport:
    """
    Calcule la macro-parallaxe longitudinale `Delta P_{t1 -> t2}` sur `tree_snapshots` en pur CPU.
    - Filtre `exclude_topics` en amont avant tout calcul.
    - Classe proprement les branches nouvelles (`emerged_branches`) et disparues (`dormant_branches`).
    - Trie `drifted_branches` par `branch_drift_norm` décroissant (départage lexicographique sur `node_path`).
    - Journalise optionnellement chaque déformation majeure dans `seams_log` (`seam_type='macro_delta'`).
    """
    nodes_t1, nodes_t2 = snapshot_manager.get_snapshot_pair_nodes_with_vectors(
        snapshot_t1_id=snapshot_t1_id,
        snapshot_t2_id=snapshot_t2_id,
        exclude_topics=exclude_topics,
    )

    paths_t1 = set(nodes_t1.keys())
    paths_t2 = set(nodes_t2.keys())
    common_paths = sorted(paths_t1 & paths_t2)
    emerged_branches = sorted(paths_t2 - paths_t1)
    dormant_branches = sorted(paths_t1 - paths_t2)

    all_deltas: Dict[str, BranchMacroDelta] = {}
    drifted: List[BranchMacroDelta] = []
    threshold = float(min_drift_norm)

    for path in common_paths:
        n1, v1 = nodes_t1[path]
        n2, v2 = nodes_t2[path]
        delta = compute_branch_macro_delta(
            node_t1=n1,
            vec_t1=v1,
            node_t2=n2,
            vec_t2=v2,
            include_delta_vector=include_delta_vectors,
        )
        all_deltas[path] = delta
        is_drifted = (
            delta.branch_drift_norm >= threshold
            if threshold > 0.0
            else delta.branch_drift_norm > 0.0
        )
        if is_drifted:
            drifted.append(delta)

    drifted.sort(key=lambda d: (-d.branch_drift_norm, d.node_path))

    if persist_seams and drifted:
        target_db = db if db is not None else getattr(snapshot_manager, "_db", None)
        now_dt = now or datetime.now(timezone.utc)
        for delta in drifted:
            safe_path = delta.node_path.replace("/", "_")
            seam_id = f"macro_{snapshot_t1_id}_{snapshot_t2_id}_{safe_path}"
            record = SeamEventRecord(
                seam_id=seam_id,
                detected_at=now_dt,
                seam_type="macro_delta",
                source_branch=delta.node_path,
                axis_id=delta.primary_shifted_axis,
                delta_theta=delta.branch_drift_norm,
                evidence_ids=[],
                status="open",
                excluded_topics_applied=bool(exclude_topics),
            )
            _persist_seam_non_blocking(target_db, record)

    return MacroParallaxReport.model_construct(
        snapshot_t1=snapshot_t1_id,
        snapshot_t2=snapshot_t2_id,
        drifted_branches=drifted,
        emerged_branches=emerged_branches,
        dormant_branches=dormant_branches,
        all_branch_deltas=all_deltas,
    )


# ==============================================================================
# SONDE 3 — ÉVALUATEUR LONGITUDINAL `temporal_pivots.jsonl` & BENCHMARK 50 BRANCHES
# ==============================================================================

def load_temporal_pivots_dataset(
    dataset_path: Optional[Path | str] = None,
) -> List[Dict[str, Any]]:
    """Charge le dataset figé `temporal_pivots.jsonl` (trajectoires t1 -> t2 + isomorphismes)."""
    path = Path(dataset_path) if dataset_path is not None else DEFAULT_TEMPORAL_PIVOTS_DATASET_PATH
    rows: List[Dict[str, Any]] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        rows.append(json.loads(line))
    return rows


def _extract_macro_topic(node_path: str) -> str:
    return node_path.split("/", 1)[0].strip()


def _split_branch_path(node_path: str) -> Tuple[str, Optional[str]]:
    if "/" in node_path:
        macro, sub = node_path.split("/", 1)
        return macro.strip(), sub.strip()
    return node_path.strip(), None


def _count_dataset_privacy_leaks(trajectories: Sequence[Dict[str, Any]]) -> int:
    leaks = 0
    for item in trajectories:
        paths: List[str] = []
        for group_key in ("pivoted_branches", "stable_branches", "emerged_branches", "dormant_branches"):
            for entry in item.get(group_key, ()):
                paths.append(str(entry.get("node_path", "")))
        for iso in item.get("true_isomorphisms", ()):
            paths.extend([str(iso.get("source_branch", "")), str(iso.get("target_branch", ""))])
        for trap in item.get("false_isomorphism_traps", ()):
            paths.extend([str(trap.get("source_branch", "")), str(trap.get("trap_branch", ""))])
        for p in paths:
            if _extract_macro_topic(p) in FORBIDDEN_PUBLIC_TOPICS:
                leaks += 1
    return leaks


def _seed_beliefs_table(
    graph: SQLiteTopologyGraph,
    branch_beliefs: Sequence[Tuple[str, Sequence[str]]],
) -> None:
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
        rows = []
        for node_path, statements in branch_beliefs:
            macro, sub = _split_branch_path(node_path)
            for stmt in statements:
                rows.append((stmt, macro, sub, "active"))
        conn.executemany(
            "INSERT INTO beliefs (statement, semantic_topic, sub_topic, status) VALUES (?, ?, ?, ?);",
            rows,
        )


def benchmark_macro_parallax_50_branches(
    seed: int = 101,
    n_branches: int = 50,
    min_drift_norm: float = 0.15,
    runs: int = 20,
) -> Dict[str, Any]:
    """
    Mesure la latence pure CPU (`0 Mo VRAM`) de `compute_macro_parallax` sur `n_branches`
    branches (niveaux 1 + 2 stockés dans `tree_snapshots`).
    """
    rng = np.random.default_rng(seed)
    t1_dt = datetime(2026, 10, 1, 8, 0, tzinfo=timezone.utc)
    t2_dt = t1_dt + timedelta(days=30)

    class _MemAdapter:
        def __init__(self, data: Dict[str, List[np.ndarray]]) -> None:
            self._data = data

        def load_branch_vectors(self) -> Dict[str, List[np.ndarray]]:
            return self._data

    with tempfile.TemporaryDirectory(prefix="exo_s3_t02_bench_") as tmpdir:
        graph = SQLiteTopologyGraph(db_path=Path(tmpdir) / "bench_macro.db", read_only=False)
        bridge = DeterministicMockBridge(seed=seed)
        for spec in DEFAULT_EXOCORTEX_AXES:
            graph.upsert_cognitive_axis(
                spec,
                bridge.embed_one(spec.label_pole_neg),
                bridge.embed_one(spec.label_pole_pos),
            )

        data_t1: Dict[str, List[np.ndarray]] = {}
        data_t2: Dict[str, List[np.ndarray]] = {}
        for idx in range(n_branches):
            macro = f"Domaine_{idx % 10:02d}"
            path = f"{macro}/Branche_{idx:02d}"
            base = l2_normalize(rng.normal(size=1024).astype(np.float32))
            data_t1[path] = [base]
            if idx < 10:
                shifted = l2_normalize(base + 0.6 * l2_normalize(rng.normal(size=1024).astype(np.float32)))
                data_t2[path] = [shifted]
            else:
                data_t2[path] = [base]

        sm1 = SnapshotManager(db=graph, vector_adapter=_MemAdapter(data_t1))
        sm1.create_snapshot(trigger_type="manual", snapshot_id="bench_t1", now=t1_dt)
        sm2 = SnapshotManager(db=graph, vector_adapter=_MemAdapter(data_t2))
        sm2.create_snapshot(trigger_type="manual", snapshot_id="bench_t2", now=t2_dt)

        # Warmup lecture SQLite (1 appel hors mesure) puis 15 mesures p50/p95
        compute_macro_parallax(
            snapshot_manager=sm2,
            snapshot_t1_id="bench_t1",
            snapshot_t2_id="bench_t2",
            min_drift_norm=min_drift_norm,
        )
        latencies_ms: List[float] = []
        last_report: Optional[MacroParallaxReport] = None
        for _ in range(max(1, runs)):
            t0 = time.perf_counter()
            last_report = compute_macro_parallax(
                snapshot_manager=sm2,
                snapshot_t1_id="bench_t1",
                snapshot_t2_id="bench_t2",
                min_drift_norm=min_drift_norm,
            )
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)

        p50_ms = float(np.percentile(latencies_ms, 50))
        p95_ms = float(np.percentile(latencies_ms, 95))
        return {
            "n_branches": n_branches,
            "node_count_compared": len(last_report.all_branch_deltas) if last_report else 0,
            "drifted_count": len(last_report.drifted_branches) if last_report else 0,
            "latencies_ms": [round(x, 3) for x in latencies_ms],
            "p50_ms": round(p50_ms, 3),
            "p95_ms": round(p95_ms, 3),
        }


def evaluate_sonde_3_macro_parallax(
    dataset_path: Optional[Path | str] = None,
    seed: int = 101,
    min_drift_norm: float = 0.15,
) -> Dict[str, Any]:
    """
    Évalue la Sonde 3 (Précision / Rappel / F1 du delta t1 -> t2 + signe Δμ_a + topologie)
    sur le dataset figé `temporal_pivots.jsonl` en pur CPU (0 Mo VRAM).
    """
    trajectories = load_temporal_pivots_dataset(dataset_path)
    privacy_leaks = _count_dataset_privacy_leaks(trajectories)
    bridge = DeterministicMockBridge(seed=seed)

    tp = 0
    fp = 0
    fn = 0
    tn = 0
    sign_correct = 0
    sign_total = 0
    top1_hits = 0
    topology_ok = True

    t1_dt = datetime(2026, 10, 1, 9, 0, tzinfo=timezone.utc)
    t2_dt = t1_dt + timedelta(days=30)

    with tempfile.TemporaryDirectory(prefix="exo_sonde3_") as tmpdir:
        graph = SQLiteTopologyGraph(db_path=Path(tmpdir) / "sonde3.db", read_only=False)
        for spec in DEFAULT_EXOCORTEX_AXES:
            graph.upsert_cognitive_axis(
                spec,
                bridge.embed_one(spec.label_pole_neg),
                bridge.embed_one(spec.label_pole_pos),
            )
        sm = SnapshotManager(db=graph, embedder=bridge, kappa=3.0)

        for item in trajectories:
            tid = str(item["trajectory_id"])
            axis_id = str(item["axis_id"])
            expected_sign = int(item["expected_delta_sign"])

            t1_rows: List[Tuple[str, Sequence[str]]] = []
            t2_rows: List[Tuple[str, Sequence[str]]] = []
            pivoted_paths: Set[str] = set()
            stable_paths: Set[str] = set()
            expected_emerged: Set[str] = set()
            expected_dormant: Set[str] = set()

            for b in item.get("pivoted_branches", ()):
                p = str(b["node_path"])
                pivoted_paths.add(p)
                t1_rows.append((p, b["beliefs_t1"]))
                t2_rows.append((p, b["beliefs_t2"]))

            for b in item.get("stable_branches", ()):
                p = str(b["node_path"])
                stable_paths.add(p)
                t1_rows.append((p, b["beliefs_t1"]))
                t2_rows.append((p, b["beliefs_t2"]))

            for b in item.get("emerged_branches", ()):
                p = str(b["node_path"])
                expected_emerged.add(p)
                t2_rows.append((p, b["beliefs_t2"]))

            for b in item.get("dormant_branches", ()):
                p = str(b["node_path"])
                expected_dormant.add(p)
                t1_rows.append((p, b["beliefs_t1"]))

            snap_t1 = f"{tid}_t1"
            snap_t2 = f"{tid}_t2"
            _seed_beliefs_table(graph, t1_rows)
            sm.create_snapshot(trigger_type="manual", snapshot_id=snap_t1, now=t1_dt)
            _seed_beliefs_table(graph, t2_rows)
            sm.create_snapshot(trigger_type="manual", snapshot_id=snap_t2, now=t2_dt)

            report = compute_macro_parallax(
                snapshot_manager=sm,
                snapshot_t1_id=snap_t1,
                snapshot_t2_id=snap_t2,
                min_drift_norm=min_drift_norm,
            )

            drifted_l2 = [d for d in report.drifted_branches if d.node_level == 2]
            drifted_l2_paths = {d.node_path for d in drifted_l2}

            for p in pivoted_paths:
                if p in drifted_l2_paths:
                    tp += 1
                else:
                    fn += 1

                delta_obj = report.all_branch_deltas.get(p)
                sign_total += 1
                if delta_obj is not None:
                    d_mu = float(delta_obj.axis_polarity_deltas.get(axis_id, 0.0))
                    if (expected_sign > 0 and d_mu > 0.0) or (expected_sign < 0 and d_mu < 0.0):
                        sign_correct += 1

            if drifted_l2 and drifted_l2[0].node_path in pivoted_paths:
                top1_hits += 1

            for p in stable_paths:
                if p in drifted_l2_paths:
                    fp += 1
                else:
                    tn += 1

            emerged_l2 = {p for p in report.emerged_branches if "/" in p}
            dormant_l2 = {p for p in report.dormant_branches if "/" in p}
            if not expected_emerged.issubset(emerged_l2) or not expected_dormant.issubset(dormant_l2):
                topology_ok = False

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2.0 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    sign_acc = sign_correct / sign_total if sign_total > 0 else 0.0
    bench = benchmark_macro_parallax_50_branches(seed=seed, n_branches=50, min_drift_norm=min_drift_norm)

    passed = (
        len(trajectories) >= 15
        and privacy_leaks == 0
        and precision >= 0.85
        and recall >= 0.85
        and f1 >= 0.85
        and sign_acc >= 0.90
        and topology_ok
        and float(bench["p95_ms"]) < 10.0
    )

    return {
        "seed": seed,
        "trajectory_count": len(trajectories),
        "privacy_leaks": privacy_leaks,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "sign_accuracy": round(sign_acc, 4),
        "top1_pivoted_rate": round(top1_hits / len(trajectories), 4) if trajectories else 0.0,
        "topology_emerged_dormant_ok": topology_ok,
        "benchmark_50_branches": bench,
        "passed": passed,
    }
