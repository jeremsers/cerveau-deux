"""
Tests hermétiques du ticket S4_T03 — Harnais générique d'audit & calibration
(`packages/audit_harness` + `apps/exocortex/probes`) :
- 5 sondes obligatoires (`S1` à `S5`) exécutables en une commande CPU (`0 Mo VRAM`), `5/5 PASS`.
- Reproductibilité CRN stricte (`delta <= 1e-6`) entre deux exécutions à graines identiques.
- Balayage OFAT complet sur les 7 hyperparamètres + 3 grilles 2D critiques.
- Contrôle mécanique des 7 drapeaux de triage (`K_BUDGET_EXCEEDED`, `VRAM_ALLOCATION_DETECTED`,
  `VAULT_MUTATION_DETECTED`, `PRIVACY_TOPIC_LEAK`, `UNCLOSED_THOUGHT`, `TRUNCATED_SENTENCE`, `QUOTE_LEAK`).
- Stress test `compile_latest_handoff` avec 500 traces synthétiques prouvant `<= 153 600` octets
  (`<= 150 Ko`), intégrité syntaxique Markdown et zéro fuite de confidentialité.
- Frontières Monorepo (`packages/audit_harness` sans aucun import `src/` ou `apps/*`).
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from apps.exocortex.probes import (
    build_default_exocortex_probes,
    build_exocortex_paired_duels,
    load_exocortex_frozen_dataset,
    run_full_etape2_audit_campaign,
)
from packages.audit_harness import (
    MAX_HANDOFF_BYTES_DEFAULT,
    CRNAuditRunner,
    check_crn_reproducibility,
    compile_latest_handoff,
    evaluate_triage_flags,
)
from packages.schemas import AxisProjectionState, CompiledCognitiveFrame, CompilerHyperparams
from scripts.check_boundaries import verify_import_boundaries

_REPO_ROOT = Path(__file__).resolve().parents[2]


def test_five_probes_single_command_and_exact_crn_reproducibility():
    dataset = load_exocortex_frozen_dataset()
    assert dataset.privacy_leaks == 0
    assert len(dataset.polarity_pairs) >= 40
    assert len(dataset.temporal_pivots) >= 15
    assert len(dataset.vault_sample) >= 10

    runner = CRNAuditRunner(dataset=dataset)
    probes = build_default_exocortex_probes(use_disk_lancedb_s4=False)
    assert [p.probe_id for p in probes] == [
        "S1_polarity",
        "S2_budget_k3",
        "S3_macro_delta",
        "S4_isomorphism_fpr",
        "S5_anti_hysteresis",
    ]

    params = CompilerHyperparams()
    rep_1 = runner.run_campaign(probes=probes, params=params, seeds=(101, 202))
    rep_2 = runner.run_campaign(probes=probes, params=params, seeds=(101, 202))

    assert rep_1.all_passed is True
    assert rep_1.triage.total_defects() == 0
    repro_ok, max_delta = check_crn_reproducibility(rep_1, rep_2, tol=1e-6)
    assert repro_ok is True
    assert max_delta <= 1e-6


def test_all_seven_mechanical_triage_flags_detected():
    now = datetime(2026, 12, 1, 4, 0, tzinfo=timezone.utc)
    # Frame valide
    ok_frame = CompiledCognitiveFrame(
        frame_id="frm_ok",
        timestamp=now,
        active_branch="IA_et_LLM_Local/RAG",
        budget_k=2,
        i_eff=0.5,
        active_axes=[AxisProjectionState(axis_id="ax1", level=1, mu=0.5, variance=0.05, delta_theta=0.0)],
    )
    clean_flags = evaluate_triage_flags(
        frames=[ok_frame],
        rendered_blocks=["[CADRE COGNITIF]\n- Branche active : IA_et_LLM_Local/RAG."],
        raw_llm_outputs=["<|channel>thought plan<channel|>Réponse finale."],
        exported_texts=["Rapport public sans catégorie privée."],
        vram_allocated_mb=0.0,
        vault_mutations=0,
    )
    assert clean_flags.total_defects() == 0

    # Frame violant K <= 3 (via model_construct pour simuler un défaut mécanique)
    bad_frame = CompiledCognitiveFrame.model_construct(
        frame_id="frm_bad",
        timestamp=now,
        active_branch="IA_et_LLM_Local/RAG",
        budget_k=2,
        i_eff=0.5,
        active_axes=[
            AxisProjectionState(axis_id=f"ax{i}", level=1, mu=0.2, variance=0.01, delta_theta=0.0)
            for i in range(4)
        ],
    )
    bad_flags = evaluate_triage_flags(
        frames=[bad_frame],
        rendered_blocks=['[CADRE]\n- Label "pollué" coupé en cours...'],
        raw_llm_outputs=["<|channel>thought pensée jamais refermée"],
        exported_texts=["Fuite Sante_et_Pharmacologie dans un export."],
        vram_allocated_mb=128.0,
        vault_mutations=1,
    )
    assert bad_flags.K_BUDGET_EXCEEDED == 1
    assert bad_flags.VRAM_ALLOCATION_DETECTED == 1
    assert bad_flags.VAULT_MUTATION_DETECTED == 1
    assert bad_flags.PRIVACY_TOPIC_LEAK == 1
    assert bad_flags.UNCLOSED_THOUGHT == 1
    assert bad_flags.TRUNCATED_SENTENCE == 1
    assert bad_flags.QUOTE_LEAK == 1


def test_full_campaign_ofat_7_params_3_grids_and_500_traces_handoff_cap(tmp_path):
    handoff_file = tmp_path / "LATEST_HANDOFF.md"
    out = run_full_etape2_audit_campaign(
        handoff_output_path=handoff_file,
        seeds=(101, 202, 303),
        use_disk_lancedb_s4=False,
    )
    campaign = out["campaign"]
    ofat = out["ofat"]
    assert campaign.all_passed is True
    assert out["crn_reproducible"] is True
    assert out["crn_max_delta"] <= 1e-6

    # Les 7 hyperparamètres OFAT sont bien couverts
    expected_7 = {
        "kappa",
        "unfold_variance_threshold",
        "seam_margin_threshold",
        "satiety_impulse",
        "satiety_decay",
        "isomorphism_min_sim",
        "hot_dissonance_delta",
    }
    assert set(ofat.curves.keys()) == expected_7
    # Au moins 5 courbes sur 7 montrent une sensibilité non plate
    non_flat = sum(1 for c in ofat.curves.values() if c.score_spread > 0.0)
    assert non_flat >= 5

    # 3 grilles 2D & 5 duels appariés
    assert out["grid_kappa_seam"].best_score >= 0.80
    assert out["grid_unfold_satiety"].best_score >= 0.80
    assert out["grid_iso_hot"].best_score >= 0.80
    assert len(out["paired_duels"]) == 5

    # Stress test : 500 traces synthétiques volumineuses -> plafond strict <= 153 600 octets (150 Ko)
    # et même sous un budget serré (18 Ko) la compression structurelle garde un Markdown intègre
    traces_500 = [
        {"id": f"trace_synth_{i:04d}_" + ("x" * 180), "status": "pass", "score": 0.995}
        for i in range(500)
    ]
    tight_path = tmp_path / "LATEST_HANDOFF_STRESS.md"
    compile_latest_handoff(
        campaign=campaign,
        ofat=ofat,
        grid_2d=out["grid_kappa_seam"],
        extra_grids=[out["grid_unfold_satiety"], out["grid_iso_hot"]],
        paired_duels=build_exocortex_paired_duels(seed=101),
        output_path=tight_path,
        max_bytes=MAX_HANDOFF_BYTES_DEFAULT,
        extra_traces=traces_500,
    )
    assert tight_path.stat().st_size <= MAX_HANDOFF_BYTES_DEFAULT
    text_150k = tight_path.read_text(encoding="utf-8")
    assert text_150k.rstrip().endswith("plafond strict <= 150 Ko)._")

    # Vérifier la compression active sous budget réduit (18 Ko) avec 500 traces -> 0 ligne tronquée
    tiny_path = tmp_path / "LATEST_HANDOFF_18K.md"
    compile_latest_handoff(
        campaign=campaign,
        ofat=ofat,
        grid_2d=out["grid_kappa_seam"],
        extra_grids=[out["grid_unfold_satiety"], out["grid_iso_hot"]],
        paired_duels=out["paired_duels"],
        output_path=tiny_path,
        max_bytes=18_000,
        extra_traces=traces_500,
    )
    assert tiny_path.stat().st_size <= 18_000
    text_18k = tiny_path.read_text(encoding="utf-8")
    assert "Compression structurelle appliquée" in text_18k
    assert text_18k.rstrip().endswith("plafond strict <= 150 Ko)._")

    # Vérifier que toute fuite de catégorie privée dans metadata est rejetée mécaniquement
    with pytest.raises(ValueError, match="Fuite de confidentialité"):
        compile_latest_handoff(
            campaign=campaign,
            ofat=ofat,
            grid_2d=out["grid_kappa_seam"],
            paired_duels=out["paired_duels"],
            output_path=tmp_path / "BAD.md",
            metadata={"Leak": "Sante_et_Pharmacologie"},
        )

    assert verify_import_boundaries(_REPO_ROOT) == []
