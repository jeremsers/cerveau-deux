"""
Étages mathématiques CPU du Compilateur de Contexte Topologique (`packages/cognitive_core`).

Contient (S2_T02) :
- Agrégation récursive des sous-axes en méta-axes Phi(Z) = (mu_Z, sigma²_Z) sans lissage
- Résolution située I_eff (résonance Top-3 de Halford + signaux de charge) -> régime K in {1, 2, 3}
- Sélection & dépliage conditionnel sous plafond strict K <= 3 à chaque niveau
- Mesure de réduction de variance / entropie post-dépliage (Sonde 2)

Invariants :
- 0 Mo VRAM (100 % CPU, numpy + pydantic + stdlib).
- Zéro import depuis `src/` ou `apps/*`.
"""

from __future__ import annotations

import math
from typing import Dict, List, Literal, Optional, Sequence, Tuple

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from packages.schemas.contracts import AxisProjectionState, CompilerHyperparams

# Seuils d'allocation de régime K in {1, 2, 3} à partir de I_eff in [0, 1]
REGIME_K2_THRESHOLD = 0.35
REGIME_K3_THRESHOLD = 0.70

_TOP3_WEIGHTS: Tuple[float, float, float] = (0.50, 0.30, 0.20)


class CognitiveLoadSignals(BaseModel):
    """Signaux génériques de charge cognitive alimentant la résolution située I_eff."""

    model_config = ConfigDict(extra="forbid")

    concurrent_projects: int = Field(default=1, ge=0)
    context_switches_per_hour: float = Field(default=0.0, ge=0.0)
    query_ambiguity: float = Field(default=0.0, ge=0.0, le=1.0)
    decision_stakes: float = Field(default=0.5, ge=0.0, le=1.0)


class RegimeAllocation(BaseModel):
    """Allocation de régime cognitif K et des budgets associés dérivée de I_eff."""

    model_config = ConfigDict(extra="forbid")

    i_eff: float = Field(..., ge=0.0, le=1.0)
    regime_k: Literal[1, 2, 3]
    rag_top_k: int = Field(..., ge=1)
    graph_hops: Literal[0, 1, 2]
    thinking_budget: int = Field(..., ge=0)


def aggregate_meta_axes(
    child_scores: Dict[str, float],
    hierarchy: Dict[str, List[str]],
    weights: Optional[Dict[str, float]] = None,
) -> Dict[str, Tuple[float, float]]:
    """
    Replie chaque famille de sous-axes enfants `{Y, A, ...}` dans son méta-axe parent `Z`
    sous forme du couple `(mu_Z, sigma2_Z)` :
      - `mu_Z` : moyenne pondérée des scores enfants (dans `[-1.0, +1.0]`)
      - `sigma2_Z` : variance interne pondérée `sum_i w_i * (s_i - mu_Z)^2` (>= 0.0)

    Invariant de non-lissage :
      Deux enfants à `-0.8` et `+0.8` (poids égaux) donnent `mu_Z = 0.0` et `sigma2_Z = 0.64`,
      signalant explicitement une tension interne cachée.
    """
    aggregated: Dict[str, Tuple[float, float]] = {}
    w_map = weights or {}

    for parent_id in sorted(hierarchy.keys()):
        children = hierarchy[parent_id]
        vals: List[float] = []
        ws: List[float] = []
        for child_id in children:
            if child_id not in child_scores:
                continue
            val = float(np.clip(child_scores[child_id], -1.0, 1.0))
            w = float(w_map.get(child_id, 1.0))
            if w <= 0.0:
                continue
            vals.append(val)
            ws.append(w)

        if not vals:
            aggregated[parent_id] = (0.0, 0.0)
            continue

        arr = np.asarray(vals, dtype=np.float64)
        w_arr = np.asarray(ws, dtype=np.float64)
        w_norm = w_arr / np.sum(w_arr)

        mu = float(np.clip(np.sum(w_norm * arr), -1.0, 1.0))
        variance = float(max(0.0, np.sum(w_norm * np.square(arr - mu))))
        aggregated[parent_id] = (round(mu, 6), round(variance, 6))

    return aggregated


