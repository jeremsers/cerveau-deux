"""
Endpoints FastAPI versionnés `/api/v2/compiler/*` — Étape 2 (`S4_T02`, 0 Mo VRAM).

Invariants :
- 0 Mo VRAM : aucun appel Ollama / llama-server ni prise de `vram.lock`.
- Lecture seule stricte (`SQLiteTopologyGraph(..., read_only=True)` / `connect_ro()`) sur
  toutes les routes `GET` pour ne jamais verrouiller SQLite.
- Confidentialité amont (`exclude_topics`) appliquée avant toute sérialisation JSON
  (union `DRIVE_EXCLUDED_TOPICS` + `MCP_EXCLUDED_TOPICS`).
- États vides propres (`200 OK`, listes vides / cadre initial explicite, zéro `500`) sur base neuve.
- Écritures (`POST /snapshots`, `PATCH /seams/{seam_id}`) protégées par `local_auth` + `Sec-Fetch-Site`
  via le middleware global de `src/api/server.py`.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set

import numpy as np
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field

from apps.exocortex.compiler import (
    DEFAULT_EXOCORTEX_AXES,
    ExocortexContextCompiler,
    IsomorphismAlert,
    MacroParallaxReport,
    build_exocortex_stage1_projector,
    compute_macro_parallax,
    detect_cross_branch_isomorphisms,
)
from apps.exocortex.storage.snapshot_manager import SnapshotManager
from packages.cognitive_core import BipolarProjector
from packages.memory_topology import (
    DeterministicMockBridge,
    SQLiteTopologyGraph,
    list_seams_conn,
)
from packages.schemas import (
    CompiledCognitiveFrame,
    SeamEventRecord,
    SeamStatus,
    SnapshotRunRecord,
    SnapshotSummary,
    TriggerType,
)
from src.config import normalize_to_macro_topic, settings
from src.database.db_manager import DBManager

router = APIRouter(prefix="/api/v2/compiler", tags=["Compiler v2"])

# Cache CPU léger (ancres des 9 axes canoniques immutables) pour garantir p95 < 60 ms
_CACHED_EMBEDDER: Optional[DeterministicMockBridge] = None
_CACHED_PROJECTOR: Optional[BipolarProjector] = None


def _get_cpu_embedder_and_projector() -> tuple[DeterministicMockBridge, BipolarProjector]:
    global _CACHED_EMBEDDER, _CACHED_PROJECTOR
    if _CACHED_EMBEDDER is None:
        _CACHED_EMBEDDER = DeterministicMockBridge(seed=101)
    if _CACHED_PROJECTOR is None:
        _CACHED_PROJECTOR = build_exocortex_stage1_projector(
            embedder=_CACHED_EMBEDDER,
            kappa=3.0,
            seed=101,
        )
    return _CACHED_EMBEDDER, _CACHED_PROJECTOR


def _compiler_excluded_topics() -> List[str]:
    """Union normalisée des catégories privées exclues des exports / vues exposées."""
    raw = list(getattr(settings, "DRIVE_EXCLUDED_TOPICS", ())) + list(
        getattr(settings, "MCP_EXCLUDED_TOPICS", ())
    )
    out: Set[str] = set()
    for item in raw:
        text = str(item or "").strip()
        if not text:
            continue
        out.add(text)
        out.add(normalize_to_macro_topic(text))
    return sorted(out)


def _branch_is_excluded(branch: Optional[str], excluded: Sequence[str]) -> bool:
    if not branch or not excluded:
        return False
    clean = branch.strip().strip("/")
    if not clean:
        return False
    macro = clean.split("/", 1)[0].strip()
    ex_set = set(excluded)
    return macro in ex_set or normalize_to_macro_topic(macro) in ex_set or clean in ex_set


def _get_ro_graph() -> Optional[SQLiteTopologyGraph]:
    db_path = Path(settings.SQLITE_DB_PATH)
    if not db_path.exists():
        return None
    return SQLiteTopologyGraph(db_path=db_path, read_only=True)


def _get_rw_db() -> DBManager:
    return DBManager(db_path=settings.SQLITE_DB_PATH, read_only=False)


class SnapshotCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trigger_type: TriggerType = "manual"
    notes: str = Field(default="", max_length=240)


class SeamStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: SeamStatus


# ==============================================================================
# ROUTES LECTURE SEULE (connect_ro(), 0 Mo VRAM, ÉTATS VIDES 200 OK)
# ==============================================================================

@router.get("/frame", response_model=CompiledCognitiveFrame)
def get_compiled_frame(
    branch: Optional[str] = Query(default=None, description="Branche taxonomique cible (ex: IA_et_LLM_Local/RAG)"),
    query: str = Query(default="", max_length=2000, description="Requête ou contexte courant à projeter"),
) -> CompiledCognitiveFrame:
    """Compile un `CompiledCognitiveFrame` pur CPU en lecture seule (`0 Mo VRAM`, `< 60 ms`)."""
    excluded = _compiler_excluded_topics()
    embedder, projector = _get_cpu_embedder_and_projector()
    safe_branch = None if _branch_is_excluded(branch, excluded) else branch

    ro_graph = _get_ro_graph()
    ro_db: Any = None
    sm: Optional[SnapshotManager] = None
    if ro_graph is not None:
        ro_db = DBManager(db_path=settings.SQLITE_DB_PATH, read_only=True)
        sm = SnapshotManager(db=ro_graph, embedder=embedder)

    compiler = ExocortexContextCompiler(
        db=ro_db,
        embedder=embedder,
        projector=projector,
    )
    frame, _, _ = compiler.compile_text(
        query_text=query or (safe_branch or "contexte cognitif"),
        active_branch=safe_branch,
        snapshot_manager=sm,
        exclude_topics=excluded,
        now=datetime.now(timezone.utc),
        persist_seams=False,
    )
    return frame


@router.get("/snapshots", response_model=List[SnapshotRunRecord])
def list_compiler_snapshots(
    limit: int = Query(default=52, ge=1, le=200),
) -> List[SnapshotRunRecord]:
    """Liste les `tree_snapshots` en lecture seule (`[]` avec `200 OK` sur base neuve)."""
    ro_graph = _get_ro_graph()
    if ro_graph is None:
        return []
    sm = SnapshotManager(db=ro_graph)
    return sm.list_snapshots(limit=limit)


@router.get("/delta", response_model=MacroParallaxReport)
def get_macro_delta(
    t1: Optional[str] = Query(default=None, description="Identifiant du snapshot de référence t1"),
    t2: Optional[str] = Query(default=None, description="Identifiant du snapshot récent t2"),
    min_drift_norm: float = Query(default=0.15, ge=0.0, le=2.0),
) -> MacroParallaxReport:
    """Calcule la macro-parallaxe `t1 -> t2` en lecture seule (`exclude_topics` en amont, `200 OK` si vide)."""
    excluded = _compiler_excluded_topics()
    ro_graph = _get_ro_graph()
    if ro_graph is None:
        return MacroParallaxReport(snapshot_t1=t1 or "", snapshot_t2=t2 or "")

    sm = SnapshotManager(db=ro_graph)
    snaps = sm.list_snapshots(limit=52)
    if len(snaps) < 2 and (not t1 or not t2):
        return MacroParallaxReport(snapshot_t1=t1 or "", snapshot_t2=t2 or "")

    resolved_t2 = (t2 or "").strip() or snaps[0].snapshot_id
    resolved_t1 = (t1 or "").strip() or (
        sm.select_reference_snapshot(resolved_t2, lookback_days=30)
        or (snaps[1].snapshot_id if len(snaps) >= 2 else "")
    )
    if not resolved_t1 or not resolved_t2:
        return MacroParallaxReport(snapshot_t1=resolved_t1, snapshot_t2=resolved_t2)

    report = compute_macro_parallax(
        snapshot_manager=sm,
        snapshot_t1_id=resolved_t1,
        snapshot_t2_id=resolved_t2,
        min_drift_norm=min_drift_norm,
        exclude_topics=excluded,
        include_delta_vectors=False,
    )
    # Ne pas exposer le dictionnaire interne complet dans la réponse HTTP publique
    return MacroParallaxReport(
        snapshot_t1=report.snapshot_t1,
        snapshot_t2=report.snapshot_t2,
        drifted_branches=report.drifted_branches,
        emerged_branches=report.emerged_branches,
        dormant_branches=report.dormant_branches,
        all_branch_deltas={},
    )


@router.get("/isomorphisms", response_model=List[IsomorphismAlert])
def get_cross_branch_isomorphisms(
    t1: Optional[str] = Query(default=None, description="Snapshot t1"),
    t2: Optional[str] = Query(default=None, description="Snapshot t2"),
    min_drift_norm: float = Query(default=0.15, ge=0.0, le=2.0),
) -> List[IsomorphismAlert]:
    """Détecte les ponts d'isomorphisme inter-branches en lecture seule (`<= 3` alertes, `exclude_topics`)."""
    excluded = _compiler_excluded_topics()
    ro_graph = _get_ro_graph()
    if ro_graph is None:
        return []

    sm = SnapshotManager(db=ro_graph)
    snaps = sm.list_snapshots(limit=52)
    if len(snaps) < 2 and (not t1 or not t2):
        return []

    resolved_t2 = (t2 or "").strip() or snaps[0].snapshot_id
    resolved_t1 = (t1 or "").strip() or (
        sm.select_reference_snapshot(resolved_t2, lookback_days=30)
        or (snaps[1].snapshot_id if len(snaps) >= 2 else "")
    )
    if not resolved_t1 or not resolved_t2:
        return []

    report = compute_macro_parallax(
        snapshot_manager=sm,
        snapshot_t1_id=resolved_t1,
        snapshot_t2_id=resolved_t2,
        min_drift_norm=min_drift_norm,
        exclude_topics=excluded,
        include_delta_vectors=True,
    )
    if not report.drifted_branches:
        return []

    cand_deltas: Dict[str, np.ndarray] = {
        path: np.asarray(delta.delta_vector, dtype=np.float32)
        for path, delta in report.all_branch_deltas.items()
        if delta.delta_vector is not None
    }
    # Évaluer depuis les branches pivotées les plus marquantes (niveau 2 en priorité)
    sources = sorted(
        report.drifted_branches,
        key=lambda d: (0 if d.node_level == 2 else 1, -d.branch_drift_norm, d.node_path),
    )[:3]

    alerts_by_pair: Dict[tuple[str, str], IsomorphismAlert] = {}
    for src in sources:
        for alert in detect_cross_branch_isomorphisms(
            source_delta=src,
            candidate_branch_deltas=cand_deltas,
            lancedb_adapter=None,
            exclude_topics=excluded,
            max_alerts=3,
        ):
            key = (alert.source_branch, alert.target_branch)
            prev = alerts_by_pair.get(key)
            if prev is None or alert.cosine_similarity > prev.cosine_similarity:
                alerts_by_pair[key] = alert

    ranked = sorted(
        alerts_by_pair.values(),
        key=lambda a: (-a.cosine_similarity, a.source_branch, a.target_branch),
    )
    return ranked[:3]


