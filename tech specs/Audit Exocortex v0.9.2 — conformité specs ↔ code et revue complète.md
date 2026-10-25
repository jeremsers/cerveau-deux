# Audit Exocortex v0.9.2 — conformité specs ↔ code et revue complète

25 octobre 2026 · second audit, après les lots de remédiation 0.5.1 → 0.5.7 et le plan de déploiement 0.6.0 → 0.9.2

## Synthèse

La remédiation de l'audit du 24/10 a tenu : les 66 constats d'alors ont un correctif, la suite de tests le rejoue (338 tests passés, 1 ignoré) et je n'ai trouvé aucune régression sur les mécanismes destructeurs de l'époque (nettoyage au démarrage, cascade Kanban, Vault Doctor, fusion, CORS, XSS). Les 20 lots livrés depuis (0.5.1 → 0.9.2) sont tous présents dans le code : 11 conformes, 9 partiels, aucun absent. Le niveau a nettement monté : verrou VRAM inter-processus, écritures atomiques, échappement systématique, tests hermétiques.

Les écarts se concentrent là où les nouvelles briques se croisent (taxonomie × social × Drive, journal × lectures, nuit × API). Quatre points méritent ton attention avant tout nouveau lot :

1. **La nuit ne tourne pas toute seule (F1).** Aucun déclenchement planifié n'existe (spec v0.0 : « 03h00 »), alors que 12 lots reposent sur « chaque nuit ». Sur ta machine, la dernière consolidation date du 24/10 vers 16 h : `git_commits`, `ideas` et `beliefs` sont vides, et aucune passe nocturne postérieure à v0.5.0 n'a encore tourné sur tes données.
2. **Tes exports Google Drive actuels sont antérieurs au correctif de confidentialité (P1).** Les 4 fichiers de `Google_Drive_Sync/` datent du 24/10 16:02, avant v0.5.2 : 15 lignes y nomment encore des catégories exclues, dont l'index complet de tes fiches santé, introspection et finances. Un `python run_exocortex.py --compile-drive` suffit à corriger, s'il est fait avant toute synchronisation.
3. **Deux pertes ou pollutions silencieuses du coffre, reproduites.** Relancer une consolidation sur une date déjà traitée duplique ses fiches conceptuelles (I1 : 1 → 2 → 3 fiches en trois passages). Toute réécriture d'une section de journal efface ce que tu as écrit à la main dans le fichier, hors des balises (I2) ; la passe « Lectures » réécrit chaque nuit les journaux des 14 derniers jours.
4. **L'export « Votre voix » vers Drive filtre en mode permissif (P2).** Un message non encore classé (cas de la quasi-totalité de l'historique les premières semaines, et de tout le profil en mode CPU) n'a pas de catégorie, donc n'est jamais exclu : un extrait sur un traitement médical part dans `00_CORE`. Les exemples du lexique ne sont pas filtrés du tout.

Rien de tout cela ne remet en cause l'architecture : ce sont des correctifs ciblés, regroupés en lots à la fin du document.

## Méthode et limites

Contrairement au premier audit (export repomix sous Linux), celui-ci a été mené directement sur ta machine Windows, dans le dépôt.

- **Reproduit** : exécuté ici, dans un bac à sable (coffre, base et dossiers temporaires, Ollama pointé sur un port fermé, modèles simulés). Douze scripts, dans `C:\Users\Jijax\AppData\Local\Temp\claude\c--Users-Jijax-projets-cerveau-deux\9bdf4429-e119-44e5-9125-0e6fa6712620\scratchpad\repro\repro_audit.py`.
- **Constaté** : observé en lecture seule sur tes données réelles. Uniquement des comptages SQLite (connexion `mode=ro`), des dates de fichiers et un comptage de lignes dans les exports Drive ; aucun contenu personnel n'a été lu.
- **Lu** : déduit du code, avec la référence `fichier:ligne` de la v0.9.2 (commit `e5868e6`).
- **À vérifier** : dépend de réglages de ta machine que je ne peux pas trancher d'ici.

Périmètre : `src/`, `tests/`, `browser_extension/`, scripts `.bat`, `requirements.txt`, `.env.example`, `.gitignore`, README, documentation fonctionnelle, changelogs 0.5.1 → 0.9.2 et `Idea vault/Plan_Deploiement_Idees.md`. Analyse statique : `pyflakes`. La suite de tests a été lancée sur ta machine ; un instantané des 12 048 fichiers de `Vault_Data/` pris avant et après est identique, donc la suite reste bien hermétique.

