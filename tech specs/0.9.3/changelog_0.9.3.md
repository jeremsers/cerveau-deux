---
task_id: "EXO-035"
project_id: "exocortex"
component_tag: "data-integrity"
title: "v0.9.3 — Audit v0.9.2, lot 1 : pertes et doublons"
status: "done"
---
# EXO-035 — v0.9.3 — Audit v0.9.2, lot 1 : pertes et doublons

## 1. CHANGELOG & SPÉCIFICATIONS TECHNIQUES

### 1.1 Objectif du Patch
Premier lot de remédiation de l'audit du 25/10/2026 (`tech specs/Audit Exocortex v0.9.2 — conformité specs ↔ code et revue complète.md`). Il supprime les mécanismes qui dupliquaient des fiches, effaçaient du texte écrit à la main, détruisaient des captures ou fabriquaient des notes à partir d'un message d'erreur. Corrige I1, I2, I5, I6 et I10.

### 1.2 Corrections

1. **I1 — Une date re-consolidée retrouve sa fiche (`night_consolidator.py`, `markdown_io.py`)**
   - Avant de créer une fiche pour un pilier ≥ 45 min, la Passe 2 cherche la fiche déjà produite pour **cette date et ce pilier** (`_find_note_for_date`) : fiche créée ce jour-là par la nuit (`created_at` = date, origine `screen_telemetry`), sinon fiche enrichie à cette date (`screen_time_by_date`). La recherche BM25 n'intervient plus qu'à défaut.
   - Fiche créée ce jour-là : seule sa durée est réajustée (`ParsedConceptNote.set_daily_screen_time`, extrait de l'enrichissement). Une journée qui s'allonge met la fiche à jour au lieu d'en créer une autre.
   - Fiche de repli écrite sans LLM (`synthesis: fallback`, ou titre « … - Travaux du AAAA-MM-JJ » pour les anciennes) : resynthétisée **sur place**, dans le même fichier, dès que le modèle répond.
   - Les nouvelles fiches nocturnes portent `screen_time_by_date` dès leur création.

2. **I2 — Notes manuelles des journaux conservées (`episodic_journal.py`)**
   - Le texte écrit hors balises dans un journal est versé dans une nouvelle section `notes`, qu'aucun producteur ne réécrit ; les notes ajoutées ensuite s'y accumulent.
   - `notes` rejoint `lectures` dans `PRIVATE_SECTIONS` : jamais exportée vers Drive.
   - Export Drive des journaux construit par `public_journal_text` (titre et sections publiques) au lieu de retirer des balises du texte brut : du texte libre non encore balisé ne part pas non plus.

3. **I5 — Passe vision sans Ollama (`night_consolidator.py`, migration v13)**
   - Si Ollama ne répond pas, la passe vision est reportée : captures conservées, activités non marquées traitées (comme en mode CPU). Au-delà de `SCREEN_VISION_MAX_WAIT_DAYS` (3 jours), une capture est libérée sans analyse pour que son activité soit classée.
   - Le texte de repli de `generate_vision` (« [Capture …] ») et un échec de vision ne sont plus jamais écrits dans `ocr_snippet`.
   - **Migration SQLite v13** : les `ocr_snippet` factices existants (`[Capture screen_….webp]`, seuls ou après « | [Visuel] ») sont nettoyés.

4. **I6 — Une seule consolidation à la fois (`night_consolidator.py`, `server.py`, `run_exocortex.py`)**
   - Verrou `_System_Buffer/consolidation.lock`, exclusif entre processus et entre fils (`ConsolidationRunningError`, `is_consolidation_running`). Une seconde demande est refusée au lieu de tourner en parallèle en mode CPU.
   - `POST /api/system/trigger-consolidate` répond **409** si une consolidation est en cours ; `--consolidate` l'indique et s'arrête.

5. **I10 — Mémo vocal sans transcription (`voice_ingestor.py`)**
   - `transcribe_audio` renvoie `None` si faster-whisper est absent ou échoue. Le mémo reste dans `voice_inbox/` : ni session, ni fiche, ni appel au LLM sur un message d'erreur. `run()` liste ces mémos dans `pending`.

### 1.3 Fichiers modifiés
`src/__init__.py`, `src/config.py`, `src/utils/markdown_io.py`, `src/utils/episodic_journal.py`, `src/consolidators/night_consolidator.py`, `src/consolidators/drive_compiler.py`, `src/database/db_manager.py`, `src/ingestors/voice_ingestor.py`, `src/api/server.py`, `run_exocortex.py`, `src/web_gui/index.html`, `start_web_center.bat`, `requirements.txt`, `.env.example`, `tests/test_v051_data_loss_verification.py`, `tests/test_v057_inference_vram_verification.py`, `tests/test_v093_data_loss_verification.py` (nouveau), `tech specs/Audit Exocortex v0.9.2 — conformité specs ↔ code et revue complète.md` (nouveau).

## 2. VÉRIFICATION

Suite `tests/test_v093_data_loss_verification.py` (15 tests), qui rejoue les reproductions R1, R2, R9 et R10 de l'audit :

| Test | Constat |
| --- | --- |
| `test_i1_reconsolidation_reuses_the_note_of_the_day` | I1 : 3 consolidations de la même date → 1 fiche (60 min, `screen_time_by_date`) |
| `test_i1_longer_day_adjusts_the_same_note` | I1 : journée allongée → même fiche, 90 min |
| `test_i1_fallback_note_is_resynthesized_in_place_once_llm_answers` | I1 : fiche de repli resynthétisée dans le même fichier, puis stable |
| `test_i1_dated_enrichment_is_found_without_bm25` | I1 : fiche enrichie à la date retrouvée sans recouvrement lexical |
| `test_i2_manual_notes_survive_section_rewrites` | I2 : note manuelle conservée une fois, notes successives cumulées |
| `test_i2_manual_notes_and_readings_never_exported` | I2 : notes et lectures absentes de la version exportée |
| `test_i5_screenshots_wait_when_ollama_is_off` | I5 : aucune vision, capture conservée, activité en attente |
| `test_i5_stale_screenshots_released_without_placeholder` | I5 : capture ancienne libérée, aucun marqueur |
| `test_i5_vision_fallback_text_is_never_stored` | I5 : repli de vision non écrit |
| `test_i5_migration_v13_cleans_existing_placeholders` | I5 : migration v13 sur une base v12 |
| `test_i6_second_consolidation_is_refused` | I6 : second fil refusé, verrou libéré ensuite |
| `test_i6_second_consolidation_from_another_process_is_refused` | I6 : second processus réel refusé |
| `test_i6_api_answers_409_while_running` | I6 : 409 côté API |
| `test_i10_untranscribable_memo_stays_in_inbox` | I10 : audio conservé, aucune session, aucune fiche, aucun appel LLM |
| `test_i10_transcription_failure_returns_none` | I10 : faster-whisper absent → `None` |

Tests existants adaptés au nouveau contrat (comportement voulu, pas une régression) : v0.5.1 A4 et v0.5.7 C5 simulent désormais un Ollama joignable, puisque la passe vision ne tourne plus sans lui.

Résultats : **353 passed, 1 skipped** avec `python -m pytest tests`. Aucun fichier de `Vault_Data/` modifié par la suite.

## 3. POINTS D'ATTENTION
- La base réelle passe en v13 au premier démarrage d'un processus : les 31 `ocr_snippet` factices relevés par l'audit sont nettoyés.
- Les doublons de fiches créés avant cette version ne sont pas fusionnés automatiquement : le défragmenteur (`--defrag-graph`) peut les rapprocher.
- Écrire ses notes **hors des balises** d'un journal (ou dans la section `notes`) : le contenu d'une section produite par l'Exocortex reste remplacé à chaque passage.
- Les mémos vocaux attendent dans `voice_inbox/` tant que faster-whisper n'est pas installé (`pip install faster-whisper`).
