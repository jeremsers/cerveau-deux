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
from apps.exocortex.compiler.stage4_seams import (
    evaluate_exocortex_seams,
    run_sprint2_calibration_and_latency,
    run_stages_1_to_5_pipeline,
)
from apps.exocortex.compiler.stage6_differential import (
    evaluate_exocortex_micro_parallax,
)

__all__ = [
    "DEFAULT_EXOCORTEX_AXES",
    "DEFAULT_POLARITY_DATASET_PATH",
    "WeightedBelief",
    "build_exocortex_stage1_projector",
    "evaluate_exocortex_micro_parallax",
    "evaluate_exocortex_seams",
    "evaluate_polarity_dataset",
    "evaluate_sonde_2_budget_k3",
    "load_polarity_pairs",
    "run_sprint2_calibration_and_latency",
    "run_stage2_stage3_budget_routing",
    "run_stages_1_to_5_pipeline",
    "simulate_satiety_rotation",
    "weight_exocortex_beliefs",
]