Limites : rien n'a été exécuté contre un vrai Ollama, ni dans un vrai Chrome. Les démons Win32 et l'extension sont audités à la lecture et par tests unitaires de leur logique.

## Suivi de l'audit du 24/10

Les 66 constats (A1–A14, B1–B18, C1–C12, D1–D7, E1–E6, F1–F3, G1–G6) ont chacun un correctif annoncé dans les changelogs 0.5.1 → 0.5.7. Je les ai contrôlés de deux façons : les suites `test_v051` à `test_v057` rejouent les reproductions de l'époque et passent ; une relecture ciblée confirme les plus graves (A1, A2, A3, A6, A7, C8, D1, D2, D3, D4). Restent ouverts :

| Constat d'origine | État au 25/10 | Renvoi |
| --- | --- | --- |
| Déclenchement planifié à 03h00 (v0.0) | Toujours absent, et désormais bloquant : la majorité des fonctions 0.6 → 0.9 sont nocturnes. | F1 |
| D6 — Catégories sensibles dans l'export Drive | Corrigé dans le code, mais les fichiers présents sur ta machine n'ont pas été régénérés ; le filtrage par ligne des journaux laisse passer les textes narratifs. | P1, P7 |
| C5 — Modèle sans vision | La Passe 1 le détecte, mais le démon continue de capturer l'écran toutes les 180 s pour rien, et Ollama éteint donne encore des captures détruites et un `ocr_snippet` factice. | F2, I5 |
| G1, G2 — Documentation périmée | Réécrite en 0.5.7, de nouveau figée à 0.5.7 alors que le code est en 0.9.2. | G1 |
| Passe 2 : chats du jour non fournis au LLM, option CF\_HDROP, heatmap calendaire (v0.0–v0.1) | Hors des lots de remédiation, toujours absents. Écarts mineurs à arbitrer (garder ou retirer de la spec). | — |

## Matrice de conformité 0.5.1 → 0.9.2

Sur 20 lots, 11 sont conformes et 9 partiels ; aucun n'est absent. « Partiel » veut dire que la fonction annoncée existe, mais qu'un cas réel la contredit ; le code renvoie au constat.

| Version | Fonctionnalité annoncée | Statut | Écart constaté |
| --- | --- | --- | --- |
| 0.5.1 | Arrêt des pertes (migrations, upsert projet, réingestion, captures, Vault Doctor, fusion, chemins) | Conforme | Aucun écart relevé. |
| 0.5.2 | CORS, jeton local, CSP, SRI, liste noire en mots entiers, domaines sensibles, export Drive filtré | Partiel | Domaines sensibles jamais appliqués aux fenêtres côté démon (P4) ; exports Drive actuels non régénérés (P1). |
| 0.5.3 | Mémos vocaux distillés, report VRAM, mode cloud, profil, rafales, mode CPU nocturne | Partiel | Sans faster-whisper (absent de ton environnement), le texte de repli est « distillé » en fiche (I10). |
| 0.5.4 | Vocabulaires et calculs partagés, contrats d'API, MCP à table unique | Conforme | Aucun écart relevé. |
| 0.5.5 | Fuseaux, inactivité, tunnels, enrichissement idempotent, estimations signalées, taxonomie par mots | Conforme | Les estimations restent comptées comme production par la vue sociale (M1). |
| 0.5.6 | Raccourci, hook non bloquant, DriftGuard, arrêt propre, journal unique, écritures atomiques, tests hermétiques | Partiel | Le journal unique efface les notes manuelles hors balises (I2). |
| 0.5.7 | Verrou VRAM inter-processus, num\_ctx, thinking, vision, purge ciblée, index LanceDB incrémental, docs | Partiel | Verrou réentrant par fil : deux consolidations du même processus se chevauchent (I6) ; documentation de nouveau périmée (G1). |
| 0.6.0 | Taxonomie à 3 niveaux (migration v4, registres, schémas, prompts, frontmatter) | Conforme | Aucun écart relevé. |
| 0.6.1 | Rétro-classification, consolidation hebdomadaire, `Taxonomie_Tags.md`, historique Git | Partiel | Fusions et archivages ignorent les tables 0.7 → 0.9 (I3) ; jamais exécutée la nuit sur tes données (F1). |
| 0.6.2 | Sunburst 4 niveaux, matrice Consommation vs Cristallisation, cycles d'obsession | Conforme | Aucun écart relevé (doublons de fiches I1 et M1 faussent indirectement la matrice). |
| 0.7.0 | Interrupteur, pause, engagement réel, surlignages, liste noire servie | Conforme | Aucun écart relevé. |
| 0.7.1 | Lecteur DOM, digestion en `04_Sources/Web`, section `lectures`, rétention | Partiel | Réécriture nocturne des journaux (I2) ; `04_Sources/` non ignoré par Git (P3). |
| 0.7.2 | YouTube Deep Watch, transcriptions, fiches `04_Sources/YouTube`, GraphRAG sur les sources | Conforme | Aucun écart relevé. |
| 0.8.0 | Parseurs Discord et Messenger, `social_raw_messages`, exclusions, secrets | Partiel | Doublons si un même fil est importé en HTML puis en JSON (I8) ; exclusion a posteriori incomplète (P5). |
| 0.8.1 | Agrégats sociaux, phases, corrélation social ↔ production, vue Social | Partiel | Corrélation nourrie par les forfaits du cold start et amputée des jours sans production (M1). |
| 0.8.2 | Unités de pensée, tagging, croyances, profil de style, lexique, injection dans `00_CORE` | Partiel | Filtrage Drive permissif (P2) ; élément oublié par le modèle classé `A_Trier` à vie (I4). |
| 0.8.3 | Avocat du diable, rapport mensuel de biais, question socratique du matin | Conforme | Dépend de la nuit (F1) pour le rapport et la question. |
| 0.9.0 | Incubateur d'idées, dédoublonnage, open loops, promotion Kanban | Conforme | Aucun écart relevé. |
| 0.9.1 | Prompt de session socratique, outil MCP, glisser-déposer, création par titre | Conforme | Aucun écart relevé. |
| 0.9.2 | Progression visible, fin de l'effet « Divers », `--reset-divers` | Conforme | Risque résiduel de file bloquée (I7), sans cas dans ta base. |

