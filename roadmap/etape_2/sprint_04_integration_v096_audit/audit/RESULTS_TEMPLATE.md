# Rapport Final d'Audit & Calibration — Sprint 4 (`sprint_04_integration_v096_audit`)

- **Date d'exécution :** `YYYY-MM-DD`
- **Commit audité :** `<sha>`
- **Dataset SHA-256 :** `<hash>`
- **Graines CRN :** `[101, 202, 303, 404, 505]`
- **Décision Gate Finale Étape 2 :** `[ ] GO PRODUCTION` / `[ ] NO-GO`

## 1. Synthèse des 5 Sondes Obligatoires

| # | Sonde | Métrique clé | Cible | Baseline RAG plat | Compilateur Étape 2 | Statut |
| :-: | :--- | :--- | :--- | :---: | :---: | :---: |
| **S1** | Polarité croisée | Précision / Séparation | $\ge 90\%$ / $\ge 0.60$ | `—` | `—` | `[ ] PASS` |
| **S2** | Plafond $K \le 3$ & entropie | Violations / Réduction var. | `0` / $\ge 25\%$ | `—` | `—` | `[ ] PASS` |
| **S3** | Delta $t_1 \to t_2$ | Précision / Rappel / $F_1$ | $\ge 85\%$ / $\ge 85\%$ / $\ge 0.85$ | `—` | `—` | `[ ] PASS` |
| **S4** | Isomorphisme inter-branches | FPR / Rappel | `< 15%` / $\ge 70\%$ | `—` | `—` | `[ ] PASS` |
| **S5** | Anti-hystérésis `Profil_Cognitif.md` | Pivot / Intégrité / Confidentialité | `100%` / `0` perte / `0` fuite | `—` | `—` | `[ ] PASS` |

## 2. Hyperparamètres Calibrés Retenus (OFAT + Grilles 2D)

| Hyperparamètre | Nominal | Plage OFAT | Valeur calibrée retenue | Plateau de stabilité |
| :--- | :---: | :---: | :---: | :---: |
| `kappa` | `3.0` | `[1.0, 6.0]` | `—` | `—` |
| `unfold_variance_threshold` | `0.25` | `[0.10, 0.45]` | `—` | `—` |
| `seam_margin_threshold` | `0.15` | `[0.05, 0.35]` | `—` | `—` |
| `satiety_impulse` | `0.30` | `[0.10, 0.60]` | `—` | `—` |
| `satiety_decay` | `0.80` | `[0.50, 0.95]` | `—` | `—` |
| `isomorphism_min_sim` | `0.72` | `[0.55, 0.90]` | `—` | `—` |
| `hot_dissonance_delta` | `0.35` | `[0.20, 0.65]` | `—` | `—` |

*Couples 2D retenus :*
- `kappa × seam_margin_threshold` : `(—, —)`
- `unfold_variance_threshold × satiety_impulse` : `(—, —)`
- `isomorphism_min_sim × hot_dissonance_delta` : `(—, —)`

## 3. Performances, Sécurité & Drapeaux de Triage
- Latence CPU compilateur 7 étages (p50 / p95) : `— ms` / `— ms` (`< 50 ms`)
- Latence API `/api/v2/compiler/frame` (p95) : `— ms` (`< 60 ms`)
- `VRAM_ALLOCATION_DETECTED` : `0`
- `VAULT_MUTATION_DETECTED` : `0`
- `K_BUDGET_EXCEEDED` : `0`
- `PRIVACY_TOPIC_LEAK` : `0`
- `TRUNCATED_SENTENCE` / `QUOTE_LEAK` / `UNCLOSED_THOUGHT` : `0` / `0` / `0`
- Contrat API ↔ `src/web_gui/app.js` & sécurité (`403`/`401`/CSP) : `[ ] PASS`
- `LATEST_HANDOFF.md` généré : `— Ko` (`<= 150 Ko`)

## 4. État des Tickets
- [ ] `S4_T01` — Branchement `socratic_engine.py` & `drive_compiler.py`
- [ ] `S4_T02` — Endpoints FastAPI & vues dans `src/web_gui/`
- [ ] `S4_T03` — Harnais d'audit/calibration & `LATEST_HANDOFF.md`

## 5. Décision & Suites
*À compléter lors de la revue finale de l'Étape 2.*
