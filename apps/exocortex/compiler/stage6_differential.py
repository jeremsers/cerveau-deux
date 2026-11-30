"""
Étage 6 — Moteur Différentiel Exocortex (0 Mo VRAM, pur CPU) :
- S3_T01 : Micro-parallaxe de session (`Delta P_session` entre `S(T)` et `S(T-1)`, pivots & angles morts)
- S3_T02 : Macro-parallaxe longitudinale (`Delta P t1 -> t2` sur `tree_snapshots`) [à venir]
- S3_T03 : Transfert par isomorphisme inter-branches (`Iso(B -> B')` sur LanceDB CPU) [à venir]

Invariants :
- 0 Mo VRAM (100 % CPU).
- Filtrage confidentialité (`exclude_topics`) appliqué sur les angles morts et journaux.
- Persistance `seams_log` strictement optionnelle et non bloquante en lecture seule.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Set

from packages.cognitive_core.pipeline_stages import (
    MicroParallaxResult,
    compute_micro_parallax,
)
from packages.memory_topology.sqlite_graph import insert_seam_event_conn
from packages.schemas.contracts import CompiledCognitiveFrame, SeamEventRecord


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
        if not getattr(db, "read_only", False):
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

    return result