Le plan `Idea vault/Plan_Deploiement_Idees.md` est suivi fidèlement, à un écart près : il réservait `00_CORE` au profil de style et au lexique, alors que les axiomes y sont aussi injectés (G2).

## Intégrité des données et du coffre

Deux mécanismes polluent ou effacent le coffre sans prévenir (I1, I2) ; les autres faussent la taxonomie ou laissent passer des doublons.

| ID | Constat et impact | Gravité | Preuve | Correctif proposé | Réf. |
| --- | --- | --- | --- | --- | --- |
| I1 | Re-consolider une date déjà traitée crée de nouvelles fiches au lieu de reconnaître les siennes. La collision de slug est « résolue » par un suffixe (`-AAAAMMJJ`, puis `-HHMMSS`), et la recherche BM25 ne retrouve pas une fiche dont le titre ne partage pas deux mots avec les fenêtres du jour. Or la date la plus récente est reprise à **chaque** consolidation : un second clic sur « Consolider », un `--consolidate --date`, ou deux nuits sans nouvelle activité suffisent. Les doublons gonflent aussi les sorties de la matrice de cristallisation. | Haute | Reproduit (R1) : 1, puis 2, puis 3 fiches pour la même journée de 60 min. | Clé d'idempotence (date, pilier) : avant de créer, chercher une fiche `origin: screen_telemetry` dont `screen_time_by_date` contient la date et le même pilier, et l'enrichir. | `night_consolidator.py:877-884`, `:1203-1207`, `:618` |
| I2 | `write_journal_section` reconstruit tout le fichier à partir des seules sections balisées : tout texte écrit à la main hors balises (notes du soir dans Obsidian) disparaît à la réécriture suivante. La passe « Lectures » réécrit chaque nuit les journaux des 14 derniers jours qui ont des lectures, et la nuit réécrit la section télémétrie. | Haute | Reproduit (R2) : note manuelle présente, puis absente après réécriture de la section `lectures`. | Conserver le texte hors balises dans une section libre (`notes`) jamais touchée par l'Exocortex, ou le réinsérer tel quel. | `episodic_journal.py:39-67`, `:81-109` ; `reading_digest.py:274-276` |
| I3 | Fusions, archivages et remise à zéro de « Divers » ne connaissent que `raw_activity`, `chat_sessions`, `historical_footprints` et `git_commits`. Les unités sociales, pages, vidéos, idées et croyances gardent l'ancien nom après une fusion ; un sous-domaine utilisé seulement par elles compte 0 et est archivé au bout de 30 jours. | Moyenne | Reproduit (R5) : usage 0 pour une unité sociale et une idée ; ancien nom conservé après fusion ; sous-domaine social archivé. | Une liste unique des tables taxonomisées, utilisée par l'usage, la fusion et la remise à zéro. | `db_manager.py:1436-1461`, `:1463-1510`, `:1637-1648` |
| I4 | Tagging social : une unité que le modèle omet de sa réponse est classée `A_Trier` et marquée `tagged = 1`, donc plus jamais reprise. C'est le comportement que la v0.9.2 a supprimé pour la rétro-classification. | Moyenne | Reproduit (R6) : 2 unités sur 3 en `A_Trier`, 0 restant à classer. | Laisser à classer toute unité sans proposition (comme en 0.9.2). | `social_semantics.py:223-229` |
| I5 | Ollama éteint mais VRAM disponible : la capacité vision est « inconnue », donc supposée présente ; `generate_vision` renvoie `[Capture screen_….webp]`, qui est écrit dans `ocr_snippet`, et l'image est supprimée. Le marqueur casse aussi le regroupement par signature de la classification. | Moyenne | Reproduit (R10). Constaté : 31 activités de ta base portent ce marqueur (22–24/10). | Pas de passe vision si Ollama ne répond pas (captures conservées) ; nettoyer les 31 lignes existantes. | `night_consolidator.py:263`, `:271-281` ; `ollama_client.py:714-716` |
| I6 | Le verrou VRAM est réentrant par fil : dans le processus de l'API, une seconde consolidation (second clic) attend `VRAM_LOCK_TIMEOUT_SEC`, puis part en mode CPU **en parallèle** de la première. Les deux écrivent les mêmes journaux, métriques et `pending_llm_dates.json`. | Moyenne | Reproduit (R9) : seconde consolidation en `cpu_only`, 2 s de recouvrement (délai abaissé à 1 s). | Verrou « consolidation en cours » non bloquant (fichier dédié) ; l'API répond 409 si elle tourne déjà. | `server.py:269-282` ; `night_consolidator.py:1115-1121` ; `ollama_client.py:161-163` |
| I7 | Rétro-classification : la requête des sessions applique `LIMIT` avant d'écarter les sessions `A_Trier` en Python, et un élément jamais classable revient en tête à chaque passage. Une file pleine de tels éléments ne progresse plus. | Basse | Reproduit (R12) avec une limite de 20 : 0 session classée en 3 passages. Constaté : aucun cas dans ta base. | Filtrer `A_Trier` en SQL (`json_extract`) ; compteur de tentatives pour écarter les éléments qui échouent toujours. | `db_manager.py:1595-1621` ; `taxonomy_consolidator.py:117-118` |
| I8 | L'identifiant d'un message Messenger inclut l'horodatage à la seconde : un même fil importé en HTML (minute) puis en JSON (milliseconde) est dédoublé, ce que la doc invite à faire (« préférer le format JSON »). Inversement, deux messages identiques dans la même minute HTML fusionnent. | Basse | Reproduit (R8) : 1 message, puis 2 après l'import JSON du même fil. | Identifiant fondé sur la minute, l'auteur et le texte normalisé ; dédoublonnage croisé des deux formats. | `social_parsers.py:250`, `:277` |
| I9 | Historique Git : `--since` filtre sur la date de commit alors que le repère est la date d'auteur (commits récupérés ou rebasés manqués) ; conversion par le fuseau du système et non `LOCAL_TIMEZONE` ; un commit sans production correspondante est rangé `A_Trier` à vie, même après rétro-classification. | Basse | Lu | Repère sur `%cI` ; `zoneinfo(LOCAL_TIMEZONE)` ; réattribuer les commits `A_Trier` récents. | `git_history.py:44-50`, `:117-120`, `:144-153` |
| I10 | Sans faster-whisper (optionnel, et absent de ton environnement), la « transcription » est un message de repli de plus de 40 caractères : le 12B en tire une fiche conceptuelle, la session vocale et l'incubateur le lisent comme un vrai texte. Le commentaire de `requirements.txt` annonce pourtant un simple archivage. | Moyenne | Lu ; constaté : faster-whisper non installé. | Détecter l'échec de transcription : laisser l'audio dans la boîte, sans session ni fiche. | `voice_ingestor.py:128-136`, `:165` ; `requirements.txt:44-46` |

