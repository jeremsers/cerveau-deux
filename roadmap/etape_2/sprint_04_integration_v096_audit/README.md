# Sprint 4 — Intégration `cerveau-deux v0.9.6`, Command Center FastAPI & Harnais d'Audit/Calibration

*   **Dossier :** `roadmap/etape_2/sprint_04_integration_v096_audit/`
*   **Référence Bible :** [00_BIBLE_ETAPE_2.md](../00_BIBLE_ETAPE_2.md) (§2.4, §3)
*   **Protocole d'audit :** [01_PROTOCOLE_AUDIT_CALIBRATION.md](../01_PROTOCOLE_AUDIT_CALIBRATION.md)
*   **Contrainte matérielle :** `0 Mo VRAM` sur tous les chemins de compilation, API lecture, export Drive et campagnes d'audit.

## Objectif du Sprint
Brancher le Compilateur de Contexte Topologique et le Moteur Différentiel sur l'écosystème opérationnel `v0.9.6`, puis exécuter la calibration complète et produire le `LATEST_HANDOFF.md` final de l'Étape 2 :
1. Brancher **`socratic_engine.py`** (`challenge_idea` v2 sur coutures & delta $t_1 \to t_2$) et **`drive_compiler.py`** (injection du bloc court `[Dérives & Coutures Actives (Top-3)]` dans `Profil_Cognitif.md` / `00_CORE` pour supprimer l'hystérésis sans toucher aux sections manuelles).
2. Exposer les endpoints FastAPI `/api/v2/compiler/*` et intégrer les **3 vues dédiées** dans `src/web_gui/` (Radar méta-axes $K \le 3$, Timeline $\Delta P_{t_1 \to t_2}$, Ponts d'isomorphisme) en actant la dépréciation définitive de `ui_streamlit/`.
3. Livrer et exécuter le **harnais d'audit et de calibration complet** (`packages/audit_harness` : CRN, OFAT sur les 7 hyperparamètres, grilles 2D, 5 sondes obligatoires et export `LATEST_HANDOFF.md <= 150 Ko`).

## Tickets du Sprint (3)

| ID | Ticket | Dépendances | Statut |
| :--- | :--- | :--- | :---: |
| `S4_T01` | [Branchement `socratic_engine.py` & `drive_compiler.py` (bloc dynamique anti-hystérésis)](tickets/S4_T01_branchement_socratic_engine_drive_compiler.md) | `S3_T02`, `S3_T03`, `S3_T04` | `planned` |
| `S4_T02` | [Endpoints FastAPI (`/api/v2/compiler/*`) & vues des coutures dans `src/web_gui/`](tickets/S4_T02_endpoints_fastapi_vue_coutures_web_gui.md) | `S3_T04`, `S4_T01` | `planned` |
| `S4_T03` | [Harnais d'audit & calibration (CRN, OFAT, grille 2D, 5 sondes, `LATEST_HANDOFF.md <= 150 Ko`)](tickets/S4_T03_harnais_audit_calibration_handoff.md) | `S4_T01`, `S4_T02` | `planned` |

## Porte d'Audit Finale Étape 2 (Sprint Gate)
* Plan détaillé : [audit/AUDIT_PLAN.md](audit/AUDIT_PLAN.md)
* Gabarit de résultats : [audit/RESULTS_TEMPLATE.md](audit/RESULTS_TEMPLATE.md)
* Critères Go/No-Go clés : **5/5 sondes obligatoires PASS** (incluant Sonde 5 anti-hystérésis), OFAT 7 hyperparamètres + grilles 2D complets, `0` fuite de confidentialité (`DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS`), `LATEST_HANDOFF.md <= 150 Ko`, `0 Mo VRAM`, 100 % des tests de contrat API ↔ `app.js` verts.
