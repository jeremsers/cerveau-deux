"""
Moteur de balayage OFAT (7 hyperparamètres) & Grilles 2D de Pareto — `packages/audit_harness/sweeps.py`
(`0 Mo VRAM`, déterministe sous graines CRN).
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from pydantic import BaseModel, ConfigDict, Field

from packages.audit_harness.aggregator import detect_stability_plateau
from packages.audit_harness.runner import AuditProbe, CRNAuditRunner
from packages.schemas.contracts import CompilerHyperparams

DEFAULT_OFAT_GRID: Dict[str, List[float]] = {
    "kappa": [1.0, 1.8, 2.5, 3.0, 4.0, 5.0, 6.0],
    "unfold_variance_threshold": [0.10, 0.16, 0.22, 0.25, 0.32, 0.38, 0.45],
    "seam_margin_threshold": [0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35],
    "satiety_impulse": [0.10, 0.20, 0.30, 0.40, 0.50, 0.60],
    "satiety_decay": [0.50, 0.65, 0.75, 0.80, 0.88, 0.95],
    "isomorphism_min_sim": [0.55, 0.62, 0.68, 0.72, 0.78, 0.84, 0.90],
    "hot_dissonance_delta": [0.20, 0.30, 0.35, 0.45, 0.55, 0.65],
}


class OFATPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: float
    overall_score: float
    all_passed: bool
    probe_scores: Dict[str, float] = Field(default_factory=dict)


class OFATCurve(BaseModel):
    model_config = ConfigDict(extra="forbid")

    param_name: str
    nominal_value: float
    recommended_value: float
    plateau_min: float
    plateau_max: float
    score_spread: float
    points: List[OFATPoint] = Field(default_factory=list)


class OFATReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seeds: List[int]
    curves: Dict[str, OFATCurve] = Field(default_factory=dict)


class Grid2DCell(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value_x: float
    value_y: float
    pareto_score: float
    all_passed: bool
    probe_scores: Dict[str, float] = Field(default_factory=dict)


class Grid2DReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    param_x: str
    param_y: str
    seeds: List[int]
    best_x: float
    best_y: float
    best_score: float
    cells: List[Grid2DCell] = Field(default_factory=list)


def run_ofat_sweep(
    runner: CRNAuditRunner,
    base_params: CompilerHyperparams,
    sweep_grid: Optional[Dict[str, Sequence[float]]] = None,
    probes: Sequence[AuditProbe] = (),
    seeds: Sequence[int] = (101, 202, 303),
    param_probe_map: Optional[Dict[str, Sequence[AuditProbe]]] = None,
) -> OFATReport:
    """
    Exécute un balayage One-Factor-At-a-Time (OFAT) déterministe sur chaque hyperparamètre
    de `sweep_grid` (7 hyperparamètres par défaut) à graines CRN constantes (`0 Mo VRAM`).
    """
    grid = sweep_grid or DEFAULT_OFAT_GRID
    seed_list = [int(s) for s in seeds]
    curves: Dict[str, OFATCurve] = {}

    for param_name, values in grid.items():
        active_probes = list((param_probe_map or {}).get(param_name) or probes)
        if not active_probes:
            raise ValueError(f"Aucune sonde fournie pour le balayage OFAT de '{param_name}'.")

        nominal = float(getattr(base_params, param_name))
        pts: List[OFATPoint] = []
        pairs: List[tuple[float, float]] = []

        for val in values:
            cand_params = base_params.model_copy(update={param_name: float(val)})
            rep = runner.run_campaign(probes=active_probes, params=cand_params, seeds=seed_list)
            p_scores = {pid: s.mean_score for pid, s in rep.probe_summaries.items()}
            pts.append(
                OFATPoint(
                    value=float(val),
                    overall_score=round(float(rep.overall_score), 4),
                    all_passed=rep.all_passed,
                    probe_scores=p_scores,
                )
            )
            pairs.append((float(val), float(rep.overall_score)))

        plateau = detect_stability_plateau(pairs, score_tol=0.03)
        p_bounds = plateau["plateau"]
        curves[param_name] = OFATCurve(
            param_name=param_name,
            nominal_value=nominal,
            recommended_value=float(plateau["best_value"]),
            plateau_min=float(p_bounds[0]),
            plateau_max=float(p_bounds[1]),
            score_spread=float(plateau["spread"]),
            points=pts,
        )

    return OFATReport(seeds=seed_list, curves=curves)


def run_2d_grid_sweep(
    runner: CRNAuditRunner,
    base_params: CompilerHyperparams,
    param_x: str,
    values_x: Sequence[float],
    param_y: str,
    values_y: Sequence[float],
    probes: Sequence[AuditProbe] = (),
    seeds: Sequence[int] = (101, 202, 303),
) -> Grid2DReport:
    """
    Évalue une grille 2D `param_x × param_y` sous graines CRN communes et sélectionne
    le couple Pareto-optimal (départage vers la valeur nominale en cas d'ex-aequo).
    """
    if not probes:
        raise ValueError("Au moins une sonde est requise pour run_2d_grid_sweep.")
    seed_list = [int(s) for s in seeds]
    nom_x = float(getattr(base_params, param_x))
    nom_y = float(getattr(base_params, param_y))

    cells: List[Grid2DCell] = []
    for vx in values_x:
        for vy in values_y:
            cand = base_params.model_copy(update={param_x: float(vx), param_y: float(vy)})
            rep = runner.run_campaign(probes=probes, params=cand, seeds=seed_list)
            cells.append(
                Grid2DCell(
                    value_x=float(vx),
                    value_y=float(vy),
                    pareto_score=round(float(rep.overall_score), 4),
                    all_passed=rep.all_passed,
                    probe_scores={pid: s.mean_score for pid, s in rep.probe_summaries.items()},
                )
            )

    best = max(
        cells,
        key=lambda c: (
            c.pareto_score,
            1 if c.all_passed else 0,
            -(abs(c.value_x - nom_x) + abs(c.value_y - nom_y)),
        ),
    )
    return Grid2DReport(
        param_x=param_x,
        param_y=param_y,
        seeds=seed_list,
        best_x=best.value_x,
        best_y=best.value_y,
        best_score=best.pareto_score,
        cells=cells,
    )
