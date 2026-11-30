# Rundown d'Audit Automatisé — Sprint 02 (`sprint_02_compression_recursive_k3`)

- **Sprint :** Sprint 2 — Compression Récursive d'Axes, Budget K <= 3, Satiété & Coutures
- **Date d'exécution (UTC) :** `2026-11-30T04:44:58+00:00`
- **Commit SHA :** `7b72b55`
- **Graines CRN :** `[101, 202, 303, 404, 505]`
- **Mode matériel :** `0 Mo VRAM` (`OLLAMA_BASE_URL=http://127.0.0.1:9`)
- **Verdict Gate Sprint 02 :** **`GO`**

## 1. Tableau des Critères Gate (Cible vs Mesuré)

| Vérification | Cible | Mesuré | Bloquant | Statut |
| :--- | :--- | :--- | :---: | :---: |
| Empreinte VRAM (`0 Mo VRAM`) | 0 Mo (`OLLAMA_BASE_URL=http://127.0.0.1:9`) | 0 Mo (CPU pur) | Oui | **PASS** |
| Intégrité `Vault_Data/` réel (avant/après) | 0 fichier modifié | 0 différence(s) | Oui | **PASS** |
| Frontières Monorepo (`scripts/check_boundaries.py`) | 0 violation | 0 violation | Oui | **PASS** |
| Analyse statique (`pyflakes` périmètre sprint) | 0 warning / 0 erreur | 0 warning | Oui | **PASS** |
| Suite `pytest` (sprint + non-régression) | 100% passed, 0 failed | 44 passed in 6.97s | Oui | **PASS** |
| Sonde 1 — Polarité croisée (45 paires × 5 CRN) | >= 90% / sép >= 0.60 | min acc=100.0% / min sép=2.00 (fuites=0) | Oui | **PASS** |
| Sonde 2 — Plafond K <= 3, entropie & satiété (5 CRN) | 0 viol. / -25% var / rot. T2-T4 | viol=0 / réd.var=94.1% / émergence=T3 | Oui | **PASS** |
| Détection `hot_dissonance` (oppositions franches) | Rappel >= 90% | rappel=100.0% | Oui | **PASS** |
| Latence CPU Étages 1–5 (200 compilations, p95) | < 35 ms (p95) | p50=0.42 ms / p95=0.57 ms | Oui | **PASS** |
| Calibration OFAT (6 params) & Grille 2D `kappa × seam` | Plateau non plat & Pareto >= 0.85 | non_plat=True / opt=(kappa=2.5, seam=0.15, F1=1.00, Pareto=1.00) | Oui | **PASS** |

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
| `S2_T01` | `done` | Projection bipolaire hiérarchique (bge-m3 CPU) et validation de polarité croisée |
| `S2_T02` | `done` | Méta-axes (mu, sigma²), résolution située I_eff et dépliage conditionnel sous K <= 3 |
| `S2_T03` | `done` | Mécanique de satiété, pondération contextuelle des croyances et sous-espace actif S(T) |
| `S2_T04` | `done` | Intégrale duale J_total, dissonance à chaud et portes de décision / zones de couture |

## 4. Résumé Exécution `pytest`

- Résultat : `44 passed in 6.97s`
- Concaténation complète des tests et logs : `SPRINT_02_TESTS_CONCAT.md`
- Synthèse externe plafonnée (`<= 150 Ko`) : `LATEST_HANDOFF.md`
