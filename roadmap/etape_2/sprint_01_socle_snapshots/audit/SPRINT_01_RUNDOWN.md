# Rundown d'Audit Automatisé — Sprint 01 (`sprint_01_socle_snapshots`)

- **Sprint :** Sprint 1 — Socle CPU (0 Mo VRAM), Contrats & Snapshots Taxonomiques
- **Date d'exécution (UTC) :** `2026-11-30T04:21:48+00:00`
- **Commit SHA :** `991b836`
- **Graines CRN :** `[101, 202, 303, 404, 505]`
- **Mode matériel :** `0 Mo VRAM` (`OLLAMA_BASE_URL=http://127.0.0.1:9`)
- **Verdict Gate Sprint 01 :** **`GO`**

## 1. Tableau des Critères Gate (Cible vs Mesuré)

| Vérification | Cible | Mesuré | Bloquant | Statut |
| :--- | :--- | :--- | :---: | :---: |
| Empreinte VRAM (`0 Mo VRAM`) | 0 Mo (`OLLAMA_BASE_URL=http://127.0.0.1:9`) | 0 Mo (CPU pur) | Oui | **PASS** |
| Intégrité `Vault_Data/` réel (avant/après) | 0 fichier modifié | 0 différence(s) | Oui | **PASS** |
| Frontières Monorepo (`scripts/check_boundaries.py`) | 0 violation | 0 violation | Oui | **PASS** |
| Analyse statique (`pyflakes` périmètre sprint) | 0 warning / 0 erreur | 0 warning | Oui | **PASS** |
| Suite `pytest` (sprint + non-régression) | 100% passed, 0 failed | 111 passed, 1 warning in 35.12s | Oui | **PASS** |
| Latence `create_snapshot` (500 docs / 50 branches, p95 CPU) | < 2000 ms | p50=28.1 ms / p95=58.9 ms (50 nœuds) | Oui | **PASS** |
| Taille SQLite d'un snapshot complet (50 branches) | < 500 Ko | 288.0 Ko (294912 octets) | Oui | **PASS** |
| Taille vecteur compressé `float32[1024]` | <= 4,5 Ko | 3.77 Ko (3863 octets) | Oui | **PASS** |
| Reproductibilité CRN des centroïdes (5 graines) | < 1e-6 | écart cosinus max = 2.38e-07 | Oui | **PASS** |

## 2. Drapeaux de Triage Mécanique

| Drapeau | Occurrences | Statut |
| :--- | :---: | :---: |
| `VRAM_ALLOCATION_DETECTED` | `0` | OK |
| `VAULT_MUTATION_DETECTED` | `0` | OK |
| `BOUNDARY_VIOLATIONS` | `0` | OK |
| `PYFLAKES_ISSUES` | `0` | OK |
| `MISSING_SPRINT_TESTS` | `0` | OK |

## 3. Statut des Tickets du Sprint

| Ticket | Statut | Titre |
| :--- | :---: | :--- |
| `S1_T01` | `done` | Préparation socle CPU (0 Mo VRAM) & contrats Pydantic partagés |
| `S1_T02` | `done` | Migration SQLite v15 : snapshot_runs, tree_snapshots, cognitive_axes, seams_log et knowledge_edges |
| `S1_T03` | `done` | Générateur de snapshots taxonomiques (t1 -> t2) et hooks de capture incrémentale |

## 4. Résumé Exécution `pytest`

- Résultat : `111 passed, 1 warning in 35.12s`
- Concaténation complète des tests et logs : `SPRINT_01_TESTS_CONCAT.md`
- Synthèse externe plafonnée (`<= 150 Ko`) : `LATEST_HANDOFF.md`
