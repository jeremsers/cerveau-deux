# Audit Exocortex — conformité specs ↔ code et revue complète

Oct 24, 2026 · @jiji

## Synthèse

La codebase fait bien ce que les specs annoncent dans ses grandes lignes : les sept modules existent, la logique métier est réelle (plus aucune simulation depuis v0.1), et l'architecture d'inférence sous contrainte VRAM est aboutie. Sur 110 fonctionnalités annoncées de v0.0 à v0.5.0, j'en compte 58 conformes et 32 partielles ; 9 sont absentes ou cassées et 4 ont régressé. L'écart se creuse sur les versions récentes (Kanban, vocal, MCP, interface web), là où les modules sont corrects isolément mais où l'assemblage n'est pas testé.

Trois choses méritent ton attention avant toute nouvelle fonctionnalité, parce qu'elles détruisent des données en silence, et je les ai reproduites :

1. **Le nettoyage au démarrage efface tes sessions récentes (A1).** `init_db()` supprime à chaque lancement les sessions courtes ; les mémos vocaux et les chats capturés en direct, qui commencent à un seul tour, disparaissent avant d'avoir grossi. C'est la cause de 3 des 4 régressions.
2. **Mettre à jour un projet efface ses tâches (A2),** et le Vault Doctor supprime définitivement des notes hors de son périmètre (A6), fusion comprise, qui peut écraser une note tierce (A7).
3. **L'interface web expose tout ça sans barrière (D1, D2) :** CORS ouvert avec credentials et rendu HTML non échappé, sur des données très personnelles. La permission Local Network Access de Chrome atténue, sans remplacer, une vérification côté serveur.

À côté de ça, deux fonctions annoncées ne tournent pas : la distillation des mémos vocaux appelle une méthode qui n'existe pas (B12), et les KPIs du jour de l'interface web retombent à 0 dès la première nuit (B1). Aucun de ces points ne remet en cause l'architecture : ce sont des correctifs ciblés, organisés en lots plus bas, du plus destructeur au plus cosmétique.

