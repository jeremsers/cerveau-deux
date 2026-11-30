---
ticket_id: "S1_T02"
sprint: "sprint_01_socle_snapshots"
epic: "Persistance Temporelle SQLite"
title: "Migration SQLite v15 : snapshot_runs, tree_snapshots, cognitive_axes, seams_log et knowledge_edges"
status: "planned"
priority: "P0"
complexity: "M"
depends_on:
  - "S1_T01"
target_modules:
  - "src/database/db_manager.py"
  - "packages/memory_topology/sqlite_graph.py"
vram_budget: "0 Mo VRAM"
---

# S1_T02 — Migration SQLite v15 (`tree_snapshots` & tables topologiques)

## 1. Objectif
Étendre le schéma versionné SQLite WAL (`PRAGMA user_version`) de la version `v14` (`cerveau-deux v0.9.6`) vers la version **`v15`** afin de persister les snapshots d'actualisation de l'arbre taxonomique (`snapshot_runs`, `tree_snapshots`), la hiérarchie d'axes bipolaires (`cognitive_axes`), le journal des coutures (`seams_log`) et le graphe d'adjacence typé (`knowledge_edges`).

## 2. Contrats & Signatures

### 2.1 Tables ajoutées en Migration v15
- `snapshot_runs(snapshot_id PK, created_at, trigger_type, total_beliefs, notes)`
- `tree_snapshots(id PK, snapshot_id FK, node_level, node_path, centroid_bge_m3 BLOB, polarity_map JSON, belief_count, entity_count, cohesion_score, UNIQUE(snapshot_id, node_path))`
- `cognitive_axes(axis_id PK, parent_axis_id FK, short_label, label_pole_neg, label_pole_pos, anchor_neg_vec BLOB, anchor_pos_vec BLOB, linked_node, is_active)`
- `seams_log(seam_id PK, detected_at, seam_type, source_branch, target_branch, axis_id FK, delta_theta, evidence_ids JSON, status)`
- `knowledge_edges(id PK, source_id, target_id, edge_type, weight, created_at, UNIQUE(source_id, target_id, edge_type))`
- Index de performance sur `(tree_snapshots.node_path, tree_snapshots.snapshot_id)`, `(seams_log.status, seams_log.detected_at)`, `(knowledge_edges.source_id, knowledge_edges.edge_type)`.

### 2.2 Méthodes d'accès (`packages/memory_topology/sqlite_graph.py` / `DBManager`)
```python
def apply_migration_v15(conn: sqlite3.Connection) -> None: ...
def pack_vector_f32(vec: np.ndarray) -> bytes: ...        # zlib(float32[1024])
def unpack_vector_f32(blob: bytes) -> np.ndarray: ...     # shape (1024,), float32
def upsert_knowledge_edge(self, source_id: str, target_id: str, edge_type: EdgeType, weight: float = 1.0) -> None: ...
def get_typed_neighbors(self, seed_ids: Sequence[str], max_hops: int = 2, edge_types: Optional[Sequence[str]] = None) -> List[Dict[str, Any]]: ...
def insert_seam_event(self, seam: SeamEventRecord) -> str: ...
```

## 3. Invariants Stricts
- **`0 Mo VRAM` :** migration et sérialisation vectorielle pur CPU (`numpy` + `zlib` + `sqlite3`).
- **Aucune perte de données :** migration strictement additive ; les 24 tables existantes de `v14` (ainsi que leurs données et contraintes) restent intactes ; idempotence garantie si rejouée sur une base déjà en `v15`.
- **Confidentialité :** les opérations de lecture/export filtrées excluent les branches appartenant à `DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS` sur demande.
- **Herméticité tests :** tous les tests de migration tournent sur des bases SQLite temporaires créées à la volée (copies synthétiques `v13` et `v14`), jamais sur `Vault_Data/_System_Buffer/telemetry.db`.

## 4. Critères d'Acceptation
- [ ] Une base neuve s'initialise directement en `PRAGMA user_version = 15` avec les 29 tables.
- [ ] Une base synthétique `v13` et une base `v14` migrent sans erreur vers `v15` en préservant 100 % des lignes préexistantes.
- [ ] `pack_vector_f32` / `unpack_vector_f32` garantit une erreur de reconstruction `< 1e-6` et une taille compressée `<= 4,5 Ko` par vecteur `1024-float32`.
- [ ] `get_typed_neighbors` supporte 1 et 2 sauts sur arêtes typées (`contredit`, `depend_de`, `prolonge`, `bloque`) avec protection anti-cycles.
- [ ] Les contraintes `CHECK` / `UNIQUE` / `FOREIGN KEY` rejettent les `trigger_type`, `seam_type` et `edge_type` invalides.

## 5. Critères de Sortie pour l'Audit
- Mesure de la taille réelle d'une ligne `tree_snapshots` (objectif `< 500 Ko` pour 100 nœuds complets).
- Vérification de l'absence de régression sur les tests `test_v051` à `test_v096` liés au schéma SQLite.
