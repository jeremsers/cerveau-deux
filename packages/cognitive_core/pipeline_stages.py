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
from pydantic import BaseModel, ConfigDict, Field, field_validator

from packages.memory_topology.embedding_bridge import l2_normalize
from packages.schemas.contracts import (
    AxisProjectionState,
    CompiledCognitiveFrame,
    CompilerHyperparams,
    SeamQualification,
)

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


# ==============================================================================
# S2_T03 — PONDÉRATION CONTEXTUELLE, SATIÉTÉ & SOUS-ESPACE ACTIF S(T)
# ==============================================================================

class SatietyState(BaseModel):
    """État persistant de satiété par axe et par nœud (valeurs strictement dans [0.0, 1.0])."""

    model_config = ConfigDict(extra="forbid")

    axis_satiety: Dict[str, float] = Field(default_factory=dict)
    node_satiety: Dict[str, float] = Field(default_factory=dict)
    turn_index: int = Field(default=0, ge=0)

    @field_validator("axis_satiety", "node_satiety")
    @classmethod
    def _validate_satiety_bounds(cls, mapping: Dict[str, float]) -> Dict[str, float]:
        cleaned: Dict[str, float] = {}
        for k, v in mapping.items():
            val = float(v)
            if not math.isfinite(val) or val < 0.0 or val > 1.0:
                raise ValueError(
                    f"La satiété pour '{k}' doit rester dans [0.0, 1.0] (reçu {val})."
                )
            cleaned[str(k)] = val
        return cleaned


def weight_beliefs_contextual(
    query_vec: np.ndarray,
    belief_vecs: np.ndarray,
    ages_days: np.ndarray,
    frequencies: np.ndarray,
    params: Optional[CompilerHyperparams] = None,
    noise_floor: float = 0.05,
) -> np.ndarray:
    """
    Calcule le poids dynamique `w_i(T)` de chaque croyance selon :
        w_i(T) = alpha * max(0, cos(v_bi, v_S(T))) + beta * exp(-lambda * age_i) + gamma * freq_i

    Invariants :
    - `ages_days >= 0` validé explicitement.
    - Toute croyance dont le poids tombe sous `noise_floor` (0.05 par défaut) est mise à `0.0`.
    - Pur CPU (`0 Mo VRAM`), retourne `float32` de forme `(N,)`.
    """
    hp = params or CompilerHyperparams()

    b_arr = np.asarray(belief_vecs, dtype=np.float32)
    if b_arr.ndim != 2:
        raise ValueError(f"belief_vecs doit être une matrice 2D (N, dim), reçu ndim={b_arr.ndim}.")
    n = b_arr.shape[0]
    if n == 0:
        return np.zeros((0,), dtype=np.float32)

    q_arr = np.asarray(query_vec, dtype=np.float32)
    if q_arr.ndim != 1 or q_arr.shape[0] != b_arr.shape[1]:
        raise ValueError(
            f"query_vec doit être de forme ({b_arr.shape[1]},), reçu shape={q_arr.shape}."
        )

    ages = np.asarray(ages_days, dtype=np.float64)
    freqs = np.asarray(frequencies, dtype=np.float64)
    if ages.shape != (n,) or freqs.shape != (n,):
        raise ValueError(f"ages_days et frequencies doivent être de forme ({n},).")
    if np.any(ages < 0.0) or not np.all(np.isfinite(ages)):
        raise ValueError("ages_days doit contenir uniquement des valeurs finies >= 0.")
    if np.any(freqs < 0.0) or not np.all(np.isfinite(freqs)):
        raise ValueError("frequencies doit contenir uniquement des valeurs finies >= 0.")

    q_norm = l2_normalize(q_arr)
    b_norm = l2_normalize(b_arr)

    cos_sim = np.clip((b_norm @ q_norm).astype(np.float64), 0.0, 1.0)
    time_decay = np.exp(-float(hp.time_decay_lambda) * ages)
    freq_norm = np.clip(freqs, 0.0, 1.0)

    weights = (
        float(hp.weight_alpha) * cos_sim
        + float(hp.weight_beta) * time_decay
        + float(hp.weight_gamma) * freq_norm
    )
    weights = np.where(weights < float(noise_floor), 0.0, weights)
    return weights.astype(np.float32, copy=False)


