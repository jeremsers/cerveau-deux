"""Noyau mathématique CPU du Compilateur de Contexte Topologique (0 Mo VRAM)."""

from packages.cognitive_core.bipolar_projection import (
    BipolarProjector,
    CrossPolarityReport,
    HierarchicalAxisScore,
    assert_axis_cross_polarity,
)

__all__ = [
    "BipolarProjector",
    "CrossPolarityReport",
    "HierarchicalAxisScore",
    "assert_axis_cross_polarity",
]
