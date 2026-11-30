# Concaténation Tests & Logs — Sprint 01 (`sprint_01_socle_snapshots`)

- **Date (UTC) :** `2026-11-30T04:21:48+00:00` | **Commit :** `991b836` | **Mode :** `0 Mo VRAM`

## 1. Sortie brute `scripts/check_boundaries.py`

```text
[BOUNDARIES OK] 0 violation d'import détectée (packages/, apps/, src/).
```

## 2. Sortie brute `pyflakes`

```text
(0 warning / 0 erreur)
```

## 3. Sortie brute `pytest`

```text
============================= test session starts =============================
platform win32 -- Python 3.11.4, pytest-8.3.5, pluggy-1.5.0 -- C:\Python311\python.exe
cachedir: .pytest_cache
metadata: {'Python': '3.11.4', 'Platform': 'Windows-10-10.0.19044-SP0', 'Packages': {'pytest': '8.3.5', 'pluggy': '1.5.0'}, 'Plugins': {'anyio': '4.7.0', 'html': '4.0.2', 'metadata': '3.1.1', 'ordering': '0.6', 'rerunfailures': '15.0', 'xdist': '3.6.1', 'seleniumbase': '4.36.5'}}
rootdir: C:\Users\Jijax\projets\cerveau-deux
plugins: anyio-4.7.0, html-4.0.2, metadata-3.1.1, ordering-0.6, rerunfailures-15.0, xdist-3.6.1, seleniumbase-4.36.5
collecting ... collected 111 items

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

## 4. Code source des fichiers de tests du Sprint

### `tests/packages/test_s1_t01_socle_contrats.py`

```python
"""
Tests hermétiques du ticket S1_T01 — Socle CPU (0 Mo VRAM), contrats Pydantic v2 partagés,
bridge bge-m3 CPU / mock déterministe et garde-fous de frontières Monorepo.
"""

from __future__ import annotations

import ast
import sys
import types
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import numpy as np
import pytest
from pydantic import ValidationError

from packages.memory_topology import (
    BGE_M3_DIM,
    DeterministicMockBridge,
    EmbeddingBridge,
    OnnxBgeM3Bridge,
    l2_normalize,
)
from packages.schemas import (
    AxisProjectionState,
    BipolarAxisSpec,
    CompiledCognitiveFrame,
    CompilerHyperparams,
    KnowledgeEdgeRecord,
    SeamEventRecord,
    SnapshotRunRecord,
    SnapshotSummary,
    TreeNodeSnapshot,
)
from scripts.check_boundaries import verify_import_boundaries

_REPO_ROOT = Path(__file__).resolve().parents[2]


# ==============================================================================
# 1. Contrats Pydantic v2 (packages/schemas)
# ==============================================================================

def test_hyperparams_defaults_and_bounds():
    hp = CompilerHyperparams()
    assert hp.budget_k_max == 3
    assert hp.kappa == 3.0
    assert hp.unfold_variance_threshold == 0.25
    assert hp.seam_margin_threshold == 0.15
    assert hp.satiety_impulse == 0.30
    assert hp.satiety_decay == 0.80
    assert hp.isomorphism_min_sim == 0.72
    assert hp.hot_dissonance_delta == 0.35

    # Aller-retour JSON exact
    restored = CompilerHyperparams.model_validate_json(hp.model_dump_json())
    assert restored == hp

    # Bornes invalides rejetées
    with pytest.raises(ValidationError):
        CompilerHyperparams(budget_k_max=4)
    with pytest.raises(ValidationError):
        CompilerHyperparams(kappa=0.0)
    with pytest.raises(ValidationError):
        CompilerHyperparams(satiety_decay=1.0)
    with pytest.raises(ValidationError):
        CompilerHyperparams(weight_alpha=0.0, weight_beta=0.0, weight_gamma=0.0)


def test_bipolar_axis_short_label_rules():
    axis = BipolarAxisSpec(
        axis_id="meta_det_emerge",
        short_label="Contrôle déterministe vs émergence",
        label_pole_neg="Contrôle / Déterminisme",
        label_pole_pos="Émergence / Exploration",
        linked_node="IA_et_LLM_Local",
    )
    assert axis.short_label == "Contrôle déterministe vs émergence"
    assert BipolarAxisSpec.model_validate_json(axis.model_dump_json()) == axis

    # Rejet guillemets littéraux
    for bad_label in (
        'Axe "contrôle" interne',
        "Axe d'arbitrage rapide",
        "Axe « tension » directe",
        "Axe `code` rapide",
    ):
        with pytest.raises(ValidationError):
            BipolarAxisSpec(
                axis_id="a1",
                short_label=bad_label,
                label_pole_neg="neg",
                label_pole_pos="pos",
            )

    # Rejet nombre de mots hors [3, 5]
    with pytest.raises(ValidationError):
        BipolarAxisSpec(axis_id="a2", short_label="Trop court", label_pole_neg="n", label_pole_pos="p")
    with pytest.raises(ValidationError):
        BipolarAxisSpec(
            axis_id="a3",
            short_label="Beaucoup trop de mots pour un label",
            label_pole_neg="n",
            label_pole_pos="p",
        )