## Confidentialité

Le modèle de menace reste celui du 24/10 : des données très personnelles, une sortie volontaire vers Google Drive, et désormais deux nouveaux chemins de sortie, le serveur MCP (lu par un agent cloud) et l'injecteur (collé dans une IA). Le code filtre bien quand une catégorie est connue ; il laisse passer quand elle ne l'est pas encore.

| ID | Constat et impact | Gravité | Preuve | Correctif proposé | Réf. |
| --- | --- | --- | --- | --- | --- |
| P1 | Les 4 exports de `Google_Drive_Sync/` présents sur ta machine datent du 24/10 16:02, avant le correctif D6 (v0.5.2) et sans l'en-tête de confidentialité. 15 lignes y nomment des catégories exclues ; l'index liste encore toutes les fiches de ces catégories avec leur résumé. Si le dossier est synchronisé, Drive les a déjà reçus. | Haute | Constaté (dates de fichiers, comptage de lignes). | `python run_exocortex.py --compile-drive` maintenant ; vérifier la corbeille et l'historique de versions Drive. | `Vault_Data/Google_Drive_Sync/*.md` |
| P2 | La section « Votre voix » de `00_CORE` exclut une catégorie seulement si l'élément est classé. Les Gold Examples sont choisis parmi **toutes** les unités, classées ou non (non classée = `A_Trier`, jamais exclu) ; en mode CPU, le profil est écrit avec des unités non classées ; un exemple du lexique (phrase tirée de tes messages ou prompts) n'est jamais filtré ; une croyance d'une unité oubliée par le modèle (I4) est en `A_Trier`. | Haute | Reproduit (R3) : un message santé non classé figure dans `00_CORE`. | Filtrage strict : n'exporter que des unités classées hors catégories exclues et hors `A_Trier` ; retirer les exemples du lexique de l'export. | `social_semantics.py:396-420`, `:503-506`, `:519-528`, `:584-604` ; `drive_compiler.py:119-126` |
| P3 | `.gitignore` ignore `00_Meta`, `01_Episodique`, `02_Concepts`, `Google_Drive_Sync` et `_System_Buffer`, mais ni `04_Sources/` (résumés de tes lectures, passages surlignés, vidéos) ni les specs de `03_Kanban_Specs/<projet>/`. `AGENT_QUEUE.md` est suivi : il change à chaque action Kanban (d'où l'arbre de travail toujours modifié) et contient des chemins absolus de ta machine. Un `git add -A` les publierait. | Moyenne | Constaté (`git check-ignore`). | Ajouter `Vault_Data/04_Sources/*` et `Vault_Data/03_Kanban_Specs/*` (avec `.gitkeep`) ; retirer `AGENT_QUEUE.md` du suivi. | `.gitignore:24-46` |
| P4 | Le démon ne connaît que le titre de la fenêtre : `SENSITIVE_DOMAINS` n'y est jamais appliqué. Une page ameli, CAF ou FranceConnect au titre neutre est enregistrée, capturée après 180 s, et peut recevoir l'URL de l'onglet précédent, puisque le récepteur rejette l'onglet sensible sans prévenir le démon. | Moyenne | Reproduit (R11) : « Mes remboursements – ameli » et « Mon espace – caf.fr » non exclus. | Sur rejet d'un onglet, marquer la fenêtre en cours comme sensible (ni enregistrement, ni capture) et oublier le dernier onglet ; ajouter les marques courantes à `TITLE_BLACKLIST`. | `telemetry_daemon.py:364-369`, `:529-533`, `:584-604` ; `browser_telemetry_receiver.py:335-341` |
| P5 | Exclure une conversation après coup retire messages, statistiques et unités, mais garde ce qui en a été tiré : croyances et leurs extraits (`Axiomes.md`, `00_CORE`), idées et leurs extraits, Gold Examples du cache de style. | Moyenne | Reproduit (R7) : 0 message et 0 unité, mais 1 croyance et 1 idée avec l'extrait. | Purger les dérivés par `unit_id` et régénérer style, axiomes et Drive. | `db_manager.py:2600-2609` ; `social_ingestor.py:96-101` |
| P6 | Le serveur MCP expose à l'agent qui le lit (souvent un modèle cloud) les transcriptions complètes, les fiches de toutes catégories et des extraits de tes messages (avocat du diable, session socratique), sans `DRIVE_EXCLUDED_TOPICS`. README et documentation affirment que seuls Drive et le mode `cloud_api` sortent de la machine. | Moyenne | Lu | Documenter cette sortie ; filtre `MCP_EXCLUDED_TOPICS` (par défaut celui de Drive) sur les outils de lecture. | `exocortex_mcp_server.py:88-123`, `:181-211`, `:247-286` ; `README.md:185` |
| P7 | Les journaux exportés ne perdent que les lignes qui **nomment** une catégorie exclue : la synthèse rédigée par le LLM et les résumés de sessions Gemini sur ces sujets passent. | Basse | Lu | Construire la version exportée à partir des données (sessions et activités hors catégories exclues) plutôt que par filtrage de texte. | `drive_compiler.py:57-65`, `:262-268` |
| P8 | L'injecteur passe par le presse-papier : le bloc enrichi (extraits de fiches) entre dans l'historique du presse-papier Windows (Win+V) et, si elle est activée, dans la synchronisation cloud du presse-papier. | Basse | À vérifier (réglages Windows). | Poser les formats `ExcludeClipboardContentFromMonitorProcessing` et `CanIncludeInClipboardHistory = 0` (win32clipboard). | `hippocampus_hotkey.py:132-153` |
| P9 | `get_concept_note` (MCP) se rabat sur `02_Concepts/<cible>.md` sans confinement : une cible `../../README` lit un `.md` hors du coffre (seulement les chemins sans `_` ni espace). | Basse | Lu | `resolve_within` comme l'API. | `graph_rag.py:184-189` |

