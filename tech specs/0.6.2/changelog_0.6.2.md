---
task_id: "EXO-024"
project_id: "exocortex"
component_tag: "web-gui"
title: "v0.6.2 — Visualisation multi-échelle : sunburst 4 niveaux, Consommation vs Cristallisation, cycles d'obsession"
status: "done"
---
# EXO-024 — v0.6.2 — Visualisation multi-échelle

## 1. CHANGELOG & SPÉCIFICATIONS TECHNIQUES

### 1.1 Objectif du Patch
Dernier lot du Pilier 1 (« Bandeur de Stats »). Les niveaux 2 et 3 de la taxonomie (0.6.0) et les commits Git (0.6.1) deviennent visibles dans un nouvel onglet du Command Center Web, **7. Échelles & Cycles**, qui répond à trois questions : où va mon temps à chaque échelle, est-ce que je consomme ou est-ce que je produis, et où en est chacune de mes obsessions.

### 1.2 Contenu
1. **Carte multi-échelle** — `GET /api/telemetry/hierarchy?days=N` (N facultatif, 1 à 3 650 ; sans N, tout l'historique) :
   - hiérarchie Pilier → Sous-domaine → Entité → Mode cognitif, en minutes ;
   - nœuds identifiés par leur chemin complet (`t:…|s:…|e:…|m:…`, motif B6 de v0.5.4) ; la durée d'une activité citant plusieurs entités est répartie entre elles, pour que chaque niveau somme exactement son parent ;
   - entités ramenées à leur nom canonique (alias fusionnés en 0.6.1) ;
   - vue : sunburst Plotly (`branchvalues: "total"`, 3 anneaux visibles), zoom d'un niveau au clic et retour au centre.
2. **Matrice Consommation vs Cristallisation** — `GET /api/telemetry/crystallization?days=30`, par (pilier, sous-domaine) :
   - **entrées** : exploration + média (temps écran) + 2 min par recherche/vidéo + 2 min par réponse d'IA lue ;
   - **sorties** : production avec saisie active + 15 min par commit + temps investi des fiches créées dans la période (plafonné à 120 min) ou 15 min par fiche enrichie + 1 min par 200 caractères écrits (prompts, mémos) ;
   - part cristallisée = sorties / (entrées + sorties) ; quadrants **Forge**, **Boulimie**, **Atelier discret**, **Veille légère** (volume au-dessus ou en dessous de la médiane, part au-dessus ou en dessous de 50 %) ;
   - les pondérations sont des constantes de `cognitive_metrics.py`, renvoyées par l'API et affichées sous la matrice ;
   - vue : nuage de points (diagonale entrée = sortie, taille selon le volume) et liste des sous-domaines par quadrant.
3. **Rattachement des commits** — `attribute_commits_to_topics` (appelé après la collecte Git de la nuit) range chaque commit dans le pilier et le sous-domaine dominants de la production active dans l'heure qui le précède ; sans activité correspondante (historique antérieur au démon), le commit va dans `A_Trier` pour ne pas être réexaminé chaque nuit.
4. **Cycles d'obsession** — `GET /api/telemetry/obsessions?level=sub_topic|entity` (calcul CPU, pandas) :
   - intensité quotidienne par sous-domaine ou entité : temps écran + 2 min par empreinte + 2 min par réponse d'IA ;
   - un cycle est une suite de jours actifs (au moins 10 min) sans interruption de plus de 7 jours, couvrant au moins 3 jours actifs ; intensité de démarrage = moyenne des 5 premiers jours actifs ;
   - **courbe-type personnelle** : médiane des cycles terminés, chacun ramené à 20 pas et à son pic ; **durée-type** = durée médiane ;
   - chaque cycle en cours est situé sur cette durée (position en %, phase : lancement, croissance, plateau, déclin attendu, au-delà de la durée-type) avec une date de saturation estimée ;
   - vue : courbes quotidiennes des cycles en cours et tableau des cycles en cours et récents.
5. **Front** : onglet et section `view-scales` (`index.html`), fonctions `loadScalesView`, `renderScalesSunburst`, `renderScalesMatrix`, `renderScalesObsessions` (`app.js`). Les textes issus des données passent par `esc()`, **y compris les libellés Plotly**, qui interprètent sinon un pseudo-HTML (`<b>`, `<a href>`).
6. **Base** : `fetch_hierarchy_rows`, `fetch_crystallization_sources`, `fetch_daily_intensity_rows` (lecture seule), `get_unattributed_commits`, `dominant_production_topic`, `set_commit_topic`.

### 1.3 Fichiers modifiés
`src/__init__.py`, `src/utils/cognitive_metrics.py`, `src/database/db_manager.py`, `src/ingestors/git_history.py`, `src/api/server.py`, `src/web_gui/app.js`, `src/web_gui/index.html`, `start_web_center.bat`, `tests/test_v062_multiscale_verification.py` (nouveau).

## 2. VÉRIFICATION

Suite `tests/test_v062_multiscale_verification.py` (14 tests) :
- **Hiérarchie** : chaque nœud égale la somme de ses enfants, répartition entre entités, sous-domaine et mode manquants, parents tous présents, alias d'entités fusionnés.
- **Matrice** : pondérations exactes (plafond des fiches, caractères, production sans saisie exclue) et affectation des quatre quadrants.
- **Cycles** : courbe-type sur deux cycles terminés, jours sous le seuil ignorés, cycle en cours situé à 50 % (plateau) avec date de saturation, coupure au-delà de 7 jours, passage au niveau entité.
- **Commits** : rattachement au sujet dominant de l'heure précédente, `A_Trier` sans activité.
- **API** : filtre de période, bornes de paramètres (422), contenu de la matrice (commits, fiche, empreinte, réponses d'IA), cycles par sous-domaine et par entité.
- **Contrats API ↔ app.js** : onglet et section câblés, chaque `getElementById("scales-…")` présent dans le HTML, ids hiérarchiques du sunburst, champs lus par le front présents dans les réponses, échappement HTML et Plotly.

Résultats : **210 passed, 1 skipped** avec `python -m pytest tests`. Aucun fichier de `Vault_Data/` modifié par la suite.

Vérification navigateur (Chrome headless piloté par le protocole DevTools, coffre temporaire de 6 sous-domaines sur 80 jours) : les trois graphiques s'affichent, quadrants Forge / Boulimie / Atelier discret correctement répartis, deux cycles terminés et trois en cours positionnés ; un sous-domaine piégé `Frontend_<b>XSS</b>` est affiché littéralement partout ; aucune erreur console ni violation CSP (seuls le favicon absent et l'avertissement de Tailwind Play, préexistants).

## 3. POINTS D'ATTENTION
- Les vues ne sont parlantes qu'une fois l'historique rétro-classé (`--backfill-taxonomy`, 0.6.1) : avant cela, l'essentiel du temps apparaît en `Sans_sous_domaine`.
- Les pondérations de la matrice sont des conventions ; elles sont affichées sous le graphique et modifiables dans `src/utils/cognitive_metrics.py`.
- La courbe-type n'apparaît qu'après un premier cycle terminé (sujet délaissé plus de 7 jours). Les commits antérieurs au démon de télémétrie restent dans `A_Trier`.
- La matrice relit les fiches de `02_Concepts/` à chaque appel ; avec plusieurs milliers de fiches, l'affichage peut prendre une à deux secondes.