def test_compiled_cognitive_frame_budget_k_and_json_roundtrip():
    children = [
        AxisProjectionState(axis_id="sub_1", level=2, mu=-0.78, variance=0.05, delta_theta=0.10),
        AxisProjectionState(axis_id="sub_2", level=2, mu=0.62, variance=0.11, delta_theta=0.48),
    ]
    meta = AxisProjectionState(
        axis_id="meta_1",
        level=1,
        mu=0.12,
        variance=0.34,
        delta_theta=0.41,
        unfolded=True,
        children=children,
    )
    frame = CompiledCognitiveFrame(
        frame_id="frm_20261130_041500",
        timestamp=datetime(2026, 11, 30, 4, 15, tzinfo=timezone.utc),
        active_branch="IA_et_LLM_Local/RAG_et_VectorDB",
        budget_k=3,
        i_eff=0.82,
        active_axes=[meta],
        hot_dissonance=True,
        is_seam=True,
        excluded_topics_applied=True,
        differential={
            "micro_parallax": {"shift_magnitude": 0.22, "pivot_detected": False},
            "macro_delta": {"reference_snapshot": "snap_2026_W44", "branch_drift_norm": 0.39},
            "isomorphisms": [{"target_branch": "Chefferie_Projet_et_Produit", "cosine_similarity": 0.78}],
        },
        evidence_belief_ids=["b_0412", "b_0891"],
    )
    restored = CompiledCognitiveFrame.model_validate_json(frame.model_dump_json())
    assert restored == frame
    assert restored.excluded_topics_applied is True

    # Dépassement budget_k rejeté (ex: 2 axes pour budget_k=1)
    with pytest.raises(ValidationError):
        CompiledCognitiveFrame(
            frame_id="frm_bad",
            timestamp=datetime(2026, 11, 30, 4, 15, tzinfo=timezone.utc),
            active_branch="IA_et_LLM_Local",
            budget_k=1,
            i_eff=0.2,
            active_axes=[
                AxisProjectionState(axis_id="m1", level=1, mu=0.1, variance=0.0, delta_theta=0.0),
                AxisProjectionState(axis_id="m2", level=1, mu=0.2, variance=0.0, delta_theta=0.0),
            ],
        )

    # Dépassement K <= 3 sur enfants rejeté
    with pytest.raises(ValidationError):
        AxisProjectionState(
            axis_id="meta_too_many",
            level=1,
            mu=0.0,
            variance=0.5,
            delta_theta=0.4,
            unfolded=True,
            children=[
                AxisProjectionState(axis_id=f"c{i}", level=2, mu=0.1, variance=0.0, delta_theta=0.0)
                for i in range(4)
            ],
        )

    # Enfants avec unfolded=False rejeté
    with pytest.raises(ValidationError):
        AxisProjectionState(
            axis_id="meta_folded",
            level=1,
            mu=0.0,
            variance=0.1,
            delta_theta=0.1,
            unfolded=False,
            children=[AxisProjectionState(axis_id="c1", level=2, mu=0.1, variance=0.0, delta_theta=0.0)],
        )


def test_supporting_records_roundtrip():
    now = datetime(2026, 11, 30, 4, 30, tzinfo=timezone.utc)
    run = SnapshotRunRecord(snapshot_id="snap_2026_W48", created_at=now, trigger_type="weekly", total_beliefs=42)
    node = TreeNodeSnapshot(
        snapshot_id="snap_2026_W48",
        node_level=2,
        node_path="IA_et_LLM_Local/RAG_et_VectorDB",
        polarity_map={"ax1": {"mu": 0.42, "var": 0.18}},
        belief_count=10,
        entity_count=5,
        cohesion_score=0.81,
    )
    summary = SnapshotSummary(
        snapshot_id="snap_2026_W48",
        created_at=now,
        trigger_type="weekly",
        node_count=12,
        total_beliefs=42,
        duration_ms=120.5,
        approx_bytes=64000,
    )
    seam = SeamEventRecord(
        seam_id="seam_001",
        detected_at=now,
        seam_type="hot_dissonance",
        source_branch="IA_et_LLM_Local/RAG_et_VectorDB",
        axis_id="ax1",
        delta_theta=0.44,
        evidence_ids=["b_1", "b_2"],
    )
    edge = KnowledgeEdgeRecord(source_id="note_a", target_id="note_b", edge_type="contredit", weight=0.9)

    assert SnapshotRunRecord.model_validate_json(run.model_dump_json()) == run
    assert TreeNodeSnapshot.model_validate_json(node.model_dump_json()) == node
    assert SnapshotSummary.model_validate_json(summary.model_dump_json()) == summary
    assert SeamEventRecord.model_validate_json(seam.model_dump_json()) == seam
    assert KnowledgeEdgeRecord.model_validate_json(edge.model_dump_json()) == edge


def test_schemas_has_zero_forbidden_imports():
    """packages/schemas ne doit importer ni src, ni apps, ni GPU, ni autre package interne."""
    contracts_src = (_REPO_ROOT / "packages" / "schemas" / "contracts.py").read_text(encoding="utf-8")
    tree = ast.parse(contracts_src)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported.isdisjoint({"src", "apps", "packages", "pynvml", "torch", "onnxruntime", "ollama", "requests"})


# ==============================================================================
# 2. Embedding Bridge CPU (0 Mo VRAM) & Mock Déterministe
# ==============================================================================

def test_deterministic_mock_bridge_contract_and_reproducibility():
    bridge_a = DeterministicMockBridge(seed=101)
    bridge_b = DeterministicMockBridge(seed=101)
    bridge_c = DeterministicMockBridge(seed=202)

    assert isinstance(bridge_a, EmbeddingBridge)
    assert bridge_a.dim == BGE_M3_DIM == 1024

    v1 = bridge_a.embed_one("Compilateur topologique sur CPU")
    v2 = bridge_b.embed_one("Compilateur topologique sur CPU")
    v3 = bridge_c.embed_one("Compilateur topologique sur CPU")

    assert v1.shape == (1024,)
    assert v1.dtype == np.float32
    assert abs(float(np.linalg.norm(v1)) - 1.0) < 1e-5
    np.testing.assert_allclose(v1, v2, atol=1e-7)
    assert not np.allclose(v1, v3)

    # Batch vide & non vide
    empty = bridge_a.embed_batch([])
    assert empty.shape == (0, 1024) and empty.dtype == np.float32

    batch = bridge_a.embed_batch(["texte un", "texte deux", "texte un"])
    assert batch.shape == (3, 1024) and batch.dtype == np.float32
    np.testing.assert_allclose(np.linalg.norm(batch, axis=1), np.ones(3), atol=1e-5)
    np.testing.assert_allclose(batch[0], batch[2], atol=1e-7)

    # Override géométrique exact
    e0 = np.zeros(1024, dtype=np.float32)
    e0[0] = 5.0
    bridge_a.register_override("axe_pos", e0)
    out = bridge_a.embed_one("axe_pos")
    assert abs(float(out[0]) - 1.0) < 1e-6
    assert abs(float(np.linalg.norm(out)) - 1.0) < 1e-6


