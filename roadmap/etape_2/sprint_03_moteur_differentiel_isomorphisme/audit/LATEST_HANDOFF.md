# Rundown d'Audit Automatisé — Sprint 03 (`sprint_03_moteur_differentiel_isomorphisme`)

- **Sprint :** Sprint 3 — Moteur Différentiel (Micro/Macro-Parallaxe), Isomorphisme & Transmission GBNF
- **Date d'exécution (UTC) :** `2026-12-01T02:15:23+00:00`
- **Commit SHA :** `990c1b9`
- **Graines CRN :** `[101, 202, 303, 404, 505]`
- **Mode matériel :** `0 Mo VRAM` (`OLLAMA_BASE_URL=http://127.0.0.1:9`)
- **Verdict Gate Sprint 03 :** **`GO`**

## 1. Tableau des Critères Gate (Cible vs Mesuré)

| Vérification | Cible | Mesuré | Bloquant | Statut |
| :--- | :--- | :--- | :---: | :---: |
| Empreinte VRAM (`0 Mo VRAM`) | 0 Mo (`OLLAMA_BASE_URL=http://127.0.0.1:9`) | 0 Mo (CPU pur) | Oui | **PASS** |
| Intégrité `Vault_Data/` réel (avant/après) | 0 fichier modifié | 0 différence(s) | Oui | **PASS** |
| Frontières Monorepo (`scripts/check_boundaries.py`) | 0 violation | 0 violation | Oui | **PASS** |
| Analyse statique (`pyflakes` périmètre sprint) | 0 warning / 0 erreur | 0 warning | Oui | **PASS** |
| Suite `pytest` (sprint + non-régression) | 100% passed, 0 failed | 34 passed in 9.67s | Oui | **PASS** |
| Micro-parallaxe de session (`S3_T01`, pivots & angles morts) | pivot + reversal + blind_spot (< 1 ms) | pivot=True, rev=['ax1'], blind=['ax_blind'] (0.011 ms) | Oui | **PASS** |
| Sonde 3 — Delta longitudinal t1 -> t2 (18 traj. × 5 CRN) | P>=85% / R>=85% / F1>=0.85 / 50 br < 10 ms | min P=100.0%, R=100.0%, F1=1.00, signe=100.0%, p50=6.98 ms / p95=8.71 ms (fuites=0) | Oui | **PASS** |
| Sonde 4 — Isomorphisme inter-branches (18 traj. × 5 CRN) | FPR<15% / R>=70% / preuves>=90% / p95<15 ms | max FPR=0.0%, min R=100.0%, preuves=100.0%, p50=0.20 ms / p95=0.51 ms (fuites=0) | Oui | **PASS** |
| Calibration OFAT `isomorphism_min_sim` & Grille 2D `iso × hot` | Courbe non plate & Pareto >= 0.85 | non_plat=True / opt=(tau=0.72, hot=0.5, Pareto=1.00) | Oui | **PASS** |
| Triage mécanique transmission (`100` payloads : `TRUNCATED`, `QUOTE_LEAK`, `PRIVACY`) | 0 défaut / iso<=3 / <=max_chars | trunc=0, quote=0, priv=0, iso_cap=0 | Oui | **PASS** |
| Grammaires GBNF, budget additif & détection `UNCLOSED_THOUGHT` | GBNF OK / 100% UNCLOSED_THOUGHT | gbnf=True, unclosed=100% (FP=0), budget K1/K3 OK | Oui | **PASS** |
| Latence bout-en-bout 7 étages CPU (`200` requêtes, p95) | < 50 ms (p95) | p50=1.00 ms / p95=2.15 ms | Oui | **PASS** |
| Non-régression Sondes 1 & 2 (polarité croisée & plafond K <= 3) | S1 PASS & S2 PASS | S1 acc=100.0%, sép=2.00 / S2 viol=0, réd.var=94.1% | Oui | **PASS** |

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
| `S3_T01` | `done` | Micro-parallaxe de session (Delta P_session entre S(T) et S(T-1), pivots et angles morts) |
| `S3_T02` | `done` | Macro-parallaxe longitudinale (Delta P t1 -> t2 sur tree_snapshots) |
| `S3_T03` | `done` | Transfert par isomorphisme inter-branches via LanceDB CPU (Iso(B -> B')) |
| `S3_T04` | `done` | Projecteur de transmission (CompiledCognitiveFrame -> contexte compact) et grammaires GBNF anti-troncature |

## 4. Résumé Exécution `pytest`

- Résultat : `34 passed in 9.67s`
- Concaténation complète des tests et logs : `SPRINT_03_TESTS_CONCAT.md`
- Synthèse externe plafonnée (`<= 150 Ko`) : `LATEST_HANDOFF.md`

## 5. Détails Benchmark CPU & Reproductibilité CRN

```json
{
  "micro_parallax": {
    "passed": true,
    "avg_ms": 0.0111,
    "shift_magnitude": 1.1,
    "polarity_reversals": [
      "ax1"
    ],
    "blind_spots": [
      "ax_blind"
    ]
  },
  "sonde_3": {
    "passed": true,
    "trajectory_count": 18,
    "privacy_leaks": 0,
    "min_precision": 1.0,
    "min_recall": 1.0,
    "min_f1": 1.0,
    "min_sign_accuracy": 1.0,
    "p50_50_branches_ms": 6.976,
    "p95_50_branches_ms": 8.706,
    "topology_emerged_dormant_ok": true
  },
  "sonde_4": {
    "passed": true,
    "trajectory_count": 18,
    "privacy_leaks": 0,
    "max_fpr": 0.0,
    "min_recall": 1.0,
    "min_evidence_exact_rate": 1.0,
    "p50_ms": 0.197,
    "p95_ms": 0.508,
    "calibration": {
      "ofat_isomorphism_min_sim": [
        {
          "isomorphism_min_sim": 0.55,
          "recall": 1.0,
          "fpr": 0.6667,
          "f1": 0.75
        },
        {
          "isomorphism_min_sim": 0.62,
          "recall": 1.0,
          "fpr": 0.5,
          "f1": 0.8
        },
        {
          "isomorphism_min_sim": 0.68,
          "recall": 1.0,
          "fpr": 0.1667,
          "f1": 0.9231
        },
        {
          "isomorphism_min_sim": 0.72,
          "recall": 1.0,
          "fpr": 0.0,
          "f1": 1.0
        },
        {
          "isomorphism_min_sim": 0.78,
          "recall": 0.6667,
          "fpr": 0.0,
          "f1": 0.8
        },
        {
          "isomorphism_min_sim": 0.84,
          "recall": 0.5,
          "fpr": 0.0,
          "f1": 0.6667
        },
        {
          "isomorphism_min_sim": 0.9,
          "recall": 0.1667,
          "fpr": 0.0,
          "f1": 0.2857
        }
      ],
      "grid_2d_iso_x_hot": [
        {
          "isomorphism_min_sim": 0.6,
          "hot_dissonance_delta": 0.35,
          "iso_recall": 1.0,
          "iso_fpr": 0.5,
          "iso_f1": 0.8,
          "hot_f1": 0.8889,
          "pareto_score": 0.84
        },
        {
          "isomorphism_min_sim": 0.6,
          "hot_dissonance_delta": 0.5,
          "iso_recall": 1.0,
          "iso_fpr": 0.5,
          "iso_f1": 0.8,
          "hot_f1": 1.0,
          "pareto_score": 0.89
        },
        {
          "isomorphism_min_sim": 0.6,
          "hot_dissonance_delta": 0.65,
          "iso_recall": 1.0,
          "iso_fpr": 0.5,
          "iso_f1": 0.8,
          "hot_f1": 0.8571,
          "pareto_score": 0.8257
        },
        {
          "isomorphism_min_sim": 0.72,
          "hot_dissonance_delta": 0.35,
          "iso_recall": 1.0,
          "iso_fpr": 0.0,
          "iso_f1": 1.0,
          "hot_f1": 0.8889,
          "pareto_score": 0.95
        },
        {
          "isomorphism_min_sim": 0.72,
          "hot_dissonance_delta": 0.5,
          "iso_recall": 1.0,
          "iso_fpr": 0.0,
          "iso_f1": 1.0,
          "hot_f1": 1.0,
          "pareto_score": 1.0
        },
        {
          "isomorphism_min_sim": 0.72,
          "hot_dissonance_delta": 0.65,
          "iso_recall": 1.0,
          "iso_fpr": 0.0,
          "iso_f1": 1.0,
          "hot_f1": 0.8571,
          "pareto_score": 0.9357
        },
        {
          "isomorphism_min_sim": 0.82,
          "hot_dissonance_delta": 0.35,
          "iso_recall": 0.5,
          "iso_fpr": 0.0,
          "iso_f1": 0.6667,
          "hot_f1": 0.8889,
          "pareto_score": 0.7667
        },
        {
          "isomorphism_min_sim": 0.82,
          "hot_dissonance_delta": 0.5,
          "iso_recall": 0.5,
          "iso_fpr": 0.0,
          "iso_f1": 0.6667,
          "hot_f1": 1.0,
          "pareto_score": 0.8167
        },
        {
          "isomorphism_min_sim": 0.82,
          "hot_dissonance_delta": 0.65,
          "iso_recall": 0.5,
          "iso_fpr": 0.0,
          "iso_f1": 0.6667,
          "hot_f1": 0.8571,
          "pareto_score": 0.7524
        }
      ],
      "best_2d_point": {
        "isomorphism_min_sim": 0.72,
        "hot_dissonance_delta": 0.5,
        "iso_recall": 1.0,
        "iso_fpr": 0.0,
        "iso_f1": 1.0,
        "hot_f1": 1.0,
        "pareto_score": 1.0
      },
      "ofat_non_flat": true
    }
  },
  "transmission_gbnf": {
    "n_payloads": 100,
    "truncated_sentence_count": 0,
    "quote_leak_count": 0,
    "privacy_leak_count": 0,
    "iso_cap_violations": 0,
    "max_chars_violations": 0,
    "unclosed_thought_detection_rate": 1.0,
    "unclosed_false_positives": 0,
    "gbnf_valid": true,
    "gbnf_errors": {
      "KanbanTaskExtractionSchema": [],
      "NoteClassificationSchema": [],
      "CoherenceAuditFindingSchema": []
    },
    "gbnf_safe_reply_floors": {
      "KanbanTaskExtractionSchema": 285,
      "NoteClassificationSchema": 135,
      "CoherenceAuditFindingSchema": 305
    },
    "additive_budget_k1_ok": true,
    "additive_budget_k3_ok": true,
    "latency_7_stages_n": 200,
    "latency_7_stages_p50_ms": 1.001,
    "latency_7_stages_p95_ms": 2.152,
    "passed": true
  },
  "non_regression_s1_s2": {
    "passed": true,
    "sonde_1_accuracy": 1.0,
    "sonde_2_k_violations": 0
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
collecting ... collected 34 items

tests/packages/test_s3_t01_micro_parallax.py::test_first_turn_previous_none_computes_blind_spots_only PASSED [  2%]
tests/packages/test_s3_t01_micro_parallax.py::test_identical_turns_produce_zero_shift_and_no_pivot PASSED [  5%]
tests/packages/test_s3_t01_micro_parallax.py::test_polarity_reversal_and_axis_rotation_trigger_pivot_and_blind_spot PASSED [  8%]
tests/packages/test_s3_t01_micro_parallax.py::test_exocortex_micro_parallax_privacy_blind_spots_and_non_blocking_seams_log PASSED [ 11%]
tests/apps/test_s3_t02_macro_parallax.py::test_identical_snapshots_return_exact_zero_drift_unit_cosine_and_no_drifted PASSED [ 14%]
tests/apps/test_s3_t02_macro_parallax.py::test_emerged_dormant_and_zero_vector_safety_no_crash PASSED [ 17%]
tests/apps/test_s3_t02_macro_parallax.py::test_exclude_topics_filters_private_branches_upstream_and_non_blocking_seams_log PASSED [ 20%]
tests/apps/test_s3_t02_macro_parallax.py::test_sonde_3_temporal_pivots_dataset_and_50_branches_latency PASSED [ 23%]
tests/apps/test_s3_t03_isomorphism.py::test_lineage_exclusion_threshold_and_max_alerts_cap PASSED [ 26%]
tests/apps/test_s3_t03_isomorphism.py::test_real_lancedb_disk_privacy_filtering_and_non_blocking_seams_log PASSED [ 29%]
tests/apps/test_s3_t03_isomorphism.py::test_sonde_4_frozen_dataset_and_ofat_2d_calibration PASSED [ 32%]
tests/packages/test_s3_t04_transmission_gbnf.py::test_gbnf_compilation_syntax_and_bounded_closure_for_critical_schemas PASSED [ 35%]
tests/packages/test_s3_t04_transmission_gbnf.py::test_additive_token_budget_and_split_thought_reply_with_unclosed_detection PASSED [ 38%]
tests/packages/test_s3_t04_transmission_gbnf.py::test_projector_enforces_cardinality_privacy_zero_quotes_and_zero_truncation PASSED [ 41%]
tests/packages/test_s3_t04_transmission_gbnf.py::test_sprint3_100_payloads_triage_and_200_req_7_stages_under_50ms PASSED [ 44%]
tests/packages/test_s2_t01_bipolar_projection.py::test_bipolar_formula_exactness_scalar_and_batch PASSED [ 47%]
tests/packages/test_s2_t01_bipolar_projection.py::test_project_batch_1000_x_20_under_5ms_cpu PASSED [ 50%]
tests/packages/test_s2_t01_bipolar_projection.py::test_shared_vocabulary_opposite_polarity_and_domain_mask PASSED [ 52%]
tests/packages/test_s2_t01_bipolar_projection.py::test_assert_axis_cross_polarity_pass_and_fail_on_inverted_axis PASSED [ 55%]
tests/packages/test_s2_t01_bipolar_projection.py::test_sonde_1_frozen_polarity_pairs_dataset_passes_gate PASSED [ 58%]
tests/packages/test_s2_t01_bipolar_projection.py::test_cognitive_core_boundaries_and_zero_gpu_imports PASSED [ 61%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_non_smoothing_symmetric_tension_unfolds_while_neutral_stays_folded PASSED [ 64%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_situated_resolution_monotonicity_and_regime_budgets PASSED [ 67%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_hard_budget_k_cap_with_20_meta_axes_and_80_sub_axes PASSED [ 70%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_exocortex_stage2_stage3_routing_and_sonde_2_gate PASSED [ 73%]
tests/packages/test_s2_t02_meta_axes_k3.py::test_pipeline_stages_boundaries_and_zero_gpu_imports PASSED [ 76%]
tests/packages/test_s2_t03_satiety_subspace.py::test_contextual_weighting_frequency_floor_noise_floor_and_validation PASSED [ 79%]
tests/packages/test_s2_t03_satiety_subspace.py::test_exocortex_belief_weighting_filters_private_topics_upstream PASSED [ 82%]
tests/packages/test_s2_t03_satiety_subspace.py::test_satiety_bounds_decay_and_10_turn_adjacent_emergence PASSED [ 85%]
tests/packages/test_s2_t03_satiety_subspace.py::test_select_active_subspace_deterministic_tie_breaking_and_sonde_2 PASSED [ 88%]
tests/packages/test_s2_t04_dual_integral_seams.py::test_dual_integral_formula_and_hot_dissonance_non_smoothing PASSED [ 91%]
tests/packages/test_s2_t04_dual_integral_seams.py::test_decision_stakes_shifts_theta_eff_and_all_four_qualifications PASSED [ 94%]
tests/packages/test_s2_t04_dual_integral_seams.py::test_exocortex_seams_privacy_filter_and_non_blocking_seams_log PASSED [ 97%]
tests/packages/test_s2_t04_dual_integral_seams.py::test_stages_1_to_5_pipeline_and_realistic_ofat_grid_2d PASSED [100%]

============================= 34 passed in 9.67s ==============================
```
