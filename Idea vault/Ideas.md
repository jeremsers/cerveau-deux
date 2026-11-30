# 🧠 MINE D'IDÉES & BACKLOG PRODUIT — EXOCORTEX
*Document de référence Product Management (Vision : Jumeau Socratique, Omniscience Locale & Granularité Analytique).*

---

## PILIER 1 : TAXONOMIE FRACTALE & GRANULARITÉ "BANDEUR DE STATS"
*Résoudre le manque de précision des 16 macro-catégories sans perdre la propreté du coffre.*

### 1.1. Architecture Taxonomique à 3 Niveaux (Rigide -> Semi-Dynamique -> Atomique)
Au lieu d'écraser toute la donnée dans `semantic_topic`, structurer chaque activité et chaque note sur 3 étages :
- **Niveau 1 — Le Pilier (`macro_topic`) :** Les 16 catégories fermées actuelles (ex: `IA_et_LLM_Local`, `MMORPG_et_Esport`). Sert de fondation stable sur 10 ans.
- **Niveau 2 — Le Sous-Domaine (`sub_topic`) :** Niveau intermédiaire semi-ouvert (5 à 10 sous-catégories max par pilier, auto-gérées par le Consolidateur). 
  - *Exemples sous `IA_et_LLM_Local` :* `RAG_et_VectorDB`, `Quantization_et_VRAM`, `Agents_et_MCP`, `Prompt_Architecture`.
  - *Exemples sous `Introspection_et_Neuroatypie` :* `Monotropisme_et_Focus`, `Masking_Social`, `Bilans_Cliniques`, `Metacognition`.
- **Niveau 3 — Les Entités & Micro-Sujets (`entities_json`) :** Extraction directe des outils, projets ou concepts précis manipulés (ex: `["LanceDB", "BGE-M3", "HybridGraphRAG"]`).

### 1.2. Visualisation Multi-Échelle dans le Dashboard
- **Treemap & Sunburst Profonds (4 niveaux de zoom) :** Passer de `Mode Cognitif -> Macro-Topic -> Application` à `Macro-Topic -> Sous-Domaine -> Entité/Projet -> Mode Cognitif`. Pouvoir cliquer sur `Dev_et_Architecture_Tech` et voir exactement le split en heures entre `Exocortex`, `Frontend_Astro` et `Debugging_SQLite`.
- **Matrice "Consommation vs Cristallisation" par Sous-Domaine :** Calculer le ratio entre le volume d'inputs (heures de lecture web, vidéos, questions) et le volume d'outputs (commits Git, notes de concepts, pavés écrits) au niveau du *Sous-Domaine* pour voir exactement où tu produis et où tu consommes passivement.
- **Tracker de Cycles d'Obsession (Courbe de Burst) :** Modéliser la durée de vie mathématique de tes *micro-obsessions* (Niveau 2 et 3) : détecter l'intensité des 5 premiers jours, prédire le moment de saturation/abandon, et afficher où se situe ton sujet actuel sur ta courbe-type.

---

## PILIER 2 : L'EXTENSION NAVIGATEUR "OMNISCIENTE" (100% Local)
*Transformer l'extension en véritable capteur intégral de ton activité numérique (0 fuite cloud, traitement nocturne local).*

### 2.1. Télémétrie d'Engagement Réel (Au-delà du simple onglet actif)
- **Scroll Depth & Temps de Lecture Actif :** Ne pas juste envoyer l'URL à l'ouverture de l'onglet. Traquer le pourcentage de scroll de la page, la vitesse de défilement et le temps passé avec la fenêtre réellement au premier plan.
- **Capture des Surlignages (Text Selection) :** Dès que tu sélectionnes du texte à la souris sur une page web pendant plus de 2 secondes (un réflexe classique de lecture attentive) ou que tu fais `Ctrl+C`, l'extension capture automatiquement le paragraphe comme "Extrait d'intérêt majeur" lié à l'URL.

