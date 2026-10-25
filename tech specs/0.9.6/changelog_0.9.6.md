---
task_id: "EXO-038"
project_id: "exocortex"
component_tag: "operations"
title: "v0.9.6 — Audit v0.9.2, lot 4 : exploitation et documentation"
status: "done"
---
# EXO-038 — v0.9.6 — Audit v0.9.2, lot 4 : exploitation et documentation

## 1. CHANGELOG & SPÉCIFICATIONS TECHNIQUES

### 1.1 Objectif du Patch
Dernier lot de l'audit du 25/10/2026. La consolidation nocturne, dont dépendent la plupart des fonctions 0.6 → 0.9, ne se déclenchait jamais seule : elle est désormais planifiée par le démon de télémétrie et son état est visible dans le Command Center. Le démon cesse de capturer l'écran pour un modèle qui ne sait pas lire les images, les passes nocturnes deviennent bornées, et la documentation rattrape le code. Corrige F1, F2, O1, G1, G2 et G3. Après ce lot, **tous les constats de l'audit ont un correctif**.

### 1.2 Corrections

1. **F1 — Consolidation planifiée (`src/utils/scheduler.py` nouveau, `telemetry_daemon.py`, `night_consolidator.py`, `server.py`, Command Center)**
   - Le démon (lancé par `start_exocortex.bat`) vérifie chaque minute si la consolidation est due et la lance dans un processus séparé (`run_exocortex.py --consolidate`, sans fenêtre) : une fois par jour à partir de `NIGHTLY_CONSOLIDATION_HOUR` (3 h), dès que l'utilisateur est inactif depuis `NIGHTLY_CONSOLIDATION_IDLE_MIN` (20 min). Un PC en veille à 3 h consolide à la première pause suffisante ; une session de travail n'est jamais interrompue. Le verrou `consolidation.lock` (v0.9.3) et un délai de relance de 2 h évitent tout doublon.
   - Chaque consolidation terminée écrit `_System_Buffer/last_consolidation.json` (heure, mode CPU, dates traitées).
   - `/api/system/status` renvoie `consolidation` (dernière fin, ancienneté, nuit manquée au-delà de `NIGHTLY_CONSOLIDATION_STALE_HOURS` = 36 h, mode CPU, en cours) ; nouvelle pastille « Nuit » dans le bandeau du Command Center (verte, bleue en mode CPU ou en cours, orange si nuit manquée ou jamais).
   - `NIGHTLY_CONSOLIDATION_ENABLED=false` désactive la planification ; la suite de tests la désactive dans `conftest.py`.

2. **F2 — Captures d'écran conditionnées à la vision (`telemetry_daemon.py`)** : `SCREEN_CAPTURE_MODE` = `auto` (défaut), `true` ou `false`. En `auto`, le démon ne capture que si le modèle de la Passe 1 déclare la capacité vision (revérifié toutes les 30 min). Avec les modèles actuels (sans vision, constat C5), plus aucune image d'écran n'est écrite.

3. **O1 — Passes nocturnes bornées (`db_manager.py`, `social_semantics.py`)**
   - Rattachement des engagements et surlignages : 30 derniers jours seulement (`max_age_days`).
   - Rattachement des visionnages aux empreintes Takeout : limité à la couverture de l'historique YouTube importé, et un visionnage examiné contre une couverture donnée ne l'est de nouveau qu'après un nouvel import (`video_link_state.json`).
   - Croyances chargées une fois par lot (rechargées après une création ou une révision), au lieu d'une relecture par position.

