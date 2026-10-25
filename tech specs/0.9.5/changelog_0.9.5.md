---
task_id: "EXO-037"
project_id: "exocortex"
component_tag: "metrics-taxonomy"
title: "v0.9.5 — Audit v0.9.2, lot 3 : exactitude et taxonomie"
status: "done"
---
# EXO-037 — v0.9.5 — Audit v0.9.2, lot 3 : exactitude et taxonomie

## 1. CHANGELOG & SPÉCIFICATIONS TECHNIQUES

### 1.1 Objectif du Patch
Troisième lot de l'audit du 25/10/2026 : des chiffres fidèles (corrélation sociale, révisions de croyances), une taxonomie qui reste cohérente dans toutes les tables apparues en 0.7 → 0.9, des files de classement qui avancent même quand le modèle oublie un élément, et des imports sociaux sans doublon. Corrige M1, M2, I3, I4, I7, I8, I9 et S2.

### 1.2 Corrections

1. **M1 — Corrélation social ↔ production (`db_manager.py`, `cognitive_metrics.py`, `server.py`, `socratic_engine.py`)**
   - `get_daily_production_minutes` ignore les journées estimées du cold start (`is_estimated = 1`, forfait 0,7 × temps de chat) : seule la production mesurée par le démon compte, comme le prévoyait la spec 0.8.1.
   - Nouveau `get_measured_days` : un jour est « mesuré » s'il a du temps d'écran dans `raw_activity`, **production nulle comprise**. `daily_social_series` porte ce drapeau (`measured`) et la corrélation (jour même et lendemain) ne retient que ces jours : une journée très sociale sans production n'est plus écartée, alors qu'elle est le signal même de la procrastination.
   - Vue Social et rapport mensuel de biais utilisent la même définition.

2. **M2 — Révision des croyances (`social_semantics.py`)** : seul pour ↔ contre révise une croyance ; une position « nuancée » ajoute une source.

3. **I3 — Tables taxonomisées (`db_manager.py`)** : `_TAXONOMY_TABLES` couvre désormais `social_units`, `web_pages`, `youtube_videos`, `ideas` et `beliefs` en plus des trois tables historiques. Usage, fusion, archivage hebdomadaire et `--reset-divers` les traitent toutes : un sous-domaine utilisé seulement par vos messages n'est plus archivé, une fusion renomme partout.

4. **I4 — Tagging social (`social_semantics.py`, migration v14)** : une unité oubliée par le modèle, ou d'un lot en échec, reste à classer ; elle repasse après les unités jamais tentées (`tag_attempts`) et n'est rangée `A_Trier` qu'après 3 essais.

5. **I7 — File de rétro-classification (`db_manager.py`, `taxonomy_consolidator.py`, migration v14)**
   - Sessions `A_Trier` écartées en SQL (`json_extract`) : elles n'occupent plus la limite de la requête.
   - Table `taxonomy_backfill_attempts` : un élément vu par le modèle sans sous-domaine retenu est compté ; les moins tentés passent d'abord ; au-delà de 3 passages, il n'est plus proposé. Le repli CPU ne consomme aucune tentative.

6. **I8 — Messenger sans doublon (`db_manager.py`, migration v14)** : clé `dedup_key` (fil, auteur, minute, texte normalisé) avec index unique ; un même fil importé en HTML (minute) puis en JSON (milliseconde) n'est plus dédoublé. Discord garde son identifiant natif. La migration dédoublonne les messages déjà importés.

7. **I9 — Historique Git (`git_history.py`)** : relecture avec 14 jours de marge (`--since` filtre la date de commit alors que le repère est la date d'auteur ; le hash dédoublonne) ; conversion en `LOCAL_TIMEZONE` ; un commit rangé `A_Trier` faute d'activité est réexaminé pendant 30 jours, son activité pouvant avoir été classée depuis.

8. **S2 — Statuts Kanban (`server.py`)** : `PATCH …/status` et `initial_status` acceptent seulement `radar`, `needs_spec`, `ready_for_agent`, `in_progress`, `done`, `icebox` (422 sinon).

### 1.3 Fichiers modifiés
`src/__init__.py`, `src/api/server.py`, `src/utils/cognitive_metrics.py`, `src/database/db_manager.py`, `src/consolidators/social_semantics.py`, `src/consolidators/socratic_engine.py`, `src/consolidators/taxonomy_consolidator.py`, `src/ingestors/git_history.py`, `src/web_gui/index.html`, `start_web_center.bat`, `tests/test_v061_taxonomy_maintenance_verification.py`, `tests/test_v095_accuracy_taxonomy_verification.py` (nouveau).

## 2. VÉRIFICATION

Suite `tests/test_v095_accuracy_taxonomy_verification.py` (14 tests), qui rejoue les reproductions R4, R5, R6, R8 et R12 de l'audit :
- **M1** : 10 journées estimées sans démon → aucune production, « données insuffisantes » (au lieu de « validation », r = 1,0) ; 10 journées mesurées dont 5 très sociales à production nulle → 10 jours retenus, « procrastination ».
- **M2** : position nuancée ajoutée en source, position contraire en révision.
- **I3** : usage compté pour une unité sociale, une idée et une page ; fusion propagée aux trois ; sous-domaine social non archivé.
- **I4** : unité oubliée reprise (1, puis 2 essais), rangée `A_Trier` au troisième, les autres classées.
- **I7** : 20 sessions `A_Trier` récentes ne bloquent plus 5 sessions classables ; élément sans proposition retiré de la file après 3 passages ; repli CPU sans tentative consommée.
- **I8** : fil HTML puis JSON → 1 message ; migration v14 sur une base v13 (doublon Messenger supprimé, messages Discord distincts conservés).
- **I9** : `--since` avec 14 jours de marge ; commit `A_Trier` rattaché une fois l'activité classée ; fuseau Europe/Paris.
- **S2** : statut inconnu → 422, statut valide → 200.

Test existant adapté : v0.6.1 (`reset_fallback_sub_topics` renvoie maintenant aussi les nouvelles tables).

Résultats : **383 passed, 1 skipped** avec `python -m pytest tests`. Aucun fichier de `Vault_Data/` modifié par la suite.

## 3. POINTS D'ATTENTION
- La base réelle passe en v14 au premier démarrage d'un processus (colonne `tag_attempts`, table `taxonomy_backfill_attempts`, clé `dedup_key`).
- Le verdict social demande maintenant 7 journées **mesurées par le démon** : sans télémétrie sur la période, il reste « données insuffisantes » au lieu d'un verdict tiré des forfaits.
- Deux messages Messenger identiques du même auteur dans la même minute ne sont gardés qu'une fois (c'était déjà le cas avec l'export HTML).
- Un élément de rétro-classification écarté après 3 passages peut être remis en file en vidant `taxonomy_backfill_attempts`.
