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
    RegimeAllocation,
    SatietyState,
    aggregate_meta_axes,
    compute_situated_resolution,
    compute_unfolding_variance_reduction,
    select_active_subspace,
    select_and_unfold_axes,
    update_satiety_state,
    weight_beliefs_contextual,
)

__all__ = [
    "BipolarProjector",
    "CognitiveLoadSignals",
    "CrossPolarityReport",
    "HierarchicalAxisScore",
    "REGIME_K2_THRESHOLD",
    "REGIME_K3_THRESHOLD",
    "RegimeAllocation",
    "SatietyState",
    "aggregate_meta_axes",
    "assert_axis_cross_polarity",
    "compute_situated_resolution",
    "compute_unfolding_variance_reduction",
    "select_active_subspace",
    "select_and_unfold_axes",
    "update_satiety_state",
    "weight_beliefs_contextual",
]