def update_satiety_state(
    state: SatietyState,
    activated_axis_ids: Sequence[str],
    activated_node_ids: Sequence[str],
    params: Optional[CompilerHyperparams] = None,
) -> SatietyState:
    """
    Met à jour l'état de satiété pour le tour suivant :
      1. Décroissance exponentielle `* satiety_decay` sur tous les axes et nœuds existants.
      2. Ajout de `+ satiety_impulse` sur les axes/nœuds mobilisés à ce tour.
      3. Bornage strict dans `[0.0, 1.0]` et incrémentation de `turn_index`.
    """
    hp = params or CompilerHyperparams()
    decay = float(hp.satiety_decay)
    impulse = float(hp.satiety_impulse)

    new_axes: Dict[str, float] = {}
    for aid, val in state.axis_satiety.items():
        decayed = round(max(0.0, min(1.0, val * decay)), 6)
        if decayed >= 1e-6:
            new_axes[aid] = decayed
    for aid in dict.fromkeys(activated_axis_ids):
        if not aid:
            continue
        new_axes[aid] = round(max(0.0, min(1.0, new_axes.get(aid, 0.0) + impulse)), 6)

    new_nodes: Dict[str, float] = {}
    for nid, val in state.node_satiety.items():
        decayed = round(max(0.0, min(1.0, val * decay)), 6)
        if decayed >= 1e-6:
            new_nodes[nid] = decayed
    for nid in dict.fromkeys(activated_node_ids):
        if not nid:
            continue
        new_nodes[nid] = round(max(0.0, min(1.0, new_nodes.get(nid, 0.0) + impulse)), 6)

    return SatietyState(
        axis_satiety=new_axes,
        node_satiety=new_nodes,
        turn_index=state.turn_index + 1,
    )


def select_active_subspace(
    raw_salience: Dict[str, float],
    satiety: SatietyState,
    regime_k: Literal[1, 2, 3],
    working_memory_lambda: float = 0.5,
    params: Optional[CompilerHyperparams] = None,
) -> List[str]:
    """
    Sélectionne au plus `K <= 3` axes formant le sous-espace actif `S(T)` en modulant la
    saillance brute par la satiété courante :
        effective_salience(a) = raw_salience(a) * (1 - lambda_wm * satiety(a))

    Départage strictement déterministe en cas d'égalité : ordre lexicographique sur `axis_id`.
    """
    hp = params or CompilerHyperparams()
    cap = min(int(regime_k), int(hp.budget_k_max), 3)
    if cap <= 0 or not raw_salience:
        return []

    lam = max(0.0, min(1.0, float(working_memory_lambda)))
    scored: List[Tuple[float, str]] = []
    for axis_id, sal in raw_salience.items():
        sat = max(0.0, min(1.0, float(satiety.axis_satiety.get(axis_id, 0.0))))
        eff = float(sal) * (1.0 - lam * sat)
        scored.append((-round(eff, 9), str(axis_id)))

    scored.sort()
    return [axis_id for _, axis_id in scored[:cap]]


# ==============================================================================
# S2_T04 — INTÉGRALE DUALE, DISSONANCE À CHAUD & PORTES DE DÉCISION / COUTURES
# ==============================================================================

class DualIntegralResult(BaseModel):
    """Résultat des Étages 4 & 5 sur un axe actif (intégrale duale, dissonance et couture)."""

    model_config = ConfigDict(extra="forbid")

    axis_id: str
    j_global: float = Field(..., ge=-1.0, le=1.0)
    j_active: float = Field(..., ge=-1.0, le=1.0)
    j_total: float = Field(..., ge=-1.0, le=1.0)
    lambda_eff: float = Field(..., ge=0.0, le=1.0)
    hot_dissonance: bool
    dissonance_magnitude: float = Field(..., ge=0.0)
    theta_eff: float
    delta_theta: float
    is_seam: bool
    seam_qualification: SeamQualification
    triggering_belief_ids: List[str] = Field(default_factory=list)


