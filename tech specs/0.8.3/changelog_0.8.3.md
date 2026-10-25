---
task_id: "EXO-031"
project_id: "exocortex"
component_tag: "socratic-engine"
title: "v0.8.3 — Moteur dialectique et métacognition"
status: "done"
---
# EXO-031 — v0.8.3 — Moteur dialectique et métacognition

## 1. CHANGELOG & SPÉCIFICATIONS TECHNIQUES

### 1.1 Objectif du Patch
Dernier lot du Pilier 3 (jumeau socratique). Les croyances, messages et rythmes accumulés en 0.6 → 0.8.2 servent enfin à **vous contredire** : un avocat du diable qui ne s'appuie que sur votre propre passé, un rapport mensuel qui met des noms de biais sur vos chiffres, et une question chaque matin pour ne pas laisser vos convictions se figer.

### 1.2 Contenu
1. **Avocat du diable historique** (`src/consolidators/socratic_engine.py`, `challenge_idea`) :
   - contexte du passé, chaque extrait **étiqueté** : fiches pertinentes `[C…]` (recherche GraphRAG, hors sources), croyances actives et **révisées** `[A…]` (recouvrement lexical, avec leur état « toujours affirmée » ou « révisée depuis »), messages écrits il y a au moins `SOCRATIC_MIN_AGE_MONTHS` (6) mois `[M…]` ; au plus `SOCRATIC_MAX_CONTEXT_ITEMS` (8) par type ; les extraits sans rapport avec l'idée sont écartés ;
   - le **26B** (`MODEL_HEAVY_SYNTHESIS`) produit le verdict de « vous d'il y a un an », 3 à 5 contre-arguments avec leur force, les angles morts et la question à trancher ; consigne stricte de ne rien inventer hors des extraits ;
   - **seules les étiquettes réellement fournies sont conservées** dans les sources d'un argument ;
   - sans extrait pertinent ou sans modèle, le résultat le dit et renvoie le contexte disponible.
2. **Accès** :
   - API `POST /api/socratic/challenge` (`idea` de 10 à 4 000 caractères, `min_age_months` optionnel), protégée par le jeton local comme toute écriture, sous le **verrou VRAM interactif** (5 s, puis HTTP 503) ;
   - outil MCP **`challenge_idea`** (même table d'outils que les cinq existants, FastMCP et JSON-RPC ; verrou 10 s) ;
   - Command Center, onglet « Cartographie & GraphRAG » : encart « Avocat du diable : vous d'il y a un an » (verdict, arguments avec leurs étiquettes et dates, angles morts, question, extraits consultables), tout le texte passé par `esc()`.
3. **Rapport mensuel de biais** (`00_Meta/Rapports/Biais_AAAA-MM.md`), dès le 1er du mois pour le mois écoulé, dans `consolidate()` :
   - **faits mesurés** (CPU) : temps consommé et cristallisé et leur part comparée au mois précédent (matrice 0.6.2, désormais bornée à une période `[début, fin[`), sous-domaines « boulimie » et « forge », consommation sans aucune production, commits, cycles d'obsession démarrés, en cours au-delà de la durée-type ou abandonnés avant la moitié, verdict social ↔ production et phases du mois, croyances révisées ;
   - **lecture** par le 26B : jusqu'à 5 biais ou schémas soutenus par ces faits, chacun avec ses indices et une suggestion pour le mois suivant ;
   - sans modèle, le rapport contient les faits et une marque d'attente ; il est complété au premier passage avec modèle, puis plus jamais réécrit.
4. **Question socratique du matin** : `ExecutiveBootloaderSchema.socratic_question` ; le bootloader reçoit vos plus anciennes croyances et vos obsessions en cours et pose une question qui confronte l'une d'elles. Nouvelle section « 5. Question Socratique du Matin » de `00_BOOTLOADER_DEMAIN.md`, avec un **repli déterministe** sans modèle (la plus ancienne croyance non revue depuis 6 mois, sinon un cycle d'obsession au-delà de sa durée-type, sinon une question générique).
5. **Mutualisation** : le relevé des fiches créées ou enrichies sur une période (`concept_note_activity`) passe de l'API à `markdown_io` pour servir aussi au rapport mensuel.

### 1.3 Fichiers modifiés
`src/consolidators/socratic_engine.py` (nouveau), `src/consolidators/night_consolidator.py`, `src/database/db_manager.py`, `src/utils/markdown_io.py`, `src/llm/prompts.py`, `src/config.py`, `src/api/server.py`, `src/mcp/exocortex_mcp_server.py`, `src/web_gui/app.js`, `src/web_gui/index.html`, `src/__init__.py`, `start_web_center.bat`, `.env.example`, `README.md`, `tests/test_v083_dialectic_engine_verification.py` (nouveau).

## 2. VÉRIFICATION

Suite `tests/test_v083_dialectic_engine_verification.py` (10 tests) :
- **Contexte** : date limite à 6 mois, message récent exclu, message hors sujet écarté, croyance étiquetée avec son état.
- **Défi** (LLM simulé) : modèle lourd appelé avec les extraits étiquetés, étiquette inventée `[Z9]` retirée, modèle déchargé ; sans contexte ou sans modèle, message explicite.
- **API** : refus sans jeton, contexte seul sans modèle, idée trop courte refusée (422), GPU occupé → 503.
- **MCP** : outil listé, présent dans la table unique, appel JSON-RPC fonctionnel.
- **Front** : encart câblé, textes échappés.
- **Rapport** : faits d'un mois de veille Rust sans production (2 520 min consommées, 0 commit, « consommation sans aucune production »), rapport sans modèle marqué en attente, non réécrit le lendemain sans modèle, complété avec modèle puis figé.
- **Bootloader** : section 5 avec la question de repli fondée sur une croyance ancienne ; avec modèle, question du modèle et croyances transmises dans le prompt.

Résultats : **315 passed, 1 skipped** avec `python -m pytest tests` (le test de contrat MCP v0.5.4 valide aussi le sixième outil). Aucun fichier de `Vault_Data/` modifié par la suite.

Vérification navigateur (Chrome headless, coffre temporaire contenant un message piégé `<script>`) : requête authentifiée depuis l'encart, message « modèle local indisponible » affiché avec les 2 extraits du passé, script non exécuté, aucune erreur console.

## 3. POINTS D'ATTENTION
- L'avocat du diable charge le **26B** (environ 15 Go de VRAM) : il répond en quelques dizaines de secondes et refuse (503) pendant une consolidation ou une autre génération.
- Sa pertinence dépend de la matière disponible : sans messages sociaux importés ni croyances (0.8.0 – 0.8.2), il ne s'appuie que sur vos fiches.
- Le premier rapport de biais sera celui du mois en cours, produit le 1er du mois suivant ; ses chiffres de production supposent le démon de télémétrie actif sur tout le mois.
- Les biais proposés sont des **hypothèses** tirées de vos chiffres, à discuter, pas des diagnostics.