### 2.2. Extraction Automatique du Contenu Lu (DOM Reader Local)
- **Aspiration du Texte Brut (Articles, Docs, Reddit, Forums) :** Si tu restes actif sur une page web plus de 60 secondes (seuil d'intérêt validé), le `content_script` extrait le texte principal de la page (façon *Firefox Reader View*, sans pubs ni menus) et l'envoie au récepteur local `127.0.0.1:8502` pour stockage en buffer.
- **Digestion Nocturne :** La nuit, le modèle local 12B/26B lit ce que tu as lu dans la journée pour savoir *exactement* quelle documentation ou quel thread Reddit a nourri ta réflexion, sans que tu aies eu besoin d'enregistrer un favori.

### 2.3. Tracker YouTube "Deep Watch" & Sous-titres Temps Réel
- **Sonde du Player Vidéo (`<video>`) :** Sur YouTube, l'extension lit directement l'état du player HTML5 : durée totale de la vidéo, temps réellement visionné (`currentTime`), vitesse de lecture (`playbackRate` à 1.5x ou 2x), et pauses.
- **Validation & Transcript Automatique :** Si le ratio de visionnage réel dépasse 70% de la vidéo (ou > 10 minutes continues), l'extension (ou le démon via `youtube-transcript-api`) aspire automatiquement le transcript complet, le tague avec le `Macro-Topic` + `Sous-Domaine` + `Entités`, et l'indexe avec le marqueur `origin: ["youtube_watched"]`.

---

## PILIER 3 : LE JUMEAU SOCRATIQUE & LES LOGS DE DISCUSSION (Discord / Messenger / IA)
*Cloner ta structure de pensée et ta syntaxe pour créer un contradicteur sur-mesure.*

### 3.1. Ingestion Sélective Discord & Messenger
- **Filtre Anti-Bruit Social :** Ignorer les messages courts ("ok", "lol", logistique). Extraire uniquement tes propres messages (ou salves de messages consécutifs) dépassant 300 caractères pour isoler tes raisonnements construits ("Rubber Duck" social).
- **Stats de Sociabilité & Chronobiologie :** Ajouter un volet analytique sur tes 5-10 ans d'archives (heures où tu parles le plus, cycles "bursts sociaux vs phases ermite", répartition de tes sous-domaines de discussion selon tes interlocuteurs).

### 3.2. Profilage Stylistique & Dictionnaire Conceptuel
- **Extraction Syntaxique :** Analyser tes messages pour formaliser tes règles d'écriture naturelles (rythme haché, densité maximale par mot, absence de formules de politesse artificielles, hybridation argot/termes techniques précis) + compilation de 50 "Gold Examples" de ta prose.
- **Index de Compression Sémantique (`Lexique_Personnel.md`) :** Repérer et définir automatiquement tes méta-concepts et expressions récurrentes (ex: *"bandeur de stats"*, *"bruit social"*, etc.) pour que le LLM comprenne tes raccourcis sans explication.

### 3.3. Moteur Dialectique & Métacognition
- **L'Avocat du Diable Historique (Crash-Test d'Idée) :** Quand tu débats d'une nouvelle idée, l'Exocortex cherche dans tes notes et logs passés ce que le "Toi d'il y a 1 an" aurait utilisé comme argument pour contredire ou tester ta thèse actuelle.
- **Détecteur Mensuel de Biais & Angles Morts :** Rapport automatique fin de mois identifiant tes patterns (ex: sur-optimisation prématurée, sujets très recherchés sur le web mais jamais passés en production).
- **Question Socratique du Matin :** Ajout dans `00_BOOTLOADER_DEMAIN.md` d'une seule question de fond inconfortable générée par le 26B sur le travail de la veille pour challenger l'utilité réelle de ce que tu t'apprêtes à coder ou creuser.

---

