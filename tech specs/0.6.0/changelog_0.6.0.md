---
task_id: "EXO-022"
project_id: "exocortex"
component_tag: "taxonomy"
title: "v0.6.0 — Taxonomie fractale : schéma à 3 niveaux (pilier → sous-domaine → entités)"
status: "done"
---
# EXO-022 — v0.6.0 — Taxonomie fractale : schéma à 3 niveaux

## 1. CHANGELOG & SPÉCIFICATIONS TECHNIQUES

### 1.1 Objectif du Patch
Premier lot du Pilier 1 (« Bandeur de Stats ») du plan `Idea vault/Plan_Deploiement_Idees.md`. Les 15 macro-catégories fermées restent le niveau 1 ; ce lot ajoute sous chaque pilier un **niveau 2 (sous-domaine)** borné et un **niveau 3 (entités)** : outils, projets, œuvres, concepts précis. C'est le socle de tous les lots suivants (rétro-classification 0.6.1, vues multi-échelles 0.6.2, tagging des lectures 0.7, logs sociaux 0.8, incubateur 0.9).

### 1.2 Contenu
1. **Migration SQLite v4** (`_apply_migrations`) :
   - colonnes `sub_topic` et `entities_json` sur `raw_activity`, `chat_sessions` et `historical_footprints` ; index `idx_raw_sub_topic (semantic_topic, sub_topic)` ;
   - table `sub_topics` (pilier, sous-domaine, description, statut `active`/`merged`, cible de fusion, première et dernière apparition) ;
   - table `entities` (clé d'alias, nom canonique, alias, pilier/sous-domaine de rattachement, nombre de mentions, première et dernière apparition).
   La migration est idempotente : elle vérifie les colonnes avant de les ajouter.
2. **Normalisation** (`src/config.py`) :
   - `canonical_sub_topic()` : mots ASCII joints par `_`, initiales en majuscule, 4 mots maximum (« rag & vector db » → `Rag_Vector_Db`) ;
   - `match_sub_topic()` : rattachement à un existant par égalité canonique, sinon similarité de Jaccard **sur des mots entiers** (même découpage que `_topic_tokens`, accents ignorés) ;
   - `entity_key()` / `normalize_entity()` : « LanceDB », « lance-db » et « lancedb » partagent une clé ; les termes génériques (« python », « code », « projet »…) sont rejetés.
3. **Registre en base** (`DBManager`) :
   - `resolve_sub_topic(pilier, brut)` : réutilise un sous-domaine proche ; en crée un tant que le pilier en compte moins de `SUB_TOPIC_MAX_PER_MACRO` (10 par défaut) ; au-delà, rattache au plus proche, à défaut à `Divers` (qui ne compte pas dans le plafond). Un sous-domaine fusionné renvoie sa cible (préparé pour le consolidateur 0.6.1). `A_Trier` n'a pas de niveau 2.
   - `register_entities()` : enregistre les entités, cumule les mentions et les alias, renvoie les noms canoniques (8 au plus par élément).
   - `resolve_taxonomy()` combine les deux ; `format_sub_topics_for_prompt()` liste les sous-domaines actifs par pilier.
   - `mark_raw_activities_processed` accepte des tuples `(id, pilier, mode, sous-domaine, entités)` (les triplets historiques restent acceptés) ; `update_session_distillation_metadata` et `set_cluster_topic` reçoivent `sub_topic` et `entities`.
4. **Schémas LLM étendus** (`sub_topic`, `entities`, facultatifs) : `WindowClassification` et `NightConceptSynthesisSchema` (consolidation nocturne), `DistilledConceptSchema` et `BurstTopicItem` (Takeout), `VoiceMemoSchema` (mémos vocaux).
5. **Prompts** : `PROMPT_SUB_TOPIC_RULE` / `build_sub_topic_rule()` (`src/llm/prompts.py`) ajoutent aux prompts de classification, de distillation, de rafales et de mémos la liste des sous-domaines existants de chaque pilier, avec la consigne de réutiliser plutôt que de créer.
6. **Pipelines** : la classification nocturne, la distillation Takeout (4 vagues), la classification des rafales Search/YouTube et les mémos vocaux écrivent les 3 niveaux en base. Le repli heuristique (Ollama absent) laisse le niveau 2 vide, à reprendre par la rétro-classification 0.6.1.
7. **Frontmatter** : `sub_topic` et `entities` ajoutés aux fiches (champs `extra` de `ConceptFrontmatter`) par `taxonomy_frontmatter()`, et omis s'ils sont vides : les fiches existantes ne changent pas.
8. **Configuration** : `SUB_TOPIC_MAX_PER_MACRO` documenté dans `.env.example`.

### 1.3 Fichiers modifiés
`src/__init__.py`, `src/config.py`, `src/database/db_manager.py`, `src/llm/prompts.py`, `src/consolidators/night_consolidator.py`, `src/ingestors/takeout_ingestor.py`, `src/ingestors/voice_ingestor.py`, `src/utils/markdown_io.py`, `src/web_gui/index.html`, `start_web_center.bat`, `.env.example`, `tests/test_v060_taxonomy_verification.py` (nouveau).

## 2. VÉRIFICATION

Suite `tests/test_v060_taxonomy_verification.py` (18 tests) :
- **Migration** : colonnes et tables présentes ; une base remise en v3 est remontée en v4 sans erreur sur les colonnes existantes.
- **Normalisation** : formes canoniques, rattachement par mots entiers (« Dock » ne rejoint pas `Homelab_Docker`), clés d'alias, rejet des entités génériques.
- **Registre** : réutilisation d'un sous-domaine proche, indépendance des piliers, plafond (rattachement au plus proche puis `Divers`), redirection d'un sous-domaine fusionné, unification des alias d'entités et cumul des mentions, bloc de prompt.
- **Pipelines** : classification nocturne (3 niveaux écrits, prompt contenant la consigne), repli heuristique (niveau 2 vide), distillation Takeout (frontmatter et `chat_sessions`), fiche sans niveaux 2/3 inchangée, prompt de distillation, mémo vocal, rafale Search, compatibilité des triplets historiques.

Résultats : **179 passed, 1 skipped** avec `python -m pytest tests`. Aucun fichier de `Vault_Data/` modifié par la suite.

## 3. POINTS D'ATTENTION
- La base réelle passe en v4 au premier démarrage d'un processus de l'Exocortex après la mise à jour (ajout de colonnes, sans réécriture des données).
- L'historique déjà classé n'a pas encore de sous-domaine ni d'entités : c'est l'objet de `--backfill-taxonomy` (0.6.1).
- Le plafond par pilier se règle par `SUB_TOPIC_MAX_PER_MACRO`. Le baisser n'efface rien : les sous-domaines au-delà restent, seules les créations sont bloquées.
- La qualité du niveau 2 dépend du modèle : les premiers jours, la liste des sous-domaines se construit à mesure ; le consolidateur 0.6.1 fusionnera les quasi-doublons.
