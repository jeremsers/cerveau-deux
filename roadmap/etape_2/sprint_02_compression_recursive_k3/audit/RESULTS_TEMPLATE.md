# Rapport de Résultats d'Audit — Sprint 2 (`sprint_02_compression_recursive_k3`)

- **Date d'exécution :** `YYYY-MM-DD`
- **Commit audité :** `<sha>`
- **Dataset SHA-256 :** `<hash>`
- **Graines CRN :** `[101, 202, 303, 404, 505]`
- **Décision Gate Sprint 2 → Sprint 3 :** `[ ] GO` / `[ ] NO-GO`

## 1. Résultats des Sondes Actives

| Sonde | Métrique | Cible | Mesuré | Statut |
| :--- | :--- | :--- | :--- | :---: |
| **S1 — Polarité croisée** | Précision signe / Séparation moyenne | $\ge 90\%$ / $\ge 0.60$ | `—` | `[ ] PASS` |
| **S2 — Budget $K \le 3$** | Violations `K_BUDGET_EXCEEDED` | `0` | `—` | `[ ] PASS` |
| **S2 — Entropie / variance** | Réduction variance post-dépliage | $\ge 25\%$ | `—` | `[ ] PASS` |
| **Dissonance à chaud** | Rappel sur contradictions franches | $\ge 90\%$ | `—` | `[ ] PASS` |
| **Latence CPU (Étages 1–5)** | p50 / p95 | `< 35 ms` (p95) | `—` | `[ ] PASS` |

## 2. Synthèse OFAT & Grille 2D Préliminaire

| Hyperparamètre | Valeur nominale | Plage testée | Plateau stable retenu |
| :--- | :---: | :---: | :---: |
| `kappa` | `3.0` | `[1.0, 6.0]` | `—` |
| `unfold_variance_threshold` | `0.25` | `[0.10, 0.45]` | `—` |
| `seam_margin_threshold` | `0.15` | `[0.05, 0.35]` | `—` |
| `satiety_impulse` | `0.30` | `[0.10, 0.60]` | `—` |
| `satiety_decay` | `0.80` | `[0.50, 0.95]` | `—` |
| `hot_dissonance_delta` | `0.35` | `[0.20, 0.65]` | `—` |

*Couple 2D `kappa × seam_margin_threshold` retenu :* `(—, —)`

## 3. Invariants & Drapeaux de Triage
- `VRAM_ALLOCATION_DETECTED` : `0`
- `VAULT_MUTATION_DETECTED` : `0`
- `K_BUDGET_EXCEEDED` : `0`
- `PRIVACY_TOPIC_LEAK` : `0`
- Taille `LATEST_HANDOFF.md` : `— Ko` (`<= 150 Ko`)

## 4. État des Tickets
- [ ] `S2_T01` — Projection bipolaire hiérarchique
- [ ] `S2_T02` — Méta-axes, $I_{\text{eff}}$ & dépliage $K \le 3$
- [ ] `S2_T03` — Satiété & sous-espace actif $S(T)$
- [ ] `S2_T04` — Intégrale duale, dissonance & coutures

## 5. Observations & Actions Correctives (si NO-GO)
*À compléter lors de l'exécution de l'audit.*
