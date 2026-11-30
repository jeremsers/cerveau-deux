"""Compilateur de Contexte Topologique Exocortex (Étages 1 à 7, 0 Mo VRAM)."""

from apps.exocortex.compiler.stage1_projection import (
    DEFAULT_EXOCORTEX_AXES,
    DEFAULT_POLARITY_DATASET_PATH,
    build_exocortex_stage1_projector,
    evaluate_polarity_dataset,
    load_polarity_pairs,
)
from apps.exocortex.compiler.stage2_weighting import (
    WeightedBelief,
    simulate_satiety_rotation,
    weight_exocortex_beliefs,
)
from apps.exocortex.compiler.stage3_budget import (
    evaluate_sonde_2_budget_k3,
    run_stage2_stage3_budget_routing,
)

__all__ = [
    "DEFAULT_EXOCORTEX_AXES",
    "DEFAULT_POLARITY_DATASET_PATH",
    "WeightedBelief",
    "build_exocortex_stage1_projector",
    "evaluate_polarity_dataset",
    "evaluate_sonde_2_budget_k3",
    "load_polarity_pairs",
    "run_stage2_stage3_budget_routing",
    "simulate_satiety_rotation",
    "weight_exocortex_beliefs",
]
