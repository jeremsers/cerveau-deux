---
task_id: "EXO-025"
project_id: "exocortex"
component_tag: "browser-extension"
title: "v0.7.0 — Extension : interrupteur de capture, engagement réel et surlignages"
status: "done"
---
# EXO-025 — v0.7.0 — Extension : interrupteur de capture, engagement réel et surlignages

## 1. CHANGELOG & SPÉCIFICATIONS TECHNIQUES

### 1.1 Objectif du Patch
Premier lot du Pilier 2 (extension « omnisciente »). Jusqu'ici l'extension ne voyait que l'URL et le titre de l'onglet actif, plus les échanges sur les trois plateformes d'IA. Ce lot lui fait mesurer **ce que vous lisez vraiment** (temps actif au premier plan, défilement) et **ce que vous retenez** (passages sélectionnés ou copiés), sous un contrôle explicite : un interrupteur, une pause d'une heure, et la liste noire appliquée avant tout envoi.

### 1.2 Arbitrage avec l'invariant v0.5.2 (E6)
La v0.5.2 limitait l'injection aux plateformes d'IA. Comme prévu par le plan (arbitrage n° 1), un second script, `capture_script.js`, est injecté sur les pages **http(s)** (et non `<all_urls>` : ni `file://`, ni `127.0.0.1`/`localhost`), mais il est **inerte** : avant de poser le moindre écouteur, il demande l'état au service worker et s'arrête si la capture étendue est désactivée (valeur par défaut), en pause, en navigation privée, si le récepteur est injoignable, ou si la page est sur la liste noire. Le test E6 de v0.5.2 vérifie désormais cet invariant.