def evaluate_dual_integral_and_gate(
    axis_id: str,
    j_global: float,
    j_active: float,
    internal_variance: float,
    belief_anchor_strength: float,
    decision_stakes: float,
    params: Optional[CompilerHyperparams] = None,
    lambda_eff: float = 0.5,
    base_theta: float = 0.0,
    triggering_belief_ids: Optional[Sequence[str]] = None,
    blind_spot_threshold: float = 0.10,
    anchor_min_strength: float = 0.20,
) -> DualIntegralResult:
    """
    Évalue les Étages 4 & 5 du Compilateur de Contexte Topologique sur un axe actif :
      1. Intégrale duale : `J_total = (1 - lambda_eff) * J_global + lambda_eff * J_active`
      2. Dissonance à chaud : opposition de signe franche (`sign(J_global) != sign(J_active)`)
         avec `|J_active - J_global| >= hot_dissonance_delta` face à une croyance ancrée
         (`belief_anchor_strength >= anchor_min_strength`). Ne lisse JAMAIS une opposition en `stable`.
      3. Porte de décision : `theta_eff = base_theta + 0.30 * (decision_stakes - 0.5)` ;
         `delta_theta = J_total - theta_eff` ; couture si `|delta_theta| <= seam_margin_threshold`.
      4. Qualification en 4 statuts distincts : `hot_dissonance`, `blind_spot`,
         `dialectic_tension`, `stable`.
    """
    hp = params or CompilerHyperparams()

    jg = float(np.clip(j_global, -1.0, 1.0))
    ja = float(np.clip(j_active, -1.0, 1.0))
    lam = float(np.clip(lambda_eff, 0.0, 1.0))
    var_i = max(0.0, float(internal_variance))
    anchor = float(np.clip(belief_anchor_strength, 0.0, 1.0))
    stakes = float(np.clip(decision_stakes, 0.0, 1.0))

    j_total = float(np.clip((1.0 - lam) * jg + lam * ja, -1.0, 1.0))

    opposite_signs = (jg > 1e-6 and ja < -1e-6) or (jg < -1e-6 and ja > 1e-6)
    dissonance_mag = abs(ja - jg)
    hot_dissonance = bool(
        opposite_signs
        and dissonance_mag >= float(hp.hot_dissonance_delta)
        and anchor >= float(anchor_min_strength)
    )

    # L'enjeu de la décision déplace le seuil effectif theta_eff
    theta_eff = float(base_theta) + 0.30 * (stakes - 0.5)
    delta_theta = j_total - theta_eff
    is_seam = bool(abs(delta_theta) <= float(hp.seam_margin_threshold))

    if hot_dissonance:
        qualification: SeamQualification = "hot_dissonance"
    elif abs(jg) >= 0.45 and abs(ja) <= float(blind_spot_threshold):
        qualification = "blind_spot"
    elif var_i > float(hp.unfold_variance_threshold) or is_seam:
        qualification = "dialectic_tension"
    else:
        qualification = "stable"

    return DualIntegralResult(
        axis_id=str(axis_id),
        j_global=round(jg, 6),
        j_active=round(ja, 6),
        j_total=round(j_total, 6),
        lambda_eff=round(lam, 6),
        hot_dissonance=hot_dissonance,
        dissonance_magnitude=round(dissonance_mag, 6),
        theta_eff=round(theta_eff, 6),
        delta_theta=round(delta_theta, 6),
        is_seam=is_seam,
        seam_qualification=qualification,
        triggering_belief_ids=list(triggering_belief_ids or ()),
    )


# ==============================================================================
# S3_T01 — MICRO-PARALLAXE DE SESSION (Delta P_session, PIVOTS & ANGLES MORTS)
# ==============================================================================