## Sécurité des services locaux

Le durcissement 0.5.2 tient : origine tierce sans en-tête CORS, `Host` contrôlé, jeton exigé pour les écritures, CSP sans script en ligne, échappement vérifié sur les vues ajoutées depuis (aucune interpolation non échappée dans `app.js`).

| ID | Constat et impact | Gravité | Preuve | Correctif proposé | Réf. |
| --- | --- | --- | --- | --- | --- |
| S1 | Deux GET ont un effet GPU sans jeton : `/api/graphrag/search` et `/api/ideas/{id}/socratic-prompt` chargent bge-m3 et prennent le verrou VRAM. Une page tierce peut les déclencher en requête « no-cors » (réponse illisible, effet exécuté), par exemple pendant une partie. | Basse | Reproduit : GET avec `Origin` tiers et `Sec-Fetch-Site: cross-site` → 200, sans `Access-Control-Allow-Origin`. | Ajouter ces routes au motif protégé, ou refuser tout `Sec-Fetch-Site: cross-site` sur `/api/*`. | `server.py:147-157`, `:656-676`, `:839-858` |
| S2 | `PATCH /api/kanban/tasks/{id}/status` accepte n'importe quel statut ; la tâche disparaît alors de toutes les colonnes. | Basse | Lu | Énumération des statuts dans le modèle Pydantic. | `server.py:98-99`, `:992-1002` |

