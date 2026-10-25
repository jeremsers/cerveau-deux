---
task_id: "EXO-032"
project_id: "exocortex"
component_tag: "idea-incubator"
title: "v0.9.0 — Incubateur d'idées : alimentation passive"
status: "done"
---
# EXO-032 — v0.9.0 — Incubateur d'idées : alimentation passive

## 1. CHANGELOG & SPÉCIFICATIONS TECHNIQUES

### 1.1 Objectif du Patch
Premier lot du Pilier 4 (incubateur zéro friction). Les idées que vous émettez au fil de l'eau — dans un prompt à une IA, un mémo vocal, un message à un proche — sont captées sans effort : extraites chaque nuit, regroupées quand elles reviennent, rangées dans la taxonomie, et transformables en tâche d'un clic.

### 1.2 Contenu
1. **Table `ideas`** (migration v12) : titre, pitch, pilier, sous-domaine, entités, statut (`inbox`, `incubation`, `promoted`, `archived`), nombre de mentions, première et dernière mention, sources datées (nature, référence, extrait ; 30 au plus), embedding bge-m3, tâche Kanban de promotion. **Curseurs de lecture** par source (`idea_scan_cursor`) : aucun texte n'est relu.
2. **Sources** (`src/consolidators/idea_incubator.py`) :
   - **chats IA** : vos prompts des tours postérieurs au curseur de chaque session terminée depuis moins de `IDEA_LOOKBACK_DAYS` (30) jours — sessions live de l'extension comme sessions récentes ;
   - **mémos vocaux** (sessions `voice_…`) : la transcription ;
   - **messages** : unités de pensée sociales (0.8.2), les plus récentes d'abord ;
   - au plus `IDEA_SCAN_MAX_ITEMS_PER_NIGHT` (60) textes par nuit.
3. **Extraction** (12B, lots de 10 textes) : seulement les vraies idées (projets, envies de construire ou d'essayer, hypothèses, intuitions de produit, d'article ou d'expérience), pas les questions factuelles, tâches routinières ou opinions ; titre précis, pitch de deux phrases, trois niveaux de taxonomie. Un lot en échec n'avance pas ses curseurs (relu la nuit suivante) ; en mode CPU, rien n'est lu.
4. **Dédoublonnage** : une idée dont le titre est proche d'une idée active (recouvrement de mots ≥ 60 %) ou dont l'embedding bge-m3 dépasse `IDEA_DEDUP_SIMILARITY` (0,85) devient une **mention** de l'idée existante : source ajoutée, dates étendues, pitch le plus riche conservé. Une même source ne compte qu'une fois ; une idée archivée n'absorbe pas les nouvelles. À `IDEA_INCUBATION_MENTIONS` (2) mentions, l'idée passe de « boîte » à « **incubation** ». Si bge-m3 est injoignable, le dédoublonnage se fait par titre seul (nouvel essai au bout d'une minute).
5. **Open loops** du bootloader : versés dans l'incubateur (source : date de consolidation et titre) au lieu d'être injectés dans le Kanban en `radar` ; un même open loop repéré deux nuits de suite gagne une mention.
6. **Promotion** : tâche Kanban créée par `kanban_engine.create_task` (statut `radar`, composant = sous-domaine, pitch enrichi du nombre de mentions et des dernières sources), idée marquée « promue » avec sa tâche ; une seconde promotion renvoie la même tâche.
7. **API** : `GET /api/ideas?status=…` (idées et compteurs par statut), `POST /api/ideas/{id}/status` (`inbox`, `incubation`, `archived`), `POST /api/ideas/{id}/promote` (`project_id`, défaut `exocortex`) ; écritures protégées par le jeton local.
8. **Vue « 9. Incubateur »** : filtre par statut (par défaut boîte + incubation), groupes **Pilier → Sous-domaine**, cartes (titre, pitch, statut et mentions, dates, trois dernières sources), boutons « Promouvoir en tâche », « Incuber », « Archiver » (délégation `data-action`), textes échappés.

### 1.3 Fichiers modifiés
`src/consolidators/idea_incubator.py` (nouveau), `src/database/db_manager.py`, `src/consolidators/night_consolidator.py`, `src/llm/prompts.py`, `src/config.py`, `src/api/server.py`, `src/web_gui/app.js`, `src/web_gui/index.html`, `src/__init__.py`, `start_web_center.bat`, `.env.example`, `tests/test_v030_proactivity_verification.py`, `tests/test_v090_idea_incubator_verification.py` (nouveau).

## 2. VÉRIFICATION

Suite `tests/test_v090_idea_incubator_verification.py` (12 tests) :
- **Sources** : chat récent et mémo vocal retenus, session ancienne écartée, curseurs par tour (un nouveau tour seul est relu), unité sociale lue une fois.
- **Dédoublonnage** : titre proche fusionné (mentions, dates, pitch le plus riche, incubation), même source sans nouvelle mention, fusion par similarité bge-m3 (vecteurs simulés) et non-fusion d'une idée sans rapport, idée archivée non absorbante, statut inconnu refusé.
- **Extraction** (LLM simulé) : bon texte attribué à chaque idée, réponse hors lot ignorée, curseurs avancés puis rien à relire ; lot en échec sans avancée des curseurs ; mode CPU sans lecture.
- **Open loops** : versement idempotent, mention le lendemain et passage en incubation.
- **Promotion** : tâche `radar` avec composant et sources, idée promue, pas de second ticket.
- **API** : compteurs, refus sans jeton, archivage, statut « promoted » refusé en écriture directe (422), promotion, idée inconnue (404).
- **Vue** câblée et échappée ; migration v12.

Test de v0.3.0 adapté : les open loops du bootloader sont désormais vérifiés dans l'incubateur (et plus aucune tâche `radar` créée), avec la même exigence d'idempotence.

Résultats : **326 passed, 1 skipped** avec `python -m pytest tests`. Aucun fichier de `Vault_Data/` modifié par la suite.

Vérification navigateur (Chrome headless, coffre temporaire) : groupes par pilier et sous-domaine, variante fusionnée affichée « Incubation · 2× », titre piégé `<img onerror>` affiché littéralement, clic « Promouvoir en tâche » : idée retirée de la vue active et compteur « Promue : 1 », aucune erreur console.

## 3. POINTS D'ATTENTION
- **Changement de comportement** : les open loops ne créent plus de tickets `radar` automatiquement ; ils attendent dans l'incubateur votre décision.
- La première nuit lit les chats des 30 derniers jours et les messages les plus récents ; l'historique social plus ancien est parcouru au rythme de 60 textes par nuit.
- L'extraction est volontairement sélective : la plupart des textes ne contiennent aucune idée. Une idée manquée peut toujours être notée par un mémo vocal.
- Le lanceur de session socratique sur une idée et le glisser-déposer du Kanban arrivent en 0.9.1.
