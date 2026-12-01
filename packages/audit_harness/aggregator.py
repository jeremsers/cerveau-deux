"""
Agrégation statistique, détection de plateaux de stabilité et contrôle de reproductibilité CRN
— `packages/audit_harness/aggregator.py` (0 Mo VRAM).
"""

from __future__ import annotations

from typing import Dict, Sequence, Tuple

from packages.audit_harness.runner import CampaignReport


def check_crn_reproducibility(
    report_a: CampaignReport,
    report_b: CampaignReport,
    tol: float = 1e-6,
) -> Tuple[bool, float]:
    """
    Compare deux campagnes exécutées avec les mêmes graines CRN et retourne
    `(is_reproducible, max_abs_delta)`. Exige `max_abs_delta <= tol` (`1e-6`).
    """
    keys_a = set(report_a.probe_summaries.keys())
    keys_b = set(report_b.probe_summaries.keys())
    if keys_a != keys_b:
        return False, 1.0

    max_delta = abs(float(report_a.overall_score) - float(report_b.overall_score))
    for pid in sorted(keys_a):
        sa = report_a.probe_summaries[pid]
        sb = report_b.probe_summaries[pid]
        max_delta = max(
            max_delta,
            abs(float(sa.mean_score) - float(sb.mean_score)),
            abs(float(sa.min_score) - float(sb.min_score)),
            abs(float(sa.std_score) - float(sb.std_score)),
        )
        if len(sa.per_seed) != len(sb.per_seed):
            return False, 1.0
        for ra, rb in zip(sa.per_seed, sb.per_seed):
            max_delta = max(max_delta, abs(float(ra.primary_score) - float(rb.primary_score)))

    return max_delta <= float(tol), round(max_delta, 9)


def detect_stability_plateau(
    points: Sequence[Tuple[float, float]],
    score_tol: float = 0.05,
) -> Dict[str, object]:
    """
    Identifie le meilleur point `(value, score)` et la plage contiguë du plateau de stabilité
    où `score >= best_score - score_tol`.
    """
    if not points:
        return {"best_value": None, "best_score": 0.0, "plateau": [], "spread": 0.0}

    ordered = sorted(((float(v), float(s)) for v, s in points), key=lambda pair: pair[0])
    scores = [s for _, s in ordered]
    best_score = max(scores)
    spread = round(best_score - min(scores), 6)

    # Choisir le point le plus proche du centre du plateau optimal
    plateau_vals = [v for v, s in ordered if s >= best_score - float(score_tol)]
    best_idx = max(range(len(ordered)), key=lambda i: ordered[i][1])
    if plateau_vals:
        mid = plateau_vals[len(plateau_vals) // 2]
        best_val = mid
    else:
        best_val = ordered[best_idx][0]

    return {
        "best_value": best_val,
        "best_score": round(best_score, 4),
        "plateau": [plateau_vals[0], plateau_vals[-1]] if plateau_vals else [best_val, best_val],
        "spread": spread,
    }
