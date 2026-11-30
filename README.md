# 🧠 Exocortex & Télémétrie Cognitive

Architecture d'hippocampe artificiel local et de quantification cognitive pour Windows 11, optimisée pour GPU **NVIDIA RTX 4070 Ti Super (16 Go VRAM)**. Version courante : **0.9.6**.

Le système observe l'activité de l'utilisateur sans keylogging, consolide la mémoire par cycles de sommeil paradoxal bi-modèle (Gemma 4 12B/26B et BGE-M3 via Ollama), indexe les concepts dans une base vectorielle embarquée (**LanceDB**), et relie ce coffre aux outils du quotidien : injection pré-prompt par raccourci global, synchronisation Google Drive pour Gemini Web, serveur MCP pour les agents, Kanban de spécifications, Command Center web.

---

## 📐 Architecture

```
  Activité OS ──► Démon de télémétrie (Win32, 0 Mo VRAM) ──┐
  Navigateur  ──► Extension MV3 ──► Récepteur 127.0.0.1:8502 ┤
  Mémos audio ──► voice_inbox/                               ├──► SQLite WAL (24 tables)
  Google Takeout ──► Ingesteur (Gemini, Search, YouTube) ────┤
  Discord / Messenger ──► Ingesteur social (social_raw/) ────┘          │
                                                                       ▼
                     Consolidation nocturne (lancée par le démon après 3 h, verrou VRAM unique)
                     Passe 0 vocal · Passe 1 vision + classification (12B)
                     Lectures & vidéos · Social (style, croyances) · Incubateur d'idées
                     Métriques & tunnels · Passe 2 journaux + fiches (26B/12B)
                     Passe 3 index LanceDB (bge-m3) · Défragmenteur (Sommeil Profond)
                                                                       │
            ┌────────────────────────────┬─────────────────────────────┼────────────────────────┐
            ▼                            ▼                             ▼                        ▼
   Coffre Obsidian (Vault_Data)   Google_Drive_Sync (4 docs)   Command Center Web :8500   Serveur MCP (stdio)
   01_Episodique · 02_Concepts    → Gemini Web App             (+ Streamlit secondaire)   → agents codeurs
   03_Kanban_Specs                                              Kanban · GraphRAG
            ▲
   Injecteur Hippocampe (Ctrl+Alt+Espace) : k-NN LanceDB + wikilinks + télémétrie SQLite
```

### Invariants
- **0 Mo VRAM au repos, un seul modèle à la fois** : déchargement `keep_alive=0` et verrou VRAM **inter-processus** (`_System_Buffer/vram.lock`) partagé par la nuit, l'ingestion, l'API, l'injecteur et le MCP. Sous 8 Go libres (jeu lancé), la nuit tourne en mode CPU et les synthèses LLM sont reportées.
- **Démon sans inférence** : `GetLastInputInfo` pour l'intensité de saisie, dwell time de 20 s, fenêtre close après 5 min sans saisie (60 min en lecture média), écran verrouillé ignoré, capture `.webp` différée après 180 s (dHash anti-doublon).
- **Coffre sans pollution** : historiques YouTube/Search en base uniquement ; corps de fiches sans paraphrase encyclopédique ; télémétrie isolée dans le callout `> [!abstract]-` ; écritures atomiques.
- **Aucune perte silencieuse** : migrations SQLite versionnées (`PRAGMA user_version`), fiches douteuses déplacées dans `02_Concepts/_Quarantine/`, fusions archivées dans `_Archive_Merged/`.

---

## 📁 Arborescence

