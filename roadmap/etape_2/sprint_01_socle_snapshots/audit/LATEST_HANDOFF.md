# Rundown d'Audit Automatisé — Sprint 01 (`sprint_01_socle_snapshots`)

- **Sprint :** Sprint 1 — Socle CPU (0 Mo VRAM), Contrats & Snapshots Taxonomiques
- **Date d'exécution (UTC) :** `2026-11-30T04:21:48+00:00`
- **Commit SHA :** `991b836`
- **Graines CRN :** `[101, 202, 303, 404, 505]`
- **Mode matériel :** `0 Mo VRAM` (`OLLAMA_BASE_URL=http://127.0.0.1:9`)
- **Verdict Gate Sprint 01 :** **`GO`**

## 1. Tableau des Critères Gate (Cible vs Mesuré)

| Vérification | Cible | Mesuré | Bloquant | Statut |
| :--- | :--- | :--- | :---: | :---: |
| Empreinte VRAM (`0 Mo VRAM`) | 0 Mo (`OLLAMA_BASE_URL=http://127.0.0.1:9`) | 0 Mo (CPU pur) | Oui | **PASS** |
| Intégrité `Vault_Data/` réel (avant/après) | 0 fichier modifié | 0 différence(s) | Oui | **PASS** |
| Frontières Monorepo (`scripts/check_boundaries.py`) | 0 violation | 0 violation | Oui | **PASS** |
| Analyse statique (`pyflakes` périmètre sprint) | 0 warning / 0 erreur | 0 warning | Oui | **PASS** |
| Suite `pytest` (sprint + non-régression) | 100% passed, 0 failed | 111 passed, 1 warning in 35.12s | Oui | **PASS** |
| Latence `create_snapshot` (500 docs / 50 branches, p95 CPU) | < 2000 ms | p50=28.1 ms / p95=58.9 ms (50 nœuds) | Oui | **PASS** |
| Taille SQLite d'un snapshot complet (50 branches) | < 500 Ko | 288.0 Ko (294912 octets) | Oui | **PASS** |
| Taille vecteur compressé `float32[1024]` | <= 4,5 Ko | 3.77 Ko (3863 octets) | Oui | **PASS** |
| Reproductibilité CRN des centroïdes (5 graines) | < 1e-6 | écart cosinus max = 2.38e-07 | Oui | **PASS** |

## 2. Drapeaux de Triage Mécanique

| Drapeau | Occurrences | Statut |
| :--- | :---: | :---: |
| `VRAM_ALLOCATION_DETECTED` | `0` | OK |
| `VAULT_MUTATION_DETECTED` | `0` | OK |
| `BOUNDARY_VIOLATIONS` | `0` | OK |
| `PYFLAKES_ISSUES` | `0` | OK |
| `MISSING_SPRINT_TESTS` | `0` | OK |

## 3. Statut des Tickets du Sprint

| Ticket | Statut | Titre |
| :--- | :---: | :--- |
| `S1_T01` | `done` | Préparation socle CPU (0 Mo VRAM) & contrats Pydantic partagés |
| `S1_T02` | `done` | Migration SQLite v15 : snapshot_runs, tree_snapshots, cognitive_axes, seams_log et knowledge_edges |
| `S1_T03` | `done` | Générateur de snapshots taxonomiques (t1 -> t2) et hooks de capture incrémentale |

## 4. Résumé Exécution `pytest`

- Résultat : `111 passed, 1 warning in 35.12s`
- Concaténation complète des tests et logs : `SPRINT_01_TESTS_CONCAT.md`
- Synthèse externe plafonnée (`<= 150 Ko`) : `LATEST_HANDOFF.md`

## 5. Détails Benchmark CPU & Reproductibilité CRN

```json
{
  "crn_seeds": [
    101,
    202,
    303,
    404,
    505
  ],
  "latencies_ms": [
    59.55,
    56.24,
    27.66,
    28.09,
    26.09
  ],
  "p50_ms": 28.09,
  "p95_ms": 58.89,
  "max_sqlite_bytes": 294912,
  "max_packed_vector_bytes": 3863,
  "max_crn_cosine_diff": 2.384185791015625e-07,
  "node_count": 50
}
```

## 6. Vérifications Statiques (`check_boundaries` & `pyflakes`)

```text
[BOUNDARIES OK] 0 violation d'import détectée (packages/, apps/, src/).
[PYFLAKES OK] 0 warning
```

## 7. Extrait final de la sortie `pytest`

