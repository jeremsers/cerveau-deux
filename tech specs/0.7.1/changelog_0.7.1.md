---
task_id: "EXO-026"
project_id: "exocortex"
component_tag: "browser-extension"
title: "v0.7.1 — Lecteur DOM local et digestion nocturne des lectures"
status: "done"
---
# EXO-026 — v0.7.1 — Lecteur DOM local et digestion nocturne des lectures

## 1. CHANGELOG & SPÉCIFICATIONS TECHNIQUES

### 1.1 Objectif du Patch
Deuxième lot du Pilier 2. La v0.7.0 mesurait combien de temps vous lisiez une page ; ce lot garde **ce que la page disait**. Le contenu principal est extrait dans le navigateur, sans service externe, puis digéré la nuit en fiches sources rangées dans la taxonomie à trois niveaux, séparées de vos propres fiches.

### 1.2 Contenu
1. **Lecteur DOM** (`capture_script.js`) : après `WEB_CONTENT_MIN_ACTIVE_SEC` (60 s) de lecture **active** sur une visite, le contenu principal est extrait par **Readability.js 0.5.0** (Mozilla, Apache 2.0), embarqué dans l'extension (`browser_extension/vendor/`, licence jointe, aucune requête réseau ni `eval`), sur une **copie** du document (la page n'est pas modifiée). Une seule extraction par visite ; textes de moins de 500 caractères ignorés. Soumis au même feu vert que la capture étendue (interrupteur, pause, navigation privée, liste noire).
2. **Réception** (`POST /telemetry/page_content`) : URL http(s) nettoyée, texte normalisé et borné à `WEB_CONTENT_MAX_CHARS` (100 000), rejet silencieux (204) d'un domaine sensible, d'un titre sur liste noire ou d'un texte contenant la valeur d'un secret. La configuration servie à l'extension inclut les nouveaux seuils.
3. **Table `web_pages`** (migration v7) : une ligne par URL normalisée (schéma et hôte en minuscules, sans `/` final, fragment ni paramètres de pistage) ; visites comptées ; tant que la page attend sa digestion, le texte le plus long reçu est conservé ; une page digérée n'est jamais redigérée.
4. **Passe nocturne « Lectures »** (`src/consolidators/reading_digest.py`, juste après la Passe 1) :
   - au plus `WEB_DIGEST_MAX_PER_NIGHT` (20) pages, sous la session VRAM de la nuit, avec le 12B ;
   - le prompt contient le temps de lecture active, la part de page parcourue et, en priorité, **vos passages surlignés** ;
   - `ReadingDigestSchema` : intérêt de la page, titre, résumé, 3 à 6 points clés, pilier, sous-domaine, entités (résolus par le registre taxonomique de 0.6.0) ;
   - page sans contenu de fond → `skipped` ; réponse invalide → `failed` ; mode CPU ou Ollama absent → la page reste en attente ;
   - fiche **`04_Sources/Web/lecture-<titre>.md`** (`type: source`, `origin: [web_read]`, URL, domaine, temps actif, défilement, sous-domaine, entités) : points clés, passages surlignés datés, lien vers la page ; même URL → même fiche, homonymes suffixés ;
   - indexation dans une table LanceDB **`sources`** distincte de `concepts` (`get_sources_store()`, état de synchronisation séparé) ; `02_Concepts/` reste réservé à vos réflexions.
5. **Section `lectures` des journaux** : pour chaque jour de la période de rétention ayant des lectures ou des surlignages, la section liste les pages (lien vers la fiche source si digérée, sinon vers la page avec son état), le temps actif et la part lue, puis les passages surlignés reliés à leur source. Les autres sections du journal sont conservées.
6. **Confidentialité** :
   - la section `lectures` n'est **jamais exportée vers Google Drive** (`strip_sections`, appliqué par la compilation des 7 derniers journaux) ; les fiches `04_Sources/` ne sont pas compilées non plus ;
   - le texte brut des pages est effacé après `WEB_CONTENT_RETENTION_DAYS` (14) jours ; une page jamais digérée dans ce délai passe au statut `expired`.
7. **Arborescence** : `04_Sources/Web/` et `04_Sources/YouTube/` créés par `ensure_directories`.

### 1.3 Fichiers modifiés
`browser_extension/manifest.json` (0.7.1), `browser_extension/capture_script.js`, `browser_extension/background.js`, `browser_extension/vendor/Readability.js` et `Readability-LICENSE.md` (nouveaux), `src/daemons/browser_telemetry_receiver.py`, `src/database/db_manager.py`, `src/database/vector_store.py`, `src/consolidators/reading_digest.py` (nouveau), `src/consolidators/night_consolidator.py`, `src/consolidators/drive_compiler.py`, `src/utils/episodic_journal.py`, `src/llm/prompts.py`, `src/config.py`, `src/__init__.py`, `src/web_gui/index.html`, `start_web_center.bat`, `.env.example`, `README.md`, `tests/test_v052_network_exposure_verification.py`, `tests/test_v070_extension_capture_verification.py`, `tests/test_v071_reading_digest_verification.py` (nouveau).

## 2. VÉRIFICATION

Suite `tests/test_v071_reading_digest_verification.py` (15 tests) :
- **Base** : migration v7, dossiers `04_Sources`, dédoublonnage par URL normalisée avec conservation du texte le plus long, page digérée non redigérée.
- **Récepteur réel** : contenu accepté et nettoyé, trop court refusé (400), borné à 100 000 caractères, domaine sensible et secret rejetés (204), configuration servie.
- **Digestion** (LLM simulé) : fiche écrite dans `04_Sources/Web/` et **rien dans `02_Concepts/`**, prompt contenant temps actif, défilement et surlignage, frontmatter complet, indexation dans `sources` ; page sans fond écartée, réponse invalide en échec ; attente sans LLM ; plafond nocturne ; même titre pour deux URL → fiche suffixée.
- **Journal et Drive** : section `lectures` (fiche digérée, page en attente, surlignage relié, libellés sans crochets ni barre verticale), section `telemetrie` conservée, export Drive des 7 jours **sans** la section `lectures`.
- **Rétention** : texte effacé et statut `expired` au-delà de 14 jours, page récente intacte.
- **Extension** : Readability embarqué avec sa licence et sans appel réseau ; `PAGE_CONTENT` relayé seulement avec le feu vert (Node).

Résultats : **249 passed, 1 skipped** avec `python -m pytest tests`. Aucun fichier de `Vault_Data/` modifié par la suite.

Vérification dans Chrome headless (API `chrome` simulée, page locale de 60 paragraphes, seuil abaissé à 3 s) : une seule extraction `PAGE_CONTENT` de 7 489 caractères (le contenu d'un `textarea` exclu), en plus des surlignages et de l'engagement de v0.7.0.

## 3. POINTS D'ATTENTION
- **Recharger l'extension** (version 0.7.1) dans `chrome://extensions`.
- Les sites qui chargent leur contenu très tardivement ou derrière une interaction peuvent ne rien livrer à Readability : la page n'apparaît alors qu'avec son engagement.
- La digestion consomme environ un appel au 12B par page (20 au plus par nuit). En mode CPU, les pages attendent ; au-delà de 14 jours sans digestion, leur texte est effacé.
- La recherche GraphRAG n'interroge pas encore la table `sources` : c'est l'objet de 0.7.2.