def test_l2_normalize_handles_zero_vector():
    z = np.zeros(16, dtype=np.float32)
    normed = l2_normalize(z)
    assert abs(float(np.linalg.norm(normed)) - 1.0) < 1e-6


def test_onnx_bridge_missing_file_fails_explicitly(tmp_path):
    missing = tmp_path / "bge-m3-missing.onnx"
    bridge = OnnxBgeM3Bridge(model_path=missing)
    assert bridge.get_execution_providers() == ("CPUExecutionProvider",)
    with pytest.raises(FileNotFoundError, match="introuvable"):
        bridge.embed_one("bonjour")


def test_onnx_bridge_forces_cpu_execution_provider_only(tmp_path, monkeypatch):
    fake_model = tmp_path / "bge-m3.onnx"
    fake_model.write_bytes(b"fake-onnx")

    recorded_providers = []

    class FakeInput:
        def __init__(self, name: str):
            self.name = name

    class FakeSession:
        def __init__(self, path, sess_options=None, providers=None):
            recorded_providers.append(list(providers or []))

        def get_inputs(self):
            return [FakeInput("input_ids"), FakeInput("attention_mask")]

        def run(self, _outputs, feed):
            batch_size = feed["input_ids"].shape[0]
            seq_len = feed["input_ids"].shape[1]
            rng = np.random.default_rng(7)
            return [rng.standard_normal((batch_size, seq_len, BGE_M3_DIM)).astype(np.float32)]

    fake_ort = types.ModuleType("onnxruntime")
    fake_ort.SessionOptions = mock.MagicMock
    fake_ort.InferenceSession = FakeSession
    monkeypatch.setitem(sys.modules, "onnxruntime", fake_ort)

    def fake_tokenizer(texts):
        n = len(texts)
        return {
            "input_ids": np.ones((n, 4), dtype=np.int64),
            "attention_mask": np.ones((n, 4), dtype=np.int64),
        }

    bridge = OnnxBgeM3Bridge(model_path=fake_model, tokenizer_fn=fake_tokenizer)
    vec = bridge.embed_one("projection bipolaire")

    assert recorded_providers == [["CPUExecutionProvider"]]
    assert vec.shape == (1024,)
    assert vec.dtype == np.float32
    assert abs(float(np.linalg.norm(vec)) - 1.0) < 1e-5


def test_embedding_bridge_has_zero_gpu_imports():
    src_text = (_REPO_ROOT / "packages" / "memory_topology" / "embedding_bridge.py").read_text(encoding="utf-8")
    tree = ast.parse(src_text)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported.isdisjoint({"pynvml", "torch", "cuda", "ollama", "src", "apps"})


# ==============================================================================
# 3. Garde-fous de frontières Monorepo (scripts/check_boundaries.py)
# ==============================================================================

def test_repo_boundaries_are_clean():
    assert verify_import_boundaries(_REPO_ROOT) == []


def test_boundaries_transition_rules_and_forbidden_imports(tmp_path):
    # Autorisé pendant la transition : src -> packages et src -> apps.exocortex
    (tmp_path / "packages" / "schemas").mkdir(parents=True)
    (tmp_path / "packages" / "memory_topology").mkdir(parents=True)
    (tmp_path / "packages" / "cognitive_core").mkdir(parents=True)
    (tmp_path / "apps" / "exocortex").mkdir(parents=True)
    (tmp_path / "apps" / "rpg_engine").mkdir(parents=True)
    (tmp_path / "src").mkdir(parents=True)

    (tmp_path / "src" / "bridge.py").write_text(
        "from packages.schemas import contracts\nimport apps.exocortex.compiler\n",
        encoding="utf-8",
    )
    (tmp_path / "packages" / "memory_topology" / "store.py").write_text(
        "from packages.schemas import contracts\n",
        encoding="utf-8",
    )
    assert verify_import_boundaries(tmp_path) == []

    # Interdit 1 : packages -> src
    (tmp_path / "packages" / "cognitive_core" / "bad_src.py").write_text(
        "from src.config import settings\n",
        encoding="utf-8",
    )
    # Interdit 2 : packages -> apps
    (tmp_path / "packages" / "memory_topology" / "bad_app.py").write_text(
        "import apps.exocortex.storage\n",
        encoding="utf-8",
    )
    # Interdit 3 : packages/schemas -> packages/memory_topology
    (tmp_path / "packages" / "schemas" / "bad_dep.py").write_text(
        "from packages.memory_topology import embedding_bridge\n",
        encoding="utf-8",
    )
    # Interdit 4 : apps/exocortex -> apps/rpg_engine
    (tmp_path / "apps" / "exocortex" / "bad_cross.py").write_text(
        "from apps.rpg_engine import taxonomy\n",
        encoding="utf-8",
    )
    # Interdit 5 : src -> apps/rpg_engine
    (tmp_path / "src" / "bad_rpg.py").write_text(
        "import apps.rpg_engine.simulation\n",
        encoding="utf-8",
    )
    # Interdit 6 : packages/cognitive_core -> packages/audit_harness
    (tmp_path / "packages" / "cognitive_core" / "bad_up.py").write_text(
        "from packages.audit_harness import runner\n",
        encoding="utf-8",
    )

    violations = verify_import_boundaries(tmp_path)
    assert len(violations) == 6
    joined = "\n".join(violations)
    assert "bad_src.py" in joined
    assert "bad_app.py" in joined
    assert "bad_dep.py" in joined
    assert "bad_cross.py" in joined
    assert "bad_rpg.py" in joined
    assert "bad_up.py" in joined
