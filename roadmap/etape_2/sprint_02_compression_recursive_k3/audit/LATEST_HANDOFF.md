# Rundown d'Audit Automatisé — Sprint 02 (`sprint_02_compression_recursive_k3`)

- **Sprint :** Sprint 2 — Compression Récursive d'Axes, Budget K <= 3, Satiété & Coutures
- **Date d'exécution (UTC) :** `2026-11-30T04:44:58+00:00`
- **Commit SHA :** `7b72b55`
- **Graines CRN :** `[101, 202, 303, 404, 505]`
- **Mode matériel :** `0 Mo VRAM` (`OLLAMA_BASE_URL=http://127.0.0.1:9`)
- **Verdict Gate Sprint 02 :** **`GO`**

## 1. Tableau des Critères Gate (Cible vs Mesuré)

| Vérification | Cible | Mesuré | Bloquant | Statut |
| :--- | :--- | :--- | :---: | :---: |
| Empreinte VRAM (`0 Mo VRAM`) | 0 Mo (`OLLAMA_BASE_URL=http://127.0.0.1:9`) | 0 Mo (CPU pur) | Oui | **PASS** |
| Intégrité `Vault_Data/` réel (avant/après) | 0 fichier modifié | 0 différence(s) | Oui | **PASS** |
| Frontières Monorepo (`scripts/check_boundaries.py`) | 0 violation | 0 violation | Oui | **PASS** |
| Analyse statique (`pyflakes` périmètre sprint) | 0 warning / 0 erreur | 0 warning | Oui | **PASS** |
| Suite `pytest` (sprint + non-régression) | 100% passed, 0 failed | 44 passed in 6.97s | Oui | **PASS** |
| Sonde 1 — Polarité croisée (45 paires × 5 CRN) | >= 90% / sép >= 0.60 | min acc=100.0% / min sép=2.00 (fuites=0) | Oui | **PASS** |
| Sonde 2 — Plafond K <= 3, entropie & satiété (5 CRN) | 0 viol. / -25% var / rot. T2-T4 | viol=0 / réd.var=94.1% / émergence=T3 | Oui | **PASS** |
| Détection `hot_dissonance` (oppositions franches) | Rappel >= 90% | rappel=100.0% | Oui | **PASS** |
| Latence CPU Étages 1–5 (200 compilations, p95) | < 35 ms (p95) | p50=0.42 ms / p95=0.57 ms | Oui | **PASS** |
| Calibration OFAT (6 params) & Grille 2D `kappa × seam` | Plateau non plat & Pareto >= 0.85 | non_plat=True / opt=(kappa=2.5, seam=0.15, F1=1.00, Pareto=1.00) | Oui | **PASS** |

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
| `S2_T01` | `done` | Projection bipolaire hiérarchique (bge-m3 CPU) et validation de polarité croisée |
| `S2_T02` | `done` | Méta-axes (mu, sigma²), résolution située I_eff et dépliage conditionnel sous K <= 3 |
| `S2_T03` | `done` | Mécanique de satiété, pondération contextuelle des croyances et sous-espace actif S(T) |
| `S2_T04` | `done` | Intégrale duale J_total, dissonance à chaud et portes de décision / zones de couture |

## 4. Résumé Exécution `pytest`

- Résultat : `44 passed in 6.97s`
- Concaténation complète des tests et logs : `SPRINT_02_TESTS_CONCAT.md`
- Synthèse externe plafonnée (`<= 150 Ko`) : `LATEST_HANDOFF.md`

## 5. Détails Benchmark CPU & Reproductibilité CRN

