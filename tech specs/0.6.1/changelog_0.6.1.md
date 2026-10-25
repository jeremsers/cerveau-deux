---
task_id: "EXO-023"
project_id: "exocortex"
component_tag: "taxonomy"
title: "v0.6.1 — Rétro-classification, consolidation des sous-domaines et historique Git"
status: "done"
---
# EXO-023 — v0.6.1 — Rétro-classification, consolidation des sous-domaines et historique Git

## 1. CHANGELOG & SPÉCIFICATIONS TECHNIQUES

### 1.1 Objectif du Patch
Deuxième lot du Pilier 1. La v0.6.0 a posé les niveaux 2 et 3 pour les nouvelles données ; ce lot les étend à **l'historique** (`--backfill-taxonomy`), **entretient** la taxonomie dans le temps (fusion des quasi-doublons, archivage, unification des entités), la rend **lisible** dans `00_Meta/Taxonomie_Tags.md`, et collecte les **commits Git** des projets suivis, qui serviront d'« outputs » à la matrice Consommation vs Cristallisation (0.6.2).

### 1.2 Contenu
1. **Migration SQLite v5** : colonne `sub_topics.merged_at` ; table `entity_aliases` (clé absorbée → entité cible) ; table `git_commits` (dépôt, hash, projet, horodatage local, auteur, `is_me`, sujet, fichiers, insertions, suppressions, pilier et sous-domaine à remplir en 0.6.2).
2. **Rétro-classification** (`src/consolidators/taxonomy_consolidator.py`, `python run_exocortex.py --backfill-taxonomy [--limit N]`) :
   - éléments déjà rangés dans un pilier mais sans sous-domaine : signatures d'activité (exécutable + titre, les plus longues d'abord), sessions distillées, rafales Search/YouTube ; `A_Trier` est exclu ;
   - lots de 20 éléments par appel au 12B, avec la liste des sous-domaines existants ; le pilier n'est jamais modifié ;
   - au plus `TAXONOMY_BACKFILL_MAX_PER_RUN` éléments (2 000) par exécution ; **reprenable** : un élément traité a un sous-domaine et ne revient plus ;
   - un élément lu par le modèle sans sous-domaine proposé va dans `Divers` ; un lot en échec reste à traiter ;
   - sous `llm_client.vram_session()` ; si le GPU est pris ou Ollama absent, repli CPU qui ne rattache qu'aux sous-domaines existants dont tous les mots figurent dans le texte (aucune création).
3. **Consolidation hebdomadaire** (`maintain_taxonomy`, appelée chaque nuit par `consolidate()`, effective tous les `TAXONOMY_CONSOLIDATION_INTERVAL_DAYS` jours) :
   - fusion des sous-domaines d'un même pilier dont les mots racinisés (singulier/pluriel) coïncident ou se recouvrent à 50 %, sinon dont la similarité bge-m3 dépasse `SUB_TOPIC_MERGE_SIMILARITY` (0,9 ; embeddings ignorés en mode CPU) ; le moins utilisé rejoint le plus utilisé ;
   - `merge_sub_topic` déplace activités, sessions, empreintes, commits et entités, redirige les fusions antérieures, et la forme absorbée renvoie ensuite vers la cible (`resolve_sub_topic`) ; la même méthode sert au renommage ;
   - archivage des sous-domaines sans élément depuis `SUB_TOPIC_ARCHIVE_DAYS` (30) ; un sous-domaine archivé redevient actif s'il est de nouveau proposé ;
   - entités : « Agent » / « Agents » unifiés (alias et mentions cumulés, clé absorbée redirigée) ; une entité citée deux fois dans un même élément ne compte qu'une mention ; `entity_alias_map()` permet d'agréger les mentions écrites avant une fusion.