```

### `tests/packages/test_s1_t02_migration_sqlite_v15.py`

```python
"""
Tests hermétiques du ticket S1_T02 — Migration SQLite v15 (source de vérité unique
dans packages/memory_topology/sqlite_graph.py), contraintes FK/CHECK/UNIQUE,
sérialisation vectorielle stricte float32[1024] et traversée de graphe typé 1–2 sauts.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pytest

from packages.memory_topology import (
    BGE_M3_DIM,
    MAX_PACKED_VECTOR_BYTES,
    SCHEMA_VERSION_V15,
    V15_TABLES,
    DeterministicMockBridge,
    SQLiteTopologyGraph,
    apply_migration_v15,
    pack_vector_f32,
    unpack_vector_f32,
)
from packages.schemas import BipolarAxisSpec, SeamEventRecord
from scripts.check_boundaries import verify_import_boundaries
from src.database.db_manager import DBManager, RawActivityRecord

_REPO_ROOT = Path(__file__).resolve().parents[2]


# ==============================================================================
# 1. Migration SQLite v15 (base neuve, v13 -> v15, v14 -> v15, idempotence)
# ==============================================================================

def test_fresh_db_initializes_at_v15_with_29_tables(tmp_path):
    db_path = tmp_path / "fresh_v15.db"
    DBManager(db_path=db_path)

    with sqlite3.connect(db_path) as conn:
        version = conn.execute("PRAGMA user_version;").fetchone()[0]
        tables = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"
            ).fetchall()
        }
    assert version == SCHEMA_VERSION_V15 == 15
    assert set(V15_TABLES).issubset(tables)
    assert len(tables) == 29


def test_migration_from_v13_and_v14_preserves_data_and_is_idempotent(tmp_path):
    db_path = tmp_path / "upgrade_test.db"
    db = DBManager(db_path=db_path)
    t0 = datetime(2026, 11, 20, 10, 0, 0)
    db.insert_raw_activities_batch(
        [
            RawActivityRecord(
                timestamp_start=t0,
                timestamp_end=t0,
                duration_sec=120,
                executable="Code.exe",
                window_title="sqlite_graph.py",
                semantic_topic="Dev_et_Architecture_Tech",
            )
        ]
    )

    # Simule une base restée en v13 sans les tables v15
    with sqlite3.connect(db_path) as conn:
        for tbl in reversed(V15_TABLES):
            conn.execute(f"DROP TABLE IF EXISTS {tbl};")
        conn.execute("PRAGMA user_version = 13;")
        conn.commit()

    # Rejeu migration v13 -> v15 via DBManager
    DBManager(db_path=db_path)
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("PRAGMA user_version;").fetchone()[0] == 15
        assert conn.execute("SELECT COUNT(*) FROM raw_activity;").fetchone()[0] == 1
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()}
        assert set(V15_TABLES).issubset(tables)

        # Simule une base en v14 sans tables v15, puis re-migre -> v15
        for tbl in reversed(V15_TABLES):
            conn.execute(f"DROP TABLE IF EXISTS {tbl};")
        conn.execute("PRAGMA user_version = 14;")
        conn.commit()

    DBManager(db_path=db_path)
    # Idempotence : rappeler apply_migration_v15 deux fois sur une base déjà en v15
    with sqlite3.connect(db_path) as conn:
        apply_migration_v15(conn)
        apply_migration_v15(conn)
        assert conn.execute("PRAGMA user_version;").fetchone()[0] == 15
        assert conn.execute("SELECT COUNT(*) FROM raw_activity;").fetchone()[0] == 1


# ==============================================================================
# 2. Contraintes strictes PRAGMA foreign_keys = ON, CHECK et UNIQUE
# ==============================================================================

def test_foreign_keys_check_and_unique_constraints_enforced(tmp_path):
    db_path = tmp_path / "constraints.db"
    graph = SQLiteTopologyGraph(db_path=db_path)
    bridge = DeterministicMockBridge(seed=101)
    blob = pack_vector_f32(bridge.embed_one("centroid"))
    now_iso = "2026-11-30T05:00:00+00:00"

    # 1. trigger_type invalide rejeté par CHECK
    with pytest.raises(sqlite3.IntegrityError):
        with graph.connect() as conn:
            conn.execute(
                "INSERT INTO snapshot_runs (snapshot_id, created_at, trigger_type, total_beliefs) VALUES (?, ?, ?, ?);",
                ("snap_bad", now_iso, "invalid_trigger", 5),
            )

    # Insertion valide d'un snapshot_run
    with graph.connect() as conn:
        assert conn.execute("PRAGMA foreign_keys;").fetchone()[0] == 1
        conn.execute(
            "INSERT INTO snapshot_runs (snapshot_id, created_at, trigger_type, total_beliefs) VALUES (?, ?, ?, ?);",
            ("snap_ok", now_iso, "weekly", 10),
        )

    # 2. Foreign key tree_snapshots -> snapshot_runs rejetée si snapshot_id inconnu
    with pytest.raises(sqlite3.IntegrityError):
        with graph.connect() as conn:
            conn.execute(
                """
                INSERT INTO tree_snapshots (snapshot_id, node_level, node_path, centroid_bge_m3, polarity_map, belief_count, cohesion_score)
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                ("snap_unknown", 1, "IA_et_LLM_Local", blob, "{}", 3, 0.8),
            )

    # 3. node_level hors (1, 2) rejeté par CHECK
    with pytest.raises(sqlite3.IntegrityError):
        with graph.connect() as conn:
            conn.execute(
                """
                INSERT INTO tree_snapshots (snapshot_id, node_level, node_path, centroid_bge_m3, polarity_map, belief_count, cohesion_score)
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                ("snap_ok", 3, "IA_et_LLM_Local/Sub/Entity", blob, "{}", 3, 0.8),
            )

    # 4. UNIQUE(snapshot_id, node_path)
    with graph.connect() as conn:
        conn.execute(
            """
            INSERT INTO tree_snapshots (snapshot_id, node_level, node_path, centroid_bge_m3, polarity_map, belief_count, cohesion_score)
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            ("snap_ok", 1, "IA_et_LLM_Local", blob, "{}", 3, 0.8),
        )
    with pytest.raises(sqlite3.IntegrityError):
        with graph.connect() as conn:
            conn.execute(
                """
                INSERT INTO tree_snapshots (snapshot_id, node_level, node_path, centroid_bge_m3, polarity_map, belief_count, cohesion_score)
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                ("snap_ok", 1, "IA_et_LLM_Local", blob, "{}", 4, 0.85),
            )

    # 5. seam_type invalide rejeté par CHECK
    with pytest.raises(sqlite3.IntegrityError):
        with graph.connect() as conn:
            conn.execute(
                """
                INSERT INTO seams_log (seam_id, detected_at, seam_type, source_branch, delta_theta, evidence_ids)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                ("seam_bad", now_iso, "bogus_type", "IA_et_LLM_Local", 0.4, "[]"),
            )

    # 6. seam status invalide rejeté par CHECK
    with pytest.raises(sqlite3.IntegrityError):
        with graph.connect() as conn:
            conn.execute(
                """
                INSERT INTO seams_log (seam_id, detected_at, seam_type, source_branch, delta_theta, evidence_ids, status)
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                ("seam_bad2", now_iso, "hot_dissonance", "IA_et_LLM_Local", 0.4, "[]", "archived"),
            )

    # 7. edge_type invalide et weight <= 0 rejetés par CHECK
    with pytest.raises(sqlite3.IntegrityError):
        with graph.connect() as conn:
            conn.execute(
                "INSERT INTO knowledge_edges (source_id, target_id, edge_type, weight, created_at) VALUES (?, ?, ?, ?, ?);",
                ("a", "b", "invented_edge", 1.0, now_iso),
            )
    with pytest.raises(sqlite3.IntegrityError):
        with graph.connect() as conn:
            conn.execute(
                "INSERT INTO knowledge_edges (source_id, target_id, edge_type, weight, created_at) VALUES (?, ?, ?, ?, ?);",
                ("a", "b", "contredit", 0.0, now_iso),
            )


# ==============================================================================
# 3. Blobs vectoriels stricts (dtype == float32, shape == (1024,), <= 4,5 Ko)
# ==============================================================================

def test_pack_unpack_vector_f32_strict_validation_and_size():
    bridge = DeterministicMockBridge(seed=77)
    vec = bridge.embed_one("vecteur bge-m3 de test")

    blob = pack_vector_f32(vec)
    assert isinstance(blob, bytes)
    assert len(blob) <= MAX_PACKED_VECTOR_BYTES  # <= 4,5 Ko

    restored = unpack_vector_f32(blob)
    assert restored.dtype == np.float32
    assert restored.shape == (BGE_M3_DIM,)
    assert float(np.max(np.abs(restored - vec))) < 1e-6

    # Rejet dtype != float32 (ex. float64, int32)
    with pytest.raises(ValueError, match="float32"):
        pack_vector_f32(vec.astype(np.float64))
    with pytest.raises(TypeError):
        pack_vector_f32([0.0] * BGE_M3_DIM)  # type: ignore[arg-type]

    # Rejet shape != (1024,)
    with pytest.raises(ValueError, match="shape"):
        pack_vector_f32(np.zeros(512, dtype=np.float32))
    with pytest.raises(ValueError, match="shape"):
        pack_vector_f32(np.zeros((1, BGE_M3_DIM), dtype=np.float32))

    # Rejet NaN / Inf
    bad = vec.copy()
    bad[0] = np.nan
    with pytest.raises(ValueError, match="NaN"):
        pack_vector_f32(bad)

    # Rejet blob corrompu ou tronqué
    with pytest.raises(ValueError):
        unpack_vector_f32(b"not-zlib-data")
    with pytest.raises(ValueError):
        unpack_vector_f32(b"")


def test_snapshot_storage_footprint_under_500kb_for_100_nodes(tmp_path):
    """Vérifie le critère d'audit S1_T02 : 100 nœuds complets < 500 Ko dans SQLite."""
    db_path = tmp_path / "footprint.db"
    graph = SQLiteTopologyGraph(db_path=db_path)
    bridge = DeterministicMockBridge(seed=101)
    now_iso = "2026-11-30T05:00:00+00:00"

    with graph.connect() as conn:
        conn.execute(
            "INSERT INTO snapshot_runs (snapshot_id, created_at, trigger_type, total_beliefs) VALUES (?, ?, ?, ?);",
            ("snap_100", now_iso, "weekly", 500),
        )
        for i in range(100):
            blob = pack_vector_f32(bridge.embed_one(f"branch_{i}"))
            pol = json.dumps({"ax1": {"mu": 0.25, "var": 0.12}, "ax2": {"mu": -0.4, "var": 0.08}})
            conn.execute(
                """
                INSERT INTO tree_snapshots
                (snapshot_id, node_level, node_path, centroid_bge_m3, polarity_map, belief_count, entity_count, cohesion_score)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """,
                ("snap_100", 1 if i < 16 else 2, f"Macro_{i % 16}/Sub_{i}", blob, pol, 5, 3, 0.78),
            )

    # Checkpoint WAL pour mesurer la taille réelle consolidée
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
    size_bytes = db_path.stat().st_size
    assert size_bytes < 500 * 1024, f"Empreinte 100 nœuds trop élevée : {size_bytes} octets"


# ==============================================================================
# 4. Graphe d'adjacence typé (1–2 sauts + anti-cycles), axes et coutures filtrées
# ==============================================================================

def test_typed_neighbors_1_and_2_hops_with_cycle_protection(tmp_path):
    graph = SQLiteTopologyGraph(db_path=tmp_path / "graph.db")

    # Graphe cyclique : A --depend_de--> B --contredit--> C --prolonge--> A ; B --bloque--> D
    graph.upsert_knowledge_edge("note_A", "note_B", "depend_de", weight=0.9)
    graph.upsert_knowledge_edge("note_B", "note_C", "contredit", weight=0.8)
    graph.upsert_knowledge_edge("note_C", "note_A", "prolonge", weight=0.7)  # cycle vers la graine
    graph.upsert_knowledge_edge("note_B", "note_D", "bloque", weight=0.6)
    graph.upsert_knowledge_edge("note_D", "note_E", "prolonge", weight=1.0)  # hop 3 (hors limite max_hops=2)

    # 1 saut
    hop1 = graph.get_typed_neighbors(["note_A"], max_hops=1)
    assert [n["node_id"] for n in hop1] == ["note_B"]
    assert hop1[0]["edge_type"] == "depend_de" and hop1[0]["hop"] == 1

    # 2 sauts (doit trouver B, C, D sans boucler sur A et sans atteindre E)
    hop2 = graph.get_typed_neighbors(["note_A"], max_hops=2)
    ids = [n["node_id"] for n in hop2]
    assert ids == ["note_B", "note_C", "note_D"]
    assert "note_A" not in ids and "note_E" not in ids

    # Filtrage par type d'arête
    only_dep_contra = graph.get_typed_neighbors(["note_A"], max_hops=2, edge_types=["depend_de", "contredit"])
    assert [n["node_id"] for n in only_dep_contra] == ["note_B", "note_C"]


def test_cognitive_axes_and_seams_privacy_filter(tmp_path):
    graph = SQLiteTopologyGraph(db_path=tmp_path / "axes_seams.db")
    bridge = DeterministicMockBridge(seed=101)

    axis = BipolarAxisSpec(
        axis_id="meta_det_emerge",
        short_label="Contrôle déterministe vs émergence",
        label_pole_neg="Contrôle",
        label_pole_pos="Émergence",
        linked_node="IA_et_LLM_Local",
    )
    neg_v = bridge.embed_one("Contrôle déterministe strict")
    pos_v = bridge.embed_one("Émergence exploratoire libre")
    graph.upsert_cognitive_axis(axis, neg_v, pos_v)

    loaded = graph.get_cognitive_axes()
    assert len(loaded) == 1
    assert loaded[0][0] == axis
    np.testing.assert_allclose(loaded[0][1], neg_v, atol=1e-6)
    np.testing.assert_allclose(loaded[0][2], pos_v, atol=1e-6)

    now = datetime(2026, 11, 30, 5, 10, tzinfo=timezone.utc)
    graph.insert_seam_event(
        SeamEventRecord(
            seam_id="seam_public",
            detected_at=now,
            seam_type="hot_dissonance",
            source_branch="IA_et_LLM_Local/RAG_et_VectorDB",
            axis_id="meta_det_emerge",
            delta_theta=0.45,
            evidence_ids=["b1"],
        )
    )
    graph.insert_seam_event(
        SeamEventRecord(
            seam_id="seam_private",
            detected_at=now,
            seam_type="isomorphism",
            source_branch="IA_et_LLM_Local/RAG_et_VectorDB",
            target_branch="Sante_et_Pharmacologie/Sommeil",
            axis_id="meta_det_emerge",
            delta_theta=0.51,
            evidence_ids=["b2"],
        )
    )

    all_seams = graph.list_seams()
    assert {s.seam_id for s in all_seams} == {"seam_public", "seam_private"}

    filtered = graph.list_seams(exclude_topics=["Sante_et_Pharmacologie"])
    assert [s.seam_id for s in filtered] == ["seam_public"]
    assert filtered[0].excluded_topics_applied is True


def test_single_source_of_truth_and_boundaries(tmp_path):
    """Vérifie qu'aucun DDL v15 n'est dupliqué dans db_manager.py, que DBManager délègue bien et que les frontières restent vertes."""
    db_mgr_src = (_REPO_ROOT / "src" / "database" / "db_manager.py").read_text(encoding="utf-8")
    assert "apply_migration_v15" in db_mgr_src
    for tbl in V15_TABLES:
        assert f"CREATE TABLE IF NOT EXISTS {tbl}" not in db_mgr_src
    assert verify_import_boundaries(_REPO_ROOT) == []

    # Vérifie la délégation DBManager -> packages/memory_topology/sqlite_graph.py
    db = DBManager(db_path=tmp_path / "delegation.db")
    db.upsert_knowledge_edge("n1", "n2", "contredit", weight=0.95)
    neighbors = db.get_typed_neighbors(["n1"], max_hops=1)
    assert len(neighbors) == 1 and neighbors[0]["node_id"] == "n2" and neighbors[0]["edge_type"] == "contredit"
    seam_id = db.insert_seam_event(
        SeamEventRecord(
            seam_id="seam_mgr_1",
            detected_at=datetime(2026, 11, 30, 5, 15, tzinfo=timezone.utc),
            seam_type="macro_delta",
            source_branch="IA_et_LLM_Local",
            delta_theta=0.33,
            evidence_ids=["b_10"],
        )
    )
    assert seam_id == "seam_mgr_1"
```

### `tests/apps/test_s1_t03_snapshot_manager.py`

```python
"""
Tests hermétiques du ticket S1_T03 — Générateur de snapshots taxonomiques (t1 -> t2),
adaptateur LanceDB pur CPU, hooks non bloquants (`graph_defragmenter`, `taxonomy_consolidator`),
confidentialité (`exclude_topics`), reproductibilité CRN et budget performance (< 2 s, < 500 Ko).
"""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import numpy as np

from apps.exocortex.storage import LanceDBAdapter, SnapshotManager
from packages.memory_topology import DeterministicMockBridge, SQLiteTopologyGraph
from packages.schemas import BipolarAxisSpec
from scripts.check_boundaries import verify_import_boundaries
from src.consolidators import taxonomy_consolidator as tc
from src.consolidators.graph_defragmenter import GraphDefragmenter
from src.database.db_manager import DBManager

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _seed_beliefs_and_taxonomy(db: DBManager, now: datetime) -> None:
    ts = now.strftime("%Y-%m-%d %H:%M:%S")
    with db.get_connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO sub_topics (macro_topic, sub_topic, description, status, created_at, last_seen) VALUES (?, ?, '', 'active', ?, ?);",
            ("IA_et_LLM_Local", "RAG_et_VectorDB", ts, ts),
        )
        conn.execute(
            "INSERT OR IGNORE INTO sub_topics (macro_topic, sub_topic, description, status, created_at, last_seen) VALUES (?, ?, '', 'active', ?, ?);",
            ("IA_et_LLM_Local", "Branche_Vide_Sans_Vecteur", ts, ts),
        )
        conn.execute(
            "INSERT OR IGNORE INTO sub_topics (macro_topic, sub_topic, description, status, created_at, last_seen) VALUES (?, ?, '', 'active', ?, ?);",
            ("Sante_et_Pharmacologie", "Sommeil", ts, ts),
        )
        conn.execute(
            "INSERT OR IGNORE INTO entities (entity_key, name, aliases_json, macro_topic, sub_topic, mention_count, first_seen, last_seen) VALUES (?, ?, '[]', ?, ?, 5, ?, ?);",
            ("lancedb", "LanceDB", "IA_et_LLM_Local", "RAG_et_VectorDB", ts, ts),
        )
        conn.execute(
            "INSERT INTO beliefs (statement, stance, semantic_topic, sub_topic, first_seen, last_seen, status) VALUES (?, 'pour', ?, ?, ?, ?, 'active');",
            ("Le compilateur CPU 0 Mo VRAM surpasse le RAG plat.", "IA_et_LLM_Local", "RAG_et_VectorDB", ts, ts),
        )
        conn.execute(
            "INSERT INTO beliefs (statement, stance, semantic_topic, sub_topic, first_seen, last_seen, status) VALUES (?, 'pour', ?, ?, ?, ?, 'active');",
            ("Les vecteurs bge-m3 sur CPU suffisent pour le routage.", "IA_et_LLM_Local", "RAG_et_VectorDB", ts, ts),
        )
        conn.execute(
            "INSERT INTO beliefs (statement, stance, semantic_topic, sub_topic, first_seen, last_seen, status) VALUES (?, 'pour', ?, ?, ?, ?, 'active');",
            ("Suivi médical privé hors export.", "Sante_et_Pharmacologie", "Sommeil", ts, ts),
        )


