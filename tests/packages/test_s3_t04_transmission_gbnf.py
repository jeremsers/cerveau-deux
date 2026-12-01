"""
Tests hermétiques du ticket S3_T04 — Projecteur de transmission (`ContextTransmissionProjector`),
grammaires GBNF bornées anti-troncature (`compile_pydantic_to_gbnf`), budget additif strict
(`compute_additive_token_budget`), split pensée/réponse (`split_thought_and_reply` + détection
`UNCLOSED_THOUGHT`), plafond de cardinalité (`max_alerts <= 3` / `K <= 3`), filtrage
`exclude_topics` avant sérialisation, batterie 100 payloads et latence 7 étages CPU < 50 ms
(`0 Mo VRAM`).
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from apps.exocortex.compiler import (
    CoherenceAuditFindingSchema,
    KanbanTaskExtractionSchema,
    NoteClassificationSchema,
    evaluate_sprint3_transmission_and_latency,
)
from packages.cognitive_core import (
    ContextTransmissionProjector,
    DualIntegralResult,
    MicroParallaxResult,
    RegimeAllocation,
    TransmissionRenderOptions,
)
from packages.llm_runtime import (
    audit_transmission_triage,
    compile_pydantic_to_gbnf,
    compute_additive_token_budget,
    estimate_gbnf_safe_reply_tokens,
    split_thought_and_reply,
    validate_gbnf_syntax,
)
from packages.schemas import AxisProjectionState, CompiledCognitiveFrame
from scripts.check_boundaries import verify_import_boundaries

_REPO_ROOT = Path(__file__).resolve().parents[2]


def test_gbnf_compilation_syntax_and_bounded_closure_for_critical_schemas():
    for cls in (KanbanTaskExtractionSchema, NoteClassificationSchema, CoherenceAuditFindingSchema):
        grammar = compile_pydantic_to_gbnf(cls, max_string_chars=120, max_array_items=3)
        assert grammar.startswith("root ::= ws ")
        assert validate_gbnf_syntax(grammar) == []
        # Vérifie que les répétitions sont bornées ({0,N}) pour empêcher une divergence infinie sous budget tokens
        assert "char{0,120}" in grammar or "char{" in grammar
        assert "{" in grammar and "}" in grammar
        floor_tokens = estimate_gbnf_safe_reply_tokens(cls, max_string_chars=120, max_array_items=3)
        assert floor_tokens >= 32
        # Un budget additif au-dessus du plancher garantit la fermeture syntaxique complète
        assert compute_additive_token_budget(floor_tokens, 200) == floor_tokens + 200

    # Vérifie que le validateur rejette les grammaires malformées
    assert validate_gbnf_syntax("") != []
    assert validate_gbnf_syntax('foo ::= "a"') != []  # root manquant
    assert validate_gbnf_syntax('root ::= unknown-rule') != []  # non-terminal inconnu


def test_additive_token_budget_and_split_thought_reply_with_unclosed_detection():
    # Régime K=1 (thinking_budget == 0) -> exactement reply_max_tokens
    assert compute_additive_token_budget(512, 0) == 512
    # Régime K=3 -> strictement additif
    assert compute_additive_token_budget(512, 300) == 812
    with pytest.raises(ValueError):
        compute_additive_token_budget(0, 100)
    with pytest.raises(ValueError):
        compute_additive_token_budget(256, -1)

    # Cas nominal Gemma-4
    th, rep, fl = split_thought_and_reply("<|channel>thought plan étape 1<channel|>Réponse claire.")
    assert th == "plan étape 1"
    assert rep == "Réponse claire."
    assert fl == []

    # Cas nominal <think>
    th2, rep2, fl2 = split_thought_and_reply("<think>analyse rapide</think>\nSortie JSON valide.")
    assert th2 == "analyse rapide"
    assert rep2 == "Sortie JSON valide."
    assert fl2 == []

    # Cas tronqués : UNCLOSED_THOUGHT obligatoire sur les deux formats
    th_u1, rep_u1, fl_u1 = split_thought_and_reply("<|channel>thought raisonnement coupé en cours")
    assert "UNCLOSED_THOUGHT" in fl_u1
    assert rep_u1 == ""
    assert "raisonnement coupé" in th_u1

    th_u2, rep_u2, fl_u2 = split_thought_and_reply("<think>raisonnement sans fermeture")
    assert "UNCLOSED_THOUGHT" in fl_u2
    assert rep_u2 == ""
    assert "sans fermeture" in th_u2


def test_projector_enforces_cardinality_privacy_zero_quotes_and_zero_truncation():
    now = datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc)
    regime = RegimeAllocation(i_eff=0.82, regime_k=3, rag_top_k=10, graph_hops=2, thinking_budget=300)
    axes = [
        AxisProjectionState(axis_id="meta_controle_emergence", level=1, mu=0.72, variance=0.31, delta_theta=0.40),
        AxisProjectionState(axis_id="meta_sobriete_complexite", level=1, mu=-0.55, variance=0.05, delta_theta=0.10),
        AxisProjectionState(axis_id="meta_cristallisation_exploration", level=1, mu=-0.45, variance=0.04, delta_theta=0.05),
        AxisProjectionState(axis_id="extra_4th_axis", level=1, mu=0.99, variance=0.01, delta_theta=0.0),
    ]
    duals = [
        DualIntegralResult(
            axis_id="meta_controle_emergence",
            j_global=0.75,
            j_active=-0.65,
            j_total=0.05,
            lambda_eff=0.5,
            hot_dissonance=True,
            dissonance_magnitude=1.40,
            theta_eff=0.10,
            delta_theta=-0.05,
            is_seam=True,
            seam_qualification="hot_dissonance",
            triggering_belief_ids=["b_pub_1"],
        )
    ]
    micro = MicroParallaxResult(
        shift_magnitude=0.80,
        pivot_detected=True,
        polarity_reversals=["meta_controle_emergence"],
        blind_spots=["ax_blind_public", "ax_blind_priv"],
    )
    # 5 isomorphismes dont 1 privé -> doit filtrer le privé ET plafonner à 3 avant sérialisation
    isos = [
        {"source_branch": "IA_et_LLM_Local/RAG", "target_branch": "Sante_et_Pharmacologie/Sommeil", "cosine_similarity": 0.99, "confidence": "high", "supporting_evidence_ids": ["b_priv"]},
        {"source_branch": "IA_et_LLM_Local/RAG", "target_branch": "Gaming_et_GameDesign/Sim", "cosine_similarity": 0.94, "confidence": "high", "supporting_evidence_ids": ["ev1"]},
        {"source_branch": "IA_et_LLM_Local/RAG", "target_branch": "Philo_et_Epistemologie/Critique", "cosine_similarity": 0.89, "confidence": "high", "supporting_evidence_ids": ["ev2"]},
        {"source_branch": "IA_et_LLM_Local/RAG", "target_branch": "Design_et_UX/Graphes", "cosine_similarity": 0.81, "confidence": "medium", "supporting_evidence_ids": ["ev3"]},
        {"source_branch": "IA_et_LLM_Local/RAG", "target_branch": "Operations_et_Infra/CI", "cosine_similarity": 0.75, "confidence": "medium", "supporting_evidence_ids": ["ev4"]},
    ]
    projector = ContextTransmissionProjector(
        axis_labels={
            "meta_controle_emergence": '"Contrôle déterministe" vs `émergence`',
            "meta_sobriete_complexite": "«Sobriété» vs 'complexité'",
        }
    )

    frame = projector.build_frame(
        active_branch="IA_et_LLM_Local/RAG",
        regime=regime,
        active_axes=axes,
        dual_results=duals,
        micro_parallax=micro,
        isomorphisms=isos,
        evidence_belief_ids=["b_pub_1", "b_priv_1"],
        now=now,
        exclude_topics=["Sante_et_Pharmacologie"],
        max_isomorphisms=3,
        belief_topics={"b_pub_1": "IA_et_LLM_Local/RAG", "b_priv_1": "Sante_et_Pharmacologie/Sommeil"},
        axis_linked_nodes={"ax_blind_priv": "Sante_et_Pharmacologie/Sommeil"},
    )

    # Validation JSON §5.1 + plafonds + confidentialité avant sérialisation
    roundtrip = CompiledCognitiveFrame.model_validate_json(frame.model_dump_json())
    assert len(roundtrip.active_axes) == 3
    assert "extra_4th_axis" not in [a.axis_id for a in roundtrip.active_axes]
    assert len(roundtrip.differential["isomorphisms"]) == 3
    assert "Sante_et_Pharmacologie" not in roundtrip.model_dump_json()
    assert "b_priv_1" not in roundtrip.evidence_belief_ids
    assert "ax_blind_priv" not in roundtrip.differential["micro_parallax"]["blind_spots"]

    # Rendu sous budgets serrés et larges : 0 QUOTE_LEAK, 0 TRUNCATED_SENTENCE, <= max_chars
    for max_c in (240, 500, 1200, 2400):
        rendered = projector.render_header_block(
            roundtrip,
            options=TransmissionRenderOptions(max_chars=max_c, exclude_topics=["Sante_et_Pharmacologie"]),
        )
        assert len(rendered) <= max_c
        assert "Sante_et_Pharmacologie" not in rendered
        assert audit_transmission_triage(rendered) == []


def test_sprint3_100_payloads_triage_and_200_req_7_stages_under_50ms():
    res = evaluate_sprint3_transmission_and_latency(
        seeds=(101, 102, 103),
        n_payloads=100,
        n_latency_requests=200,
    )
    assert res["truncated_sentence_count"] == 0
    assert res["quote_leak_count"] == 0
    assert res["privacy_leak_count"] == 0
    assert res["iso_cap_violations"] == 0
    assert res["max_chars_violations"] == 0
    assert res["unclosed_thought_detection_rate"] == 1.0
    assert res["unclosed_false_positives"] == 0
    assert res["gbnf_valid"] is True
    assert float(res["latency_7_stages_p95_ms"]) < 50.0
    assert res["passed"] is True
    assert verify_import_boundaries(_REPO_ROOT) == []
