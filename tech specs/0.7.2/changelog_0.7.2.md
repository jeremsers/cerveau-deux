---
task_id: "EXO-027"
project_id: "exocortex"
component_tag: "browser-extension"
title: "v0.7.2 — YouTube « Deep Watch » et GraphRAG sur les sources"
status: "done"
---
# EXO-027 — v0.7.2 — YouTube « Deep Watch » et GraphRAG sur les sources

## 1. CHANGELOG & SPÉCIFICATIONS TECHNIQUES

### 1.1 Objectif du Patch
Dernier lot du Pilier 2. L'historique YouTube de Takeout dit qu'une vidéo a été ouverte, pas qu'elle a été regardée. Ce lot mesure le **visionnage réel**, garde la **transcription** des vidéos vraiment regardées, les digère en fiches sources et rend lectures et vidéos **interrogeables par GraphRAG**, à côté de vos fiches et avec un poids moindre.

### 1.2 Contenu
1. **Sonde vidéo** (`capture_script.js`, sur `youtube.com`, même feu vert que la capture étendue) : chaque seconde, intervalles de la vidéo réellement lus (fusionnés), vitesse de lecture, pauses, sauts, plus longue lecture continue, durée. Envoi (`VIDEO_WATCH`) toutes les 60 s, au passage en arrière-plan, à la fermeture et au changement de vidéo (navigation interne de YouTube). Vidéos classiques et Shorts.
2. **Transcription** : dès que la vidéo est **vraiment regardée** (`YOUTUBE_DEEP_WATCH_PCT` = 70 % de sa durée, ou `YOUTUBE_DEEP_WATCH_MIN_SEC` = 10 min d'affilée), une seule fois par visite :
   - le pont `youtube_main_world.js` (monde `MAIN`, YouTube uniquement) renvoie la liste des pistes de sous-titres déjà chargée par le lecteur ; il ne lit ni n'envoie rien d'autre et ne contacte aucun serveur ;
   - le script de capture n'accepte que les URL `https://www.youtube.com/api/timedtext…` (la page pourrait forger la réponse), préfère les langues `YOUTUBE_TRANSCRIPT_LANGUAGES` (fr puis en) et les pistes manuelles aux automatiques, et lit la piste au format json3 (requête vers youtube.com, comme le lecteur) ;
   - à défaut, repli sur les **sous-titres affichés** pendant le visionnage (`dom_captions`).
3. **Réception** : `POST /telemetry/video_watch` (identifiant de vidéo à 11 caractères, URL YouTube uniquement, nombres bornés, maxima conservés) et `POST /telemetry/transcript` (source `timedtext` ou `dom_captions`, au moins 200 caractères, borné à `YOUTUBE_TRANSCRIPT_MAX_CHARS`) ; liste noire et détection de secret comme les autres routes.
4. **Tables** (migration v8) : `video_watch_sessions` (une ligne par visionnage) et `youtube_videos` (transcription, statut, taxonomie, fiche). Chaque visionnage est **relié à l'empreinte YouTube de Takeout** de même titre à moins de 12 h (`footprint_id`).
5. **Digestion nocturne** (`src/consolidators/video_digest.py`, dans la passe « Lectures ») : au plus `YOUTUBE_DIGEST_MAX_PER_NIGHT` (10) vidéos par nuit, seulement si le visionnage est qualifié (sinon la vidéo est réévaluée la nuit suivante sans bloquer la file) ; fiche **`04_Sources/YouTube/video-<titre>.md`** (`origin: [youtube_watched]`, identifiant, chaîne, part regardée, minutes réelles, sous-domaine, entités) indexée dans la table `sources`.
6. **Repli réseau optionnel** : `youtube-transcript-api`, **désactivé par défaut** (`YOUTUBE_TRANSCRIPT_API_FALLBACK=false`) et non installé par `requirements.txt` ; activé, il ne sert qu'aux vidéos vraiment regardées dont aucune transcription n'a été reçue.
7. **Journal** : la section `lectures` liste aussi les **vidéos regardées** du jour (fiche si digérée, sinon lien vers la vidéo, chaîne, minutes, part vue). Toujours exclue de l'export Drive. Transcriptions effacées après `WEB_CONTENT_RETENTION_DAYS`.
8. **GraphRAG** : `search_hybrid` renvoie en plus `source_nodes`, issus de la table `sources` ; leur similarité est multipliée par `GRAPHRAG_SOURCES_WEIGHT` (0,8) pour qu'à pertinence égale vos fiches passent devant ; `GRAPHRAG_SOURCES_K` (3) sources au plus, filtrables par pilier. Sans fiche source, aucune recherche supplémentaire.
   - API `/api/graphrag/search` : `source_nodes` et nœuds de type `source` ; nouvel endpoint `GET /api/sources/{slug}` (confiné à `04_Sources/Web` et `04_Sources/YouTube`).
   - Command Center : cartes « 📚 / ▶️ source » après vos fiches (textes échappés), ouverture de la fiche source.
   - Injecteur Hippocampe : section « Sources lues ou regardées (pondérées) » dans le contexte injecté.
   - Le serveur MCP renvoie le résultat complet, sources comprises.

### 1.3 Fichiers modifiés
`browser_extension/manifest.json` (0.7.2), `browser_extension/capture_script.js`, `browser_extension/background.js`, `browser_extension/youtube_main_world.js` (nouveau), `src/daemons/browser_telemetry_receiver.py`, `src/database/db_manager.py`, `src/database/graph_rag.py`, `src/consolidators/video_digest.py` (nouveau), `src/consolidators/reading_digest.py`, `src/api/server.py`, `src/web_gui/app.js`, `src/daemons/hippocampus_hotkey.py`, `src/llm/prompts.py`, `src/config.py`, `src/__init__.py`, `src/web_gui/index.html`, `start_web_center.bat`, `requirements.txt`, `.env.example`, `README.md`, `tests/test_v052_network_exposure_verification.py`, `tests/test_v072_youtube_deep_watch_verification.py` (nouveau).

## 2. VÉRIFICATION

Suite `tests/test_v072_youtube_deep_watch_verification.py` (15 tests) :
- **Récepteur réel** : visionnage accepté, règle « 10 min continues » suffisante, maxima conservés, 4 charges invalides refusées (identifiant, domaine non YouTube, vitesse, pourcentage) ; transcription acceptée, source inconnue et texte trop court refusés, titre sur liste noire rejeté, vidéo digérée non redigérée.
- **Base** : migration v8 ; visionnage relié à l'empreinte Takeout du même soir et non à celle de trois jours plus tôt.
- **Digestion** (LLM simulé) : fiche `04_Sources/YouTube` complète, rien dans `02_Concepts` ; vidéo survolée laissée en attente sans bloquer la file ; repli `youtube-transcript-api` **inactif par défaut** (aucun appel), actif sur demande ; vidéo listée dans le journal ; transcription expirée effacée.
- **GraphRAG** : sources classées et pondérées (90 % brut → 72 %), type web/YouTube et URL ; aucune recherche dans `sources` sans fiche source ; API (nœuds `source`, endpoint de lecture, chemin hors dossier refusé) ; cartes du Command Center échappées ; section dédiée de l'injecteur.
- **Extension** : pont `MAIN` limité à YouTube, sans `fetch` ni API `chrome` ; filtre des URL timedtext ; messages vidéo relayés seulement avec le feu vert (Node).

Résultats : **264 passed, 1 skipped** avec `python -m pytest tests`. Aucun fichier de `Vault_Data/` modifié par la suite.

Vérification dans Chrome headless : faux `www.youtube.com` servi en HTTPS local (certificat jetable, résolution DNS redirigée vers 127.0.0.1), lecteur simulé (20 s à vitesse 2, pause de 2 s), pont `MAIN` et capture réels. Résultat : la piste forgée vers `evil.example` est ignorée, la piste française est choisie et lue une seule fois, la transcription part à 70 %, la pause est comptée et le dernier envoi indique 80 % vus à vitesse 2.

## 3. POINTS D'ATTENTION
- **Recharger l'extension** (0.7.2). Le pont YouTube s'exécute dans la page mais ne fait que répondre au script de capture.
- YouTube restreint parfois la lecture directe des pistes de sous-titres : la transcription vient alors des sous-titres **affichés**, donc seulement si vous les avez activés pendant le visionnage. Sans aucune transcription, la vidéo figure dans le journal mais n'a pas de fiche (sauf repli `youtube-transcript-api` activé).
- Le rattachement aux empreintes Takeout suppose des titres identiques ; un titre modifié après coup par la chaîne n'est pas relié.
- Le poids des sources dans GraphRAG se règle par `GRAPHRAG_SOURCES_WEIGHT` (1,0 = même poids que vos fiches).