def test_create_snapshot_levels_cohesion_polarity_and_empty_branch_safety(tmp_path):
    db = DBManager(db_path=tmp_path / "snap_core.db")
    t0 = datetime(2026, 11, 30, 5, 0, tzinfo=timezone.utc)
    _seed_beliefs_and_taxonomy(db, t0)

    bridge = DeterministicMockBridge(seed=101)
    graph = SQLiteTopologyGraph(db_path=db.db_path)
    axis = BipolarAxisSpec(
        axis_id="meta_det_emerge",
        short_label="Contrôle déterministe vs émergence",
        label_pole_neg="Contrôle strict",
        label_pole_pos="Émergence libre",
    )
    graph.upsert_cognitive_axis(axis, bridge.embed_one("Contrôle strict"), bridge.embed_one("Émergence libre"))

    # Vecteurs pré-calculés LanceDB (incluant une branche sans croyance SQLite)
    adapter = LanceDBAdapter(
        records=[
            {
                "id": "c1",
                "title": "LanceDB CPU",
                "semantic_topic": "IA_et_LLM_Local",
                "sub_topic": "RAG_et_VectorDB",
                "vector": bridge.embed_one("LanceDB CPU indexation"),
            }
        ]
    )
    mgr = SnapshotManager(db=db, vector_adapter=adapter, embedder=bridge)
    summary = mgr.create_snapshot(trigger_type="manual", snapshot_id="snap_t0", now=t0, notes="Initial")

    assert summary.snapshot_id == "snap_t0"
    assert summary.trigger_type == "manual"
    assert summary.total_beliefs == 3
    assert summary.node_count == 4  # 2 macros + 2 subs avec vecteurs (la branche vide est ignorée sans crash)

    # Lecture complète
    tree = mgr.get_snapshot_tree("snap_t0")
    assert set(tree.keys()) == {
        "IA_et_LLM_Local",
        "IA_et_LLM_Local/RAG_et_VectorDB",
        "Sante_et_Pharmacologie",
        "Sante_et_Pharmacologie/Sommeil",
    }
    assert "IA_et_LLM_Local/Branche_Vide_Sans_Vecteur" not in tree

    rag_node = tree["IA_et_LLM_Local/RAG_et_VectorDB"]
    assert rag_node.node_level == 2
    assert rag_node.belief_count == 2
    assert rag_node.entity_count == 1
    assert -1.0 <= rag_node.cohesion_score <= 1.0
    assert "meta_det_emerge" in rag_node.polarity_map
    assert -1.0 <= rag_node.polarity_map["meta_det_emerge"]["mu"] <= 1.0
    assert rag_node.polarity_map["meta_det_emerge"]["var"] >= 0.0

    # Filtrage confidentialité (exclude_topics)
    public_tree = mgr.get_snapshot_tree("snap_t0", exclude_topics=["Sante_et_Pharmacologie"])
    assert set(public_tree.keys()) == {"IA_et_LLM_Local", "IA_et_LLM_Local/RAG_et_VectorDB"}
    public_vecs = mgr.get_snapshot_vectors("snap_t0", exclude_topics=["Sante_et_Pharmacologie"])
    assert set(public_vecs.keys()) == {"IA_et_LLM_Local", "IA_et_LLM_Local/RAG_et_VectorDB"}
    for vec in public_vecs.values():
        assert vec.shape == (1024,) and vec.dtype == np.float32
        assert abs(float(np.linalg.norm(vec)) - 1.0) < 1e-5