4. **Document `00_Meta/Taxonomie_Tags.md` à deux niveaux** : sous chaque pilier, ses sous-domaines actifs avec le nombre d'éléments rattachés, puis le journal des fusions. Réécrit chaque nuit, après la rétro-classification, et par le Vault Doctor (qui ne l'écrase plus avec les seuls piliers lorsque la base est disponible).
5. **Export Drive** : `00_CORE` rend la taxonomie depuis la base **sans le niveau 2 des catégories `DRIVE_EXCLUDED_TOPICS`** et sans le journal des fusions ; repli sur le fichier si la base est indisponible.
6. **Historique Git** (`src/ingestors/git_history.py`) : chaque nuit, `git log --all --no-merges --numstat` (sans fenêtre console) sur le `repo_path` validé (`validate_repo_path`) de chaque projet connu, depuis le dernier commit enregistré, ou `GIT_HISTORY_INITIAL_DAYS` (365) jours la première fois. Les commits d'autres auteurs sont gardés mais marqués `is_me = 0` (identité : `user.email` / `user.name` du dépôt et `GIT_MY_EMAILS`). Dédoublonnage par dépôt + hash.
7. **Configuration** : nouveaux réglages documentés dans `.env.example`.

### 1.3 Fichiers modifiés
`src/__init__.py`, `src/config.py`, `src/database/db_manager.py`, `src/llm/prompts.py`, `src/consolidators/taxonomy_consolidator.py` (nouveau), `src/ingestors/git_history.py` (nouveau), `src/consolidators/night_consolidator.py`, `src/consolidators/vault_doctor.py`, `src/consolidators/drive_compiler.py`, `src/ingestors/takeout_ingestor.py`, `run_exocortex.py`, `src/web_gui/index.html`, `start_web_center.bat`, `.env.example`, `tests/test_v061_taxonomy_maintenance_verification.py` (nouveau).

## 2. VÉRIFICATION

Suite `tests/test_v061_taxonomy_maintenance_verification.py` (17 tests) :
- **Migration v5** : tables et colonne présentes.
- **Rétro-classification** : une signature répétée traitée en un appel et écrite sur toutes ses lignes ; `A_Trier` ignoré ; second passage sans appel (reprise) ; élément sans proposition → `Divers` ; lot en échec laissé en attente ; repli CPU sans création de sous-domaine ; limite par exécution respectée, puis sessions et rafales couvertes ; commande CLI déclarée.
- **Consolidation** : doublon singulier/pluriel fusionné et redirigé ; synonymes fusionnés par embeddings (vecteurs simulés) ; sous-domaine vide ancien archivé puis réactivé ; entités unifiées avec redirection des mentions futures ; périodicité hebdomadaire.
- **Documents** : niveau 2 et journal des fusions ; Drive sans le niveau 2 d'une catégorie exclue (rendu et `00_CORE` compilé) ; Vault Doctor conservant le niveau 2.
- **Git** : analyse `--numstat` (fichiers binaires, fuseaux) ; collecte réelle sur un dépôt temporaire à deux auteurs : 2 commits, 1 à l'utilisateur, dépôt invalide ignoré, second passage sans doublon.

Résultats : **196 passed, 1 skipped** avec `python -m pytest tests`. Aucun fichier de `Vault_Data/` modifié par la suite.

## 3. POINTS D'ATTENTION
- Lancer `python run_exocortex.py --backfill-taxonomy` plusieurs fois pour couvrir tout l'historique (2 000 éléments par passage, environ 100 appels au 12B). La commande prend le verrou VRAM : ne pas la lancer pendant la consolidation nocturne.
- La base réelle passe en v5 au premier démarrage d'un processus après la mise à jour.
- Le projet `exocortex` créé par défaut pointe vers ce dépôt : ses commits sont collectés dès la première nuit. Pour un autre dépôt, renseigner son `repo_path` dans le Kanban.
- Si vos commits utilisent plusieurs adresses e-mail, les lister dans `GIT_MY_EMAILS`, sinon ceux d'une autre adresse sont comptés comme ceux d'un tiers.
- Les fusions sont définitives (aucune séparation automatique) mais tracées dans le journal de `Taxonomie_Tags.md`.