## PILIER 4 : L'INCUBATEUR D'IDÉES ZÉRO-FRICTION (Refonte Kanban)
- **Alimentation 100% Passive :** Suppression du workflow lourd de création de tickets. Le `NightConsolidator` scanne les chats IA et les logs Discord capturés par l'extension pour extraire de lui-même les idées évoquées à la volée (*Open Loops*) et les ranger par `Macro-Topic > Sous-Domaine`.
- **Lanceur de Session Socratique :** Un simple clic sur une idée dans l'interface prépare un prompt contenant l'idée + tes notes passées + ton profil de Jumeau Socratique pour démarrer immédiatement l'itération.

## pipeline logs messenger/discord

La Double Passe d'Ingestion (Le Pipeline d'Exhaustivité)

Pour répondre à ton obsession d'exhaustivité tout en protégeant ton coffre, la base SQLite (telemetry.db) va stocker 100 % de la matière brute, tandis que la distillation sémantique se fera en deux flux parallèles distincts.
Étape 0 : La Table Brute Universelle (social_raw_messages)

On crée une table SQLite dédiée qui absorbe absolument tout (le "tout, sans exception" pour tes stats) :

    source : 'discord' | 'messenger'

    timestamp : Date et heure

    author : Toi ou un tiers

    content : Texte brut

    channel_or_conversation : Nom du salon ou du contact

    is_me : Booléen (1 si c'est toi, 0 si c'est un tiers)

Passe 1 : Le Volet Statistiques & Profilage Global (Le "Tout-Permis")

    Cible : 100 % des messages de la table social_raw_messages, y compris les messages des autres et les messages courts ("ok", "lol", emojis, logistique).

    Ce qu'elle calcule (pour le Dashboard Streamlit / "Bandeur de Stats") :

        Batterie Sociale & Rythmes : Heatmaps croisées montrant à quelles heures et quels jours de la semaine tu es le plus actif socialement par rapport à tes heures de code.

        Analyse relationnelle : Qui te parle de quoi ? Quel est le ratio de volume de messages entre toi et tes interlocuteurs sur les 5 dernières années ?

        Dynamique des flux : Est-ce que tes pics de discussion sociale coïncident avec des baisses de productivité (procrastination sociale) ou au contraire avec des phases de validation d'idées ?

    Stockage : Tables d'agrégation temporelle pour alimenter les graphiques Plotly sans saturer la VRAM.

Passe 2 : Le Volet Sémantique, Stylistique & Socratique (Le Filtre Anti-Bruit Social)

    Cible : Uniquement tes messages (is_me = 1), après un filtrage drastique anti-bruit :

        Suppression automatique des messages de moins de 150-200 caractères (adieu les "oui", "haha", "re").

        Suppression des liens seuls ou de la pure logistique sans argumentaire.

        Conservation des "pavés", des explications techniques, des coups de gueule argumentés et des débats (ce que l'on a appelé l'effet Rubber Duck social).

    Ce qu'elle extrait (pour nourrir ton Jumeau Socratique) :

        Clonage de style : Analyse par LLM local de ta syntaxe, de ton rythme haché, de ton vocabulaire d'ancrage (connecteurs, argot, jargon technique) pour alimenter ton profil de style dans 00_CORE_IDENTITE_ET_STYLE.md.

        Extraction d'Axiomes : Repérage de tes prises de position profondes au fil des ans (ex: tes choix d'archi, tes avis sur l'IA, tes postures) pour alimenter la base de tes croyances et permettre au LLM de jouer l'avocat du diable contre toi.

Résumé de l'architecture des données pour ton projet :
Plaintext

[ Logs Bruts Discord / Messenger ] 
       │
       ▼
[ Table SQLite Brute : 100% des messages ] ──(Passe 1: Stats & Rythmes Sociaux)──► Dashboard Streamlit
       │
       ├──(Filtre Anti-Bruit : Uniquement tes messages > 200 car.)
       │
       ▼
[ Passe 2 : Distillation Sémantique & Stylistique ] ──► Profil Jumeau Socratique & Lexique