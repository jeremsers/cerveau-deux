"""Couche mémoire hybride & géométrie sémantique CPU (0 Mo VRAM)."""

from packages.memory_topology.embedding_bridge import (
    BGE_M3_DIM,
    DeterministicMockBridge,
    EmbeddingBridge,
    OnnxBgeM3Bridge,
    l2_normalize,
)

__all__ = [
    "BGE_M3_DIM",
    "DeterministicMockBridge",
    "EmbeddingBridge",
    "OnnxBgeM3Bridge",
    "l2_normalize",
]
