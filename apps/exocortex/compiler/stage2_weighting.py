"""
Instanciation Exocortex de l'Étage 2/3 — Pondération contextuelle des croyances (avec
filtrage confidentialité en amont et horloge injectable) et simulation de rotation par satiété.

Invariants :
- 0 Mo VRAM (100 % CPU).
- Filtrage `exclude_topics` appliqué AVANT toute pondération vectorielle.
- Horloge injectable (`now`) garantissant `ages_days >= 0` et reproductibilité totale des tests.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional, Sequence, Set

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from packages.cognitive_core.pipeline_stages import (
    SatietyState,
    select_active_subspace,
    update_satiety_state,
    weight_beliefs_contextual,
)
from packages.schemas.contracts import CompilerHyperparams


class WeightedBelief(BaseModel):
    """Croyance active pondérée contextuellement et retenue au-dessus de `noise_floor`."""

    model_config = ConfigDict(extra="forbid")

    belief_id: str
    statement: str
    macro_topic: str
    sub_topic: Optional[str] = None
    weight: float = Field(..., ge=0.0)
    age_days: float = Field(..., ge=0.0)
    frequency_norm: float = Field(..., ge=0.0, le=1.0)


def _to_utc(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    dt = datetime.fromisoformat(str(value))
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _topic_is_excluded(macro: str, sub: Optional[str], excluded: Set[str]) -> bool:
    if not excluded:
        return False
    if macro in excluded:
        return True
    if sub and f"{macro}/{sub}" in excluded:
        return True
    return False


def weight_exocortex_beliefs(
    query_vec: np.ndarray,
    beliefs: Sequence[Dict[str, Any]],
    belief_vectors: np.ndarray,
    now: datetime,
    exclude_topics: Optional[Sequence[str]] = None,
    params: Optional[CompilerHyperparams] = None,
    noise_floor: float = 0.05,
) -> List[WeightedBelief]:
    """
    Filtre en amont les croyances relevant de `exclude_topics`, calcule leurs âges depuis
    l'horloge injectable `now`, applique `weight_beliefs_contextual` et retourne les croyances
    retenues (`weight >= noise_floor`) triées de façon déterministe.
    """
    if not beliefs:
        return []

    vecs = np.asarray(belief_vectors, dtype=np.float32)
    if vecs.ndim != 2 or vecs.shape[0] != len(beliefs):
        raise ValueError(
            f"belief_vectors doit avoir {len(beliefs)} lignes, reçu shape={vecs.shape}."
        )

    now_utc = _to_utc(now)
    excluded: Set[str] = {t.strip() for t in (exclude_topics or ()) if t and t.strip()}

    kept_indices: List[int] = []
    kept_meta: List[Dict[str, Any]] = []
    ages_list: List[float] = []
    freqs_list: List[float] = []

    for idx, b in enumerate(beliefs):
        macro = str(b.get("semantic_topic") or b.get("macro_topic") or "").strip()
        sub = str(b.get("sub_topic") or "").strip() or None
        if _topic_is_excluded(macro, sub, excluded):
            continue

        last_seen_raw = b.get("last_seen") or b.get("first_seen") or now_utc
        last_seen_utc = _to_utc(last_seen_raw)
        age_days = max(0.0, (now_utc - last_seen_utc).total_seconds() / 86400.0)

        # Fréquence normalisée dans [0, 1] : directe si déjà dans [0, 1], sinon saturation douce 1 - exp(-count / 4)
        if "frequency_norm" in b and b["frequency_norm"] is not None:
            freq_norm = max(0.0, min(1.0, float(b["frequency_norm"])))
        else:
            ev_count = float(b.get("evidence_count") or b.get("mentions") or 1.0)
            freq_norm = max(0.0, min(1.0, 1.0 - math.exp(-max(0.0, ev_count) / 4.0)))

        kept_indices.append(idx)
        kept_meta.append(
            {
                "belief_id": str(b.get("id") or b.get("belief_id") or idx),
                "statement": str(b.get("statement") or ""),
                "macro_topic": macro,
                "sub_topic": sub,
                "age_days": age_days,
                "frequency_norm": freq_norm,
            }
        )
        ages_list.append(age_days)
        freqs_list.append(freq_norm)

    if not kept_indices:
        return []

    filtered_vecs = vecs[kept_indices]
    weights = weight_beliefs_contextual(
        query_vec=query_vec,
        belief_vecs=filtered_vecs,
        ages_days=np.asarray(ages_list, dtype=np.float64),
        frequencies=np.asarray(freqs_list, dtype=np.float64),
        params=params,
        noise_floor=noise_floor,
    )

    results: List[WeightedBelief] = []
    for pos, w in enumerate(weights):
        wf = float(w)
        if wf <= 0.0:
            continue
        meta = kept_meta[pos]
        results.append(
            WeightedBelief(
                belief_id=meta["belief_id"],
                statement=meta["statement"],
                macro_topic=meta["macro_topic"],
                sub_topic=meta["sub_topic"],
                weight=round(wf, 6),
                age_days=round(meta["age_days"], 4),
                frequency_norm=round(meta["frequency_norm"], 6),
            )
        )

    results.sort(key=lambda item: (-round(item.weight, 9), item.belief_id))
    return results


def simulate_satiety_rotation(
    raw_salience: Dict[str, float],
    turns: int = 10,
    regime_k: Literal[1, 2, 3] = 1,
    params: Optional[CompilerHyperparams] = None,
    working_memory_lambda: float = 0.5,
) -> Dict[str, Any]:
    """
    Simule de manière strictement déterministe `turns` tours consécutifs à saillance brute
    constante afin de mesurer l'émergence d'axes adjacents sous satiété sans jamais violer `K <= 3`.
    """
    hp = params or CompilerHyperparams()
    state = SatietyState()
    history: List[List[str]] = []
    k_violations = 0
    satiety_bounds_ok = True
    first_turn_axes: Optional[Set[str]] = None
    first_emergence_turn: Optional[int] = None

    for t in range(1, int(turns) + 1):
        selected = select_active_subspace(
            raw_salience=raw_salience,
            satiety=state,
            regime_k=regime_k,
            working_memory_lambda=working_memory_lambda,
            params=hp,
        )
        if len(selected) > min(int(regime_k), int(hp.budget_k_max), 3):
            k_violations += 1
        history.append(selected)
        if first_turn_axes is None:
            first_turn_axes = set(selected)
        elif first_emergence_turn is None and any(a not in first_turn_axes for a in selected):
            first_emergence_turn = t

        state = update_satiety_state(
            state=state,
            activated_axis_ids=selected,
            activated_node_ids=[],
            params=hp,
        )
        for val in state.axis_satiety.values():
            if val < 0.0 or val > 1.0:
                satiety_bounds_ok = False

    unique_axes = sorted({aid for turn_sel in history for aid in turn_sel})
    return {
        "turns": int(turns),
        "regime_k": int(regime_k),
        "history": history,
        "first_emergence_turn": first_emergence_turn,
        "unique_axes_covered": unique_axes,
        "k_violations": k_violations,
        "satiety_bounds_ok": satiety_bounds_ok,
        "final_satiety": dict(state.axis_satiety),
    }