@router.get("/seams", response_model=List[SeamEventRecord])
def list_compiler_seams(
    status: Optional[SeamStatus] = Query(default=None, description="Filtre statut : open, acknowledged ou resolved"),
    limit: int = Query(default=100, ge=1, le=500),
) -> List[SeamEventRecord]:
    """Liste les coutures enregistrées dans `seams_log` en lecture seule (`exclude_topics` en amont)."""
    excluded = _compiler_excluded_topics()
    ro_graph = _get_ro_graph()
    if ro_graph is None:
        return []
    try:
        with ro_graph.connect_ro() as conn:
            table_ok = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='seams_log';"
            ).fetchone()
            if not table_ok:
                return []
            return list_seams_conn(conn, status=status, exclude_topics=excluded, limit=limit)
    except Exception:
        return []


# ==============================================================================
# ROUTES D'ÉCRITURE (PROTÉGÉES PAR local_auth + Sec-Fetch-Site, 0 Mo VRAM)
# ==============================================================================

@router.post("/snapshots", response_model=SnapshotSummary)
def create_compiler_snapshot(req: Optional[SnapshotCreateRequest] = None) -> SnapshotSummary:
    """Capture manuellement un snapshot taxonomique `tree_snapshots` en pur CPU (`0 Mo VRAM`)."""
    payload = req or SnapshotCreateRequest()
    embedder, _ = _get_cpu_embedder_and_projector()
    db = _get_rw_db()

    # S'assurer que les axes canoniques sont présents dans `cognitive_axes` pour les cartes de polarité
    from packages.memory_topology.sqlite_graph import upsert_cognitive_axis_conn

    with db.get_connection() as conn:
        existing_axes = conn.execute("SELECT COUNT(*) FROM cognitive_axes;").fetchone()[0]
        if existing_axes == 0:
            for spec in DEFAULT_EXOCORTEX_AXES:
                upsert_cognitive_axis_conn(
                    conn,
                    spec,
                    embedder.embed_one(spec.label_pole_neg),
                    embedder.embed_one(spec.label_pole_pos),
                )

    sm = SnapshotManager(db=db, embedder=embedder)
    return sm.create_snapshot(
        trigger_type=payload.trigger_type,
        notes=payload.notes,
        now=datetime.now(timezone.utc),
    )