4. **G1 — Documentation** : README (version, architecture avec l'ingestion sociale, 24 tables, arborescence complète, planification nocturne, `--backfill-taxonomy`, 7 outils MCP, 9 vues) et documentation fonctionnelle (version, planification, section 13 étendue à 0.6 → 0.9.6, base à 24 tables) alignés sur le code ; `.env.example` complété. Un test vérifie désormais la concordance version ↔ docs.

5. **G2 — Écart plan ↔ livraison** : les axiomes restent injectés dans `00_CORE`, comme le décrivait déjà le changelog 0.8.2, désormais en filtrage strict (v0.9.4). Le plan `Idea vault/` (hors dépôt) n'est pas modifié.

6. **G3 — Dette** : `list_tables()` de LanceDB au lieu de `table_names()`, déprécié (repli pour les anciennes versions) ; imports inutilisés de la bibliothèque standard retirés, import inutile de `fastapi.status` supprimé (il masquait 4 redéfinitions), f-strings vides et variable morte corrigées. Les imports de `takeout_ingestor` et `vault_doctor` signalés par pyflakes sont des réexportations de compatibilité (v0.2.1, testées) et restent en place.

### 1.3 Fichiers modifiés
`src/__init__.py`, `src/config.py`, `src/utils/scheduler.py` (nouveau), `src/daemons/telemetry_daemon.py`, `src/daemons/hippocampus_hotkey.py`, `src/daemons/git_ide_probe.py`, `src/consolidators/night_consolidator.py`, `src/consolidators/social_semantics.py`, `src/consolidators/social_stats.py`, `src/consolidators/kanban_engine.py`, `src/consolidators/drive_compiler.py`, `src/consolidators/graph_defragmenter.py`, `src/consolidators/vault_doctor.py`, `src/database/db_manager.py`, `src/database/vector_store.py`, `src/ingestors/takeout_ingestor.py`, `src/ingestors/takeout_parsers.py`, `src/ingestors/voice_ingestor.py`, `src/utils/markdown_io.py`, `src/api/server.py`, `src/dashboard/app.py`, `src/web_gui/app.js`, `src/web_gui/index.html`, `run_exocortex.py`, `start_web_center.bat`, `.env.example`, `README.md`, `tech specs/DOCUMENTATION_FONCTIONNELLE_ET_TECHNIQUE.md`, `tests/conftest.py`, `tests/test_v096_operations_verification.py` (nouveau).

## 2. VÉRIFICATION

Suite `tests/test_v096_operations_verification.py` (14 tests) :
- **F1** : règles d'échéance (avant 3 h, utilisateur actif, rattrapage d'un PC éteint à 3 h, déjà faite, désactivée) ; un seul lancement puis délai de relance ; rien pendant une consolidation en cours ; fin enregistrée et exposée par `/api/system/status` ; boucle du démon qui interroge le planificateur ; pastille câblée ; planification désactivée dans la suite.
- **F2** : `auto` sans vision → aucune capture, revérification toutes les 30 min, capture dès que la vision est déclarée ; `false` et `true` forcés.
- **O1** : engagement ancien non parcouru, engagement récent rattaché ; visionnage examiné une fois par couverture Takeout puis rattaché après un nouvel import ; croyances chargées deux fois pour cinq positions.
- **G1/G3** : versions du README et de la documentation égales à `__version__`, nombre d'outils MCP, commandes et réglages documentés ; `list_tables()`.

Résultats : **397 passed, 1 skipped** avec `python -m pytest tests` ; il ne reste qu'un avertissement (dépréciation de `httpx` dans `starlette.testclient`, hors du code du projet). Instantané de `Vault_Data/` identique avant et après la suite.

Bilan de la remédiation (0.9.3 → 0.9.6) : les 12 reproductions de l'audit sont devenues des tests de non-régression (`test_v093` à `test_v096`, 59 tests).

## 3. POINTS D'ATTENTION
- **Relancer `start_exocortex.bat`** (ou le démon) pour que la planification démarre ; la première consolidation partira après 3 h, à la première pause de 20 minutes. Elle traitera d'un coup tout ce qui attend depuis le 24/10 (social, incubateur, taxonomie, Git, index LanceDB complet la première fois) : compter plus longtemps qu'une nuit ordinaire.
- La pastille « Nuit » reste orange tant qu'aucune consolidation n'a été enregistrée par cette version.
- Pour rétablir les captures d'écran avec un modèle vision, `SCREEN_CAPTURE_MODE=auto` suffit (détection automatique) ; `SCREEN_CAPTURE_MODE=true` les force.
- `pip install -r requirements.txt` reste à faire sur la machine : `mcp` et `google-genai` n'y sont pas installés (MCP en mode autonome, mode `cloud_api` indisponible).
