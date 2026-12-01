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
from apps.exocortex.compiler.stage5_payload import (
    CoherenceAuditFindingSchema,
    ExocortexContextCompiler,
    KanbanTaskExtractionSchema,
    NoteClassificationSchema,
    compile_exocortex_context,
    evaluate_sprint3_transmission_and_latency,
)
from apps.exocortex.compiler.stage6_differential import (
    DEFAULT_TEMPORAL_PIVOTS_DATASET_PATH,
    BranchMacroDelta,
    IsomorphismAlert,
    MacroParallaxReport,
    benchmark_macro_parallax_50_branches,
    compute_branch_macro_delta,
    compute_macro_parallax,
    detect_cross_branch_isomorphisms,
    evaluate_exocortex_micro_parallax,
    evaluate_sonde_3_macro_parallax,
    evaluate_sonde_4_isomorphism,
    load_temporal_pivots_dataset,
    run_sprint3_isomorphism_calibration,
)

__all__ = [
    "BranchMacroDelta",
    "CoherenceAuditFindingSchema",
    "DEFAULT_EXOCORTEX_AXES",
    "DEFAULT_POLARITY_DATASET_PATH",
    "DEFAULT_TEMPORAL_PIVOTS_DATASET_PATH",
    "ExocortexContextCompiler",
    "IsomorphismAlert",
    "KanbanTaskExtractionSchema",
    "MacroParallaxReport",
    "NoteClassificationSchema",
    "WeightedBelief",
    "benchmark_macro_parallax_50_branches",
    "build_exocortex_stage1_projector",
    "compile_exocortex_context",
    "compute_branch_macro_delta",
    "compute_macro_parallax",
    "detect_cross_branch_isomorphisms",
    "evaluate_exocortex_micro_parallax",
    "evaluate_exocortex_seams",
    "evaluate_polarity_dataset",
    "evaluate_sonde_2_budget_k3",
    "evaluate_sonde_3_macro_parallax",
    "evaluate_sonde_4_isomorphism",
    "evaluate_sprint3_transmission_and_latency",
    "load_polarity_pairs",
    "load_temporal_pivots_dataset",
    "run_sprint2_calibration_and_latency",
    "run_sprint3_isomorphism_calibration",
    "run_stage2_stage3_budget_routing",
    "run_stages_1_to_5_pipeline",
    "simulate_satiety_rotation",
    "weight_exocortex_beliefs",
]
