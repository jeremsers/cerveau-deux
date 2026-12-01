# Rapport Final d'Audit & Calibration — Sprint 4 (`sprint_04_integration_v096_audit`)

- **Date d'exécution :** `2026-12-01` (`2026-12-01T03:08:35+00:00`)
- **Commit audité :** `6deca06` (base `S4_T02` + livrables `S4_T03` avant commit de clôture Sprint 4)
- **Dataset SHA-256 :** `2536a16bf391205a`
- **Graines CRN :** `[101, 202, 303, 404, 505]`
- **Décision Gate Finale Étape 2 :** `[x] GO PRODUCTION` / `[ ] NO-GO`

## 1. Synthèse des 5 Sondes Obligatoires

| # | Sonde | Métrique clé | Cible | Baseline RAG plat | Compilateur Étape 2 | Statut |
| :-: | :--- | :--- | :--- | :---: | :---: | :---: |
| **S1** | Polarité croisée | Précision / Séparation | $\ge 90\%$ / $\ge 0.60$ | Lissage neutre ($\approx 0$) | `100.0%` / `2.00` (score `0.9100`) | `[x] PASS` |
| **S2** | Plafond $K \le 3$ & entropie | Violations / Réduction var. | `0` / $\ge 25\%$ | Effet tunnel (Top-K fixe) | `0` / `94.12%` (score `0.9760`) | `[x] PASS` |
| **S3** | Delta $t_1 \to t_2$ | Précision / Rappel / $F_1$ | $\ge 85\%$ / $\ge 85\%$ / $\ge 0.85$ | Hystérésis (pas de delta) | `100.0%` / `100.0%` / `1.00` (`p95 = 2.68 ms`) | `[x] PASS` |
| **S4** | Isomorphisme inter-branches | FPR / Rappel | `< 15%` / $\ge 70\%$ | Piège lexical (FPR élevé) | `0.0%` / `100.0%` (preuves `100%`, `p95 = 0.28 ms`) | `[x] PASS` |
| **S5** | Anti-hystérésis `Profil_Cognitif.md` | Pivot / Intégrité / Confidentialité | `100%` / `0` perte / `0` fuite | Statique / manuel | `100%` / `0` perte / `0` fuite (idempotent) | `[x] PASS` |

## 2. Hyperparamètres Calibrés Retenus (OFAT + Grilles 2D)

| Hyperparamètre | Nominal | Plage OFAT | Valeur calibrée retenue | Plateau de stabilité |
| :--- | :---: | :---: | :---: | :---: |
| `kappa` | `3.0` | `[1.0, 6.0]` | `2.5` | `[1.8, 2.5]` (amplitude `0.2450`) |
| `unfold_variance_threshold` | `0.25` | `[0.10, 0.45]` | `0.22` | `[0.16, 0.25]` (amplitude `0.1400`) |
| `seam_margin_threshold` | `0.15` | `[0.05, 0.35]` | `0.30` | `[0.20, 0.35]` (amplitude `0.4500`) |
| `satiety_impulse` | `0.30` | `[0.10, 0.60]` | `0.50` | `[0.30, 0.60]` (amplitude `0.2250`) |
| `satiety_decay` | `0.80` | `[0.50, 0.95]` | `0.80` | `[0.65, 0.95]` (amplitude `0.1350`) |
| `isomorphism_min_sim` | `0.72` | `[0.55, 0.90]` | `0.72` | `[0.72, 0.72]` (amplitude `0.5500`) |
| `hot_dissonance_delta` | `0.35` | `[0.20, 0.65]` | `0.55` | `[0.45, 0.65]` (amplitude `0.1125`) |

*Couples 2D retenus (Pareto = `1.0000` sur les 3 grilles) :*
- `kappa × seam_margin_threshold` : `(3.0, 0.25)` (`12` cellules)
- `unfold_variance_threshold × satiety_impulse` : `(0.25, 0.50)` (`9` cellules)
- `isomorphism_min_sim × hot_dissonance_delta` : `(0.72, 0.45)` (`9` cellules)

## 3. Performances, Sécurité & Drapeaux de Triage
- Latence CPU compilateur 7 étages (p50 / p95) : `0.97 ms` / `1.74 ms` (`< 50 ms`)
- Latence API `/api/v2/compiler/frame` (p50 / p95) : `7.30 ms` / `11.87 ms` (`< 60 ms`)
- Reproductibilité CRN (max delta sur 5 graines) : `0.00e+00` (`<= 1e-6`)
- `VRAM_ALLOCATION_DETECTED` : `0` (`0 Mo VRAM`, `OLLAMA_BASE_URL=http://127.0.0.1:9`)
- `VAULT_MUTATION_DETECTED` : `0` (`12 048` fichiers `Vault_Data/` contrôlés avant/après)
- `K_BUDGET_EXCEEDED` : `0`
- `PRIVACY_TOPIC_LEAK` : `0`
- `TRUNCATED_SENTENCE` / `QUOTE_LEAK` / `UNCLOSED_THOUGHT` : `0` / `0` / `0`
- Contrat API ↔ `src/web_gui/app.js` & sécurité (`403`/`401`/CSP/`0 XSS`) : `[x] PASS`
- `LATEST_HANDOFF.md` généré : `5.05 Ko` (`5 171 o`, strictement `<= 150 Ko`)
- Non-régression globale (`python -m pytest tests`) : `465 passed, 1 skipped, 0 failed` (`0` violation frontières, `0` warning `pyflakes`)

## 4. État des Tickets
- [x] `S4_T01` — Branchement `socratic_engine.py` & `drive_compiler.py`
- [x] `S4_T02` — Endpoints FastAPI & vues dans `src/web_gui/`
- [x] `S4_T03` — Harnais d'audit/calibration & `LATEST_HANDOFF.md`

## 5. Décision & Suites
- **Verdict :** **`GO PRODUCTION`** — L'intégralité des 4 sprints (`S1_T01` → `S4_T03`), des 5 sondes obligatoires sous CRN, des 7 courbes OFAT, des 3 grilles 2D, des 5 duels qualitatifs appariés (5/5 `compiler_etape_2`), des garde-fous GBNF/confidentialité et de la suite complète `pytest tests` (`465 passed, 0 failed`) est validée à `0 Mo VRAM` et sans aucune mutation sur `Vault_Data/`.
- **Suites :** Validation utilisateur et commit/push de clôture du Sprint 4 / Étape 2.