def test_select_reference_snapshot_lookback_and_single_snapshot(tmp_path):
    db = DBManager(db_path=tmp_path / "snap_ref.db")
    bridge = DeterministicMockBridge(seed=101)
    adapter = LanceDBAdapter(
        records=[{"id": "c1", "semantic_topic": "IA_et_LLM_Local", "vector": bridge.embed_one("doc")}]
    )
    mgr = SnapshotManager(db=db, vector_adapter=adapter, embedder=bridge)

    t_now = datetime(2026, 11, 30, 5, 0, tzinfo=timezone.utc)
    mgr.create_snapshot(trigger_type="weekly", snapshot_id="snap_j90", now=t_now - timedelta(days=88))
    # Un seul snapshot -> aucun référent antérieur
    assert mgr.select_reference_snapshot("snap_j90", lookback_days=30) is None

    mgr.create_snapshot(trigger_type="weekly", snapshot_id="snap_j32", now=t_now - timedelta(days=32))
    mgr.create_snapshot(trigger_type="weekly", snapshot_id="snap_j7", now=t_now - timedelta(days=7))
    mgr.create_snapshot(trigger_type="weekly", snapshot_id="snap_now", now=t_now)

    assert mgr.select_reference_snapshot("snap_now", lookback_days=30) == "snap_j32"
    assert mgr.select_reference_snapshot("snap_now", lookback_days=90) == "snap_j90"
    assert mgr.select_reference_snapshot("snap_now", lookback_days=5) == "snap_j7"
    assert [r.snapshot_id for r in mgr.list_snapshots()] == ["snap_now", "snap_j7", "snap_j32", "snap_j90"]