Le reste du document détaille chaque constat avec sa preuve, sa référence `fichier:ligne` (numérotation de l'export) et un correctif proposé. La colonne Statut des tableaux est modifiable : tu peux t'en servir comme suivi.

## Méthode et limites

Chaque constat porte un niveau de preuve explicite, pour que tu saches ce qui est établi et ce qui reste une hypothèse.

- **Reproduit** : exécuté ici, sur une copie de la codebase extraite de l'export repomix, avec une base et un coffre temporaires.
- **Lu** : déduit de la lecture du code, avec la référence `fichier:ligne` (numérotation de l'export repomix).
- **À vérifier** : dépend de ton environnement (Windows, version d'Ollama, modèles installés, tes données) et ne peut pas être tranché d'ici.

Périmètre : tout l'export (src/, tests/, browser\_extension/, scripts .bat, tech specs v0.0 → v0.5.0, README, documentation fonctionnelle). Tout tourne sous Linux, sans GPU ni Ollama, avec des substituts pour les API Win32. FastAPI et LanceDB n'étant pas installables ici, une couche minimale sur Starlette et un faux magasin vectoriel les remplacent ; le routage et le CORS restent ceux de Starlette, que FastAPI réutilise.

## Matrice de conformité

Sur 110 fonctionnalités annoncées de v0.0 à v0.5.0, 58 sont conformes, 32 partielles et 9 absentes ou cassées ; 4 ont régressé et 6 ont été remplacées par une version ultérieure. Trois des quatre régressions ont une seule cause : le nettoyage de v0.1.3, exécuté à chaque démarrage, efface les sessions live et vocales (A1).

La colonne Statut est un menu modifiable, utilisable comme suivi des corrections. Les codes (A1, B12…) renvoient aux constats des sections suivantes.

### Socle et ingestion : v0.0 à v0.1.3

| Version | Fonctionnalité annoncée | Statut | Écart constaté |
| --- | --- | --- | --- |
| v0.0 | Exclusion mutuelle VRAM (`keep_alive=0` en fin de lot) | Partiel | Tenue dans un processus, pas entre processus (C8) ; variables Ollama sans effet (C1). |
| v0.0 | Sonde VRAM pynvml, seuils 8 / 14,5 Go | Remplacé | Seuil de 12,8 Go depuis v0.1.1 ; repli à 16 Go libres trop optimiste (C6). |
| v0.0 | Backend llama-server avec `--override-tensor` | Partiel | Client compatible OpenAI présent ; le lancement et les regex restent hors du code. |
| v0.0 | Schéma SQLite (4 tables, WAL) | Conforme | Étendu depuis (chat\_messages, tables Kanban). |
| v0.0 | Sessionisation à 120 min, filtre anti-bruit | Remplacé | 45 min depuis v0.1.4 ; filtre « ou » depuis v0.1. |
| v0.0 | Fichiers de staging (prompts seuls, lots) | Conforme | Aucun écart relevé. |
| v0.0 | Passe 2 web\_manual : profil et taxonomie | Partiel | Prompt généré, réponse jamais réimportée (B15). |
| v0.0 | Passe 2 cloud\_api : profil automatique | Absent ou cassé | Le profil reste un gabarit codé en dur (B15). |
| v0.0 | Passe 3 : distillation atomique et LanceDB | Conforme | Voie cloud conditionnée à Ollama (B14). |
| v0.0 | Multi-Takeout : table, jointure \[-60 ; +30 min\], non-pollution | Conforme | Rattachement au premier venu ; fuseaux mélangés (A12). |
| v0.0 | Rafales de 5 événements ou plus : topic par le 12B | Absent ou cassé | Aucun topic attribué (B11). |
| v0.0 | Démon : polling 2 s, liste noire, GetLastInputInfo, dwell 20 s | Conforme | Liste noire trop large (D7) ; inactivité non découpée (A5). |
| v0.0 | OCR CPU sans image sur disque | Remplacé | Remplacé par des captures .webp différées (A4). |
| v0.0 | Classification nocturne par signatures | Conforme | 500 activités au plus par nuit (A11). |
| v0.0 | Tunnels d'hyperfocus, tolérance de 120 s | Partiel | Ni seuil de trou ni seuil d'inactivité, une seule interruption tolérée (A5). |
| v0.0 | Journal quotidien avec chronologie des tunnels | Partiel | Seul le tunnel maximal y figure ; collision avec le cold start (A10). |
| v0.0 | Fiches au-delà de 45 min et mise à jour LanceDB | Conforme | Crée aussi des fiches « Non\_Classe » (A11). |
| v0.0 | Déclenchement planifié (03h00, verrouillage) | Absent ou cassé | Déclenchement manuel uniquement (CLI, bouton web). |
| v0.0 | 4 méga-fichiers Google Drive | Conforme | Aucun filtre de catégories (D6). |
| v0.0 | Alt+Espace : copie, bge-m3 top 5, injection | Partiel | Extraits de 700 caractères au lieu des notes complètes ; voir E1 et E2. |
| v0.0 | Option CF\_HDROP (note en pièce jointe) | Absent ou cassé | Aucune trace dans le code. |
| v0.0 | Injection en moins de 100 ms | À vérifier | bge-m3 rechargé à chaque appel (C12) : à mesurer. |
| v0.0 | Dashboard : KPIs, heatmaps, treemap, demi-vie, rabbit holes | Partiel | Heatmap calendaire absente ; record d'hyperfocus global, pas hebdomadaire. |
| v0.0 | Gabarit de note (frontmatter et callout) | Conforme | Étendu (session\_id, distillation\_status). |
| v0.1 | Correctif du crash `run_daemon` | Conforme | Aucun écart relevé. |
| v0.1 | Suppression des vecteurs SHA-256 factices | Conforme | Aucun écart relevé. |
| v0.1 | Nettoyage des dumps, durée par intervalles plafonnés | Conforme | Aucun écart relevé. |
| v0.1 | Dates sans repli `datetime.now()` (Gemini) | Conforme | Fuseaux non normalisés (A12). |
| v0.1 | Filtre anti-bruit « ou » | Conforme | Aucun écart relevé. |
| v0.1 | Distillation DistilledConceptSchema, mise à jour de chat\_sessions | Conforme | Aucun écart relevé. |
| v0.1 | Taxonomie émergente | Remplacé | Remplacée par la taxonomie fermée en v0.1.2. |
| v0.1 | Vraie Passe 2 LLM (journal et fiches) | Partiel | Les chats du jour ne sont pas fournis au LLM. |
| v0.1 | Arrêt propre sans activité | Conforme | Aucun écart relevé. |
| v0.1.1 | Seuil de 12,8 Go, TAKEOUT\_MAX\_DISTILL\_SESSIONS | Conforme | Aucun écart relevé. |
| v0.1.1 | Variables OLLAMA\_\* dans le .bat | Partiel | Présentes, sans effet sur le serveur (C1). |
| v0.1.1 | Provisioning GGUF appelé (CLI, nuit, Takeout) | Conforme | Ancien format de /api/create, repli CLI (C9). |
| v0.1.1 | Modelfile à num\_ctx 8192 | Remplacé | 16384 depuis v0.1.3. |
| v0.1.1 | keep\_alive « 5m » en boucle, déchargement en sortie | Partiel | Le défragmenteur recharge le 26B à chaque paire (C3). |
| v0.1.1 | `is_cloud_available`, appel cloud corrigé | Conforme | Conditionné à Ollama (B14). |
| v0.1.1 | Dates YouTube et Search sans `datetime.now()` | Conforme | Aucun écart relevé. |
| v0.1.1 | Débridage, 26B en local, sync LanceDB et Drive en fin | Conforme | Aucun écart relevé. |
| v0.1.1 | CLI --init-models, --ingest-takeout --limit | Conforme | Aucun écart relevé. |
| v0.1.2 | Taxonomie fermée à 16 catégories, normalisation | Partiel | Normalisation par sous-chaînes (B17). |
| v0.1.2 | Décodage contraint par schéma JSON | Conforme | Aucun écart relevé. |
| v0.1.2 | Retry adaptatif à 3 niveaux | Remplacé | Remplacé par les vagues de v0.1.3. |
| v0.1.2 | Moteur Delta, scan des faux succès | Partiel | Purge appliquée à toutes les notes (A6). |
| v0.1.2 | Quarantaine A\_Trier | Conforme | Purgée au run suivant, par conception. |
| v0.1.2 | Retrait de YouTube et Search des fiches | Conforme | Aucun écart relevé. |
| v0.1.2 | Registre du bruit, misc\_noise jamais resoumis | Régressé | Statut écrasé à la réingestion (A3). |
| v0.1.2 | Table chat\_messages | Conforme | turn\_index part de 1 (Takeout) ou de 0 (live, vocal). |
| v0.1.2 | Cold start épisodique et daily\_metrics | Partiel | Ratios fixes (A9) ; collision des journaux (A10). |
| v0.1.2 | Barres de progression tqdm | Conforme | Aucun écart relevé. |
| v0.1.3 | Distillation en 3 vagues sans ping-pong | Conforme | Aucun écart relevé. |
| v0.1.3 | Purge puis report si VRAM sous 8 Go (Vague 1) | Absent ou cassé | NameError au lieu du report (B13). |
| v0.1.3 | Thinking en Vague 1, think=False en Vagues 2 et 3 | Partiel | Activation non vérifiée (C4). |
| v0.1.3 | `repair_truncated_json` | Conforme | Aucun écart relevé. |
| v0.1.3 | `force_clear_vram` | Conforme | Décharge aussi les modèles des autres applications (C7). |
| v0.1.3 | Déduplication des empreintes (index unique) | Conforme | Dédoublonnage rejoué à chaque démarrage. |
| v0.1.3 | chat\_sessions limitées aux sessions qualifiées | Régressé | Le nettoyage tourne à chaque démarrage et efface live et vocal (A1). |
| v0.1.3 | Sessions terminées déduites des fichiers valides | Partiel | Part aussi des statuts en base. |
| v0.1.3 | Protection anti-écrasement par A\_Trier | Conforme | Aucun écart relevé. |
| v0.1.3 | Purge des notes tronquées | Partiel | Critère appliqué à toutes les notes (A6). |

### Modules et interfaces : v0.1.4 à v0.5.0

| Version | Fonctionnalité annoncée | Statut | Écart constaté |
| --- | --- | --- | --- |
| v0.1.4 | Inactivité 45 min, capture à 180 s | Conforme | Aucun écart relevé. |
| v0.1.4 | Anti-collision des slugs, clé LanceDB par slug | Conforme | Aucun écart relevé. |
| v0.1.4 | Passe 2 : schéma structuré et matcher CPU | Conforme | Aucun écart relevé. |
| v0.1.4 | Enrichissement d'une fiche existante | Partiel | Durée non réajustée, sections dupliquées (A13). |
| v0.1.4 | Dashboard : KPIs corrigés, onglet 5 | Conforme | Aucun écart relevé. |
| v0.2.0 | Tables projects et kanban\_tasks, IDs séquentiels | Conforme | Aucun écart relevé. |
| v0.2.0 | Création ou mise à jour d'un projet | Absent ou cassé | La mise à jour supprime ses tâches (A2). |
| v0.2.0 | Context-pack, ingestion de spec, AGENT\_QUEUE.md | Conforme | Chemins non validés (D3). |
| v0.2.0 | Onglet Kanban Streamlit | Conforme | Aucun écart relevé. |
| v0.2.0 | CLI --kanban-status, --next-task, --complete-task | Conforme | Aucun écart relevé. |
| v0.2.1 | markdown\_io (PyYAML, aller-retour) | Conforme | Écriture non atomique (G6). |
| v0.2.1 | Enrichissement idempotent, delta si la durée change | Partiel | Delta non appliqué (A13). |
| v0.2.1 | Matcher BM25 | Conforme | Aucun écart relevé. |
| v0.2.1 | Découpage takeout\_parsers et vault\_doctor | Conforme | Aucun écart relevé. |
| v0.2.1 | Presse-papier non destructif, DPI et mss | Conforme | Aucun écart relevé. |
| v0.2.1 | Requêtes analytiques dans db\_manager, `render_dashboard()` | Conforme | Le dashboard ouvre pourtant la base en écriture (G1). |
| v0.2.1 | Tests hermétiques | Conforme | Aucun écart relevé. |
| v0.2.2 | GraphRAG : hop 0, hop 1, traces épisodiques | Conforme | Index reconstruit à chaque requête API (C12). |
| v0.2.2 | Serveur MCP, 5 outils, double chemin | Partiel | Noms d'outils différents selon le chemin (B10). |
| v0.2.2 | --mcp-server, logs sur stderr | Conforme | Aucun écart relevé. |
| v0.3.0 | Bootloader et open loops dédupliqués | Conforme | Entrée : 15 dernières activités, pas les 2 dernières heures. |
| v0.3.0 | DriftGuard (zapping, dérive média, cooldown) | Partiel | Condition « après un tunnel » absente (E3). |
| v0.3.0 | Affichage Streamlit (expander, alerte de moins de 60 min) | Partiel | Expander lié à toute la base (B8). |
| v0.3.5 | Sonde Git/IDE (cache 30 s, timeout 0,5 s) | Partiel | Résolution du dépôt peu fiable (E5). |
| v0.3.5 | Récepteur 8502 en loopback, liste noire | Partiel | Sans authentification ; URL rattachée à toute fenêtre (D4). |
| v0.3.5 | Capture live idempotente des chats | Régressé | Sessions effacées au démarrage suivant (A1) ; voir A14. |
| v0.3.5 | Extension Manifest V3 | Conforme | Content script sur tous les sites (E6). |
| v0.3.5 | url\_or\_path renseigné | Partiel | Stocké, jamais affiché (B4). |
| v0.4.0 | Sas vocal CPU int8, archivage dans processed/ | Conforme | Aucun écart relevé. |
| v0.4.0 | Session vocale en base | Régressé | Effacée au démarrage suivant (A1). |
| v0.4.0 | Distillation vocale par le pipeline structuré | Absent ou cassé | Méthode inexistante, topic figé (B12). |
| v0.4.0 | Défragmenteur : seuils, décision 26B, archive, wikilinks | Partiel | Voir A7, A8 et B18. |
| v0.4.0 | Callout « Évolution d'arbitrage » idempotent | Conforme | Aucun écart relevé. |
| v0.4.1 | Pas d'auto-fusion, sync vectorielle différée | Conforme | 26B rechargé à chaque paire (C3). |
| v0.4.1 | Passe 0 vocale dans la nuit | Conforme | Aucun écart relevé. |
| v0.4.1 | Reconsolider les dates aux nouvelles activités | Partiel | Seules les dates sans journal et la plus récente (A11). |
| v0.4.1 | Bootloader sur la date la plus récente | Conforme | Aucun écart relevé. |
| v0.4.1 | Filtres de statut alignés, résumé live initialisé | Conforme | Côté Streamlit ; régressé côté web (B5). |
| v0.5.0 | API REST : routes annoncées | Conforme | Toutes présentes. |
| v0.5.0 | CORS limité au dev local | Absent ou cassé | « \* » avec credentials (D1). |
| v0.5.0 | Bandeau : VRAM, Ollama, DriftGuard, bootloader | Partiel | DriftGuard jamais affiché (B3) ; cases à cocher inactives (à vérifier). |
| v0.5.0 | Vue 1 : KPIs, Gantt, tunnels, table avec url\_or\_path | Absent ou cassé | KPIs à 0 (B1), url\_or\_path absent (B4), modes (B2). |
| v0.5.0 | Vue 2 : treemap, donut, GraphRAG visuel | Partiel | Treemap sans ids (B6). |
| v0.5.0 | Vues 3 et 4 : archéologie, rythmes circadiens | Partiel | Diagnostic codé en dur (B9). |
| v0.5.0 | Vue 5 : recherche à 250 ms, modale, empreintes | Partiel | Filtres (B5) ; XSS (D2). |
| v0.5.0 | Vue 6 : Kanban en 1 clic ou glisser-déposer | Partiel | Glisser-déposer absent. |
| v0.5.0 | Remplacement de Streamlit | Partiel | Les deux interfaces coexistent (G3). |
| v0.5.0 | fastapi et uvicorn déclarés, option --web | Conforme | Aucun écart relevé. |

## Intégrité et cycle de vie des données

Quatre mécanismes suppriment ou écrasent des données sans prévenir : le nettoyage au démarrage (A1), la mise à jour d'un projet (A2), le Vault Doctor (A6) et la fusion du défragmenteur (A7). Tous sont reproduits sur une base et un coffre temporaires, et chacun se corrige localement, sans refonte.

Les autres constats faussent les métriques ou font tourner le LLM pour rien, sans perte définitive.

| ID | Constat et impact | Gravité | Preuve | Correctif proposé | Réf. |
| --- | --- | --- | --- | --- | --- |
| A1 | `init_db()` supprime à chaque démarrage les sessions de moins de 3 tours ou de 250 caractères. Il tourne à chaque `DBManager()` hors lecture seule (démon, API, Streamlit, ingesteurs). Sessions vocales et live récentes disparaissent, leurs messages restent orphelins, et le tour suivant recrée la session à 1 tour. | Critique | Reproduit : 2 sessions → 0 après un simple `DBManager()` ; session recréée à 1 tour pour 2 messages. | Retirer ce DELETE d'`init_db` ; filtrer les micro-sessions à l'ingestion Takeout seulement ; migrations versionnées (`PRAGMA user_version`). | `db_manager.py:314-320`, `:131-136`, `:546-558` ; `voice_ingestor.py:195-206` |
| A2 | `upsert_project` utilise INSERT OR REPLACE : SQLite supprime puis réinsère la ligne, ce qui déclenche ON DELETE CASCADE. Mettre à jour un projet par l'API (« Crée ou met à jour ») ou ressaisir un slug existant dans Streamlit efface toutes ses tâches. | Critique | Reproduit : 3 tâches → 0 après un renommage du projet. | `INSERT … ON CONFLICT(project_id) DO UPDATE SET …` ; refuser un slug existant à la création. | `db_manager.py:992-1014`, `:350`, `:174` ; `server.py:600-612` ; `app.py:838-850` |
| A3 | La réingestion Takeout réinsère toutes les sessions qualifiées en `pending` avant le Vault Doctor. Statuts misc\_noise et résumés LLM sont perdus : les sessions triviales repartent au LLM à chaque run, les journaux affichent le premier prompt brut. | Haute | Reproduit : misc\_noise → pending ; résumé du 26B remplacé par le prompt brut ; session triviale hors du mode Delta. | `ON CONFLICT(session_id) DO UPDATE` limité aux colonnes temporelles et volumétriques. | `db_manager.py:376-403` ; `takeout_ingestor.py:1007-1020` ; `vault_doctor.py:166-171`, `:220-223` |
| A4 | Deux fuites de captures .webp. Le démon remplace `screenshot_path` toutes les 180 s sans supprimer l'ancien fichier. La Passe 1 analyse 50 captures par nuit mais marque jusqu'à 500 activités traitées : les autres captures ne sont plus jamais lues ni supprimées. | Haute | Reproduit : 1 h sur une fenêtre = 19 fichiers, 1 référencé ; 60 activités avec capture → 10 fichiers orphelins. | Supprimer la capture remplacée ; ne marquer traité qu'après la vision ; purger les orphelins du staging en fin de Passe 1. | `telemetry_daemon.py:428-431`, `:553-564` ; `night_consolidator.py:213`, `:248` |
| A5 | La durée d'une fenêtre court jusqu'au changement de fenêtre, inactivité comprise, et l'écran verrouillé devient une activité « Idle ». L'algorithme des tunnels ignore les trous entre activités et ne tolère qu'une interruption à la fois. | Haute | Reproduit : 8 h sans saisie = 480 min d'hyperfocus ; 2 h verrouillées = activité « Idle » ; deux sessions espacées de 10 h = tunnel de 120 min ; Slack 1 min puis Mail 1 min cassent un tunnel. | Couper la fenêtre au-delà d'un seuil d'inactivité (ex. 5 min), ignorer hwnd = 0 ; rompre un tunnel si l'écart dépasse la tolérance ; tolérer un cumul d'interruptions sous 120 s. | `telemetry_daemon.py:126-128`, `:366-368`, `:509-529` ; `night_consolidator.py:360-407` |
| A6 | À chaque ingestion Takeout, le Vault Doctor supprime définitivement (unlink, sans archive) toute note de 02\_Concepts jugée tronquée ou classée A\_Trier, quelle que soit son origine. Notes vocales courtes, notes nocturnes « Non\_Classe » (normalisées en A\_Trier) et notes écrites à la main sont touchées. | Haute | Reproduit : une note vocale, une note nocturne et une note manuelle supprimées ; archive non utilisée. | Limiter la purge aux notes `origin: gemini_takeout` avec session\_id ; déplacer en quarantaine au lieu de supprimer. | `vault_doctor.py:131-163` ; `markdown_io.py:69-74` ; `config.py:90-91` ; `takeout_ingestor.py:681` |
| A7 | Le slug canonique d'une fusion vient du LLM sans contrôle. S'il désigne une note tierce, elle est écrasée sans sauvegarde ; s'il contient `../`, la fiche est écrite hors de 02\_Concepts. | Haute | Reproduit : note « budget-2027 » écrasée, aucune copie ; slug `../01_Episodique/2026-10-01` écrit sur le journal du jour. | Slugifier, refuser toute cible existante hors de la paire, vérifier que le chemin résolu reste dans 02\_Concepts. | `graph_defragmenter.py:238-275` |
| A8 | La fiche fusionnée est rédigée à partir des 1 500 premiers caractères de chaque note et perd les session\_id. Les sessions fusionnées ne comptent plus comme terminées : le Takeout suivant les redistille, puis le défragmenteur les refusionne. | Moyenne | Reproduit : un détail placé après 1 500 caractères n'atteint pas le prompt ; session\_id vide après fusion. | Fournir les corps complets ou résumés par section ; garder une liste de session\_ids reconnue par le mode Delta. | `graph_defragmenter.py:241-252`, `:432-433` ; `vault_doctor.py:88` |
| A9 | Des valeurs fixes sont stockées comme des mesures : production 0,7, exploration 0,3 et ratio 0,4 au cold start, 10 min par session Gemini, 15 min par mémo, topic absent compté « Dev ». Rien ne les distingue des mesures réelles dans les tableaux de bord. | Moyenne | Lu | Colonne `is_estimated` (ou NULL) et mention « estimé » dans les deux interfaces. | `takeout_ingestor.py:429-443` ; `db_manager.py:1182-1183`, `:1308-1309` ; `voice_ingestor.py:239` ; `markdown_io.py:72-74` |
| A10 | Journaux Takeout et nocturnes se marchent dessus. Un journal cold start bloque la consolidation de son jour (sauf le plus récent) ; pour le jour le plus récent, le journal nocturne l'écrase et perd les sessions Gemini. | Moyenne | Reproduit : le 05/10 n'est jamais consolidé ; le 06/10 est réécrit sans ses sessions. | Un seul générateur de journal à sections balisées (télémétrie, sessions IA), chacune remplacée séparément. | `night_consolidator.py:655-683`, `:1040-1047` ; `takeout_ingestor.py:446-454` |
| A11 | La Passe 1 classe 500 activités au plus par nuit. Le journal d'une journée chargée est écrit avec une part « Non\_Classe », puis la date n'est plus jamais recalculée ; une fiche « non-classe-AAAAMMJJ » est aussi créée. | Moyenne | Reproduit : 3 000 s « Non\_Classe » figées pour le 01/10 après la nuit 2. | Classer par lots jusqu'à épuisement ; reconsolider toute date dont une activité a changé ; exclure Non\_Classe des fiches. | `night_consolidator.py:248`, `:354-355`, `:1040-1047` |
| A12 | Les exports Takeout HTML sont en heure locale, les exports JSON en UTC, sans conversion. La jointure Gemini ↔ Search/YouTube et la heatmap circadienne se décalent d'1 à 2 h selon les formats choisis à l'export. | Moyenne | Reproduit : le même instant lu 14:30 (HTML) et 12:30 (JSON). | Convertir en UTC à l'ingestion (zoneinfo Europe/Paris pour les formats locaux), afficher en heure locale. | `takeout_parsers.py:113-145` ; `server.py:359-369` |
| A13 | L'enrichissement « idempotent » ne l'est qu'à durée constante. Si la journée s'allonge, le total n'est pas réajusté ; un sous-titre ### est dupliqué à chaque relance ; un callout \[!abstract\] écrit par le LLM (le prompt système le demande) relègue la suite du corps dans la télémétrie. | Moyenne | Reproduit : 145 min au lieu de 190 ; « ### Arbitrages » en double ; section « Choix Techniques » déplacée dans le callout. | Durées par date dans le frontmatter et total recalculé ; marqueur de fin de section ; retirer les callouts du corps, comme le fait déjà le Takeout. | `markdown_io.py:159-181`, `:286-293` ; `prompts.py:17` ; `night_consolidator.py:774` |
| A14 | La capture live déduplique sur le texte exact du prompt : un second « continue » dans la même conversation écrase la réponse du premier. | Basse | Reproduit : 2 tours stockés au lieu de 3. | Dédupliquer sur (session, rang du tour) transmis par l'extension. | `db_manager.py:509-533` |

## Contrats entre modules et interfaces

Les deux interfaces et le serveur MCP lisent des clés, des statuts et des modes que le backend n'écrit pas. Le plus visible : dans l'interface web, les KPIs du jour retombent à 0 dès la première nuit consolidée (B1), et la pastille DriftGuard reste « STABLE » (B3).

Côté pipeline, deux étapes annoncées n'ont jamais tourné : la distillation des mémos vocaux (B12) et le topic des rafales de recherche (B11).

| ID | Constat et impact | Gravité | Preuve | Correctif proposé | Réf. |
| --- | --- | --- | --- | --- | --- |
| B1 | Les KPIs du jour de l'interface web retombent à 0 dès qu'une ligne daily\_metrics existe, donc après chaque nuit. L'API renvoie les colonnes brutes ; app.js lit total\_active\_sec, hyperfocus\_tunnel\_count, total\_chat\_turns et total\_deep\_work\_sec. | Haute | Reproduit : aucune des quatre clés n'est présente dans la réponse. | Un modèle de réponse unique (Pydantic) construit dans les deux branches ; test de contrat. | `server.py:199-235` ; `app.js:275-286` |
| B2 | Le backend écrit les modes production, exploration, chat\_ia, gaming et media. L'interface web attend Deep\_Work, Execution, Communication, Passive et Noise : les activités non classées s'affichent « Deep\_Work » et le ratio de focus vaut toujours 0. | Moyenne | Lu | Énumération unique dans config, servie par l'API ; « Non classé » pour NULL. | `night_consolidator.py:91`, `:280` ; `server.py:222` ; `app.js:334-346`, `:447`, `:500` |
| B3 | La pastille DriftGuard de l'interface web reste « STABLE » : le démon écrit active\_alert et detected\_at, app.js lit drift\_detected. Seul Streamlit affiche l'alerte (fenêtre d'1 h). | Moyenne | Reproduit : drift\_detected absent alors que active\_alert vaut true. | L'API calcule un booléen « active » (alerte de moins d'1 h) et renvoie un objet stable. | `telemetry_daemon.py:251-263` ; `server.py:116` ; `app.js:165` ; `app.py:284-297` |
| B4 | url\_or\_path (Git ou URL, v0.3.5) n'atteint aucune interface : la requête de chronologie ne sélectionne pas la colonne. | Moyenne | Reproduit : clé absente des événements renvoyés. | Ajouter url\_or\_path (et id) au SELECT. | `db_manager.py:1258-1272` ; `app.js:353`, `:438-440` |
| B5 | Explorateur web : le filtre de statut propose « skipped », qui n'existe pas, et omet misc\_noise et failed\_fallback (correctif v0.4.1 appliqué à Streamlit seulement). Le filtre de topic n'est jamais alimenté. | Moyenne | Lu | Options servies par l'API (statuts et topics réels). | `index.html:442-450` ; `app.js:856`, `:1374` |
| B6 | Treemap web : libellés répétés (un topic sous plusieurs modes, un exécutable sous plusieurs topics) sans `ids`, et parents désignés par libellé. Plotly ne peut pas résoudre une hiérarchie ambiguë. | Basse | Lu, rendu à vérifier | Passer `ids` (mode\_\_topic\_\_exe) et des parents par id. | `app.js:486-550` |
| B7 | Deux définitions des tunnels : la nuit fusionne par topic, l'API liste chaque fenêtre de 30 min ou plus. | Basse | Reproduit : API 50, 40 et 35 min ; nuit 50 min pour la même journée. | Une seule fonction de calcul partagée par la nuit, l'API et Streamlit. | `server.py:207-218` ; `night_consolidator.py:360-407` |
| B8 | Le bootloader Streamlit n'est déplié que si la production cumulée de toute la base est nulle, au lieu de « aucune production aujourd'hui » (spec v0.3.0). | Basse | Lu | Utiliser la production du jour. | `app.py:305` |
| B9 | Libellés et volumes codés en dur : « Profil : Hyperfocus Crépusculaire & Nocturne », « Chronotype du Loup », « 690 sessions », « 73 153 empreintes » s'affichent quelles que soient les données. | Basse | Lu | Dériver le libellé de l'index calculé (seuils explicites) ou le retirer ; lire les volumes en base. | `index.html:396-402` ; `app.py:463`, `:597-598`, `:735` |
| B10 | Serveur MCP : avec le SDK mcp 2.x, l'import de FastMCP échoue et le serveur bascule sur sa boucle JSON-RPC ; avec mcp 1.x, les cinq outils portent d'autres noms. mcp est absent de requirements.txt et serverInfo annonce 0.2.2. | Moyenne | Reproduit pour l'import (mcp 2.3.0) ; Lu pour les noms | Une seule table d'outils pour les deux chemins ; épingler mcp ou migrer vers MCPServer. | `exocortex_mcp_server.py:242-327`, `:474-503`, `:365` |
| B11 | Les rafales Search/YouTube ne reçoivent jamais de semantic\_topic : les prompts prévus ne sont pas appelés. Le compteur « recherches/vidéos » par topic de l'injecteur reste à 0. | Moyenne | Reproduit : 6 empreintes en rafale, 0 avec un topic. | Lot 12B sur les rafales de 5 événements ou plus ; à défaut, normalisation des requêtes. | `takeout_ingestor.py:280` ; `prompts.py:124-138` ; `db_manager.py:955-971` |
| B12 | Les mémos vocaux ne sont jamais distillés : voice\_ingestor appelle `llm_client.generate()`, qui n'existe pas, et l'erreur est avalée. Titre = début de la transcription, topic toujours Dev\_et\_Architecture\_Tech. | Haute | Reproduit : Ollama simulé en ligne, mémo sur un budget de vacances classé Dev. | `generate_structured` avec un schéma (titre, topic, résumé, corps), puis `normalize_to_macro_topic`. | `voice_ingestor.py:148-176` |
| B13 | Ingestion Takeout avec moins de 8 Go de VRAM libres : NameError au lieu du report prévu, car VRAMInsufficientError n'est pas importée. L'ingestion s'arrête après avoir réécrit les sessions (A3). | Haute | Reproduit : `NameError: name 'VRAMInsufficientError' is not defined`. | Importer l'exception ; reporter la distillation sans interrompre la suite du pipeline. | `takeout_ingestor.py:39`, `:720-724` |
| B14 | Le mode cloud\_api n'est tenté que si Ollama répond et qu'une purge laisse au moins 8 Go libres. Ollama éteint : aucun appel Gemini, aucune fiche. | Moyenne | Reproduit : 0 appel cloud, 0 fiche produite. | Sortir la branche cloud de la condition locale. | `takeout_ingestor.py:703-749` |
| B15 | Le profil cognitif n'est jamais produit. Le mode web\_manual demande à Gemini un profil et une taxonomie de 15 à 30 topics, mais rien ne réimporte la réponse ; la taxonomie est réécrite à 16 catégories à chaque ingestion et le profil reste un gabarit. | Moyenne | Lu | Commande d'import du livrable (séparateur ===SPLIT\_LIVRABLE===), profil seul ; prompt aligné sur la taxonomie fermée. | `takeout_ingestor.py:178-197`, `:662-675` ; `vault_doctor.py:31-44` |
| B16 | Avec moins de 8 Go libres au début de la Passe 1 (jeu lancé la nuit), toute la consolidation est abandonnée, y compris métriques, journaux et compilation Drive, qui n'ont pas besoin du GPU. | Moyenne | Reproduit : VRAMInsufficientError, 0 ligne daily\_metrics, 0 activité classée. | Basculer en mode CPU (heuristique, métriques, journal sans LLM) et marquer les dates à enrichir. | `night_consolidator.py:205-210`, `:1034` |
| B17 | `normalize_to_macro_topic` classe par sous-chaînes : « Psychotherapie » et « Therapie\_Cognitive » → Dev (« api »), « Storage\_Strategy » et « Fragmentation\_Attention » → IA (« rag »), « Research\_Notes » → Marketing (« sea »), « Enjeux\_Climatiques » → Gaming (« jeu »). | Moyenne | Reproduit : 6 classements erronés sur 8 cas, les 2 autres en A\_Trier. | Correspondance sur mots entiers (découpage sur \_ - et espace), test par table de cas. | `config.py:98-145` |
| B18 | Les wikilinks pointent vers des titres (fusion, connexions suggérées) ou des noms de catégories, alors que les fichiers sont nommés par slug. Obsidian ne les résout pas ; le GraphRAG interne, qui indexe aussi les titres, si. | Basse | Lu, à vérifier dans Obsidian | Écrire `[[slug\|Titre]]` ou ajouter `aliases` au frontmatter. | `graph_defragmenter.py:302`, `:378-382` ; `night_consolidator.py:775-789` ; `takeout_ingestor.py:606` |

## Sécurité et vie privée

Tu n'as pas fixé de modèle de menace, donc je le pose : l'Exocortex agrège des données très personnelles (santé, finances, introspection) et écoute sur trois ports locaux (8500, 8502, 11434). Le risque principal n'est pas un attaquant sur ton réseau, mais une page web ouverte dans ton navigateur : tant que les démons tournent, elle peut parler à ces ports.

Les navigateurs commencent à cloisonner cela : la permission Local Network Access de Chrome (lancée dans Chrome 142) demandera ton accord avant qu'un site public n'atteigne 127.0.0.1. C'est une protection utile mais partielle et récente ; elle ne remplace pas une vérification d'origine côté serveur. Les constats ci-dessous sont classés selon ce modèle.

| ID | Constat et impact | Gravité | Preuve | Correctif proposé | Réf. |
| --- | --- | --- | --- | --- | --- |
| D1 | L'API 8500 autorise toutes les origines avec `allow_credentials=True`, sans authentification. Un site ouvert dans ton navigateur peut lire toute la télémétrie, les chats et les concepts, et appeler DELETE, PATCH ou la consolidation. La spec demandait localhost:4321 et 5173 seulement. | Haute | Reproduit : lecture, prévol DELETE et suppression acceptés depuis une origine tierce, avec l'en-tête renvoyé égal à l'origine. | Restreindre allow\_origins aux ports de dev ; GET sans credentials ; jeton local pour les routes d'écriture et système. | `server.py:83-89` |
| D2 | XSS stocké puis exécuté : les messages de chat et le Markdown des concepts sont insérés en innerHTML (ou via marked sans assainissement). La chaîne page web → POST 8502 → chat\_messages → rendu 8500 donne un script qui s'exécute dans la même origine que l'API, donc avec son accès complet. | Haute | Lu | Échapper le texte (textContent) ; assainir le HTML de marked (DOMPurify) ; Content-Security-Policy. | `app.js:118`, `:945-946`, `:437-440` ; `index.html:39` |
| D3 | Chemins contrôlés par la requête. `/api/concepts/{slug}` accepte `..%5C` (remontée sous Windows) ; project\_id libre fait écrire une spec hors du coffre ; repo\_path libre fait lister une arborescence du disque via le context-pack, lisible depuis une origine tierce (D1). | Haute | Reproduit : slug `..\01_Episodique\...` atteint le handler ; spec écrite hors coffre ; arborescence du dépôt renvoyée à une origine tierce. | Vérifier que chaque chemin résolu reste sous son dossier ; slugifier project\_id ; restreindre repo\_path. | `server.py:553-569`, `:600-612`, `:677-688` ; `kanban_engine.py:347-350` |
| D4 | Le récepteur 8502 renvoie aussi « origine \* », sans limite de taille ni authentification. Un POST /telemetry/tab rattache une URL arbitraire à la fenêtre active, même hors navigateur (course), et POST /telemetry/chat\_turn insère des tours forgés qui alimentent ensuite D2. | Moyenne | Reproduit : URL tierce rattachée à une fenêtre VS Code ; tour de chat forgé accepté (origine \*). | Rattacher l'URL à un exécutable navigateur seulement ; borner la taille ; jeton partagé avec l'extension. | `browser_telemetry_receiver.py:53-58`, `:88-126` ; `telemetry_daemon.py:543-551` |
| D5 | Tailwind, Plotly et Marked sont chargés depuis des CDN sans version épinglée ni intégrité (SRI). Un CDN compromis injecte du code dans la même origine que l'API. | Moyenne | Lu | Épingler les versions, ajouter integrity/crossorigin, ou héberger les bibliothèques en local. | `index.html:9`, `:36`, `:39` |
| D6 | La compilation Drive concatène toutes les catégories, Sante, Introspection, Admin\_Finance comprises, dans des fichiers destinés à Google Drive puis au chat Gemini web. Le README affirme « aucune donnée transmise », ce qui ne tient pas dès que Drive sync ou le mode cloud est actif. | Moyenne | Lu | Liste de catégories à exclure de la compilation Drive ; corriger la formulation du README (voir G1). | `drive_compiler.py:268-296` ; `README.md:207` |
| D7 | La liste noire filtre par sous-chaîne : « login », « connexion », « bank » écartent des fenêtres techniques légitimes (login\_flow.ts, « problème de connexion », « Bankai ») ; inversement « Mon compte — Boursorama » passe car aucun mot n'y figure. | Moyenne | Reproduit : 5 titres sur 5 mal classés dans l'échantillon testé. | Cibler les domaines (banques, gestionnaires de mots de passe) et un indicateur de navigation privée, plutôt que des sous-chaînes de titre. | `config.py:297-331` ; `telemetry_daemon.py:348-358` |

## Inférence, VRAM et performance

L'invariant « 0 Mo VRAM au repos, un seul modèle à la fois » tient dans un processus, par les déchargements `keep_alive=0`. Il ne tient pas entre processus : rien n'empêche le démon, une ingestion et une requête web d'appeler Ollama en même temps (C8).

Deux points demandent ta machine pour être tranchés, et leur gravité ci-dessous vaut « si confirmé » : l'activation réelle du mode thinking (C4) et la vision sans mmproj (C5). Tout le reste est lu dans le code.

| ID | Constat et impact | Gravité | Preuve | Correctif proposé | Réf. |
| --- | --- | --- | --- | --- | --- |
| C1 | start\_exocortex.bat pose OLLAMA\_FLASH\_ATTENTION, KV\_CACHE\_TYPE, MAX\_LOADED\_MODELS sur le processus du .bat. Le serveur Ollama tourne à part et ne les voit pas : il faut les définir au niveau système et redémarrer Ollama. Le budget VRAM du 26B repose pourtant sur ces options (cache KV q8\_0). | Haute | Lu (doc Ollama : variables au niveau système, redémarrage). | Documenter la configuration système, ou vérifier /api/ps au démarrage et avertir si le cache KV n'est pas quantifié. | `start_exocortex.bat:6-9` ; `.env.example:30-34` |
| C2 | num\_ctx 16384 n'est posé que dans generate\_structured. generate\_text (synthèse, enrichissement) n'envoie pas num\_ctx, donc Ollama retombe sur le num\_ctx du Modelfile ou 4096 ; un changement de num\_ctx entre requêtes recharge le modèle. | Moyenne | Lu | Fixer num\_ctx de manière cohérente (OLLAMA\_CONTEXT\_LENGTH ou options constantes). | `ollama_client.py:486-492`, `:640-644` |
| C3 | Le défragmenteur évalue chaque paire avec `generate_structured(...)` sans keep\_alive explicite, donc keep\_alive=0 : le 26B est déchargé puis rechargé à chaque paire, exactement le thrashing que v0.1.1 et v0.1.3 voulaient supprimer. | Haute | Lu | keep\_alive « 5m » dans la boucle, déchargement unique en sortie (déjà présent). | `graph_defragmenter.py:439-443`, `:470-474` |
| C4 | Le mode thinking est demandé par `"think": False` quand désactivé, mais jamais activé explicitement. Selon la version d'Ollama et le Modelfile, Gemma peut émettre ou non le bloc de réflexion en Vague 1. | Moyenne | À vérifier (dépend d'Ollama). | Confirmer le comportement sur ta version, poser `think: True` explicitement si besoin. | `ollama_client.py:653-654` |
| C5 | Les modèles sont créés depuis un GGUF sans projecteur multimodal (mmproj) ni aucune directive vision dans le Modelfile. L'analyse d'image de la Passe 1 risque d'être ignorée ou de renvoyer du vide. | Moyenne | À vérifier (dépend du GGUF et d'Ollama). | Vérifier le support vision du modèle créé ; fournir le mmproj ou retirer la Passe vision. | `ollama_client.py:306-318` ; `night_consolidator.py:227-232` |
| C6 | Sans sonde GPU accessible, HardwareProbe suppose 16 Go libres. Une machine sans pynvml ni nvidia-smi fonctionnelle lancerait donc le 26B en croyant la VRAM libre, au lieu de s'abstenir. Hypothèse optimiste pour un repli. | Moyenne | Lu | Replier vers 0 Go libre (abstention) plutôt que 16. | `ollama_client.py:144-146` |
| C7 | force\_clear\_vram décharge non seulement les modèles de l'Exocortex mais tous ceux listés par /api/ps : si tu utilises Ollama pour un autre outil en parallèle, son modèle est éjecté. | Haute | Lu | Ne décharger que les modèles connus de l'Exocortex. | `ollama_client.py:395-425` |
| C8 | L'exclusion mutuelle est garantie par `currently_loaded_model`, un état d'instance, donc par processus. Deux processus (démon, nuit, API, injecteur) peuvent charger deux modèles en même temps et dépasser les 16 Go. | Moyenne | Lu | Verrou inter-processus (fichier .lock sur \_System\_Buffer) autour des appels lourds. | `ollama_client.py:162`, `:203-204` |
| C9 | ensure\_local\_gguf\_models envoie à /api/create `name` et `modelfile`, l'ancien format d'API ; les versions récentes attendent `model` et `files`/`from`. Le repli CLI `ollama create` reste fonctionnel, donc le provisioning marche encore par ce biais. | Moyenne | Lu (format API observé variable selon versions). | Passer au format courant, ou documenter le provisioning CLI comme voie principale. | `ollama_client.py:323-334` |
| C10 | Les seuils VRAM existent en double : MIN\_FREE\_VRAM\_GB et VRAM\_STRICT\_ABORT\_FREE\_GB valent tous deux 8,0 ; FULL\_DUAL\_MODEL\_VRAM\_GB et VRAM\_REASONING\_MIN\_FREE\_GB tous deux 12,8. Risque de divergence si l'un est modifié sans l'autre. | Moyenne | Lu | Une seule source par seuil. | `config.py:213-224` |
| C11 | L'indexation LanceDB fait un delete puis un add par note chaque nuit, sans compaction ni optimisation, et re-embarque tout le coffre ; les fichiers `all-*` du vault sont indexables. Coût croissant avec la taille du coffre. | Moyenne | Lu | Indexer le delta par mtime/hash ; compacter périodiquement ; exclure les fichiers agrégés. | `vector_store.py:146-152`, `:170-189` |
| C12 | HybridGraphRAG reconstruit son index mémoire des concepts à chaque instanciation, et l'API en crée une par requête /api/graphrag/search : relecture et parsing de tout 02\_Concepts à chaque appel. Impacte aussi la latence de l'injecteur (annonce « moins de 100 ms »). | Moyenne | Lu | Partager une instance ou un cache d'index entre requêtes. | `server.py:465` ; `graph_rag.py:83-135` |

## Démons Windows et capteurs

Ces modules dépendent d'API Win32 absentes d'ici, donc tout est audité à la lecture, à confirmer sur ta machine. Le point le plus sérieux est E2 : l'injecteur Alt+Espace exécute une recherche vectorielle complète dans le callback clavier de pynput.

| ID | Constat et impact | Gravité | Preuve | Correctif proposé | Réf. |
| --- | --- | --- | --- | --- | --- |
| E1 | Alt+Espace est le raccourci natif du menu système de la fenêtre sous Windows, souvent capté aussi par PowerToys Run. Conflit probable à l'ouverture du menu système au lieu de l'injection. | Moyenne | À vérifier (dépend de ta config Windows). | Raccourci configurable, par défaut moins conflictuel (ex. Ctrl+Alt+Espace). | `hippocampus_hotkey.py:322` |
| E2 | on\_hotkey\_triggered fait tout le travail (copie, GraphRAG, embedding, collage) directement dans le callback de pynput, qui s'exécute sur le thread du hook bas niveau Windows. Microsoft documente qu'un hook trop lent est silencieusement retiré (LowLevelHooksTimeout, plafond 1 s) ; le risque est un gel des entrées et la perte du raccourci. | Haute | Lu (doc Microsoft LowLevelKeyboardProc) + code. | Déclencher le travail sur un thread séparé, le callback se contentant de signaler. | `hippocampus_hotkey.py:284-315`, `:323` |
| E3 | DriftGuard évalue à chaque changement de fenêtre, mais la condition « après un tunnel de production » de la spec v0.3.0 n'est pas implémentée : la dérive média se déclenche sur du temps passif pur, sans tunnel de travail préalable. | Moyenne | Lu | Conditionner l'alerte média à un tunnel de production récent dans la fenêtre glissante. | `telemetry_daemon.py:220-235` |
| E4 | stop\_exocortex.bat tue les processus par wmic (déprécié, parfois absent de Windows 11) et termine sans sauvegarde gracieuse ; il n'arrête ni Streamlit ni le serveur web. La fenêtre en cours n'est pas écrite en base à l'arrêt. | Moyenne | Lu | Signal d'arrêt propre (le démon gère déjà SIGTERM) ; cibler aussi Streamlit et uvicorn ; remplacer wmic par Get-CimInstance (déjà présent en partie). | `stop_exocortex.bat:89-92` |
| E5 | La résolution du dépôt Git repose sur une correspondance de sous-chaîne entre le titre de fenêtre et le nom du dossier, puis sur psutil.Process(pid).cwd(), peu fiable pour VS Code (processus multiples, cwd rarement égal au dépôt). Souvent pas de dépôt résolu, ou le mauvais. | Moyenne | Lu | S'appuyer d'abord sur repo\_path des projets connus, puis sur le workspace VS Code si détectable. | `git_ide_probe.py:145-184` |
| E6 | Le content script s'injecte sur `<all_urls>` alors que seules trois plateformes IA sont exploitées. Il observe le DOM de tous les sites visités et lit chaque `<h1>` ; surface d'exposition et coût inutiles. | Moyenne | Lu | Restreindre les matches aux domaines IA, ou n'activer l'observateur que sur ceux-ci. | `browser_extension/manifest.json:20-32` ; `content_script.js:144-150` |

## Tests

La suite se partage en deux. Les tests v0.2.1 à v0.4.1 sont hermétiques : base et coffre dans un tmp\_path, modèles injectés. Exécutés ici, ils passent (21 sur 24, les 3 échecs étant mes substituts : plotly et winsound absents, et un test Git/IDE qui a besoin d'un vrai dépôt) — c'est le bon modèle.

Les tests v0.1.2, v0.1.3, v0.1.4 et v0.5.0, eux, s'exécutent sur ta base et ton coffre réels et attendent tes volumes personnels (73 153 empreintes, 480 sessions, 6 649 messages, 392 fiches). Ils ne valident donc rien sur une autre machine, et surtout ils écrivent dans tes vraies données : le test v0.1.3 lance le Vault Doctor sur ton coffre et affirme l'absence de deux fiches précises. L'horodatage 15:52 de AGENT\_QUEUE.md, cohérent avec une exécution récente de la suite, suggère que ces effets de bord ont déjà eu lieu.

| ID | Constat et impact | Gravité | Preuve | Correctif proposé | Réf. |
| --- | --- | --- | --- | --- | --- |
| F1 | Quatre suites ciblent la base et le coffre réels, avec des comptes personnels codés en dur, et mutent les données (Vault Doctor, consolidation, CRUD Kanban, synchronisation). Non reproductibles ailleurs et destructeurs. | Haute | Reproduit : sur coffre vide, v0.1.2 et v0.1.3 échouent (0 au lieu de 392 et 73 153) ; les suites hermétiques passent. | Fixture tmp\_path et coffre temporaire pour toutes les suites ; remplacer les comptes absolus par des invariants relatifs. | `tests/test_v012…`, `test_v013…`, `test_v014…`, `test_v050…` |
| F2 | Aucun test ne couvre les contrats inter-modules (clés JSON API ↔ app.js, vocabulaire des modes, drift\_state), là où se trouvent B1 à B5. Chaque module est vert mais l'assemblage casse. | Moyenne | Lu | Tests de contrat sur les réponses d'API (clés et énumérations attendues par le front). | — |
| F3 | test\_v013 affirme l'absence de deux fichiers précis après le Vault Doctor : le test dépend d'un état passé de ton coffre et le modifie. | Moyenne | Lu | Construire l'état d'entrée dans la fixture, pas dans le coffre réel. | `tests/test_v013_verification.py:152-162` |

## Documentation, configuration et dépendances

La documentation a décroché du code : le README et la documentation fonctionnelle décrivent l'état v0.1.4, sans le Kanban, l'extension, le vocal, le MCP ni l'interface web, et certains détails qu'ils donnent ne sont plus dans le code.

| ID | Constat et impact | Gravité | Preuve | Correctif proposé | Réf. |
| --- | --- | --- | --- | --- | --- |
| G1 | README périmé : arborescence et CLI anciennes, seuil 14,5 Go, « lecture seule stricte » du dashboard (faux, kanban\_engine en écriture, D1), « aucune donnée transmise » (contredit par Drive et le cloud, D6). Rien sur v0.2.0 à v0.5.0. | Moyenne | Lu | Mettre à jour l'arborescence, les commandes, les seuils ; nuancer confidentialité et lecture seule. | `README.md:49-207` |
| G2 | La documentation fonctionnelle (v0.1.4) décrit des comportements absents du code : gc.collect et vidage du cache CUDA, stop sur \`< | thought | >\`, bip 1200 Hz (le code fait 600 Hz), stop.bat arrêtant Streamlit, « 5 tables » (il y en a 7). | Moyenne | Lu |
| G3 | Streamlit n'est pas remplacé par l'interface web : les deux coexistent, divergent (filtres, drift, KPIs) et start\_exocortex.bat lance toujours Streamlit. Double maintenance et double source de vérité UI. | Moyenne | Lu | Décider d'une interface ; si les deux restent, partager la couche de requêtes et de contrats. | `start_exocortex.bat:52` ; `run_exocortex.py:105-152` |
| G4 | requirements.txt : dépendances déclarées non importées (rapidocr-onnxruntime, imagehash, beautifulsoup4, lxml, python-dotenv, pydantic-settings, rich) ; pynvml et nvidia-ml-py font doublon ; pandas est utilisé mais non déclaré ; pytest absent alors que la suite en dépend. | Basse | Reproduit : comptage des imports par module. | Élaguer les dépendances inutiles, ajouter pandas et pytest, garder un seul binding NVML. | `requirements.txt` |
| G5 | .env.example incomplet : VRAM\_STRICT\_ABORT\_FREE\_GB, VRAM\_REASONING\_MIN\_FREE\_GB, DRIFT\_MAX\_*, BROWSER\_RECEIVER\_*, WEB\_GUI\_\* ne sont pas documentés alors qu'ils pilotent des comportements sensibles. | Basse | Lu | Documenter toutes les variables lues par Settings. | `.env.example` ; `config.py:219-294` |
| G6 | write\_concept\_file se dit atomique mais écrit directement le fichier (pas d'écriture temporaire puis renommage). Une interruption pendant l'écriture laisse une note tronquée, que le Vault Doctor supprimera ensuite (A6). | Moyenne | Lu | Écrire dans un fichier temporaire puis os.replace. | `markdown_io.py:410-420` |

## Plan de remédiation proposé, par lots

L'ordre suit le risque de perte de données, puis l'exposition, puis l'exactitude. Le lot 1 arrête les trois mécanismes qui détruisent des données ; il est petit et sans refonte. Je peux te rédiger chacun de ces lots en specs EXO-015 et suivantes, dans le format de ton Kanban, si tu veux les dépiler comme les autres.

### Lot 1 — Arrêter les pertes (prioritaire)

1. Retirer le DELETE des micro-sessions d'`init_db` et ne filtrer qu'à l'ingestion Takeout (A1).
2. Passer `upsert_project` en ON CONFLICT DO UPDATE (A2).
3. Limiter la purge du Vault Doctor aux notes `gemini_takeout`, déplacer en quarantaine au lieu de supprimer (A6).
4. Slugifier et confiner le slug canonique de fusion dans 02\_Concepts (A7).
5. Limiter l'écriture de spec et la lecture d'arborescence au coffre et aux dépôts déclarés (D3).

### Lot 2 — Fermer l'exposition réseau

1. Restreindre le CORS de l'API et du récepteur, retirer `allow_credentials`, ajouter un jeton local pour les écritures (D1, D4).
2. Échapper le rendu des chats et concepts, assainir marked, poser une CSP (D2).
3. Épingler les bibliothèques CDN avec intégrité, ou les héberger en local (D5).
4. Exclure les catégories sensibles de la compilation Drive et corriger le README (D6, G1).

### Lot 3 — Rétablir les fonctions annoncées mais inertes

1. Corriger la distillation vocale (méthode LLM, topic) (B12).
2. Importer VRAMInsufficientError et sortir la branche cloud de la condition Ollama (B13, B14).
3. Attribuer un topic aux rafales (B11).
4. Classer toutes les activités par lots et reconsolider les dates modifiées (A11).
5. Repli CPU de la consolidation quand la VRAM manque (B16).

### Lot 4 — Réconcilier backend et interfaces

1. Modèle de réponse unique pour la chronologie (KPIs, url\_or\_path) et l'état du drift (B1, B3, B4).
2. Un seul vocabulaire de modes cognitifs, servi par l'API (B2).
3. Aligner les filtres de l'explorateur web sur les statuts et topics réels (B5).
4. Une seule fonction de calcul des tunnels (B7).
5. Tests de contrat sur les réponses d'API (F2).

### Lot 5 — Exactitude des métriques et du coffre

1. Normaliser les fuseaux à l'ingestion (A12).
2. Découper les fenêtres sur l'inactivité et corriger l'algorithme des tunnels (A5).
3. Rendre l'enrichissement vraiment idempotent, retirer les callouts du corps (A13).
4. Marquer les valeurs estimées comme telles (A9).
5. Normalisation de taxonomie par mots entiers (B17).
6. Dédupliquer la capture live sur le rang de tour (A14).

### Lot 6 — Démons, robustesse et dette

1. Sortir le travail de l'injecteur du callback clavier ; raccourci configurable (E1, E2).
2. Un seul générateur de journal épisodique à sections balisées (A10).
3. Écriture atomique des notes ; verrou VRAM inter-processus (G6, C8).
4. Suite de tests entièrement hermétique (F1, F3).
5. Nettoyer requirements.txt et .env.example, mettre à jour la documentation (G4, G5, G2).
6. Trancher entre Streamlit et l'interface web (G3).

## Annexe : preuves exécutées

La codebase a été reconstituée depuis l'export repomix (91 fichiers, 0 anomalie de format), puis analysée de deux façons. Analyse statique : `ruff --select F` signale 2 noms non définis (VRAMInsufficientError en `takeout_ingestor.py:724`, Optional dans un test), 1 redéfinition (`status` en `server.py:397`) et des imports inutilisés. Reproductions : cinq scripts sur une base SQLite et un coffre temporaires, Ollama pointé vers un port fermé, LanceDB et les API Win32 remplacés par des substituts, FastAPI simulé sur Starlette.

Sorties condensées des reproductions (chaque bloc correspond à un constat) :

```text
A1  Avant redémarrage : {'claude_live1': (1, 41), 'voice_...': (1, 900)}
    Après un simple DBManager() : {}
    Tour suivant : session recréée à turn_count=1 alors que chat_messages en a 2
A2  Tâches avant mise à jour du projet : 3  →  après renommage : 0
A3  Après 1re ingestion : sess_noise=misc_noise, sess_ok='Résumé du 26B'
    Après réingestion : les deux repassent 'pending', résumés perdus ; Delta ne garde que sess_ok
A4  1 h sur une fenêtre = 19 captures .webp écrites, 1 référencée en base
    60 activités à capture → Passe 1 : 10 fichiers orphelins, 0 réanalysable
A5  8 h sans saisie = hyperfocus 480 min ; 2 h verrouillées = activité 'Idle'
    2 sessions à 10 h d'écart = tunnel 120 min ; Slack 1min + Mail 1min cassent le tunnel
A6  Note vocale + note nocturne 'Non_Classe' + note manuelle : supprimées ; archive non utilisée
A7  'budget-2027' écrasée sans copie ; slug '../01_Episodique/2026-10-01' écrit hors 02_Concepts
A10 05/10 jamais consolidé ; 06/10 réécrit sans ses sessions Gemini
A11 01/10 : 3000 s 'Non_Classe' figées, 100 activités non classées après la nuit 2
A12 même instant : 14:30 (HTML local) vs 12:30 (JSON UTC)
A13 enrichissement relancé : total 145 min au lieu de 190 ; '### Arbitrages' en double
A14 deux 'continue' dans une conversation : 2 tours stockés au lieu de 3
B1  daily_metric renvoyé sans total_active_sec / hyperfocus_tunnel_count / total_chat_turns / total_deep_work_sec
B3  drift_state : active_alert=true mais pas de clé drift_detected
B4  événements timeline sans url_or_path
B11 6 empreintes en rafale, 0 avec semantic_topic
B12 Ollama simulé en ligne : llm_client.generate() absent ; mémo 'budget vacances' classé Dev
B13 VRAM 5 Go : NameError: name 'VRAMInsufficientError' is not defined
B14 cloud_api, Ollama éteint : 0 appel Gemini, 0 fiche
B16 VRAM 4 Go : VRAMInsufficientError, 0 daily_metrics, 0 activité classée
B17 Psychotherapie→Dev, Storage_Strategy→IA, Research_Notes→Marketing, Enjeux_Climatiques→Gaming
D1  GET/DELETE/prévol depuis origine tierce : 200, en-tête ACAO = l'origine, credentials=true, tâche supprimée
D3  slug '..\\01_Episodique\\...' atteint le handler ; spec écrite hors coffre ; arborescence renvoyée à une origine tierce
D4  POST 8502 (origine *) rattache une URL à VS Code ; tour de chat forgé accepté
D7  5 titres sur 5 mal classés (login_flow.ts, 'connexion', 'Bankai' ignorés ; Boursorama capturé)
```

Les scripts et leurs sorties complètes sont dans le bac à sable de cette session (`tools/repro_*.py`, `work/evidence/`). Je peux te les fournir si tu veux les rejouer.