### 1.3 Contenu
1. **Fenêtre de l'extension** (`popup.html`, `popup.js`, sans script en ligne) : interrupteur « Capture étendue », bouton **Pause 1 h** et **Reprendre**. État dans `chrome.storage.local`. Badge : `ON` (capture étendue active), `II` (pause, levée automatiquement par `chrome.alarms`).
2. **Pause** : suspend **toute** la télémétrie de l'extension (onglets, tours de chat IA, capture étendue).
3. **Manifeste 0.7.0** : permissions `storage` et `alarms`, `incognito: "not_allowed"` (l'extension ne peut pas être activée en navigation privée), et le service worker refuse en plus tout message d'un onglet privé.
4. **Liste noire servie à l'extension** : `GET /config` (jeton requis) renvoie `SENSITIVE_DOMAINS`, `TITLE_BLACKLIST` et les réglages de capture ; le service worker applique la même règle que le récepteur (domaine ou sous-domaine sensible, terme en mot entier sans accents) **avant** d'envoyer, puis le récepteur la contrôle de nouveau.
5. **Engagement réel** (`POST /telemetry/engagement`, table `web_engagement`) : une ligne par visite de page (`page_session_id`) ; temps actif compté seconde par seconde seulement si l'onglet est visible, la fenêtre au premier plan et une interaction a eu lieu depuis moins de `WEB_ENGAGEMENT_IDLE_SEC` (90 s), ou si une vidéo/un son est en lecture ; défilement maximal (%) ; vitesse de défilement (px/s, sur les défilements continus). Envoi toutes les 60 s, au passage en arrière-plan et à la fermeture ; les navigations internes des applications monopages ouvrent une nouvelle visite. Le récepteur ne garde que les maxima (un envoi rejoué ne fait pas régresser les totaux).
6. **Surlignages** (`POST /telemetry/highlight`, table `web_highlights`) : sélection d'au moins 20 caractères tenue plus de `WEB_HIGHLIGHT_HOLD_MS` (2 s), ou copie (Ctrl+C) ; paragraphe de contexte ; textes bornés à `WEB_HIGHLIGHT_MAX_CHARS` (2 000) ; **jamais dans un champ de saisie** (`input`, `textarea`, `contenteditable`) ; dédoublonnés par page et texte normalisé ; rejetés si le titre, le texte ou le contexte contient un terme de la liste noire ou la valeur d'un secret (`contains_secret_disclosure`).
7. **Validation** côté récepteur : URL http(s) uniquement (nettoyée des paramètres de pistage), identifiant de visite `[A-Za-z0-9_-]{8,64}`, nombres bornés, déclencheur `hold` ou `copy`, corps JSON objet ; jeton et taille maximale comme les routes existantes.
8. **Rattachement à l'activité** : `link_web_rows_to_activities()` (chaque nuit après la Passe 1) relie engagements et surlignages à la fenêtre de **navigateur** active au même instant dans `raw_activity`, en préférant la même URL.
9. **Migration SQLite v6** : tables `web_engagement` et `web_highlights`.

### 1.4 Fichiers modifiés
`browser_extension/manifest.json`, `browser_extension/background.js`, `browser_extension/capture_script.js` (nouveau), `browser_extension/popup.html` (nouveau), `browser_extension/popup.js` (nouveau), `src/daemons/browser_telemetry_receiver.py`, `src/database/db_manager.py`, `src/consolidators/night_consolidator.py`, `src/config.py`, `src/__init__.py`, `src/web_gui/index.html`, `start_web_center.bat`, `.env.example`, `README.md`, `tests/test_v052_network_exposure_verification.py`, `tests/test_v070_extension_capture_verification.py` (nouveau).

## 2. VÉRIFICATION

Suite `tests/test_v070_extension_capture_verification.py` (23 tests) :
- **Récepteur réel** (port éphémère) : `/config` refusé sans jeton et conforme aux réglages ; engagement conservant les maxima et l'URL nettoyée ; 5 charges invalides refusées (identifiant, `javascript:`, nombres hors bornes ou de mauvais type) ; domaine sensible, titre sur liste noire et divulgation de secret rejetés en 204 sans écriture ; surlignage dédoublonné, borné et validé ; nouvelles routes refusées sans jeton.
- **Base** : migration v6 ; rattachement à la fenêtre de navigateur (et non à VS Code ouverte au même moment), surlignage hors fenêtre laissé libre.
- **Logique de l'extension sous Node** (API `chrome` et `fetch` simulées) : feu vert refusé si capture désactivée, en pause, onglet privé, domaine sensible ou titre sur liste noire ; capture étendue non envoyée sans feu vert ; pause coupant aussi les tours de chat ; badge `ON` / `II` / vide ; `capture_script.js` n'arme **aucun** écouteur sans feu vert (ni si le service worker ne répond pas), et arme sélection, copie, défilement et visibilité avec.
- **Manifeste et fenêtre** : version, permissions, `incognito`, motifs d'injection ; aucun script en ligne dans la fenêtre.

Résultats : **234 passed, 1 skipped** avec `python -m pytest tests`. Aucun fichier de `Vault_Data/` modifié par la suite.

Vérification dans Chrome headless (protocole DevTools, API `chrome` simulée, page de test locale) : sélection tenue 2,6 s → surlignage `hold` avec son paragraphe ; sélection de 0,5 s → rien ; copie → surlignage `copy` ; sélection dans un `textarea` copiée → rien ; 7 s de défilement actif puis passage en arrière-plan → engagement (10 s actives, défilement 100 %, 400 px/s). Feu vert refusé : une seule demande d'état, aucun autre message.

## 3. POINTS D'ATTENTION
- **Recharger l'extension** dans `chrome://extensions` après la mise à jour : Chrome demandera la permission d'accéder aux sites (nouveau script). La capture étendue reste désactivée tant que vous ne l'activez pas dans la fenêtre de l'extension.
- Le démon de télémétrie (récepteur 8502) doit tourner : sans lui, l'extension ne reçoit pas la liste noire et la capture étendue reste inerte.
- Les surlignages et engagements ne sont pas encore exploités : la digestion nocturne des lectures et leur section dans le journal arrivent en 0.7.1. Ils ne sont jamais exportés vers Drive.
- La liste noire de l'extension est mise en cache 10 minutes : une modification de `TITLE_BLACKLIST_EXTRA` ou des domaines sensibles s'applique côté extension au plus tard 10 minutes après le redémarrage du démon (immédiatement côté récepteur).
