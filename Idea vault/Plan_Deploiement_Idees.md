# Plan de déploiement versionné — Mine d'idées Exocortex (`Idea vault/Ideas.md`)

## Contexte
`Idea vault/Ideas.md` liste 4 piliers + un pipeline de logs sociaux : taxonomie fractale, extension « omnisciente », jumeau socratique, incubateur d'idées. Le code est en v0.5.7 (audit soldé, suite hermétique de 161 tests). Objectif : un plan de déploiement en lots versionnés, **une version mineure par pilier** (0.6 → 0.9), chaque lot livré comme les précédents : commit `X.Y.Z` sur `main`, `roadmap/etape_1/X.Y.Z/changelog_X.Y.Z.md`, suite `tests/test_vXYZ_*.py` hermétique (fixture `exo_env`).

Choix validés avec toi :
- Numérotation : 0.6 taxonomie · 0.7 extension · 0.8 social + jumeau · 0.9 incubateur, patchs `.0/.1/.2…` dans chaque mineure.
- Extension : capture sur tous les sites **avec interrupteur** (pause d'un clic) + liste noire existante toujours appliquée.
- Sources sociales : **paquet de données officiel Discord** (tes messages seulement) + **export HTML Messenger** (les deux côtés).
- Nouvelles visualisations : **Command Center Web uniquement** (Streamlit inchangé).

Ce document est la feuille de route : aucun code n'est encore écrit. Chaque lot sera implémenté sur demande, lot par lot, dans l'ordre ci-dessous.

## Ordre et dépendances
```
0.6 Taxonomie 3 niveaux ──► socle (sub_topic, entités) de tout le reste
   └─► 0.7 Extension (tagging des lectures/vidéos)  ─┐
   └─► 0.8 Social + Jumeau (tagging, profil, axiomes) ┼─► 0.9 Incubateur (idées issues de chats, Discord, vocal + lanceur socratique)
```

## Arbitrages de conception (conflits avec les invariants actuels)
1. **Extension vs v0.5.2 (E6)** : retour à `<all_urls>`, mais content script inerte tant que l'interrupteur n'est pas activé ; jamais de capture sur `SENSITIVE_DOMAINS`, termes `TITLE_BLACKLIST`, fenêtres privées (extension non autorisée en navigation privée) ; textes stockés en local, purgés après digestion (`WEB_CONTENT_RETENTION_DAYS`).
2. **Non-pollution du coffre** (YouTube/Search ne créent pas de fiches, invariant v0.1.2) : les lectures et vidéos regardées vont dans un nouveau dossier `Vault_Data/04_Sources/` (`Web/`, `YouTube/`) et une table LanceDB séparée `sources` ; `02_Concepts/` reste réservé à tes réflexions.
3. **Transcripts YouTube 100 % local** : récupération des sous-titres déjà chargés par le player (piste `timedtext` lue depuis la page) ; `youtube-transcript-api` seulement en repli optionnel désactivé par défaut (requête réseau vers YouTube).
4. **Discord officiel = tes messages uniquement** : stats relationnelles complètes (qui te parle, ratios) pour Messenger ; pour Discord, volume sortant par salon/DM seulement. Documenté dans les vues.
5. **Confidentialité** : nouvelles tables jamais exportées vers Drive ; seuls `Profil_Style.md` et `Lexique_Personnel.md` (tes propres textes) peuvent alimenter `00_CORE`, catégories `DRIVE_EXCLUDED_TOPICS` toujours exclues.
6. **Budget VRAM nocturne** : chaque nouvelle passe LLM s'exécute sous la session VRAM unique de la nuit, respecte le mode CPU (report via `pending_llm_dates`) et a un plafond par nuit (`*_MAX_PER_NIGHT`).

## Lots

### 0.6 — Taxonomie fractale & granularité « Bandeur de Stats » (Pilier 1)
**0.6.0 — Schéma à 3 niveaux**
- Migration SQLite v4 (`_apply_migrations`, `src/database/db_manager.py`) : colonnes `sub_topic`, `entities_json` sur `raw_activity`, `chat_sessions`, `historical_footprints` ; tables `sub_topics` (macro, sub, description, statut, compteurs, plafond `SUB_TOPIC_MAX_PER_MACRO=10`) et `entities` (nom canonique, alias, macro/sub, first_seen, last_seen).
- Schémas LLM étendus (`sub_topic`, `entities`) : `WindowClassification` (`night_consolidator.py`), `DistilledConceptSchema` (`takeout_ingestor.py`), `VoiceMemoSchema`, `BurstTopicItem` ; prompts dans `src/llm/prompts.py` avec la liste des sous-domaines existants du pilier.
- `normalize_sub_topic(macro, brut)` et `normalize_entity()` dans `src/config.py`, réutilisant `_topic_tokens`/`_keyword_matches` (correspondance mots entiers) ; création d'un sous-domaine seulement sous le plafond, sinon rattachement au plus proche.
- Frontmatter : `sub_topic`, `entities` (champs `extra` de `ConceptFrontmatter`, `src/utils/markdown_io.py`).
- Tests : migration, normalisation, plafond, classification nocturne écrit les 3 niveaux.

**0.6.1 — Rétro-classification, gestion des sous-domaines, sources de production**
- `run_exocortex.py --backfill-taxonomy` : reclasse l'historique par lots, reprenable (`sub_topic IS NULL`), sous `llm_client.vram_session()`, plafond par exécution.
- Consolidateur des sous-domaines (nuit, hebdomadaire) : fusion des quasi-doublons (similarité bge-m3 + tokens), renommage, archivage des vides ; journalisé dans `00_Meta/Taxonomie_Tags.md` (niveau 2 ajouté sous chaque pilier).
- Registre d'entités : alias (« LanceDB », « lancedb ») unifiés.
- Table `git_commits` alimentée chaque nuit par `git log` sur les `repo_path` des projets connus (réutiliser `validate_repo_path` et `_query_git_state` de `git_ide_probe.py`) : base des « outputs » de 0.6.2.

**0.6.2 — Visualisation multi-échelle (Command Center)**
- API `/api/telemetry/hierarchy` (Macro → Sous-domaine → Entité/Projet → Mode) ; vue Sunburst/Treemap 4 niveaux avec `ids` hiérarchiques (motif B6 de `renderTreemapChart`, `src/web_gui/app.js`) et zoom au clic.
- Matrice **Consommation vs Cristallisation** par sous-domaine (`src/utils/cognitive_metrics.py`) : inputs = temps exploration/média, empreintes, prompts IA ; outputs = commits, minutes de fiches créées/enrichies, caractères écrits ; ratio et quadrants.
- **Tracker de cycles d'obsession** : série quotidienne d'intensité par sous-domaine/entité, détection de démarrage (intensité des 5 premiers jours), courbe-type personnelle (médiane normalisée des cycles passés), estimation de la saturation et position du sujet courant. Pur CPU (pandas).
- Tests de contrat API ↔ `app.js` comme v0.5.4.

### 0.7 — Extension navigateur « omnisciente » (Pilier 2)
**0.7.0 — Interrupteur, engagement réel, surlignages**
- `browser_extension/popup.html|js` : interrupteur capture on/off + pause 1 h, état dans `chrome.storage`, badge ; manifest `<all_urls>`, `incognito: "not_allowed"`, version 0.7.0.
- Récepteur (`browser_telemetry_receiver.py`) : `GET /config` (liste noire servie à l'extension, jeton), `POST /telemetry/engagement` (scroll max %, vitesse, temps actif réel au premier plan), `POST /telemetry/highlight` (sélection tenue > 2 s ou Ctrl+C, paragraphe de contexte, ≤ 2 000 car.). Réutiliser `is_payload_blacklisted`, `contains_secret_disclosure`, jeton `local_auth`, borne de taille.
- Tables `web_engagement`, `web_highlights` ; rattachement à `raw_activity` par horodatage + exécutable navigateur.

**0.7.1 — DOM Reader local & digestion nocturne**
- Content script : après 60 s actives, extraction du contenu principal avec Readability.js embarqué dans l'extension (Apache 2.0) → `POST /telemetry/page_content` ; table `web_pages` (dédoublonnage par hash d'URL normalisée, texte borné).
- Nouvelle passe nocturne « Lectures » (12B, plafond `WEB_DIGEST_MAX_PER_NIGHT`) : résumé, macro/sous-domaine/entités, notes `04_Sources/Web/` et table LanceDB `sources` ; section `lectures` du journal via `write_journal_section` (`src/utils/episodic_journal.py`) ; purge du texte brut après `WEB_CONTENT_RETENTION_DAYS`.
- Surlignages du jour listés dans la section et liés à la source.

**0.7.2 — YouTube « Deep Watch »**
- Sonde `<video>` sur les pages YouTube : durée, intervalles réellement vus, `playbackRate`, pauses → `POST /telemetry/video_watch` ; table `video_watch_sessions` reliée à `historical_footprints`.
- Si vu ≥ 70 % ou ≥ 10 min continues : transcript lu depuis la piste de sous-titres du player → `POST /telemetry/transcript` ; repli optionnel `youtube-transcript-api` (désactivé par défaut).
- Nuit : tagging 3 niveaux, note `04_Sources/YouTube/` avec `origin: ["youtube_watched"]`, indexation LanceDB `sources` ; GraphRAG (`graph_rag.py`) interroge `concepts` + `sources` avec une pondération.

### 0.8 — Logs sociaux & Jumeau Socratique (Pilier 3 + pipeline)
**0.8.0 — Ingestion brute universelle**
- Parseurs `src/ingestors/social_parsers.py` : Discord officiel (`messages/index.json`, `messages/c*/channel.json` + `messages.json` ou `messages.csv`) ; Messenger HTML (`messages/inbox/*/message_*.html`, dates françaises via `parse_date_pair` de `takeout_parsers.py`).
- Table `social_raw_messages` (source, message_id unique, timestamp, author, is_me, content, conversation, type dm/groupe/serveur) ; identité par `SOCIAL_MY_NAMES` ; exclusions `SOCIAL_EXCLUDED_CONVERSATIONS` ; CLI `--ingest-social` (dossier `social_raw/` dans `.gitignore`).

**0.8.1 — Passe 1 : statistiques & rythmes sociaux**
- Tables d'agrégation `social_hourly_stats`, `social_conversation_stats` (CPU, rejouées par incrément).
- API + vue web « Social » : heatmap sociale vs heures de code (`raw_activity` production), ratios par interlocuteur (Messenger complet, Discord sortant), phases « burst social / ermite », corrélation pics sociaux ↔ production du jour (`daily_metrics`) = indice de procrastination ou de validation.

**0.8.2 — Passe 2 : sémantique, style, lexique, axiomes**
- Filtre anti-bruit : `is_me = 1`, salves consécutives fusionnées (< 3 min), ≥ `SOCIAL_MIN_CHARS` (200), liens seuls et logistique écartés.
- Tagging 3 niveaux par lots LLM (sous-domaines par interlocuteur dans la vue Social).
- `00_Meta/Profil_Style.md` : métriques CPU (longueur de phrase, connecteurs, ratio jargon/argot) + synthèse LLM + 50 « Gold Examples » (score densité/diversité/période).
- `00_Meta/Lexique_Personnel.md` : expressions récurrentes (n-grammes sur tes messages + prompts IA, hors mots vides) définies par LLM.
- Table `beliefs` + `00_Meta/Axiomes.md` : prises de position datées, sources, évolution ; injection dans `00_CORE` via `DriveCompiler` (filtrage `DRIVE_EXCLUDED_TOPICS`).

**0.8.3 — Moteur dialectique & métacognition**
- **Avocat du diable historique** : `POST /api/socratic/challenge` + outil MCP `challenge_idea` + bouton web : GraphRAG + `beliefs` + messages d'au moins N mois → contre-arguments du « toi d'il y a un an » (26B, verrou VRAM interactif).
- **Rapport mensuel de biais** : 1er du mois dans `consolidate()`, à partir de la matrice 0.6.2, des cycles d'obsession et des commits → `00_Meta/Rapports/Biais_AAAA-MM.md`.
- **Question socratique du matin** : champ `socratic_question` dans `ExecutiveBootloaderSchema` (`night_consolidator.py`), section dédiée de `00_BOOTLOADER_DEMAIN.md`.

### 0.9 — Incubateur d'idées zéro-friction (Pilier 4)
**0.9.0 — Alimentation passive**
- Table `ideas` (titre, pitch, macro/sous-domaine, sources, mentions, first/last_seen, statut inbox/incubation/promue/archivée).
- Extraction nocturne depuis chats live, messages sociaux filtrés (0.8.2), mémos vocaux et open loops du bootloader ; dédoublonnage par similarité bge-m3 + titre ; remplace l'injection directe des open loops en `radar`.
- Vue web « Incubateur » groupée Macro → Sous-domaine ; promotion en tâche Kanban d'un clic (`kanban_engine.create_task`).

**0.9.1 — Lanceur de session socratique & Kanban allégé**
- Un clic sur une idée : prompt = idée + notes et sources liées (GraphRAG) + mentions passées + profil de style, lexique, axiomes ; copie presse-papier (motif `build_sota_context_pack_prompt`) + outil MCP `start_socratic_session`.
- Kanban : glisser-déposer entre colonnes (absent depuis v0.5.0) et création de ticket réduite au titre.

## Fichiers clés touchés (récurrents)
`src/database/db_manager.py` (migrations v4+), `src/config.py`, `src/llm/prompts.py`, `src/consolidators/night_consolidator.py`, `src/daemons/browser_telemetry_receiver.py`, `browser_extension/*`, `src/api/server.py`, `src/web_gui/app.js|index.html`, `src/utils/cognitive_metrics.py`, `src/consolidators/drive_compiler.py`, nouveaux `src/ingestors/social_parsers.py`, `src/ingestors/social_ingestor.py`, `src/consolidators/socratic_engine.py`, `src/consolidators/idea_incubator.py`.

## Vérification (par lot)
- `python -m pytest tests` hermétique, nouvelle suite `tests/test_vXYZ_*.py` par version (fixtures synthétiques : exports Discord/Messenger générés, pages HTML de test, LLM simulé).
- Tests de contrat API ↔ `app.js` pour chaque nouvelle vue ; rendu dans Chrome headless sous CSP.
- Extension : tests du récepteur (jeton, liste noire, tailles) + vérification manuelle de l'interrupteur dans Chrome.
- Aucune écriture dans `Vault_Data/` réel pendant les tests ; changelog `roadmap/etape_1/X.Y.Z/` et commit `X.Y.Z` à chaque lot.