def test_reproducibility_and_500_docs_50_branches_benchmark(tmp_path):
    db_path = tmp_path / "bench_500.db"
    graph = SQLiteTopologyGraph(db_path=db_path)
    bridge = DeterministicMockBridge(seed=101)

    macros = [f"Macro_{i:02d}" for i in range(16)]
    sub_pairs = [(macros[i % 16], f"Sub_{i:02d}") for i in range(34)]
    records = [
        {
            "id": f"doc_{idx}",
            "semantic_topic": sub_pairs[idx % len(sub_pairs)][0],
            "sub_topic": sub_pairs[idx % len(sub_pairs)][1],
            "vector": bridge.embed_one(f"doc_{idx}"),
        }
        for idx in range(500)
    ]

    mgr = SnapshotManager(db=graph, vector_adapter=LanceDBAdapter(records=records), embedder=bridge)
    t0 = datetime(2026, 11, 30, 5, 0, tzinfo=timezone.utc)
    s1 = mgr.create_snapshot(trigger_type="weekly", snapshot_id="snap_a", now=t0)
    s2 = mgr.create_snapshot(trigger_type="weekly", snapshot_id="snap_b", now=t0 + timedelta(seconds=1))

    assert s1.node_count == 50  # 16 macros + 34 subs
    assert s2.node_count == 50
    assert s1.duration_ms < 2000.0  # < 2 s CPU

    # Reproductibilité stricte < 1e-6
    v1 = mgr.get_snapshot_vectors("snap_a")
    v2 = mgr.get_snapshot_vectors("snap_b")
    assert set(v1.keys()) == set(v2.keys())
    for k in v1:
        assert abs(1.0 - float(np.dot(v1[k], v2[k]))) < 1e-6

    # Taille SQLite pour 1 snapshot complet (< 500 Ko)
    with graph.connect() as conn:
        conn.execute("DELETE FROM snapshot_runs WHERE snapshot_id = 'snap_b';")
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("VACUUM;")
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
    finally:
        conn.close()
    assert db_path.stat().st_size < 500 * 1024