```text
cerveau-deux/
├── run_exocortex.py                 # Point d'entrée CLI unifié
├── start_exocortex.bat              # Démons silencieux + Command Center Web
├── start_web_center.bat             # Command Center Web seul
├── stop_exocortex.bat               # Arrêt propre (démons, serveur web, Streamlit)
├── requirements.txt · .env.example
├── browser_extension/               # Extension Chrome/Edge MV3 (onglets, chats IA, capture étendue sur activation)
├── src/
│   ├── config.py                    # Réglages Pydantic, taxonomie fermée, vocabulaires partagés
│   ├── api/server.py                # API FastAPI + service du Command Center
│   ├── web_gui/                     # Interface web (index.html, app.js, vendor/)
│   ├── dashboard/app.py             # Dashboard Streamlit (interface secondaire)
│   ├── consolidators/               # night_consolidator, drive_compiler, vault_doctor, graph_defragmenter,
│   │                                #   kanban_engine, taxonomy_consolidator, reading_digest, video_digest,
│   │                                #   social_stats, social_semantics, socratic_engine, idea_incubator
│   ├── daemons/                     # telemetry_daemon, browser_telemetry_receiver,
│   │                                #   git_ide_probe, hippocampus_hotkey
│   ├── database/                    # db_manager (SQLite), vector_store (LanceDB), graph_rag
│   ├── ingestors/                   # takeout_ingestor, takeout_parsers, voice_ingestor, git_history,
│   │                                #   social_parsers, social_ingestor
│   ├── llm/                         # ollama_client (sonde VRAM, verrou, Gemini), prompts
│   ├── mcp/exocortex_mcp_server.py  # 7 outils MCP (FastMCP ou JSON-RPC autonome)
│   └── utils/                       # markdown_io, episodic_journal, cognitive_metrics, privacy,
│                                    #   local_auth, path_safety, atomic_io, lifecycle, scheduler
├── tests/                           # Suites de vérification hermétiques (v0.1.2 → v0.9.6)
├── roadmap/                         # Spécifications, changelogs (etape_1/) et plan Étape 2 (etape_2/)
└── Vault_Data/                      # Coffre Obsidian et données persistantes (hors Git)
    ├── 00_Meta/                     # Profil_Cognitif.md, Taxonomie_Tags.md, bootloader, registre du bruit,
    │                                #   Profil_Style.md, Lexique_Personnel.md, Axiomes.md, Rapports/
    ├── 01_Episodique/               # Journaux quotidiens (sections télémétrie, sessions IA, lectures, notes)
    ├── 02_Concepts/                 # Fiches atomiques, _Archive_Merged/, _Quarantine/
    ├── 04_Sources/                  # Lectures web et vidéos digérées (Web/, YouTube/), table LanceDB `sources`
    ├── 03_Kanban_Specs/             # Specs par projet et AGENT_QUEUE.md (hors Git)
    ├── Google_Drive_Sync/           # 4 méga-documents pour Gemini Web
    └── _System_Buffer/              # telemetry.db, lancedb_store, screen_staging, voice_inbox, jetons
```

Base SQLite (`_System_Buffer/telemetry.db`, schéma versionné par `PRAGMA user_version`, v14) :
- activité et mémoire : `raw_activity`, `daily_metrics`, `chat_sessions`, `chat_messages`, `historical_footprints` ;
- Kanban : `projects`, `kanban_tasks` ;
- taxonomie fractale (0.6) : `sub_topics`, `entities`, `entity_aliases`, `taxonomy_backfill_attempts`, `git_commits` ;
- extension (0.7) : `web_engagement`, `web_highlights`, `web_pages`, `video_watch_sessions`, `youtube_videos` ;
- logs sociaux (0.8) : `social_raw_messages`, `social_hourly_stats`, `social_conversation_stats`, `social_units`, `beliefs` ;
- incubateur (0.9) : `ideas`, `idea_scan_cursor`.

---

## 🚀 Installation & Configuration