```json
{
  "sonde_1": {
    "pair_count": 45,
    "crn_accuracies": [
      1.0,
      1.0,
      1.0,
      1.0,
      1.0
    ],
    "crn_separations": [
      2.0,
      2.0,
      2.0,
      2.0,
      2.0
    ],
    "min_accuracy": 1.0,
    "min_separation": 2.0,
    "privacy_leaks": 0,
    "passed": true
  },
  "sonde_2": {
    "k_violations": 0,
    "crn_variance_reductions": [
      0.9412,
      0.9412,
      0.9412,
      0.9412,
      0.9412
    ],
    "min_variance_reduction": 0.9412,
    "symmetric_non_smoothing_ok": true,
    "satiety_rotation_ok": true,
    "satiety_first_emergence_turn": 3,
    "passed": true
  },
  "hot_dissonance_recall": 1.0,
  "latency_stages_1_5_ms": {
    "p50": 0.423,
    "p95": 0.571
  },
  "calibration": {
    "ofat_kappa_non_flat": true,
    "best_2d_kappa_seam": {
      "kappa": 2.5,
      "seam_margin_threshold": 0.15,
      "seam_f1": 1.0,
      "clip_rate": 0.0,
      "pareto_score": 1.0
    },
    "ofat_kappa_curve": [
      {
        "value": 1.0,
        "seam_f1": 0.6826,
        "clip_rate": 0.0,
        "pareto_score": 0.6826
      },
      {
        "value": 1.5,
        "seam_f1": 1.0,
        "clip_rate": 0.0,
        "pareto_score": 1.0
      },
      {
        "value": 2.0,
        "seam_f1": 1.0,
        "clip_rate": 0.0,
        "pareto_score": 1.0
      },
      {
        "value": 2.5,
        "seam_f1": 1.0,
        "clip_rate": 0.0,
        "pareto_score": 1.0
      },
      {
        "value": 3.0,
        "seam_f1": 1.0,
        "clip_rate": 0.03,
        "pareto_score": 0.9925
      },
      {
        "value": 3.5,
        "seam_f1": 1.0,
        "clip_rate": 0.18,
        "pareto_score": 0.955
      },
      {
        "value": 4.0,
        "seam_f1": 1.0,
        "clip_rate": 0.36,
        "pareto_score": 0.91
      },
      {
        "value": 4.5,
        "seam_f1": 0.9247,
        "clip_rate": 0.5067,
        "pareto_score": 0.7981
      },
      {
        "value": 5.0,
        "seam_f1": 0.8889,
        "clip_rate": 0.5933,
        "pareto_score": 0.7406
      },
      {
        "value": 5.5,
        "seam_f1": 0.8235,
        "clip_rate": 0.6667,
        "pareto_score": 0.6569
      },
      {
        "value": 6.0,
        "seam_f1": 0.7879,
        "clip_rate": 0.6667,
        "pareto_score": 0.6212
      }
    ],
    "ofat_seam_curve": [
      {
        "value": 0.05,
        "seam_f1": 0.3471,
        "clip_rate": 0.03,
        "pareto_score": 0.3396
      },
      {
        "value": 0.1,
        "seam_f1": 0.6301,
        "clip_rate": 0.03,
        "pareto_score": 0.6226
      },
      {
        "value": 0.15,
        "seam_f1": 0.8889,
        "clip_rate": 0.03,
        "pareto_score": 0.8814
      },
      {
        "value": 0.2,
        "seam_f1": 1.0,
        "clip_rate": 0.03,
        "pareto_score": 0.9925
      },
      {
        "value": 0.25,
        "seam_f1": 1.0,
        "clip_rate": 0.03,
        "pareto_score": 0.9925
      },
      {
        "value": 0.3,
        "seam_f1": 1.0,
        "clip_rate": 0.03,
        "pareto_score": 0.9925
      },
      {
        "value": 0.35,
        "seam_f1": 1.0,
        "clip_rate": 0.03,
        "pareto_score": 0.9925
      }
    ],
    "ofat_unfold_curve": [
      {
        "value": 0.1,
        "passed": true,
        "var_reduction": 0.9412
      },
      {
        "value": 0.15,
        "passed": true,
        "var_reduction": 0.9412
      },
      {
        "value": 0.2,
        "passed": true,
        "var_reduction": 0.9412
      },
      {
        "value": 0.25,
        "passed": true,
        "var_reduction": 0.9412
      },
      {
        "value": 0.3,
        "passed": true,
        "var_reduction": 0.9412
      },
      {
        "value": 0.35,
        "passed": true,
        "var_reduction": 0.9412
      },
      {
        "value": 0.4,
        "passed": true,
        "var_reduction": 0.9412
      },
      {
        "value": 0.45,
        "passed": true,
        "var_reduction": 0.9412
      }
    ],
    "ofat_satiety_impulse": [
      {
        "value": 0.1,
        "first_emergence_turn": null
      },
      {
        "value": 0.2,
        "first_emergence_turn": 4
      },
      {
        "value": 0.3,
        "first_emergence_turn": 3
      },
      {
        "value": 0.4,
        "first_emergence_turn": 3
      },
      {
        "value": 0.5,
        "first_emergence_turn": 2
      },
      {
        "value": 0.6,
        "first_emergence_turn": 2
      }
    ],
    "ofat_satiety_decay": [
      {
        "value": 0.5,
        "first_emergence_turn": 4
      },
      {
        "value": 0.6,
        "first_emergence_turn": 3
      },
      {
        "value": 0.7,
        "first_emergence_turn": 3
      },
      {
        "value": 0.8,
        "first_emergence_turn": 3
      },
      {
        "value": 0.85,
        "first_emergence_turn": 3
      },
      {
        "value": 0.9,
        "first_emergence_turn": 3
      },
      {
        "value": 0.95,
        "first_emergence_turn": 3
      }
    ],
    "ofat_hot_dissonance": [
      {
        "value": 0.2,
        "recall": 1.0
      },
      {
        "value": 0.25,
        "recall": 1.0
      },
      {
        "value": 0.3,
        "recall": 1.0
      },
      {
        "value": 0.35,
        "recall": 1.0
      },
      {
        "value": 0.45,
        "recall": 1.0
      },
      {
        "value": 0.55,
        "recall": 1.0
      },
      {
        "value": 0.65,
        "recall": 1.0
      }
    ]
  }
}
```

