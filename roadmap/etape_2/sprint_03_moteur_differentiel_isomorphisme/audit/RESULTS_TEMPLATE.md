# Rapport de Résultats d'Audit — Sprint 3 (`sprint_03_moteur_differentiel_isomorphisme`)

- **Date d'exécution :** `YYYY-MM-DD`
- **Commit audité :** `<sha>`
- **Dataset SHA-256 :** `<hash>`
- **Graines CRN :** `[101, 202, 303, 404, 505]`
- **Décision Gate Sprint 3 → Sprint 4 :** `[ ] GO` / `[ ] NO-GO`

## 1. Résultats des Sondes Actives

| Sonde | Métrique | Cible | Mesuré | Statut |
| :--- | :--- | :--- | :--- | :---: |
| **S1 — Polarité croisée (non-rég.)** | Précision / Séparation | $\ge 90\%$ / $\ge 0.60$ | `—` | `[ ] PASS` |
| **S2 — Plafond $K \le 3$ (non-rég.)** | Violations / Réduction var. | `0` / $\ge 25\%$ | `—` | `[ ] PASS` |
| **S3 — Delta $t_1 \to t_2$** | Précision / Rappel / $F_1$ | $\ge 85\%$ / $\ge 85\%$ / $\ge 0.85$ | `—` | `[ ] PASS` |
| **S4 — Isomorphisme** | FPR / Rappel | `< 15%` / $\ge 70\%$ | `—` | `[ ] PASS` |
| **Latence bout-en-bout (7 étages)** | p50 / p95 CPU | `< 50 ms` (p95) | `—` | `[ ] PASS` |

## 2. Calibration Différentielle (`isomorphism_min_sim`)
- Plage OFAT testée : `[0.55, 0.90]` (pas `0.05`)
- Plateau stable retenu : `—`
- Couple 2D `isomorphism_min_sim × hot_dissonance_delta` retenu : `(—, —)`

## 3. Drapeaux de Triage Mécanique
- `VRAM_ALLOCATION_DETECTED` : `0`
- `VAULT_MUTATION_DETECTED` : `0`
- `K_BUDGET_EXCEEDED` : `0`
- `PRIVACY_TOPIC_LEAK` : `0`
- `TRUNCATED_SENTENCE` : `0`
- `QUOTE_LEAK` : `0`
- `UNCLOSED_THOUGHT` (détection sur cas injectés) : `100%`
- Taille `LATEST_HANDOFF.md` : `— Ko` (`<= 150 Ko`)

## 4. État des Tickets
- [ ] `S3_T01` — Micro-parallaxe de session
- [ ] `S3_T02` — Macro-parallaxe sur `tree_snapshots`
- [ ] `S3_T03` — Transfert par isomorphisme inter-branches
- [ ] `S3_T04` — Projecteur de transmission & grammaires GBNF

## 5. Observations & Actions Correctives (si NO-GO)
*À compléter lors de l'exécution de l'audit.*