def compute_situated_resolution(
    meta_scores: Dict[str, Tuple[float, float]],
    load: CognitiveLoadSignals,
    params: Optional[CompilerHyperparams] = None,
) -> RegimeAllocation:
    """
    Calcule la résolution effective `I_eff in [0, 1]` à partir :
      1. De la résonance pondérée sur le **Top-3** des méta-axes (limite de Halford),
         où chaque méta-axe contribue par `min(1.0, |mu_Z| + sqrt(sigma2_Z))`.
      2. De la charge cognitive courante (projets concurrents, context switches, ambiguïté, enjeux).

    Dérive de façon monotone le régime `K in {1, 2, 3}` (plafonné par `params.budget_k_max`) :
      - K = 1 : direct / basse friction (`thinking_budget = 0`, `graph_hops = 0`, `rag_top_k = 3`)
      - K = 2 : croisé / analytique (`thinking_budget = 512`, `graph_hops = 1`, `rag_top_k = 5`)
      - K = 3 : arbitrage profond (`thinking_budget = 1536`, `graph_hops = 2`, `rag_top_k = 8`)
    """
    hp = params or CompilerHyperparams()

    # 1. Résonance Top-3 pondérée (Halford)
    resonances = sorted(
        (
            min(1.0, abs(float(mu)) + math.sqrt(max(0.0, float(var))))
            for mu, var in meta_scores.values()
        ),
        reverse=True,
    )
    top3 = (resonances + [0.0, 0.0, 0.0])[:3]
    top3_resonance = sum(w * r for w, r in zip(_TOP3_WEIGHTS, top3))

    # 2. Signal normalisé de charge cognitive & complexité de requête
    proj_norm = min(1.0, max(0, load.concurrent_projects - 1) / 4.0)
    switch_norm = min(1.0, load.context_switches_per_hour / 30.0)
    load_signal = (
        0.20 * proj_norm
        + 0.20 * switch_norm
        + 0.30 * float(load.query_ambiguity)
        + 0.30 * float(load.decision_stakes)
    )

    i_eff = float(np.clip(0.60 * top3_resonance + 0.40 * load_signal, 0.0, 1.0))

    if i_eff < REGIME_K2_THRESHOLD:
        raw_k = 1
    elif i_eff < REGIME_K3_THRESHOLD:
        raw_k = 2
    else:
        raw_k = 3

    effective_k = min(raw_k, int(hp.budget_k_max), 3)
    if effective_k == 1:
        return RegimeAllocation(
            i_eff=round(i_eff, 6),
            regime_k=1,
            rag_top_k=3,
            graph_hops=0,
            thinking_budget=0,
        )
    if effective_k == 2:
        return RegimeAllocation(
            i_eff=round(i_eff, 6),
            regime_k=2,
            rag_top_k=5,
            graph_hops=1,
            thinking_budget=512,
        )
    return RegimeAllocation(
        i_eff=round(i_eff, 6),
        regime_k=3,
        rag_top_k=8,
        graph_hops=2,
        thinking_budget=1536,
    )


def _axis_tension_rank_key(axis: AxisProjectionState) -> Tuple[float, str]:
    """Score composite déterministe classant les axes par saillance + variance + couture."""
    score = abs(axis.mu) + 1.5 * math.sqrt(max(0.0, axis.variance)) + 1.25 * abs(axis.delta_theta)
    # Négatif sur le score pour tri décroissant, axis_id croissant en départage stable
    return (-round(score, 9), axis.axis_id)


def select_and_unfold_axes(
    meta_states: Sequence[AxisProjectionState],
    child_states_by_parent: Dict[str, Sequence[AxisProjectionState]],
    regime_k: Literal[1, 2, 3],
    params: Optional[CompilerHyperparams] = None,
) -> List[AxisProjectionState]:
    """
    Sélectionne au plus `K <= 3` méta-axes actifs et applique le dépliage conditionnel :
    un méta-axe `Z` reste replié (`unfolded=False`, `children=[]`) tant que son état est stable ;
    il se déplie vers ses sous-axes enfants (plafonnés eux aussi à `<= 3`) uniquement si :
        sigma2_Z > params.unfold_variance_threshold
        OU |delta_theta_Z| > params.hot_dissonance_delta
    """
    hp = params or CompilerHyperparams()
    root_cap = min(int(regime_k), int(hp.budget_k_max), 3)
    child_cap = min(int(hp.budget_k_max), 3)

    ranked_metas = sorted(meta_states, key=_axis_tension_rank_key)[:root_cap]
    selected: List[AxisProjectionState] = []

    for meta in ranked_metas:
        candidates = list(child_states_by_parent.get(meta.axis_id, ()))
        should_unfold = bool(candidates) and (
            meta.variance > hp.unfold_variance_threshold
            or abs(meta.delta_theta) > hp.hot_dissonance_delta
        )

        if should_unfold:
            top_children = sorted(candidates, key=_axis_tension_rank_key)[:child_cap]
            clean_children = [
                AxisProjectionState(
                    axis_id=c.axis_id,
                    level=2,
                    mu=float(np.clip(c.mu, -1.0, 1.0)),
                    variance=max(0.0, float(c.variance)),
                    delta_theta=float(c.delta_theta),
                    unfolded=False,
                    children=[],
                )
                for c in top_children
            ]
            selected.append(
                AxisProjectionState(
                    axis_id=meta.axis_id,
                    level=1,
                    mu=float(np.clip(meta.mu, -1.0, 1.0)),
                    variance=max(0.0, float(meta.variance)),
                    delta_theta=float(meta.delta_theta),
                    unfolded=True,
                    children=clean_children,
                )
            )
        else:
            selected.append(
                AxisProjectionState(
                    axis_id=meta.axis_id,
                    level=1,
                    mu=float(np.clip(meta.mu, -1.0, 1.0)),
                    variance=max(0.0, float(meta.variance)),
                    delta_theta=float(meta.delta_theta),
                    unfolded=False,
                    children=[],
                )
            )

    return selected


def compute_unfolding_variance_reduction(selected_axes: Sequence[AxisProjectionState]) -> float:
    """
    Mesure la réduction relative de variance interne apportée par le dépliage conditionnel :
    compare la variance interne des méta-axes dépliés à la variance résiduelle moyenne de
    leurs sous-axes exposés (`(parent_var - residual_child_var) / parent_var`).
    """
    reductions: List[float] = []
    for axis in selected_axes:
        if axis.unfolded and axis.children and axis.variance > 1e-9:
            residual = float(np.mean([c.variance for c in axis.children]))
            reduction = max(0.0, (axis.variance - residual) / axis.variance)
            reductions.append(reduction)
    if not reductions:
        return 0.0
    return round(float(np.mean(reductions)), 6)