```text

tests/packages/test_s1_t01_socle_contrats.py::test_hyperparams_defaults_and_bounds PASSED [  0%]
tests/packages/test_s1_t01_socle_contrats.py::test_bipolar_axis_short_label_rules PASSED [  1%]
tests/packages/test_s1_t01_socle_contrats.py::test_compiled_cognitive_frame_budget_k_and_json_roundtrip PASSED [  2%]
tests/packages/test_s1_t01_socle_contrats.py::test_supporting_records_roundtrip PASSED [  3%]
tests/packages/test_s1_t01_socle_contrats.py::test_schemas_has_zero_forbidden_imports PASSED [  4%]
tests/packages/test_s1_t01_socle_contrats.py::test_deterministic_mock_bridge_contract_and_reproducibility PASSED [  5%]
tests/packages/test_s1_t01_socle_contrats.py::test_l2_normalize_handles_zero_vector PASSED [  6%]
tests/packages/test_s1_t01_socle_contrats.py::test_onnx_bridge_missing_file_fails_explicitly PASSED [  7%]
tests/packages/test_s1_t01_socle_contrats.py::test_onnx_bridge_forces_cpu_execution_provider_only PASSED [  8%]
tests/packages/test_s1_t01_socle_contrats.py::test_embedding_bridge_has_zero_gpu_imports PASSED [  9%]
tests/packages/test_s1_t01_socle_contrats.py::test_repo_boundaries_are_clean PASSED [  9%]
tests/packages/test_s1_t01_socle_contrats.py::test_boundaries_transition_rules_and_forbidden_imports PASSED [ 10%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_fresh_db_initializes_at_v15_with_29_tables PASSED [ 11%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_migration_from_v13_and_v14_preserves_data_and_is_idempotent PASSED [ 12%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_foreign_keys_check_and_unique_constraints_enforced PASSED [ 13%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_pack_unpack_vector_f32_strict_validation_and_size PASSED [ 14%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_snapshot_storage_footprint_under_500kb_for_100_nodes PASSED [ 15%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_typed_neighbors_1_and_2_hops_with_cycle_protection PASSED [ 16%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_cognitive_axes_and_seams_privacy_filter PASSED [ 17%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_single_source_of_truth_and_boundaries PASSED [ 18%]
tests/apps/test_s1_t03_snapshot_manager.py::test_create_snapshot_levels_cohesion_polarity_and_empty_branch_safety PASSED [ 18%]
tests/apps/test_s1_t03_snapshot_manager.py::test_select_reference_snapshot_lookback_and_single_snapshot PASSED [ 19%]
tests/apps/test_s1_t03_snapshot_manager.py::test_reproducibility_and_500_docs_50_branches_benchmark PASSED [ 20%]
tests/apps/test_s1_t03_snapshot_manager.py::test_lancedb_adapter_query_excludes_branch_and_private_topics PASSED [ 21%]
tests/apps/test_s1_t03_snapshot_manager.py::test_hooks_in_taxonomy_consolidator_and_graph_defragmenter PASSED [ 22%]
tests/test_v020_kanban_verification.py::test_project_crud_and_id_generation PASSED [ 23%]
tests/test_v020_kanban_verification.py::test_sync_existing_tech_specs PASSED [ 24%]
tests/test_v020_kanban_verification.py::test_ticket_lifecycle_and_context_pack PASSED [ 25%]
tests/test_v020_kanban_verification.py::test_cli_commands PASSED         [ 26%]
tests/test_v040_deep_sleep_verification.py::test_cosine_similarity_pure_python PASSED [ 27%]
tests/test_v040_deep_sleep_verification.py::test_graph_defragmenter_merge_and_wikilink_rewrite PASSED [ 27%]
tests/test_v040_deep_sleep_verification.py::test_contradiction_callout_injection_idempotence PASSED [ 28%]
tests/test_v040_deep_sleep_verification.py::test_voice_ingestor_pipeline PASSED [ 29%]
tests/test_v051_data_loss_verification.py::test_a1_restart_keeps_short_live_and_voice_sessions PASSED [ 30%]
tests/test_v051_data_loss_verification.py::test_a1_orphan_messages_rebuild_their_session PASSED [ 31%]
tests/test_v051_data_loss_verification.py::test_a1_footprint_dedup_runs_once PASSED [ 32%]
tests/test_v051_data_loss_verification.py::test_a2_project_update_keeps_tasks PASSED [ 33%]
tests/test_v051_data_loss_verification.py::test_a3_reingestion_preserves_status_and_summary PASSED [ 34%]
tests/test_v051_data_loss_verification.py::test_a4_pass1_analyzes_every_screenshot_and_purges_orphans PASSED [ 35%]
tests/test_v051_data_loss_verification.py::test_a4_daemon_deletes_replaced_screenshot PASSED [ 36%]
tests/test_v051_data_loss_verification.py::test_a4_unprocessed_query_skips_pending_screenshots PASSED [ 36%]
tests/test_v051_data_loss_verification.py::test_a6_vault_doctor_scope_and_quarantine PASSED [ 37%]
tests/test_v051_data_loss_verification.py::test_a7_a8_merge_is_confined_and_keeps_session_ids PASSED [ 38%]
tests/test_v051_data_loss_verification.py::test_a8_merge_prompt_receives_full_bodies PASSED [ 39%]
tests/test_v051_data_loss_verification.py::test_d3_api_rejects_path_traversal_and_invalid_projects PASSED [ 40%]
tests/test_v051_data_loss_verification.py::test_d3_spec_written_inside_kanban_dir PASSED [ 41%]
tests/test_v051_data_loss_verification.py::test_d3_repo_path_must_be_git_repo PASSED [ 42%]
tests/test_v061_taxonomy_maintenance_verification.py::test_migration_v5_tables PASSED [ 43%]
tests/test_v061_taxonomy_maintenance_verification.py::test_backfill_with_llm_writes_levels_and_is_resumable PASSED [ 44%]
tests/test_v061_taxonomy_maintenance_verification.py::test_backfill_without_usable_proposal_stays_pending PASSED [ 45%]
tests/test_v061_taxonomy_maintenance_verification.py::test_generic_sub_topics_refused_and_hidden_from_prompt PASSED [ 45%]
tests/test_v061_taxonomy_maintenance_verification.py::test_reset_fallback_sub_topics PASSED [ 46%]
tests/test_v061_taxonomy_maintenance_verification.py::test_session_candidates_include_note_titles PASSED [ 47%]
tests/test_v061_taxonomy_maintenance_verification.py::test_backfill_interruption_keeps_progress PASSED [ 48%]
tests/test_v061_taxonomy_maintenance_verification.py::test_backfill_failed_batch_stays_pending PASSED [ 49%]
tests/test_v061_taxonomy_maintenance_verification.py::test_backfill_cpu_matches_existing_sub_topics_only PASSED [ 50%]
tests/test_v061_taxonomy_maintenance_verification.py::test_backfill_respects_limit_and_covers_sessions_and_clusters PASSED [ 51%]
tests/test_v061_taxonomy_maintenance_verification.py::test_backfill_cli_registered PASSED [ 52%]
tests/test_v061_taxonomy_maintenance_verification.py::test_consolidation_merges_plural_duplicates PASSED [ 53%]
tests/test_v061_taxonomy_maintenance_verification.py::test_consolidation_uses_embeddings_for_synonyms PASSED [ 54%]
tests/test_v061_taxonomy_maintenance_verification.py::test_consolidation_archives_empty_old_and_reactivates PASSED [ 54%]
tests/test_v061_taxonomy_maintenance_verification.py::test_entity_plural_merge_and_alias_redirect PASSED [ 55%]
tests/test_v061_taxonomy_maintenance_verification.py::test_maintain_taxonomy_is_weekly_and_writes_document PASSED [ 56%]
tests/test_v061_taxonomy_maintenance_verification.py::test_taxonomy_document_levels_and_merge_log PASSED [ 57%]
tests/test_v061_taxonomy_maintenance_verification.py::test_drive_core_excludes_sensitive_sub_topics PASSED [ 58%]
tests/test_v061_taxonomy_maintenance_verification.py::test_vault_doctor_keeps_level_two PASSED [ 59%]
tests/test_v061_taxonomy_maintenance_verification.py::test_parse_git_log_numstat PASSED [ 60%]
tests/test_v061_taxonomy_maintenance_verification.py::test_collect_git_commits_incremental PASSED [ 61%]
tests/test_v093_data_loss_verification.py::test_i1_reconsolidation_reuses_the_note_of_the_day PASSED [ 62%]
tests/test_v093_data_loss_verification.py::test_i1_longer_day_adjusts_the_same_note PASSED [ 63%]
tests/test_v093_data_loss_verification.py::test_i1_fallback_note_is_resynthesized_in_place_once_llm_answers PASSED [ 63%]
tests/test_v093_data_loss_verification.py::test_i1_dated_enrichment_is_found_without_bm25 PASSED [ 64%]
tests/test_v093_data_loss_verification.py::test_i2_manual_notes_survive_section_rewrites PASSED [ 65%]
tests/test_v093_data_loss_verification.py::test_i2_manual_notes_and_readings_never_exported PASSED [ 66%]
tests/test_v093_data_loss_verification.py::test_i5_screenshots_wait_when_ollama_is_off PASSED [ 67%]
tests/test_v093_data_loss_verification.py::test_i5_stale_screenshots_released_without_placeholder PASSED [ 68%]
tests/test_v093_data_loss_verification.py::test_i5_vision_fallback_text_is_never_stored PASSED [ 69%]
tests/test_v093_data_loss_verification.py::test_i5_migration_v13_cleans_existing_placeholders PASSED [ 70%]
tests/test_v093_data_loss_verification.py::test_i6_second_consolidation_is_refused PASSED [ 71%]
tests/test_v093_data_loss_verification.py::test_i6_second_consolidation_from_another_process_is_refused PASSED [ 72%]
tests/test_v093_data_loss_verification.py::test_i6_api_answers_409_while_running PASSED [ 72%]
tests/test_v093_data_loss_verification.py::test_i10_untranscribable_memo_stays_in_inbox PASSED [ 73%]
tests/test_v093_data_loss_verification.py::test_i10_transcription_failure_returns_none PASSED [ 74%]
tests/test_v095_accuracy_taxonomy_verification.py::test_m1_estimated_cold_start_days_are_not_production PASSED [ 75%]
tests/test_v095_accuracy_taxonomy_verification.py::test_m1_zero_production_measured_days_count PASSED [ 76%]
tests/test_v095_accuracy_taxonomy_verification.py::test_m2_nuanced_position_adds_evidence_without_revision PASSED [ 77%]
tests/test_v095_accuracy_taxonomy_verification.py::test_i3_merge_and_usage_cover_new_tables PASSED [ 78%]
tests/test_v095_accuracy_taxonomy_verification.py::test_i3_social_only_sub_topic_is_not_archived PASSED [ 79%]
tests/test_v095_accuracy_taxonomy_verification.py::test_i4_forgotten_unit_is_retried_then_given_up PASSED [ 80%]
tests/test_v095_accuracy_taxonomy_verification.py::test_i7_atrier_sessions_do_not_block_the_queue PASSED [ 81%]
tests/test_v095_accuracy_taxonomy_verification.py::test_i7_never_classified_items_leave_the_queue PASSED [ 81%]
tests/test_v095_accuracy_taxonomy_verification.py::test_i7_cpu_fallback_does_not_burn_attempts PASSED [ 82%]
tests/test_v095_accuracy_taxonomy_verification.py::test_i8_same_thread_in_html_then_json_is_not_duplicated PASSED [ 83%]
tests/test_v095_accuracy_taxonomy_verification.py::test_i8_migration_v14_deduplicates_existing_rows PASSED [ 84%]
tests/test_v095_accuracy_taxonomy_verification.py::test_i9_git_since_has_a_margin_and_atrier_commits_are_retried PASSED [ 85%]
tests/test_v095_accuracy_taxonomy_verification.py::test_i9_git_timestamps_use_local_timezone PASSED [ 86%]
tests/test_v095_accuracy_taxonomy_verification.py::test_s2_unknown_kanban_status_rejected PASSED [ 87%]
tests/test_v096_operations_verification.py::test_f1_due_rules PASSED     [ 88%]
tests/test_v096_operations_verification.py::test_f1_tests_never_schedule_by_default PASSED [ 89%]
tests/test_v096_operations_verification.py::test_f1_scheduler_launches_once_then_waits PASSED [ 90%]
tests/test_v096_operations_verification.py::test_f1_scheduler_skips_while_a_consolidation_runs PASSED [ 90%]
tests/test_v096_operations_verification.py::test_f1_consolidation_is_recorded_and_exposed PASSED [ 91%]
tests/test_v096_operations_verification.py::test_f1_daemon_loop_ticks_the_scheduler PASSED [ 92%]
tests/test_v096_operations_verification.py::test_f1_night_pill_is_wired PASSED [ 93%]
tests/test_v096_operations_verification.py::test_f2_capture_mode PASSED  [ 94%]
tests/test_v096_operations_verification.py::test_o1_old_unlinked_web_rows_are_not_rescanned PASSED [ 95%]
tests/test_v096_operations_verification.py::test_o1_video_links_examined_once_per_takeout_coverage PASSED [ 96%]
tests/test_v096_operations_verification.py::test_o1_beliefs_loaded_once_per_batch PASSED [ 97%]
tests/test_v096_operations_verification.py::test_g1_docs_follow_the_code PASSED [ 98%]
tests/test_v096_operations_verification.py::test_g1_env_example_documents_new_settings PASSED [ 99%]
tests/test_v096_operations_verification.py::test_g3_lancedb_uses_list_tables PASSED [100%]

============================== warnings summary ===============================
..\..\..\..\Python311\Lib\site-packages\fastapi\testclient.py:1
  C:\Python311\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================= 111 passed, 1 warning in 35.12s =======================
```
