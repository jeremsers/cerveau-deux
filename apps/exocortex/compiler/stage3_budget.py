"""
Instanciation Exocortex des Étages 2 & 3 — Compression récursive (mu_Z, sigma²_Z),
allocation de régime K in {1, 2, 3} et dépliage conditionnel sous budget strict K <= 3 (0 Mo VRAM).

Fournit également l'évaluateur déterministe de la **Sonde 2** (stabilité du plafond K <= 3
et réduction de variance post-dépliage >= 25 %) pour `scripts/run_sprint_audit.py`.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np

from apps.exocortex.compiler.stage2_weighting import simulate_satiety_rotation
from packages.cognitive_core.bipolar_projection import BipolarProjector
from packages.cognitive_core.pipeline_stages import (
    CognitiveLoadSignals,
    RegimeAllocation,
    aggregate_meta_axes,
    compute_situated_resolution,
    compute_unfolding_variance_reduction,
    select_and_unfold_axes,
)
from packages.schemas.contracts import AxisProjectionState, CompilerHyperparams


def run_stage2_stage3_budget_routing(
    query_vec: np.ndarray,
    projector: BipolarProjector,
    load: Optional[CognitiveLoadSignals] = None,
    historical_mu_by_axis: Optional[Dict[str, float]] = None,
    domain_mask: Optional[Set[str]] = None,
    params: Optional[CompilerHyperparams] = None,
) -> Tuple[RegimeAllocation, List[AxisProjectionState]]:
    """
    Exécute la chaîne Stage 1 -> Stage 2/3 pour l'Exocortex :
      1. Projette `query_vec` sur la hiérarchie d'axes bipolaires.
      2. Agrège chaque méta-axe `(mu_Z, sigma2_Z)` à partir de ses sous-axes enfants.
      3. Calcule `I_eff` et le régime `K in {1, 2, 3}`.
      4. Sélectionne et déplie conditionnellement les méta-axes sous plafond strict `K <= 3`.
    """
    hp = params or CompilerHyperparams()
    load_signals = load or CognitiveLoadSignals()
    hist_mu = historical_mu_by_axis or {}

    hierarchy_scores = projector.project_hierarchy(query_vec, domain_mask=domain_mask)

    child_scores: Dict[str, float] = {}
    hierarchy_map: Dict[str, List[str]] = {}
    child_states_by_parent: Dict[str, List[AxisProjectionState]] = {}

    for meta_id, meta_node in hierarchy_scores.items():
        if meta_node.children:
            hierarchy_map[meta_id] = [c.axis_id for c in meta_node.children]
            child_states: List[AxisProjectionState] = []
            for child in meta_node.children:
                child_scores[child.axis_id] = child.score
                delta_c = child.score - float(hist_mu.get(child.axis_id, child.score))
                child_states.append(
                    AxisProjectionState(
                        axis_id=child.axis_id,
                        level=2,
                        mu=child.score,
                        variance=0.0,
                        delta_theta=round(delta_c, 6),
                        unfolded=False,
                        children=[],
                    )
                )
            child_states_by_parent[meta_id] = child_states
        else:
            # Méta-axe sans enfants dans le masque courant : son propre score sert de représentation
            hierarchy_map[meta_id] = [meta_id]
            child_scores[meta_id] = meta_node.score
            child_states_by_parent[meta_id] = []

    meta_agg = aggregate_meta_axes(child_scores, hierarchy_map)
    regime = compute_situated_resolution(meta_agg, load=load_signals, params=hp)

    meta_states: List[AxisProjectionState] = []
    for meta_id, (mu_z, var_z) in sorted(meta_agg.items()):
        delta_z = mu_z - float(hist_mu.get(meta_id, mu_z))
        meta_states.append(
            AxisProjectionState(
                axis_id=meta_id,
                level=1,
                mu=mu_z,
                variance=var_z,
                delta_theta=round(delta_z, 6),
                unfolded=False,
                children=[],
            )
        )

    selected_axes = select_and_unfold_axes(
        meta_states=meta_states,
        child_states_by_parent=child_states_by_parent,
        regime_k=regime.regime_k,
        params=hp,
    )
    return regime, selected_axes


def _count_k_violations(
    axes: Sequence[AxisProjectionState],
    regime_k: int,
) -> int:
    violations = 0
    if len(axes) > min(regime_k, 3):
        violations += 1
    for ax in axes:
        if len(ax.children) > 3:
            violations += 1
    return violations


def evaluate_sonde_2_budget_k3(
    params: Optional[CompilerHyperparams] = None,
    seed: int = 101,
) -> Dict[str, Any]:
    """
    Évalue la **Sonde 2** (stabilité du plafond `K <= 3` & réduction d'entropie/variance
    post-dépliage >= 25 %) sur une batterie déterministe CPU (`0 Mo VRAM`) incluant :
      - Stress-test 20 méta-axes × 4 sous-axes (80 sous-axes) sur les 3 régimes K=1, 2, 3
      - Cas canonique de non-lissage symétrique (`-0.8` vs `+0.8` -> `mu=0.0`, `var=0.64`)
      - Cas neutre homogène (`0.0, 0.0` -> reste replié)
    """
    hp = params or CompilerHyperparams()
    rng = np.random.default_rng(seed)

    k_violations = 0
    variance_reductions: List[float] = []
    symmetric_unfolded_ok = True
    neutral_folded_ok = True

    # 1. Batterie stress : 20 méta-axes × 4 enfants (= 80 sous-axes) sur K=1, 2, 3
    for target_k in (1, 2, 3):
        hierarchy: Dict[str, List[str]] = {}
        child_scores: Dict[str, float] = {}
        child_states_by_parent: Dict[str, List[AxisProjectionState]] = {}

        for m in range(20):
            m_id = f"meta_{m:02d}"
            c_ids: List[str] = []
            c_states: List[AxisProjectionState] = []
            # Injecte de fortes tensions internes sur les 6 premiers méta-axes
            for c in range(4):
                c_id = f"{m_id}_sub_{c}"
                c_ids.append(c_id)
                if m < 6:
                    score = 0.85 if (c % 2 == 0) else -0.80
                else:
                    score = float(np.clip(rng.uniform(-0.2, 0.2), -1.0, 1.0))
                child_scores[c_id] = score
                c_states.append(
                    AxisProjectionState(
                        axis_id=c_id,
                        level=2,
                        mu=score,
                        variance=0.04,  # faible variance résiduelle atomique
                        delta_theta=0.05,
                    )
                )
            hierarchy[m_id] = c_ids
            child_states_by_parent[m_id] = c_states

        agg = aggregate_meta_axes(child_scores, hierarchy)
        meta_states = [
            AxisProjectionState(
                axis_id=m_id,
                level=1,
                mu=mu_z,
                variance=var_z,
                delta_theta=0.0,
            )
            for m_id, (mu_z, var_z) in sorted(agg.items())
        ]
        selected = select_and_unfold_axes(
            meta_states=meta_states,
            child_states_by_parent=child_states_by_parent,
            regime_k=target_k,  # type: ignore[arg-type]
            params=hp,
        )
        k_violations += _count_k_violations(selected, target_k)
        red = compute_unfolding_variance_reduction(selected)
        if red > 0.0:
            variance_reductions.append(red)

    # 2. Vérification non-lissage symétrique (-0.8, +0.8) vs neutre (0.0, 0.0)
    sym_agg = aggregate_meta_axes(
        {"c_neg": -0.8, "c_pos": 0.8, "n1": 0.0, "n2": 0.0},
        {"meta_sym": ["c_neg", "c_pos"], "meta_neutral": ["n1", "n2"]},
    )
    sym_mu, sym_var = sym_agg["meta_sym"]
    neu_mu, neu_var = sym_agg["meta_neutral"]
    sel_pair = select_and_unfold_axes(
        meta_states=[
            AxisProjectionState(axis_id="meta_sym", level=1, mu=sym_mu, variance=sym_var, delta_theta=0.0),
            AxisProjectionState(axis_id="meta_neutral", level=1, mu=neu_mu, variance=neu_var, delta_theta=0.0),
        ],
        child_states_by_parent={
            "meta_sym": [
                AxisProjectionState(axis_id="c_neg", level=2, mu=-0.8, variance=0.0, delta_theta=0.0),
                AxisProjectionState(axis_id="c_pos", level=2, mu=0.8, variance=0.0, delta_theta=0.0),
            ],
            "meta_neutral": [
                AxisProjectionState(axis_id="n1", level=2, mu=0.0, variance=0.0, delta_theta=0.0),
                AxisProjectionState(axis_id="n2", level=2, mu=0.0, variance=0.0, delta_theta=0.0),
            ],
        },
        regime_k=2,
        params=hp,
    )
    k_violations += _count_k_violations(sel_pair, 2)
    by_id = {ax.axis_id: ax for ax in sel_pair}
    symmetric_unfolded_ok = bool(by_id["meta_sym"].unfolded and abs(sym_mu) < 1e-6 and abs(sym_var - 0.64) < 1e-6)
    neutral_folded_ok = bool(not by_id["meta_neutral"].unfolded and abs(neu_var) < 1e-6)

    mean_var_reduction = round(float(np.mean(variance_reductions)) if variance_reductions else 0.0, 4)

    # 3. Simulation déterministe de satiété sur 10 tours identiques (émergence axe adjacent en 2–3 tours)
    sat_sim = simulate_satiety_rotation(
        raw_salience={
            "meta_controle_emergence": 0.85,
            "meta_sobriete_complexite": 0.65,
            "meta_cristallisation_exploration": 0.50,
            "meta_extra_blind_spot": 0.45,
        },
        turns=10,
        regime_k=1,
        params=hp,
        working_memory_lambda=0.5,
    )
    k_violations += int(sat_sim["k_violations"])
    satiety_rotation_ok = bool(
        sat_sim["satiety_bounds_ok"]
        and sat_sim["first_emergence_turn"] is not None
        and 2 <= int(sat_sim["first_emergence_turn"]) <= 4
        and len(sat_sim["unique_axes_covered"]) >= 2
    )

    passed = (
        k_violations == 0
        and mean_var_reduction >= 0.25
        and symmetric_unfolded_ok
        and neutral_folded_ok
        and satiety_rotation_ok
    )
    return {
        "probe_id": "S2_budget_k3",
        "k_violations": k_violations,
        "mean_variance_reduction": mean_var_reduction,
        "symmetric_unfolded_ok": symmetric_unfolded_ok,
        "neutral_folded_ok": neutral_folded_ok,
        "satiety_rotation_ok": satiety_rotation_ok,
        "satiety_first_emergence_turn": sat_sim["first_emergence_turn"],
        "satiety_unique_axes_covered": len(sat_sim["unique_axes_covered"]),
        "passed": passed,
    }
