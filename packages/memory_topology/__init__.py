"""Couche mémoire hybride & géométrie sémantique CPU (0 Mo VRAM)."""

from packages.memory_topology.embedding_bridge import (
    BGE_M3_DIM,
    DeterministicMockBridge,
    EmbeddingBridge,
    OnnxBgeM3Bridge,
    l2_normalize,
)
from packages.memory_topology.sqlite_graph import (
    MAX_PACKED_VECTOR_BYTES,
    SCHEMA_VERSION_V15,
    V15_TABLES,
    SQLiteTopologyGraph,
    apply_migration_v15,
    get_cognitive_axes_conn,
    get_typed_neighbors_conn,
    insert_seam_event_conn,
    list_seams_conn,
    pack_vector_f32,
    unpack_vector_f32,
    upsert_cognitive_axis_conn,
    upsert_knowledge_edge_conn,
)

__all__ = [
    "BGE_M3_DIM",
    "DeterministicMockBridge",
    "EmbeddingBridge",
    "MAX_PACKED_VECTOR_BYTES",
    "OnnxBgeM3Bridge",
    "SCHEMA_VERSION_V15",
    "SQLiteTopologyGraph",
    "V15_TABLES",
    "apply_migration_v15",
    "get_cognitive_axes_conn",
    "get_typed_neighbors_conn",
    "insert_seam_event_conn",
    "l2_normalize",
    "list_seams_conn",
    "pack_vector_f32",
    "unpack_vector_f32",
    "upsert_cognitive_axis_conn",
    "upsert_knowledge_edge_conn",
]
