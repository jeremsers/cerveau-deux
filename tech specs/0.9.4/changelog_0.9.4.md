---
task_id: "EXO-036"
project_id: "exocortex"
component_tag: "privacy"
title: "v0.9.4 — Audit v0.9.2, lot 2 : confidentialité"
status: "done"
---
# EXO-036 — v0.9.4 — Audit v0.9.2, lot 2 : confidentialité

## 1. CHANGELOG & SPÉCIFICATIONS TECHNIQUES

### 1.1 Objectif du Patch
Deuxième lot de l'audit du 25/10/2026. Les filtres de confidentialité fonctionnaient quand la catégorie d'un élément était connue et laissaient passer le reste ; ils deviennent stricts pour l'export automatique vers Drive, s'étendent aux deux autres sorties de la machine (serveur MCP, injecteur), et l'exclusion d'une conversation emporte enfin ce qui en avait été tiré. Corrige P1 à P9 et S1.

### 1.2 Corrections

1. **P1 — Exports Drive régénérés** : `--compile-drive` relancé sur le coffre réel avec ce lot. Les 4 fichiers dataient du 24/10 16:02 (avant v0.5.2) ; il ne reste qu'une ligne nommant une catégorie exclue, l'en-tête de confidentialité de `00_CORE`.

2. **P2 — « Votre voix » en filtrage strict (`social_semantics.py`)**
   - Un Gold Example, une croyance ne partent vers `00_CORE` que si l'unité est **classée** et hors des catégories exclues ; un message non classé ou oublié par le modèle (`A_Trier`) reste sur la machine.
   - Les tags sont relus en base au moment de l'export : un cache de style antérieur au classement n'exporte plus rien de non vérifié.
   - Le lexique est exporté sans ses exemples (phrases tirées de vos messages et prompts) ; `Lexique_Personnel.md` local les garde.