## 6. Vérifications Statiques (`check_boundaries` & `pyflakes`)

```text
[BOUNDARIES OK] 0 violation d'import détectée (packages/, apps/, src/).
[PYFLAKES OK] 0 warning
```

## 7. Extrait final de la sortie `pytest`

```text
============================= test session starts =============================
platform win32 -- Python 3.11.4, pytest-8.3.5, pluggy-1.5.0 -- C:\Python311\python.exe
cachedir: .pytest_cache
metadata: {'Python': '3.11.4', 'Platform': 'Windows-10-10.0.19044-SP0', 'Packages': {'pytest': '8.3.5', 'pluggy': '1.5.0'}, 'Plugins': {'anyio': '4.7.0', 'html': '4.0.2', 'metadata': '3.1.1', 'ordering': '0.6', 'rerunfailures': '15.0', 'xdist': '3.6.1', 'seleniumbase': '4.36.5'}}
rootdir: C:\Users\Jijax\projets\cerveau-deux
plugins: anyio-4.7.0, html-4.0.2, metadata-3.1.1, ordering-0.6, rerunfailures-15.0, xdist-3.6.1, seleniumbase-4.36.5
collecting ... collected 44 items

tests/packages/test_s2_t01_bipolar_projection.py::test_bipolar_formula_exactness_scalar_and_batch PASSED [  2%]
tests/packages/test_s2_t01_bipolar_projection.py::test_project_batch_1000_x_20_under_5ms_cpu PASSED [  4%]
tests/packages/test_s2_t01_bipolar_projection.py::test_shared_vocabulary_opposite_polarity_and_domain_mask PASSED [  6%]
tests/packages/test_s2_t01_bipolar_projection.py::test_assert_axis_cross_polarity_pass_and_fail_on_inverted_axis PASSED [  9%]
tests/packages/test_s2_t01_bipolar_projection.py::test_sonde_1_frozen_polarity_pairs_dataset_passes_gate PASSED [ 11%]
tests/packages/test_s2_t01_bipolar_projection.py::test_cognitive_core_boundaries_and_zero_gpu_imports PASSED [ 13%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_non_smoothing_symmetric_tension_unfolds_while_neutral_stays_folded PASSED [ 15%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_situated_resolution_monotonicity_and_regime_budgets PASSED [ 18%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_hard_budget_k_cap_with_20_meta_axes_and_80_sub_axes PASSED [ 20%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_exocortex_stage2_stage3_routing_and_sonde_2_gate PASSED [ 22%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_pipeline_stages_boundaries_and_zero_gpu_imports PASSED [ 25%]
tests/packages/test_s2_t03_satiety_subspace.py::test_contextual_weighting_frequency_floor_noise_floor_and_validation PASSED [ 27%]
tests/packages/test_s2_t03_satiety_subspace.py::test_exocortex_belief_weighting_filters_private_topics_upstream PASSED [ 29%]
tests/packages/test_s2_t03_satiety_subspace.py::test_satiety_bounds_decay_and_10_turn_adjacent_emergence PASSED [ 31%]
tests/packages/test_s2_t03_satiety_subspace.py::test_select_active_subspace_deterministic_tie_breaking_and_sonde_2 PASSED [ 34%]
tests/packages/test_s2_t04_dual_integral_seams.py::test_dual_integral_formula_and_hot_dissonance_non_smoothing PASSED [ 36%]
tests/packages/test_s2_t04_dual_integral_seams.py::test_decision_stakes_shifts_theta_eff_and_all_four_qualifications PASSED [ 38%]
tests/packages/test_s2_t04_dual_integral_seams.py::test_exocortex_seams_privacy_filter_and_non_blocking_seams_log PASSED [ 40%]
tests/packages/test_s2_t04_dual_integral_seams.py::test_stages_1_to_5_pipeline_and_realistic_ofat_grid_2d PASSED [ 43%]
tests/packages/test_s1_t01_socle_contrats.py::test_hyperparams_defaults_and_bounds PASSED [ 45%]
tests/packages/test_s1_t01_socle_contrats.py::test_bipolar_axis_short_label_rules PASSED [ 47%]
tests/packages/test_s1_t01_socle_contrats.py::test_compiled_cognitive_frame_budget_k_and_json_roundtrip PASSED [ 50%]
tests/packages/test_s1_t01_socle_contrats.py::test_supporting_records_roundtrip PASSED [ 52%]
tests/packages/test_s1_t01_socle_contrats.py::test_schemas_has_zero_forbidden_imports PASSED [ 54%]
tests/packages/test_s1_t01_socle_contrats.py::test_deterministic_mock_bridge_contract_and_reproducibility PASSED [ 56%]
tests/packages/test_s1_t01_socle_contrats.py::test_l2_normalize_handles_zero_vector PASSED [ 59%]
tests/packages/test_s1_t01_socle_contrats.py::test_onnx_bridge_missing_file_fails_explicitly PASSED [ 61%]
tests/packages/test_s1_t01_socle_contrats.py::test_onnx_bridge_forces_cpu_execution_provider_only PASSED [ 63%]
tests/packages/test_s1_t01_socle_contrats.py::test_embedding_bridge_has_zero_gpu_imports PASSED [ 65%]
tests/packages/test_s1_t01_socle_contrats.py::test_repo_boundaries_are_clean PASSED [ 68%]
tests/packages/test_s1_t01_socle_contrats.py::test_boundaries_transition_rules_and_forbidden_imports PASSED [ 70%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_fresh_db_initializes_at_v15_with_29_tables PASSED [ 72%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_migration_from_v13_and_v14_preserves_data_and_is_idempotent PASSED [ 75%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_foreign_keys_check_and_unique_constraints_enforced PASSED [ 77%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_pack_unpack_vector_f32_strict_validation_and_size PASSED [ 79%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_snapshot_storage_footprint_under_500kb_for_100_nodes PASSED [ 81%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_typed_neighbors_1_and_2_hops_with_cycle_protection PASSED [ 84%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_cognitive_axes_and_seams_privacy_filter PASSED [ 86%]
tests/packages/test_s1_t02_migration_sqlite_v15.py::test_single_source_of_truth_and_boundaries PASSED [ 88%]
tests/apps/test_s1_t03_snapshot_manager.py::test_create_snapshot_levels_cohesion_polarity_and_empty_branch_safety PASSED [ 90%]
tests/apps/test_s1_t03_snapshot_manager.py::test_select_reference_snapshot_lookback_and_single_snapshot PASSED [ 93%]
tests/apps/test_s1_t03_snapshot_manager.py::test_reproducibility_and_500_docs_50_branches_benchmark PASSED [ 95%]
tests/apps/test_s1_t03_snapshot_manager.py::test_lancedb_adapter_query_excludes_branch_and_private_topics PASSED [ 97%]
tests/apps/test_s1_t03_snapshot_manager.py::test_hooks_in_taxonomy_consolidator_and_graph_defragmenter PASSED [100%]

============================= 44 passed in 6.97s ==============================
```
