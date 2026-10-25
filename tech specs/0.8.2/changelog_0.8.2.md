---
task_id: "EXO-030"
project_id: "exocortex"
component_tag: "social-logs"
title: "v0.8.2 — Passe 2 sociale : sémantique, style, lexique et axiomes"
status: "done"
---
# EXO-030 — v0.8.2 — Passe 2 sociale : sémantique, style, lexique et axiomes

## 1. CHANGELOG & SPÉCIFICATIONS TECHNIQUES

### 1.1 Objectif du Patch
Troisième lot du Pilier 3. Après les rythmes (0.8.1), ce lot lit **le fond** de vos messages : de quoi vous parlez (taxonomie à trois niveaux), **comment** vous écrivez (profil de style, lexique personnel) et **ce que vous pensez** (prises de position datées, avec leur évolution). C'est le socle du moteur dialectique de 0.8.3 (« le toi d'il y a un an ») et de l'incubateur de 0.9.

### 1.2 Contenu
1. **Unités de pensée** (`src/consolidators/social_semantics.py`, table `social_units`, migration v11), calculées sur CPU :
   - **vos messages seulement** ; une salve de messages consécutifs à moins de `SOCIAL_BURST_MERGE_MIN` (3 min) d'intervalle forme une seule unité ; un message d'un interlocuteur coupe la salve ;
   - filtre anti-bruit : au moins `SOCIAL_MIN_CHARS` (200) caractères, liens seuls écartés (moins de 20 caractères hors URL), messages logistiques écartés (au moins 25 % de mots d'organisation : horaires, trajets, rendez-vous) ;
   - identifiant stable (empreinte du premier message de la salve) ; si un import ultérieur complète une salve, l'unité est mise à jour et **reclassée** ;
   - reconstruite par incrément (conversations touchées depuis le dernier passage) à la fin de `--ingest-social` et chaque nuit ; supprimée avec sa conversation si celle-ci est exclue.
2. **Tagging à trois niveaux** (12B, lots de 15, `SOCIAL_TAG_MAX_PER_NIGHT` = 200 unités par nuit) : pilier, sous-domaine et entités via le registre taxonomique de 0.6.0. La vue « Social » affiche désormais les **sous-domaines de vos messages par interlocuteur** (colonne « Sujets »).
3. **Croyances** (12B, lots de 10, `SOCIAL_BELIEF_MAX_PER_NIGHT` = 60 unités par nuit ; table `beliefs`) :
   - prises de position **explicites** seulement, formulées en thèses courtes avec une position (pour, contre, nuancé) ;
   - une thèse proche d'une croyance du même pilier (recouvrement de mots ≥ 60 %) et de même position ajoute une **source datée** (extrait, date, messagerie) ;
   - une position **contraire et plus récente** crée une nouvelle croyance et marque l'ancienne « révisée » (chaîne de révisions conservée) ; une position contraire plus ancienne est gardée comme source contradictoire ;
   - `00_Meta/Axiomes.md` : croyances actives par pilier, depuis quand, dernière occurrence, nombre de sources, chaîne des révisions, dernier extrait.
4. **Profil de style** (`00_Meta/Profil_Style.md`) :
   - mesures CPU : longueur des phrases (moyenne, médiane), longueur médiane d'un message, connecteurs logiques les plus fréquents (‰), registre (jargon technique, argot, ratio), questions, exclamations, points de suspension, émojis ;
   - synthèse du 12B (registre, structure, argumentation, tics, ce que vous évitez), à partir des mesures et de 30 extraits ;
   - **50 « Gold Examples »** (`SOCIAL_GOLD_EXAMPLES`) : unités les plus denses (variété du vocabulaire × longueur), au plus 5 par sous-domaine et réparties équitablement entre trimestres, classées chronologiquement ;
   - **sans les noms de vos interlocuteurs**.
5. **Lexique personnel** (`00_Meta/Lexique_Personnel.md`) : expressions de 2 à 3 mots de vos messages **et de vos prompts aux IA** (`chat_messages`), au moins 5 fois sur au moins 3 jours ; une expression peut commencer par un mot vide (« du coup », « au final ») mais pas finir par un ; les variantes (forme précédée d'un article, forme longue rare, forme courte toujours employée dans la même forme longue) sont fusionnées ; 60 expressions au plus, chacune **définie selon votre usage** par le 12B, qui peut écarter une suite de mots sans sens propre.
6. **Rythme** : unités chaque nuit (CPU) ; tagging et croyances chaque nuit avec le modèle ; profil de style et lexique tous les `SOCIAL_STYLE_REFRESH_DAYS` (7) jours. En mode CPU, le profil est écrit avec ses mesures et ses Gold Examples, et la synthèse et les définitions sont complétées au prochain passage avec modèle.
7. **Injection dans `00_CORE`** (Drive) : section « Votre voix : style, lexique & axiomes » (titres décalés d'un niveau) : profil (15 Gold Examples au plus), lexique, axiomes **sans extraits** ; catégories `DRIVE_EXCLUDED_TOPICS` retirées (Gold Examples et croyances), noms d'interlocuteurs jamais présents. Désactivable par `DRIVE_INCLUDE_STYLE_PROFILE=false`.

### 1.3 Fichiers modifiés
`src/consolidators/social_semantics.py` (nouveau), `src/database/db_manager.py`, `src/llm/prompts.py`, `src/config.py`, `src/consolidators/night_consolidator.py`, `src/consolidators/drive_compiler.py`, `src/ingestors/social_ingestor.py`, `src/api/server.py`, `src/web_gui/app.js`, `src/web_gui/index.html`, `src/__init__.py`, `start_web_center.bat`, `.env.example`, `tests/test_v082_social_semantics_verification.py` (nouveau).

## 2. VÉRIFICATION

Suite `tests/test_v082_social_semantics_verification.py` (15 tests ; LLM simulé, aiguillé selon le schéma demandé) :
- **Unités** : salve de deux messages fusionnée, interruption par un interlocuteur, lien seul, logistique, message trop court et message d'autrui écartés ; identifiant stable ; incrément et reclassement d'une salve complétée ; suppression avec la conversation.
- **Tagging** : trois niveaux écrits, sous-domaines par interlocuteur.
- **Croyances** : création, ajout de source sur une thèse proche, révision par une position contraire plus récente (chaîne visible dans `Axiomes.md`), réponses hors lot ou trop courtes ignorées, unités marquées examinées.
- **Style et lexique** : mesures (connecteurs, registre, questions, émojis) ; Gold Examples plafonnés par sous-domaine et répartis entre trimestres ; « au final » et « dette technique » retenus, variantes fusionnées, exemples sans doublon ; fichiers écrits sans puis avec modèle.
- **Orchestration** : mode CPU (unités et mesures seulement, synthèse reportée) ; périodicité hebdomadaire du profil.
- **00_CORE** : section présente, croyance d'une catégorie exclue et son Gold Example absents, aucun nom d'interlocuteur, désactivation par réglage.
- Migration v11 ; sujets par interlocuteur échappés dans la vue.

Résultats : **305 passed, 1 skipped** avec `python -m pytest tests`. Aucun fichier de `Vault_Data/` modifié par la suite.

Deux défauts trouvés pendant les tests et corrigés : le lexique écartait toute expression commençant par un mot vide (donc « du coup », « au final », les tics les plus typiques) ; une forme précédée d'un article (« la dette technique ») absorbait la forme nue.

## 3. POINTS D'ATTENTION
- **Volume** : un historique de plusieurs années représente des milliers d'unités ; à 200 par nuit, le tagging initial prend plusieurs nuits, et les croyances suivent les unités classées.
- **Drive** : la section « Votre voix » envoie vers Google Drive des extraits de **vos** messages (Gold Examples) et vos positions, hors catégories exclues. Mettre `DRIVE_INCLUDE_STYLE_PROFILE=false` pour ne rien exporter de tout cela.
- Les croyances reflètent ce que vous avez **écrit**, pas nécessairement ce que vous pensez aujourd'hui : `Axiomes.md` indique pour chacune sa dernière occurrence et ses révisions.
- Les listes de connecteurs, d'argot et de jargon sont des constantes de `social_semantics.py`, à enrichir selon votre vocabulaire.