3. **P3 — Git (`.gitignore`)** : `Vault_Data/03_Kanban_Specs/*` et `Vault_Data/04_Sources/*` ignorés (`.gitkeep` conservés) ; `AGENT_QUEUE.md` retiré du suivi (le fichier reste sur le disque, il n'apparaît plus comme modifié à chaque action Kanban).

4. **P4 — Domaines sensibles côté démon (`browser_telemetry_receiver.py`, `telemetry_daemon.py`, `config.py`)**
   - Quand le récepteur rejette un onglet (domaine sensible), il le signale au démon (`sensitive_tab`, drapeau `sensitive` de la fenêtre en cours) et oublie le dernier onglet accepté. La fenêtre de navigateur qui affiche cet onglet n'est ni enregistrée ni capturée, et ne reçoit plus l'URL de l'onglet précédent. Un onglet accepté lève le signal.
   - `TITLE_BLACKLIST` : `ameli`, `ameli.fr`, `caf.fr`, `franceconnect`, `mon espace santé`, `doctolib`.

5. **P5 — Conversation exclue après coup (`db_manager.py`, `social_ingestor.py`, `social_semantics.py`)**
   - `remove_unit_derivatives` : sources de croyances et d'idées tirées des unités retirées supprimées ; une croyance ou une idée sans autre source est supprimée (une idée promue est gardée), une croyance qu'elle révisait redevient active ; curseurs de l'incubateur nettoyés.
   - `refresh_style_after_purge` : Gold Examples retirés, lexique recalculé sur les textes restants (définitions conservées), mesures de style, `Profil_Style.md`, `Lexique_Personnel.md` et `Axiomes.md` réécrits, sans appel au modèle. `write_axioms` réécrit aussi le fichier quand il ne reste aucune croyance.

6. **P6 — Serveur MCP (`exocortex_mcp_server.py`, `socratic_engine.py`, `idea_incubator.py`)**
   - `MCP_EXCLUDED_TOPICS` (par défaut les catégories de Drive, vide pour tout exposer) : fiches, nœuds GraphRAG, sources et traces de session de ces catégories retirés ; fiche ou session privée refusée ; télémétrie agrégée sous « Catégorie privée » ; avocat du diable et session socratique sans extraits privés ; idée privée refusée.
   - README et documentation fonctionnelle : la section « Ce qui peut sortir de la machine » liste enfin MCP, injecteur, prompts copiés et « Votre voix ».

7. **P7 — Journaux exportés (`takeout_ingestor.py`, `night_consolidator.py`, `drive_compiler.py`)**
   - Chaque ligne de session du cold start porte sa catégorie en commentaire invisible (`<!-- exo:topic … -->`) : l'export retire la ligne d'une catégorie exclue.
   - La synthèse rédigée de la journée est balisée avec les catégories notables du jour (≥ 10 % ou ≥ 15 min) ; l'export la remplace par une mention si l'une d'elles est exclue.

8. **P8 — Presse-papier de l'injecteur (`hippocampus_hotkey.py`)** : le bloc enrichi est copié avec `ExcludeClipboardContentFromMonitorProcessing`, `CanIncludeInClipboardHistory = 0` et `CanUploadToCloudClipboard = 0` (win32clipboard) : il n'entre ni dans l'historique Win+V ni dans la synchronisation cloud. Repli pyperclip si l'API est indisponible.

9. **P9 — Résolution de fiche confinée (`graph_rag.py`)** : le repli par nom de fichier passe par `resolve_within` ; `get_concept_note` (MCP) ne lit plus de `.md` hors de `02_Concepts/`.

10. **S1 — Requêtes inter-sites (`server.py`)** : toute requête `/api/*` portant `Sec-Fetch-Site: cross-site` ou `same-site` hors des origines de dev autorisées reçoit 403. Une page tierce ne peut plus déclencher de chargement de bge-m3 ni prendre le verrou VRAM par une image ou un script « no-cors ».

### 1.3 Fichiers modifiés
`src/__init__.py`, `src/config.py`, `src/api/server.py`, `src/consolidators/social_semantics.py`, `src/consolidators/socratic_engine.py`, `src/consolidators/idea_incubator.py`, `src/consolidators/drive_compiler.py`, `src/consolidators/night_consolidator.py`, `src/daemons/browser_telemetry_receiver.py`, `src/daemons/telemetry_daemon.py`, `src/daemons/hippocampus_hotkey.py`, `src/database/db_manager.py`, `src/database/graph_rag.py`, `src/ingestors/social_ingestor.py`, `src/ingestors/takeout_ingestor.py`, `src/mcp/exocortex_mcp_server.py`, `src/web_gui/index.html`, `start_web_center.bat`, `.gitignore`, `.env.example`, `README.md`, `tech specs/DOCUMENTATION_FONCTIONNELLE_ET_TECHNIQUE.md`, `Vault_Data/03_Kanban_Specs/.gitkeep` et `Vault_Data/04_Sources/.gitkeep` (nouveaux), `Vault_Data/03_Kanban_Specs/AGENT_QUEUE.md` (retiré du suivi), `tests/test_v094_privacy_verification.py` (nouveau).

## 2. VÉRIFICATION

Suite `tests/test_v094_privacy_verification.py` (16 tests), qui rejoue les reproductions R3, R7 et R11 et le test S1 de l'audit :
- **P2** : message santé non classé présent dans `Profil_Style.md` local mais absent de `00_CORE` ; tags relus à l'export (unité technique exportée, unité santé retirée) ; exemple du lexique et croyance `A_Trier` non exportés.
- **P3** : `git check-ignore` sur une source, `AGENT_QUEUE.md` et une spec ; `AGENT_QUEUE.md` absent de `git ls-files`.
- **P4** : récepteur réel : onglet ameli rejeté → fenêtre marquée sensible, dernier onglet oublié, fenêtre de navigateur exclue puis réintégrée après un onglet accepté ; fenêtre sensible ni enregistrée ni capturée ; ameli et caf.fr exclus, « Amélie » non.
- **P5** : croyance, idée, Gold Example, lexique et axiomes purgés de la conversation exclue, unité technique conservée ; idée partagée réduite à ses autres sources.
- **P6** : fiche, session et télémétrie privées non communiquées, nœuds et traces filtrés, réglage vide qui rétablit tout ; contexte de l'avocat du diable sans message privé.
- **P7** : ligne de session santé et synthèse balisée santé retirées de `01_TELEMETRIE`, ligne technique conservée.
- **P8** : formats d'exclusion posés (win32clipboard simulé).
- **P9** : `../secret` et un chemin absolu non résolus.
- **S1** : GET inter-site → 403 ; même origine et origine de dev → 200.

Résultats : **369 passed, 1 skipped** avec `python -m pytest tests`. Aucun fichier de `Vault_Data/` modifié par la suite.

Sur la machine : `--compile-drive` relancé (P1) ; la base réelle est passée en v13 et ne contient plus de marqueur `[Capture …]`.

## 3. POINTS D'ATTENTION
- **Google Drive** : si `Google_Drive_Sync/` est synchronisé, les anciennes versions des 4 fichiers restent dans l'historique de versions de Drive : les supprimer depuis l'interface Drive.
- Les journaux cold start déjà écrits n'ont pas encore les balises de catégorie : elles apparaissent à la prochaine ingestion Takeout. D'ici là, leurs lignes de sessions passent le filtre comme avant.
- Les premières semaines après l'import social, « Votre voix » exporte peu d'exemples : seuls les messages déjà classés (200 par nuit) partent.
- L'injecteur n'est pas filtré par catégorie : c'est vous qui choisissez où coller le contexte.
- Si un outil MCP doit voir vos fiches privées, mettre `MCP_EXCLUDED_TOPICS=` (vide) dans `.env`.