class MicroParallaxResult(BaseModel):
    """Résultat de la micro-parallaxe court terme entre S(T) et S(T-1)."""

    model_config = ConfigDict(extra="forbid")

    shift_magnitude: float = Field(..., ge=0.0)
    pivot_detected: bool
    polarity_reversals: List[str] = Field(default_factory=list)
    entered_axes: List[str] = Field(default_factory=list)
    exited_axes: List[str] = Field(default_factory=list)
    blind_spots: List[str] = Field(default_factory=list)


def _flatten_frame_axis_scores(frame: CompiledCognitiveFrame) -> Dict[str, float]:
    """Extrait `{axis_id: mu}` de tous les axes actifs (racine et enfants dépliés)."""
    scores: Dict[str, float] = {}
    for ax in frame.active_axes:
        scores[ax.axis_id] = float(ax.mu)
        for child in ax.children:
            scores[child.axis_id] = float(child.mu)
    return scores


def compute_micro_parallax(
    current_state: CompiledCognitiveFrame,
    previous_state: Optional[CompiledCognitiveFrame],
    branch_historical_axes: Dict[str, float],
    projection_threshold: float = 0.15,
    pivot_threshold: float = 0.35,
    historical_salience_min: float = 0.50,
    excluded_axis_ids: Optional[Sequence[str]] = None,
) -> MicroParallaxResult:
    """
    Calcule la micro-parallaxe de session `Delta P_session` entre `S(T)` et `S(T-1)` :
      - Angles morts (`blind_spots`) : axes historiquement forts (`|hist| >= historical_salience_min`)
        mais absents de `S(T)` ou sous `projection_threshold`, toujours calculés dès le premier tour
        (en excluant `excluded_axis_ids`).
      - Si `previous_state is None` (premier tour) : `shift_magnitude = 0.0`, `pivot_detected = False`.
      - Sinon : calcule la norme L2 RMS du déplacement, les axes entrés/sortis, les inversions
        de signe (`polarity_reversals`) et lève `pivot_detected` sur inversion ou dépassement de `pivot_threshold`.
    """
    cur_map = _flatten_frame_axis_scores(current_state)
    excluded = {str(a) for a in (excluded_axis_ids or ()) if a}

    # Angles morts calculés systématiquement, y compris au premier tour
    blind_spots = sorted(
        aid
        for aid, hist_val in branch_historical_axes.items()
        if aid not in excluded
        and abs(float(hist_val)) >= float(historical_salience_min)
        and (aid not in cur_map or abs(cur_map[aid]) < float(projection_threshold))
    )

    if previous_state is None:
        return MicroParallaxResult(
            shift_magnitude=0.0,
            pivot_detected=False,
            polarity_reversals=[],
            entered_axes=[],
            exited_axes=[],
            blind_spots=blind_spots,
        )

    prev_map = _flatten_frame_axis_scores(previous_state)
    cur_ids = set(cur_map.keys())
    prev_ids = set(prev_map.keys())
    all_ids = sorted(cur_ids | prev_ids)

    entered_axes = sorted(cur_ids - prev_ids)
    exited_axes = sorted(prev_ids - cur_ids)

    polarity_reversals: List[str] = []
    for aid in sorted(cur_ids & prev_ids):
        p_val = prev_map[aid]
        c_val = cur_map[aid]
        opposite = (p_val > 1e-6 and c_val < -1e-6) or (p_val < -1e-6 and c_val > 1e-6)
        if opposite and abs(c_val - p_val) >= float(projection_threshold):
            polarity_reversals.append(aid)

    if not all_ids:
        shift_magnitude = 0.0
    else:
        diffs = np.asarray(
            [cur_map.get(aid, 0.0) - prev_map.get(aid, 0.0) for aid in all_ids],
            dtype=np.float64,
        )
        shift_magnitude = float(math.sqrt(float(np.mean(np.square(diffs)))))

    pivot_detected = bool(polarity_reversals) or (shift_magnitude >= float(pivot_threshold))
    return MicroParallaxResult(
        shift_magnitude=round(shift_magnitude, 6),
        pivot_detected=pivot_detected,
        polarity_reversals=polarity_reversals,
        entered_axes=entered_axes,
        exited_axes=exited_axes,
        blind_spots=blind_spots,
    )
