# Plan d'Audit — Sprint 1 (`sprint_01_socle_snapshots`)

**Gate de sortie :** passage vers `sprint_02_compression_recursive_k3`  
**Référence protocole :** [01_PROTOCOLE_AUDIT_CALIBRATION.md](../../01_PROTOCOLE_AUDIT_CALIBRATION.md)

## 1. Périmètre Audité
- `S1_T01` : Contrats Pydantic v2 (`packages/schemas`), `EmbeddingBridge` CPU (`0 Mo VRAM`), `scripts/check_boundaries.py`.
- `S1_T02` : Migration SQLite `v14 → v15` (`snapshot_runs`, `tree_snapshots`, `cognitive_axes`, `seams_log`, `knowledge_edges`).
- `S1_T03` : `SnapshotManager` ($t_1 \to t_2$), compression vectorielle, hooks `graph_defragmenter.py` / `taxonomy_consolidator.py`.

## 2. Vérifications Automatisées (`0 Mo VRAM`)
1. **Non-régression globale :** exécution de `python -m pytest tests` (vérifier 0 régression et 0 modification de `Vault_Data/`).
2. **Frontières Monorepo :** `python scripts/check_boundaries.py` → `0` violation.
3. **Migration & Intégrité :** rejeu `v13 → v15` et `v14 → v15` sur copies temporaires + vérification d'idempotence.
4. **Benchmark Snapshot CPU :** génération de 5 snapshots consécutifs (graines CRN `[101..105]`) sur corpus synthétique (500 documents, 16 macro-topics, 34 sub-topics).
5. **Contrôle VRAM :** vérification qu'aucun appel Ollama/GPU n'est effectué (`OLLAMA_BASE_URL=http://127.0.0.1:9`).

## 3. Critères Go / No-Go

| Critère | Seuil Gate PASS | Bloquant ? |
| :--- | :--- | :---: |
| Allocation VRAM | `0 Mo` (`VRAM_ALLOCATION_DETECTED = 0`) | Oui |
| Modification `Vault_Data/` réel | `0` fichier modifié (`VAULT_MUTATION_DETECTED = 0`) | Oui |
| Violations frontières Monorepo | `0` | Oui |
| Migration `v14 → v15` sans perte | `100%` lignes préservées, idempotence OK | Oui |
| Latence `create_snapshot` (500 docs) | `< 2,0 s` (p95 CPU) | Oui |
| Taille stockage d'un snapshot | `< 500 Ko` dans SQLite | Oui |
| Reproductibilité CRN des centroïdes | Écart cosinus `< 1e-6` | Oui |
| Export `LATEST_HANDOFF.md` Sprint 1 | Présent et `<= 150 Ko` | Oui |