## Exactitude des métriques

| ID | Constat et impact | Gravité | Preuve | Correctif proposé | Réf. |
| --- | --- | --- | --- | --- | --- |
| M1 | La corrélation social ↔ production prend la production dans `daily_metrics`, y compris les 254 journées estimées du cold start (forfait 0,7 × temps de chat Gemini), alors que la spec 0.8.1 exclut les périodes antérieures au démon. Elle ne garde ensuite que les jours à production > 0, ce qui écarte les journées très sociales sans aucune production, soit le signal même de la « procrastination ». | Moyenne | Reproduit (R4) : verdict « validation » (r = 1,0) sans aucune journée mesurée par le démon. Constaté : 254 lignes estimées, toutes avec production > 0. | Ignorer `is_estimated` ; jour « mesuré » = jour avec du temps d'écran dans `raw_activity`, production nulle comprise. | `db_manager.py:2542-2551` ; `cognitive_metrics.py:683` |
| M2 | Une position « nuancée » face à une croyance « pour » compte comme contraire et crée une révision. | Basse | Lu | Ne réviser que sur pour ↔ contre ; « nuancé » ajoute une source. | `social_semantics.py:265-275` |

## Fonctionnement et exploitation

| ID | Constat et impact | Gravité | Preuve | Correctif proposé | Réf. |
| --- | --- | --- | --- | --- | --- |
| F1 | Aucun déclenchement planifié de la consolidation : ni tâche Windows, ni horloge dans un démon, alors que la spec v0.0 prévoit 03h00 et que les lots 0.6.1 à 0.9.0 sont nocturnes (taxonomie hebdomadaire, Git, sémantique sociale, croyances, incubateur, lectures, vidéos, rapport mensuel). | Haute | Constaté : dernière consolidation le 24/10 vers 16 h ; `git_commits`, `ideas`, `beliefs` vides ; ni `taxonomy_state.json` ni état de synchronisation LanceDB. | Tâche planifiée Windows (`schtasks`, 03h00, « si inactif ») installée par une commande dédiée, et alerte dans le bandeau si la dernière nuit date de plus de 36 h. | `run_exocortex.py` ; `start_exocortex.bat` |
| F2 | Le modèle n'a pas de vision (confirmé en 0.5.7), mais le démon capture toujours la fenêtre active toutes les 180 s. Les images (contenu d'écran privé) attendent la nuit pour être supprimées sans analyse ; sans nuit (F1), elles restent : 5 captures du 22 au 24/10 sont encore dans le staging. | Moyenne | Lu ; constaté (5 fichiers `.webp`). | Réglage `SCREEN_CAPTURE_ENABLED` (désactivé tant qu'aucun modèle vision n'est déclaré). | `telemetry_daemon.py:593-604` |
| O1 | Plusieurs passes nocturnes relisent toute leur table sans borne : rattachement des engagements et surlignages (une requête par ligne jamais rattachée, chaque nuit), rattachement des visionnages aux empreintes, croyances relues pour chaque position. Sans gravité aujourd'hui (tables vides), le coût croît avec l'usage. | Basse | Lu | Borne temporelle (30 jours), marquage « sans correspondance », cache des croyances par lot. | `db_manager.py:2759-2779`, `:3015-3043` ; `social_semantics.py:265` |