### 1. Prérequis
- Windows 10/11 64 bits, Python 3.11+, pilote NVIDIA récent.
- [Ollama](https://ollama.com) avec les modèles `gemma4:12b`, `gemma4:26b-a4b` et `bge-m3` (les deux Gemma peuvent être provisionnés depuis des GGUF locaux de `models/` par `--init-models`).

### 2. Dépendances
```bash
pip install -r requirements.txt
```
`faster-whisper` (transcription des mémos vocaux) est optionnel, voir la fin de `requirements.txt` : sans lui, les mémos attendent dans `voice_inbox/`.

### 3. Serveur Ollama (une fois)
Le budget VRAM du 26B suppose un cache KV quantifié. Ces variables doivent être vues par le **serveur** Ollama : définissez-les au niveau utilisateur puis redémarrez Ollama.
```bat
setx OLLAMA_FLASH_ATTENTION 1
setx OLLAMA_KV_CACHE_TYPE q8_0
setx OLLAMA_MAX_LOADED_MODELS 1
setx OLLAMA_NUM_PARALLEL 1
```
`python run_exocortex.py --init-models` vérifie l'environnement réel du processus serveur et prévient s'il manque une variable.

### 4. Fichier `.env`
Copiez `.env.example` en `.env`. Toutes les variables y sont documentées ; les principales :
```ini
VAULT_ROOT=./Vault_Data
OLLAMA_BASE_URL=http://localhost:11434
MODEL_FAST_VISION=gemma4:12b
MODEL_HEAVY_SYNTHESIS=gemma4:26b-a4b
MODEL_EMBEDDING=bge-m3
VRAM_STRICT_ABORT_FREE_GB=8.0      # sous ce seuil, aucune inférence (mode CPU la nuit)
VRAM_REASONING_MIN_FREE_GB=12.8    # sous ce seuil, le 26B est remplacé par le 12B
OLLAMA_NUM_CTX=16384
TAKEOUT_MODE=web_manual            # ou cloud_api avec GEMINI_API_KEY
HIPPOCAMPUS_HOTKEY=<ctrl>+<alt>+<space>
```

### 5. Extension navigateur
Chargez `browser_extension/` comme extension non empaquetée (`chrome://extensions`, mode développeur). Elle s'authentifie auprès du récepteur local avec un jeton obtenu automatiquement.

- **Par défaut** : onglet actif (URL nettoyée, titre) et échanges sur Gemini, Claude et ChatGPT.
- **Capture étendue** (v0.7.0, désactivée par défaut) : à activer dans la fenêtre de l'extension (icône de la barre d'outils, badge `ON`). Elle mesure l'engagement réel de lecture (temps au premier plan, défilement) et garde les passages sélectionnés plus de 2 s ou copiés. Le script est injecté sur les pages http(s) mais reste inerte tant que la capture n'est pas activée.
- **Pages lues** (v0.7.1) : après une minute de lecture active, le contenu principal est extrait localement (Readability.js embarqué), digéré la nuit en fiche `04_Sources/Web/` et listé dans la section « Lectures & surlignages » du journal. Le texte brut est effacé après `WEB_CONTENT_RETENTION_DAYS` jours.
- **YouTube « Deep Watch »** (v0.7.2) : intervalles réellement vus, vitesse, pauses ; une vidéo vue à 70 % ou 10 min d'affilée voit sa transcription lue depuis la piste de sous-titres du lecteur, digérée la nuit en fiche `04_Sources/YouTube/`. La recherche GraphRAG interroge vos fiches et ces sources (pondérées par `GRAPHRAG_SOURCES_WEIGHT`).
- **Pause 1 h** (badge `II`) : suspend toute la télémétrie de l'extension.
- Jamais de capture en navigation privée (`incognito: not_allowed`), sur les domaines sensibles ni sur les pages dont le titre contient un terme de la liste noire : la liste est servie par le récepteur et appliquée avant tout envoi, puis contrôlée de nouveau à la réception.

---

## 🕹️ Utilisation

### Démarrage en 1 clic
`start_exocortex.bat` vérifie Ollama, démarre le démon de télémétrie et l'injecteur en arrière-plan (`pythonw`), puis ouvre le **Command Center** sur `http://127.0.0.1:8500`. `stop_exocortex.bat` arrête tout proprement : les démons sauvegardent la fenêtre en cours avant de sortir.

### Consolidation nocturne automatique (v0.9.6)
Le démon de télémétrie lance `--consolidate` une fois par jour, à partir de 3 h (`NIGHTLY_CONSOLIDATION_HOUR`), dès que vous êtes inactif depuis 20 minutes (`NIGHTLY_CONSOLIDATION_IDLE_MIN`) : un PC en veille à 3 h consolide à la première pause suffisante. Une seule consolidation tourne à la fois (un second lancement est refusé). La pastille « Nuit » du Command Center indique la dernière consolidation terminée et passe à l'orange au-delà de 36 h. `NIGHTLY_CONSOLIDATION_ENABLED=false` désactive la planification.

