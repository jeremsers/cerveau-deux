"""Noyau mathématique CPU du Compilateur de Contexte Topologique (0 Mo VRAM)."""

from packages.cognitive_core.bipolar_projection import (
    BipolarProjector,
    CrossPolarityReport,
    HierarchicalAxisScore,
    assert_axis_cross_polarity,
)
from packages.cognitive_core.pipeline_stages import (
    REGIME_K2_THRESHOLD,
    REGIME_K3_THRESHOLD,
    CognitiveLoadSignals,
    DualIntegralResult,
    MicroParallaxResult,
    RegimeAllocation,
    SatietyState,
    aggregate_meta_axes,
    compute_micro_parallax,
    compute_situated_resolution,
    compute_unfolding_variance_reduction,
    evaluate_dual_integral_and_gate,
    select_active_subspace,
    select_and_unfold_axes,
    update_satiety_state,
    weight_beliefs_contextual,
)

from packages.cognitive_core.transmission import (
    ContextTransmissionProjector,
    TransmissionRenderOptions,
)

__all__ = [
    "BipolarProjector",
    "CognitiveLoadSignals",
    "ContextTransmissionProjector",
    "CrossPolarityReport",
    "DualIntegralResult",
    "HierarchicalAxisScore",
    "MicroParallaxResult",
    "REGIME_K2_THRESHOLD",
    "REGIME_K3_THRESHOLD",
    "RegimeAllocation",
    "SatietyState",
    "TransmissionRenderOptions",
    "aggregate_meta_axes",
    "assert_axis_cross_polarity",
    "compute_micro_parallax",
    "compute_situated_resolution",
    "compute_unfolding_variance_reduction",
    "evaluate_dual_integral_and_gate",
    "select_active_subspace",
    "select_and_unfold_axes",
    "update_satiety_state",
    "weight_beliefs_contextual",
]
