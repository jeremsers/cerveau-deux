# Sprint 1 — Socle CPU (`0 Mo VRAM`), Contrats & Snapshots Taxonomiques (`tree_snapshots`)

*   **Dossier :** `roadmap/etape_2/sprint_01_socle_snapshots/`
*   **Référence Bible :** [00_BIBLE_ETAPE_2.md](../00_BIBLE_ETAPE_2.md) (§2.2, §3)
*   **Protocole d'audit :** [01_PROTOCOLE_AUDIT_CALIBRATION.md](../01_PROTOCOLE_AUDIT_CALIBRATION.md)
*   **Contrainte matérielle :** `0 Mo VRAM` strict sur l'ensemble du périmètre Sprint 1.

## Objectif du Sprint
Poser les fondations isolées de l'Étape 2 sans perturber la production `v0.9.6` :
1. Définir les contrats de données partagés (`CompiledCognitiveFrame`, axes bipolaires, hyperparamètres, snapshots) et le socle d'embeddings pur CPU (`bge-m3` CPU + mode mock déterministe).
2. Faire évoluer le schéma SQLite de `v14` vers **`v15`** de manière strictement additive et idempotente (`snapshot_runs`, `tree_snapshots`, `cognitive_axes`, `seams_log`, `knowledge_edges`).
3. Implémenter le générateur de snapshots taxonomiques ($t_1 \to t_2$) et le brancher en fin de cycle de `graph_defragmenter.py` / `taxonomy_consolidator.py` pour figer l'arbre d'actualisation en `< 2 s` CPU (`< 500 Ko` par snapshot).

## Tickets du Sprint (3)

| ID | Ticket | Dépendances | Statut |
| :--- | :--- | :--- | :---: |
| `S1_T01` | [Socle CPU (`0 Mo VRAM`) & contrats partagés](tickets/S1_T01_socle_cpu_contrats_partages.md) | — | `planned` |
| `S1_T02` | [Migration SQLite v15 (`tree_snapshots`, `cognitive_axes`, `seams_log`, `knowledge_edges`)](tickets/S1_T02_migration_sqlite_v15_tree_snapshots.md) | `S1_T01` | `planned` |
| `S1_T03` | [Générateur de snapshots taxonomiques ($t_1 \to t_2$) & hooks de capture](tickets/S1_T03_generateur_snapshots_taxonomiques.md) | `S1_T01`, `S1_T02` | `planned` |

## Porte d'Audit (Sprint Gate)
* Plan détaillé : [audit/AUDIT_PLAN.md](audit/AUDIT_PLAN.md)
* Gabarit de résultats : [audit/RESULTS_TEMPLATE.md](audit/RESULTS_TEMPLATE.md)
* Critères Go/No-Go clés : migration `v14 → v15` sans perte, snapshot complet `< 2 s` sur CPU et `< 500 Ko`, `0 Mo VRAM`, suite `pytest` existante + nouveaux tests 100 % verts sans modification de `Vault_Data/`.