def test_lancedb_adapter_query_excludes_branch_and_private_topics():
    bridge = DeterministicMockBridge(seed=101)
    target_vec = bridge.embed_one("Compilateur topologique")
    adapter = LanceDBAdapter(
        records=[
            {"id": "1", "semantic_topic": "IA_et_LLM_Local", "sub_topic": "RAG", "vector": target_vec},
            {"id": "2", "semantic_topic": "Sante_et_Pharmacologie", "sub_topic": "Sommeil", "vector": target_vec},
            {"id": "3", "semantic_topic": "Dev_et_Architecture_Tech", "sub_topic": "API", "vector": target_vec},
        ]
    )
    hits = adapter.query_by_vector(
        target_vec,
        top_k=5,
        exclude_branch="IA_et_LLM_Local/RAG",
        exclude_topics=["Sante_et_Pharmacologie"],
    )
    assert [h["id"] for h in hits] == ["3"]


def test_hooks_in_taxonomy_consolidator_and_graph_defragmenter(exo_env):
    db = exo_env.db
    t0 = date(2026, 11, 30)

    # 1. Hook taxonomy_consolidator.maintain_taxonomy (trigger_type='consolidation')
    res = tc.maintain_taxonomy(db, use_embeddings=False, today=t0, force=True)
    assert res["consolidated"] is True
    assert res.get("snapshot_id") is not None

    # 2. Hook graph_defragmenter._run_defragmentation_cycle (trigger_type='weekly')
    fake_store = mock.MagicMock()
    fake_store._table = None
    defrag = GraphDefragmenter(db_manager=db, vector_store=fake_store)
    with mock.patch.object(defrag, "find_merge_and_contradiction_candidates", return_value=[]):
        defrag_res = defrag._run_defragmentation_cycle()
    assert defrag_res.get("snapshot_id") is not None

    runs = SnapshotManager(db=db).list_snapshots()
    assert {r.trigger_type for r in runs} >= {"consolidation", "weekly"}
    assert verify_import_boundaries(_REPO_ROOT) == []
```