### Commandes (`run_exocortex.py`)

| Commande | Action |
|---|---|
| `--init-models` | Vérifie la configuration du serveur Ollama et provisionne les modèles GGUF locaux. |
| `--ingest-takeout [--limit N]` | Ingestion complète Google Takeout (sessions, empreintes, rafales, distillation Delta, journaux). |
| `--import-profile FICHIER` | Importe le profil cognitif renvoyé par Gemini Web (mode `web_manual`). |
| `--ingest-social [--path DOSSIER]` | Importe les exports Discord (paquet officiel) et Messenger (HTML ou JSON) déposés dans `social_raw/` (v0.8.0). |
| `--backfill-taxonomy [--limit N] [--reset-divers]` | Rétro-classe l'historique aux niveaux sous-domaine et entités (reprenable ; `--reset-divers` remet à classer les éléments rangés dans « Divers »). |
| *(MCP)* `start_socratic_session` | Prompt de session socratique sur une idée de l'incubateur (identifiant ou texte) : idée, fiches et sources liées, positions passées, style et lexique (v0.9.1 ; aussi le bouton « Session socratique » de l'onglet Incubateur). |
| *(MCP)* `challenge_idea` | Avocat du diable historique : contre-arguments de « vous d'il y a un an », sourcés par vos fiches, croyances et anciens messages (v0.8.3 ; aussi `POST /api/socratic/challenge` et l'onglet Cartographie). |
| `--daemon` | Démon de télémétrie Win32 (et récepteur de l'extension sur 8502). |
| `--consolidate [--date AAAA-MM-JJ]` | Consolidation nocturne (Passes 0 à 3, lectures, social, incubateur, taxonomie, Git, Drive) ; refusée si une autre tourne déjà. |
| `--ingest-voice` | Transcrit et distille les mémos de `_System_Buffer/voice_inbox/`. |
| `--defrag-graph` | Sommeil Profond : fusions et évolutions d'arbitrage entre fiches proches. |
| `--compile-drive` | Régénère les 4 méga-documents de `Google_Drive_Sync/`. |
| `--hotkey` | Injecteur Hippocampe (raccourci `HIPPOCAMPUS_HOTKEY`). |
| `--web [--port --host]` | Command Center Web (interface principale). |
| `--dashboard` | Dashboard Streamlit (interface secondaire, mêmes requêtes et contrats). |
| `--all` | Démons d'arrière-plan + Command Center au premier plan. |
| `--stop` | Arrêt propre de tous les processus Exocortex. |
| `--mcp-server` | Serveur MCP stdio (7 outils : recherche, fiche, télémétrie, session, file Kanban, avocat du diable, session socratique ; catégories `MCP_EXCLUDED_TOPICS` jamais renvoyées). |
| `--kanban-status` · `--next-task` · `--complete-task ID` | Pilotage du Kanban et de `AGENT_QUEUE.md`. |

### Injecteur Hippocampe
Dans n'importe quelle zone de saisie, tapez votre prompt puis **Ctrl+Alt+Espace** : le texte est capturé, enrichi d'un bloc `<contexte_hippocampe_local>` (fiches proches par k-NN, voisins par wikilinks, heures investies) et réinjecté. Si une consolidation détient le GPU, l'injection est annulée au bout de 3 s plutôt que de bloquer. Test sans clavier :
```bash
python -m src.daemons.hippocampus_hotkey --test "Comment optimiser mon pipeline RAG avec LanceDB ?"
```

### Google Takeout
Placez les exports dans `takeout_raw/` (HTML ou JSON ; les dates JSON en UTC sont converties en heure locale). En mode `web_manual`, suivez `_System_Buffer/takeout_staging/PROMPT_A_COPIER_DANS_GEMINI_WEB.txt` puis importez la réponse avec `--import-profile`. En mode `cloud_api`, distillation et profil passent par Gemini, même Ollama éteint.

### Command Center Web
Neuf vues : chronologie et tunnels d'hyperfocus, cartographie et GraphRAG (avec l'avocat du diable), archéologie longitudinale, rythmes circadiens, explorateur épistémique (chats, empreintes, rafales), studio Kanban (glisser-déposer, création par le titre), échelles et cycles d'obsession, rythmes sociaux, incubateur d'idées. Les modes cognitifs, statuts et topics affichés sont servis par l'API (`/api/meta/vocabulary`) ; les valeurs estimées (journées issues du cold start Takeout) sont signalées.

