---
task_id: "EXO-033"
project_id: "exocortex"
component_tag: "idea-incubator"
title: "v0.9.1 — Lanceur de session socratique et Kanban allégé"
status: "done"
---
# EXO-033 — v0.9.1 — Lanceur de session socratique et Kanban allégé

## 1. CHANGELOG & SPÉCIFICATIONS TECHNIQUES

### 1.1 Objectif du Patch
Dernier lot du plan de déploiement (Pilier 4). Une idée de l'incubateur peut maintenant être **travaillée** en un clic : tout ce que l'Exocortex sait d'elle et de vous est assemblé dans un prompt de session socratique prêt à coller dans une IA de conversation. Côté Kanban, la friction disparaît : glisser-déposer entre colonnes et création d'une tâche par son seul titre.

### 1.2 Contenu
1. **Prompt de session socratique** (`build_socratic_session_prompt`, `src/consolidators/idea_incubator.py`), sur le motif du context pack Kanban :
   - **contrat** : une question à la fois, problème réel d'abord, hypothèses implicites attaquées avec vos propres positions passées, aucune validation de politesse, registre calqué sur le vôtre ; « bilan » rend une fiche de décision (idée reformulée, hypothèses validées et fragiles, objections non levées, premier pas testable en moins de deux heures, critère d'abandon) ;
   - **l'idée** : titre, pitch, pilier et sous-domaine, nombre de mentions et période, extraits des dernières sources ;
   - **ce que vous avez déjà écrit, lu ou regardé** : fiches et voisins (GraphRAG) et sources pondérées (0.7.2) ;
   - **vos positions passées liées** (croyances actives et révisées de 0.8.2, par recouvrement lexical) ;
   - **comment vous pensez et écrivez** : synthèse de style, longueur des phrases, connecteurs favoris, lexique défini (0.8.2).
2. **Accès** :
   - bouton **« 🧠 Session socratique »** sur chaque carte de l'incubateur (copie dans le presse-papier) ;
   - `GET /api/ideas/{id}/socratic-prompt` : recherche GraphRAG sous verrou VRAM interactif ; si le GPU est pris, le prompt est construit sans elle (`with_graphrag: false`) au lieu d'échouer ;
   - outil MCP **`start_socratic_session`** (`idea_id`, ou `query` pour retrouver une idée par recouvrement de mots ; un texte sans idée correspondante est traité comme une idée nouvelle).
3. **Kanban : glisser-déposer** (absent depuis v0.5.0) : cartes déplaçables, dépôt sur une colonne → changement de statut par l'API existante (`PATCH …/status`, manifeste recompilé) ; la colonne « Prêt & En cours » donne « prêt », et une carte « en cours » déposée dans sa propre colonne n'est pas ramenée à « prêt ». Écouteurs délégués sur le document (aucun gestionnaire en ligne, CSP inchangée), retour visuel de la colonne survolée et de la carte déplacée.
4. **Kanban : création par le titre** : champ « Nouvelle tâche : titre puis Entrée » dans la barre d'outils, qui crée la tâche au Radar avec les valeurs par défaut ; le formulaire complet reste accessible (« Tâche détaillée »).

### 1.3 Fichiers modifiés
`src/consolidators/idea_incubator.py`, `src/api/server.py`, `src/mcp/exocortex_mcp_server.py`, `src/web_gui/app.js`, `src/web_gui/index.html`, `src/web_gui/styles.css`, `README.md`, `src/__init__.py`, `start_web_center.bat`, `tests/test_v091_socratic_launcher_kanban_verification.py` (nouveau).

## 2. VÉRIFICATION

Suite `tests/test_v091_socratic_launcher_kanban_verification.py` (8 tests) :
- **Prompt** : contrat, idée et domaine, source datée, fiche et source GraphRAG, croyance passée liée, style et lexique (expression sans définition écartée), fin d'appel à la première question ; version minimale sans GraphRAG ni profil.
- **Recherche d'idée** par texte, et non-correspondance.
- **API** : prompt avec GraphRAG, idée inconnue (404), GPU occupé → prompt sans GraphRAG.
- **MCP** : par identifiant, par texte, idée nouvelle, appel sans argument.
- **Front** : bouton et copie ; glisser-déposer (cartes déplaçables, quatre événements, correspondance des colonnes, colonnes présentes, style de survol, aucun `ondrop` en ligne) ; ajout rapide par le titre, tâche créée au Radar par l'API avec seulement un titre.

Résultats : **334 passed, 1 skipped** avec `python -m pytest tests` (les tests de contrat MCP de v0.5.4 valident les sept outils). Aucun fichier de `Vault_Data/` modifié par la suite.

Vérification navigateur (Chrome headless, événements de glisser-déposer réels avec `DataTransfer`, coffre temporaire) : carte du Radar déposée dans « Terminé » et déplacée ; carte « en cours » déposée dans sa propre colonne restée « en cours » ; ajout rapide de « Tâche <b>rapide</b> » créé au Radar (EXO-003) avec le titre affiché littéralement ; aucune erreur console.

## 3. POINTS D'ATTENTION
- Le prompt socratique contient des extraits de vos sources (mémos, messages) : il est destiné à être collé dans l'IA de votre choix, à votre initiative.
- Sa richesse dépend des lots précédents : sans profil de style (0.8.2) ni croyances, il se limite à l'idée et à vos fiches.
- Le glisser-déposer suit le navigateur de bureau ; sur écran tactile, le sélecteur de statut de chaque carte reste disponible.
- **Fin du plan de déploiement** : les douze lots (0.6.0 → 0.9.1) sont livrés.