## Documentation, dépendances et qualité

| ID | Constat et impact | Gravité | Preuve | Correctif proposé | Réf. |
| --- | --- | --- | --- | --- | --- |
| G1 | README et documentation fonctionnelle sont restés à 0.5.7 : « Version courante 0.5.7 », « 7 tables » (25 aujourd'hui), « Six vues » (9), « 5 outils » MCP (7), suites de tests « v0.1.2 → v0.5.7 », ni `--backfill-taxonomy` ni `--reset-divers`, arborescence sans les nouveaux modules ; la section « Ce qui peut sortir de la machine » omet MCP, injecteur et « Votre voix ». | Moyenne | Lu | Mettre à jour à chaque lot (case du gabarit de changelog). | `README.md:3`, `:14`, `:61-64`, `:154`, `:167`, `:185` ; `DOCUMENTATION_FONCTIONNELLE_ET_TECHNIQUE.md:4`, `:548-560` |
| G2 | Écart plan ↔ livraison : le plan réservait `00_CORE` au profil de style et au lexique (« tes propres textes ») ; les axiomes y sont aussi injectés. | Basse | Lu | Trancher et aligner plan ou code. | `Plan_Deploiement_Idees.md:26` ; `social_semantics.py:600-602` |
| G3 | Environnement et dette : `mcp` et `google-genai`, exigés par `requirements.txt`, ne sont pas installés (le MCP tourne en mode autonome, le mode `cloud_api` échouerait) ; `table_names()` de LanceDB est déprécié et cassera à la prochaine version majeure ; pyflakes relève 4 redéfinitions de `status` dans `server.py` (l'import de `fastapi.status` est inutile), 53 imports inutilisés, 2 f-strings vides et 2 variables mortes. | Basse | Constaté (`importlib.metadata`, avertissements de la suite, pyflakes). | `pip install -r requirements.txt` ; `list_tables()` ; nettoyage pyflakes. | `vector_store.py:78` ; `server.py:23` |

## Tests

La suite est saine : 338 tests passés, 1 ignoré (FastMCP, SDK `mcp` absent), en 61 s, sans toucher au coffre réel. Chaque lot a sa suite et les tests de contrat API ↔ `app.js` couvrent les nouvelles vues.

Ce qui manque, ce sont des tests d'enchaînement, là où se trouvent les constats Haute et Moyenne de cet audit : relancer une consolidation (I1), réécrire un journal annoté (I2), exporter Drive avec des données non classées (P2), deux consolidations simultanées (I6), une fusion qui touche les tables sociales (I3). Les douze reproductions de l'annexe sont écrites pour devenir des tests de non-régression presque telles quelles.

## Plan de remédiation proposé

L'ordre suit l'exposition des données, puis les pertes, puis l'exactitude. Le lot 0 tient en quelques minutes et ne demande aucun code.

### Lot 0 — Immédiat, sans code

1. `python run_exocortex.py --compile-drive`, puis contrôle de l'historique de versions Drive (P1).
2. Compléter `.gitignore` et sortir `AGENT_QUEUE.md` du suivi (P3).
3. `pip install -r requirements.txt` (G3).
4. En attendant F1 : une tâche planifiée Windows qui lance `python run_exocortex.py --consolidate` à 03h00.

### Lot 1 — Arrêter les pertes et doublons

1. Idempotence des fiches nocturnes par (date, pilier) (I1).
2. Préserver le texte libre des journaux (I2).
3. Verrou « consolidation en cours » et 409 côté API (I6).
4. Pas de vision sans Ollama ; nettoyer les 31 `ocr_snippet` factices (I5).
5. Pas de session ni de fiche sur un échec de transcription (I10).

### Lot 2 — Confidentialité

1. Filtrage strict de « Votre voix » ; exemples du lexique hors export (P2).
2. Fenêtre sensible signalée par le récepteur au démon (P4).
3. Purge des dérivés d'une conversation exclue (P5).
4. Filtre MCP et mise à jour de la section « Ce qui peut sortir » (P6).
5. Export des journaux construit depuis les données (P7) ; presse-papier hors historique (P8) ; confinement MCP (P9) ; GET à effet GPU protégés (S1).

### Lot 3 — Exactitude et taxonomie

1. Corrélation sociale sans estimations et avec les jours à production nulle (M1).
2. Liste unique des tables taxonomisées pour l'usage, la fusion et la remise à zéro (I3).
3. Unités sociales oubliées laissées à classer (I4) ; file de rétro-classification non bloquante (I7).
4. Identifiants Messenger stables entre HTML et JSON (I8) ; repère et fuseau Git (I9) ; révision des croyances (M2) ; statuts Kanban validés (S2).

### Lot 4 — Exploitation et documentation

1. Planification intégrée et alerte « nuit manquée » (F1) ; captures désactivées sans modèle vision (F2).
2. Bornes des passes nocturnes (O1).
3. README et documentation à jour, case « docs » dans le gabarit de changelog (G1, G2) ; dette pyflakes et LanceDB (G3).
4. Les douze reproductions converties en tests de non-régression.

Comme pour le premier audit, je peux rédiger ces lots en specs EXO-035 et suivantes, au format de ton Kanban.

## Annexe : preuves exécutées

Suite de tests sur ta machine : `338 passed, 1 skipped, 11 warnings in 61.07s` ; instantané de `Vault_Data/` (12 048 fichiers, taille et date) identique avant et après. Sorties condensées des reproductions (script cité dans « Méthode ») :

```text
R1  consolidation n°1 : 1 fiche ; n°2 : 2 fiches ; n°3 : 3 fiches (même date, même journée de 60 min)
R2  note manuelle présente = True ; après réécriture de la section « lectures » = False
R3  unité non classée (semantic_topic=None) ; extrait santé présent dans 00_CORE = True
R4  10 jours « mesurés » sans aucun démon (forfaits cold start) ; verdict = validation (r = 1.0)
R5  usage compté pour un sous-domaine social + idée = 0 ; ancien nom conservé après fusion ; sous-domaine social archivé
R6  3 unités : 1 classée, 2 en A_Trier, 0 restant à classer
R7  conversation exclue : 0 message, 0 unité, mais 1 croyance et 1 idée avec l'extrait
R8  fil Messenger : 1 message (HTML) puis 2 (JSON du même fil)
R9  première consolidation cpu_only=False, seconde cpu_only=True, exécutées simultanément pendant 2.0 s
R10 capture supprimée sans analyse ; ocr_snippet = '[Capture screen_20261020_100000.webp]' ; processed = 1
R11 « Mes remboursements – ameli » et « Mon espace – caf.fr » non exclus par le démon (l'URL ameli l'est côté récepteur)
R12 limite 20 : 0 session classée en 3 passages ; 5 sessions classables bloquées derrière 20 sessions A_Trier
S1  GET /api/graphrag/search depuis une origine tierce : 200, sans Access-Control-Allow-Origin
```

Constats en lecture seule sur tes données (comptages uniquement) : schéma en version 12 ; 139 activités du 21 au 24/10, dont 31 avec le marqueur `[Capture screen_…` ; 258 lignes `daily_metrics`, dont 254 estimées ; `git_commits`, `ideas`, `beliefs` et tables sociales vides ; 34 sous-domaines actifs, aucun « Divers » ; 5 captures dans le staging, non référencées ; exports Drive datés du 24/10 16:02 (15 lignes nommant une catégorie exclue).
