# Plan d'Audit Final — Sprint 4 (`sprint_04_integration_v096_audit`)

**Gate de sortie :** validation finale Étape 2 & mise en production  
**Référence protocole :** [01_PROTOCOLE_AUDIT_CALIBRATION.md](../../01_PROTOCOLE_AUDIT_CALIBRATION.md)

## 1. Périmètre Audité
- `S4_T01` : Branchement `socratic_engine.py` (`challenge_idea` v2) & `drive_compiler.py` (`[Dérives & Coutures Actives (Top-3)]` dans `Profil_Cognitif.md` / `00_CORE`) + filtrage MCP.
- `S4_T02` : Endpoints FastAPI `/api/v2/compiler/*` et 3 nouvelles vues dans `src/web_gui/` (sécurité, CSP, contrat API ↔ `app.js`).
- `S4_T03` : Harnais complet `packages/audit_harness` (CRN, OFAT 7 hyperparamètres, grilles 2D, 5 sondes obligatoires, `LATEST_HANDOFF.md <= 150 Ko`).

## 2. Campagne Finale de Calibration & Non-Régression (`0 Mo VRAM`)
1. **Suite complète `python -m pytest tests`** (non-régression intégrale Étape 1 + Étape 2, instantané `Vault_Data/` identique avant/après).
2. **Vérification frontières :** `python scripts/check_boundaries.py` (`0` violation).
3. **Exécution des 5 Sondes Obligatoires (CRN `[101..105]`) :**
   - `S1` Polarité croisée
   - `S2` Stabilité $K \le 3$ & réduction d'entropie résiduelle
   - `S3` Précision / rappel du delta $t_1 \to t_2$
   - `S4` Taux de faux positifs d'isomorphisme
   - `S5` Effet anti-hystérésis sur `Profil_Cognitif.md` (préservation sections manuelles + filtrage `DRIVE_EXCLUDED_TOPICS`)
4. **Balayage OFAT complet (7 hyperparamètres)** + **Grilles 2D** (`kappa × seam_margin_threshold`, `unfold_variance_threshold × satiety_impulse`, `isomorphism_min_sim × hot_dissonance_delta`).
5. **Génération de `LATEST_HANDOFF.md`** (`<= 150 Ko`) incluant 5 duels qualitatifs appariés (RAG plat `v0.9.6` vs Compilateur Topologique Étape 2).

## 3. Critères Go / No-Go Final Étape 2

| Critère | Seuil Gate PASS | Bloquant ? |
| :--- | :--- | :---: |
| **Sonde 1** — Polarité croisée | Précision $\ge 90\%$, séparation $\ge 0.60$ | Oui |
| **Sonde 2** — Plafond $K \le 3$ & entropie | `0` violation, réduction variance $\ge 25\%$ | Oui |
| **Sonde 3** — Delta $t_1 \to t_2$ | Précision $\ge 85\%$, Rappel $\ge 85\%$ ($F_1 \ge 0.85$) | Oui |
| **Sonde 4** — Isomorphisme | FPR `< 15%`, Rappel $\ge 70\%$ | Oui |
| **Sonde 5** — Anti-hystérésis `Profil_Cognitif.md` | `100%` pivot reflété, `0` perte manuelle, `0` fuite privée | Oui |
| Sécurité API `/api/v2/compiler/*` & `app.js` | `403` cross-site, `401` sans jeton, `0` XSS | Oui |
| Latence CPU compilateur / API (p95) | `< 50 ms` compilateur / `< 60 ms` API | Oui |
| Empreinte VRAM & intégrité `Vault_Data/` | `0 Mo VRAM`, `0` mutation coffre | Oui |
| Artefact `LATEST_HANDOFF.md` | Présent, intègre, taille `<= 150 Ko` | Oui |
