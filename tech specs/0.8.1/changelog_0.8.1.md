---
task_id: "EXO-029"
project_id: "exocortex"
component_tag: "social-logs"
title: "v0.8.1 — Statistiques et rythmes sociaux (Passe 1)"
status: "done"
---
# EXO-029 — v0.8.1 — Statistiques et rythmes sociaux (Passe 1)

## 1. CHANGELOG & SPÉCIFICATIONS TECHNIQUES

### 1.1 Objectif du Patch
Deuxième lot du Pilier 3. Les messages bruts importés en 0.8.0 deviennent des **rythmes** : quand vous êtes social face à quand vous produisez, avec qui et dans quel équilibre, quelles périodes de « burst social » ou d'« ermite » vous traversez, et si vos pics sociaux accompagnent ou remplacent vos journées productives. Tout est calculé sur CPU, sans modèle.

### 1.2 Contenu
1. **Agrégats** (migration v10, `src/consolidators/social_stats.py`) :
   - `social_hourly_stats` : messages envoyés et reçus, caractères envoyés, par jour, heure et source ;
   - `social_conversation_stats` : messages et caractères de chaque côté, **initiations** (premier message après au moins 6 h de silence), **délai de réponse médian** de chaque côté (changement d'auteur dans les 6 h), premier et dernier échange, jours actifs.
   - **Recalcul incrémental** : seuls les jours et conversations touchés par les messages insérés depuis le dernier calcul (repère : identifiant de message, dans `_System_Buffer/social_stats_state.json`) sont rejoués ; recalcul complet quand une conversation est exclue après coup (ses statistiques sont supprimées avec ses messages).
   - Déclenché à la fin de `--ingest-social` et chaque nuit (CPU, même en mode CPU).
2. **Rythmes** (`src/utils/cognitive_metrics.py`) :
   - cartes **7 jours × 24 h** des messages et des minutes de production active (`raw_activity`, mode production avec saisie) ;
   - série quotidienne continue (jours sans message compris) avec la production du jour (`daily_metrics` si consolidé, sinon somme des activités) ;
   - **phases** : « burst social » quand le volume du jour atteint au moins 2 fois le volume médian de la période, « ermite » quand il tombe au quart ou moins, sur au moins 3 jours consécutifs ;
   - **corrélation social ↔ production** (Pearson, au moins 7 jours mesurés), le jour même et le lendemain, et production moyenne des jours de pic social (20 % les plus sociaux) face aux autres. Verdict : **procrastination** (r ≤ −0,3 : vos jours très sociaux sont peu productifs), **validation** (r ≥ 0,3 : la sociabilité accompagne les jours productifs), **indépendant** sinon.
3. **API** `GET /api/social/overview?days=90` : cartes, série, phases, corrélation, 50 conversations les plus actives sur la période, totaux, et `outbound_only_sources: ["discord"]`.
4. **Vue « 8. Social »** du Command Center : indicateurs (envoyés, reçus, conversations, verdict avec coefficients et production des jours de pic), deux cartes horaires côte à côte, histogramme quotidien envoyés/reçus avec la courbe de production et les phases en bandes de couleur, tableau des interlocuteurs (part de vos messages, initiations, délais). Pour **Discord**, ni « reçus », ni ratio, ni délais : le paquet officiel ne contient que vos messages, ce que la vue indique. Tous les noms passent par `esc()`.

### 1.3 Fichiers modifiés
`src/consolidators/social_stats.py` (nouveau), `src/utils/cognitive_metrics.py`, `src/database/db_manager.py`, `src/ingestors/social_ingestor.py`, `src/consolidators/night_consolidator.py`, `src/api/server.py`, `src/web_gui/app.js`, `src/web_gui/index.html`, `src/__init__.py`, `start_web_center.bat`, `tests/test_v081_social_rhythms_verification.py` (nouveau).

## 2. VÉRIFICATION

Suite `tests/test_v081_social_rhythms_verification.py` (12 tests) :
- **Conversations** : 4 messages à vous, 3 à eux ; une initiation de chaque côté (dont une après 8 h de silence) ; délais médians exacts (20 min et 28,5 min).
- **Incrément** : premier calcul (1 jour, 1 conversation), second sans travail, puis seulement le nouveau jour et la nouvelle conversation ; agrégats horaires exacts ; recalcul automatique à l'ingestion et nettoyage des statistiques d'une conversation exclue.
- **Rythmes** : cartes par jour de semaine ; série continue ; phase « burst » du 15 au 21 janvier (7 jours) puis « ermite » de 10 jours, exactement alignées sur les données ; verdicts « procrastination » et « validation » sur séries construites, coefficient du lendemain calculé, refus sous 7 jours.
- **API et vue** : totaux, cartes et production sur 10 jours mêlant Messenger et Discord, délai de réponse, Discord signalé « sortant seulement », bornes du paramètre ; onglet, section et identifiants câblés ; noms échappés.
- Migration v10.

Résultats : **290 passed, 1 skipped** avec `python -m pytest tests`. Aucun fichier de `Vault_Data/` modifié par la suite.

Vérification navigateur (Chrome headless, coffre temporaire de 80 jours avec un burst semé et un nom piégé `Alice <b>Martin</b>`) : trois graphiques rendus, verdict « Procrastination » (r = −0,64), phase « burst » affichée sur exactement les 7 jours semés (un premier essai avec moyenne glissante la décalait de 3 jours : corrigé), nom affiché littéralement, Discord marqué « sortant », aucune erreur console.

## 3. POINTS D'ATTENTION
- Les statistiques n'apparaissent qu'après un `--ingest-social` (ou la nuit suivante).
- Le verdict est une **corrélation**, pas une causalité : il décrit votre historique, il ne dit pas ce qui cause quoi. Il demande au moins 7 jours ayant à la fois des messages et de la production mesurée par le démon.
- La production horaire vient du démon de télémétrie : les périodes antérieures à son installation n'ont pas de production, et ne comptent pas dans la corrélation.
- Les seuils (6 h de silence, facteurs 2 et 0,25, 3 jours) sont des constantes documentées de `social_stats.py` et `cognitive_metrics.py`.