@router.patch("/seams/{seam_id}", response_model=SeamEventRecord)
def update_seam_status(seam_id: str, req: SeamStatusUpdateRequest) -> SeamEventRecord:
    """Met à jour le statut d'une couture (`open` / `acknowledged` / `resolved`) avec filtrage privé."""
    excluded = _compiler_excluded_topics()
    db = _get_rw_db()
    with db.get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM seams_log WHERE seam_id = ?;",
            (seam_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail=f"Couture '{seam_id}' introuvable.")
        if _branch_is_excluded(row["source_branch"], excluded) or _branch_is_excluded(row["target_branch"], excluded):
            raise HTTPException(status_code=404, detail=f"Couture '{seam_id}' introuvable.")

        conn.execute(
            "UPDATE seams_log SET status = ? WHERE seam_id = ?;",
            (req.status, seam_id),
        )
        updated = conn.execute(
            "SELECT * FROM seams_log WHERE seam_id = ?;",
            (seam_id,),
        ).fetchone()

    raw_ev = updated["evidence_ids"]
    ev_ids = json.loads(raw_ev) if isinstance(raw_ev, str) else list(raw_ev or [])
    det = updated["detected_at"]
    det_dt = det if isinstance(det, datetime) else datetime.fromisoformat(str(det))
    return SeamEventRecord(
        seam_id=updated["seam_id"],
        detected_at=det_dt,
        seam_type=updated["seam_type"],
        source_branch=updated["source_branch"],
        target_branch=updated["target_branch"],
        axis_id=updated["axis_id"],
        delta_theta=float(updated["delta_theta"]),
        evidence_ids=ev_ids,
        status=updated["status"],
        excluded_topics_applied=True,
    )