### Google Drive (Pont B)
`00_CORE_IDENTITE_ET_STYLE.md`, `01_TELEMETRIE_ET_EPISODIQUE_7J.md`, `02_PROJETS_ET_CONCEPTS_ACTIFS.md`, `03_INDEX_GRAPHE_CONCEPTS.md` sont compilés chaque nuit. Les catégories de `DRIVE_EXCLUDED_TOPICS` en sont retirées (fiches, sessions, synthèses du jour), ainsi que les sections privées des journaux (lectures, notes écrites à la main).

---

## 🧪 Tests
```bash
python -m pytest tests
```
La suite est **hermétique** : `tests/conftest.py` redirige coffre, base, Takeout, Ollama et clé Gemini vers des valeurs de test avant tout import, et refuse de démarrer si la configuration pointe vers `Vault_Data`. Aucun test ne lit ni ne modifie vos données.

---

## 🔒 Confidentialité & Sécurité
- **Liste noire ciblée :** fenêtres et onglets de navigation privée, gestionnaires de mots de passe, banques et administrations sont exclus de la télémétrie. La correspondance se fait en mots entiers sur des marques et marqueurs précis, et par domaine sur les URL (`TITLE_BLACKLIST`, `SENSITIVE_DOMAINS`, extensibles via `TITLE_BLACKLIST_EXTRA` et `SENSITIVE_DOMAINS_EXTRA`). Un tour de chat qui divulgue un mot de passe ou une clé d'API est rejeté.
- **Stockage local :** la base SQLite, les vecteurs LanceDB et les notes Markdown restent sur votre machine.
- **Ce qui peut sortir de la machine :**
  - les 4 méga-documents de `Vault_Data/Google_Drive_Sync/`, si ce dossier est synchronisé avec Google Drive puis lu par Gemini Web. Les catégories de `DRIVE_EXCLUDED_TOPICS` (par défaut `Sante_et_Pharmacologie`, `Introspection_et_Neuroatypie`, `Admin_Finance_et_Droit`) en sont retirées : fiches, sessions et synthèses du jour qui les concernent. La section « Votre voix » de `00_CORE` (style, lexique, axiomes) n'exporte que des messages déjà classés hors de ces catégories, et jamais les exemples du lexique (`DRIVE_INCLUDE_STYLE_PROFILE=false` pour ne rien exporter de vos messages) ;
  - ce que lit l'agent connecté au **serveur MCP** (souvent un modèle cloud) : fiches, sessions, télémétrie et extraits de vos messages, hors catégories de `MCP_EXCLUDED_TOPICS` (par défaut celles de Drive) ;
  - le bloc `<contexte_hippocampe_local>` que l'**injecteur** colle à votre demande dans l'application active (souvent une IA en ligne) : il n'est pas filtré par catégorie, et il est exclu de l'historique du presse-papier Windows ;
  - les prompts de session socratique et les context-packs Kanban que vous copiez vous-même ;
  - les sessions envoyées à l'API Gemini si vous activez le mode `TAKEOUT_MODE=cloud_api` avec votre clé ;
  - les fichiers de staging Takeout que vous copiez vous-même dans Gemini Web (mode `web_manual`).
- **Services locaux protégés :** l'API du Command Center (8500) et le récepteur de l'extension (8502) n'écoutent que sur `127.0.0.1`, refusent les origines web tierces (CORS restreint, contrôle de l'en-tête `Host`, requêtes inter-sites `Sec-Fetch-Site` rejetées) et exigent un jeton local (`_System_Buffer/*_token`) pour toute écriture. L'interface web applique une Content-Security-Policy et échappe tout contenu affiché.
