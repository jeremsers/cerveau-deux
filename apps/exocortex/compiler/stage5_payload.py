"""
Étage 5/7 — Orchestrateur bout-en-bout du Compilateur de Contexte Topologique Exocortex
(7 étages CPU, 0 Mo VRAM) & Batterie d'Audit Sprint 3 (`S3_T04`) :
- Assemble les Étages 1 à 7 (`BipolarProjector` -> pondération/satiété -> `I_eff` & dépliage
  `K <= 3` -> intégrale duale & coutures -> micro/macro-parallaxe & isomorphisme ->
  `ContextTransmissionProjector` + budget additif + GBNF anti-troncature).
- Fournit les 3 schémas Pydantic critiques (Kanban, Classification, Audit de Cohérence)
  et la batterie mécanique Sprint 3 : 100 payloads variés (`TRUNCATED_SENTENCE = 0`,
  `QUOTE_LEAK = 0`, `PRIVACY_LEAK = 0`), détection `UNCLOSED_THOUGHT = 100%`,
  et benchmark bout-en-bout 7 étages sur 200 requêtes (`p95 < 50 ms` CPU).
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Literal, Optional, Sequence, Set, Tuple, Type

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from apps.exocortex.compiler.stage1_projection import (
    DEFAULT_EXOCORTEX_AXES,
    FORBIDDEN_PUBLIC_TOPICS,
    build_exocortex_stage1_projector,
)
from apps.exocortex.compiler.stage2_weighting import weight_exocortex_beliefs
from apps.exocortex.compiler.stage3_budget import run_stage2_stage3_budget_routing
from apps.exocortex.compiler.stage4_seams import evaluate_exocortex_seams
from apps.exocortex.compiler.stage6_differential import (
    BranchMacroDelta,
    IsomorphismAlert,
    compute_macro_parallax,
    detect_cross_branch_isomorphisms,
    evaluate_exocortex_micro_parallax,
)
from apps.exocortex.storage.lancedb_adapter import LanceDBAdapter
from apps.exocortex.storage.snapshot_manager import SnapshotManager
from packages.cognitive_core.bipolar_projection import BipolarProjector
from packages.cognitive_core.pipeline_stages import (
    CognitiveLoadSignals,
    SatietyState,
    select_active_subspace,
    update_satiety_state,
)
from packages.cognitive_core.transmission import (
    ContextTransmissionProjector,
    TransmissionRenderOptions,
)
from packages.llm_runtime.gbnf import (
    compile_pydantic_to_gbnf,
    estimate_gbnf_safe_reply_tokens,
    validate_gbnf_syntax,
)
from packages.llm_runtime.prompt_guards import (
    audit_transmission_triage,
    compute_additive_token_budget,
    split_thought_and_reply,
)
from packages.memory_topology.embedding_bridge import (
    BGE_M3_DIM,
    DeterministicMockBridge,
    EmbeddingBridge,
    l2_normalize,
)
from packages.schemas.contracts import CompiledCognitiveFrame, CompilerHyperparams


# ==============================================================================
# SCHÉMAS PYDANTIC CRITIQUES VERROUILLÉS PAR GBNF (KANBAN / CLASSIF / COHÉRENCE)
# ==============================================================================

class KanbanTaskExtractionSchema(BaseModel):
    """Schéma GBNF pour l'extraction structurée Kanban sans troncature."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=3, max_length=100)
    priority: Literal["P0", "P1", "P2"]
    category: str = Field(..., min_length=2, max_length=48)
    actionable: bool
    tags: List[str] = Field(default_factory=list, max_length=3)


class NoteClassificationSchema(BaseModel):
    """Schéma GBNF pour la classification taxonomique d'une note."""

    model_config = ConfigDict(extra="forbid")

    macro_topic: str = Field(..., min_length=2, max_length=64)
    sub_topic: Optional[str] = Field(default=None, max_length=64)
    confidence: float = Field(..., ge=0.0, le=1.0)
    rationale: str = Field(..., min_length=5, max_length=160)


class CoherenceAuditFindingSchema(BaseModel):
    """Schéma GBNF pour l'audit de cohérence / détection de tensions."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["stable", "dialectic_tension", "hot_dissonance", "blind_spot"]
    summary: str = Field(..., min_length=5, max_length=180)
    affected_axes: List[str] = Field(default_factory=list, max_length=3)
    requires_user_arbitration: bool


# ==============================================================================
# PIPELINE COMPLET 7 ÉTAGES EXOCORTEX (0 MO VRAM, PUR CPU)
# ==============================================================================

def compile_exocortex_context(
    query_vec: np.ndarray,
    projector: BipolarProjector,
    active_branch: str,
    beliefs: Sequence[Dict[str, Any]],
    belief_vectors: np.ndarray,
    historical_mu_by_axis: Dict[str, float],
    now: Optional[datetime] = None,
    previous_frame: Optional[CompiledCognitiveFrame] = None,
    macro_delta: Optional[BranchMacroDelta] = None,
    candidate_branch_deltas: Optional[Dict[str, np.ndarray]] = None,
    lancedb_adapter: Optional[LanceDBAdapter] = None,
    load: Optional[CognitiveLoadSignals] = None,
    satiety: Optional[SatietyState] = None,
    exclude_topics: Optional[Sequence[str]] = None,
    domain_mask: Optional[Set[str]] = None,
    params: Optional[CompilerHyperparams] = None,
    render_options: Optional[TransmissionRenderOptions] = None,
    reply_max_tokens: int = 512,
    gbnf_schema_model: Optional[Type[BaseModel]] = None,
    db: Any = None,
    persist_seams: bool = False,
) -> Tuple[CompiledCognitiveFrame, str, Dict[str, Any]]:
    """
    Exécute de bout en bout les 7 étages du Compilateur de Contexte Topologique sur CPU :
      1. Projection bipolaire hiérarchique (`BipolarProjector`)
      2. Pondération contextuelle & filtrage confidentialité des croyances
      3. Résolution située `I_eff`, budget `K <= 3`, dépliage conditionnel & satiété
      4. Intégrale duale `J_total`, dissonance à chaud & portes / coutures
      5. Pré-assemblage et preuve
      6. Moteur différentiel (micro-parallaxe + macro-delta + isomorphisme <= 3)
      7. Projecteur de transmission (en-tête compact `<= max_chars`), budget additif & GBNF

    Retourne `(frame, rendered_header, runtime_meta)`.
    """
    now_dt = now or datetime.now(timezone.utc)
    hp = params or CompilerHyperparams()
    load_sig = load or CognitiveLoadSignals()
    sat_state = satiety or SatietyState()
    excluded_list = list(exclude_topics or ())

    # Étages 1 & 2 : pondération contextuelle avec filtrage amont `exclude_topics`
    weighted = weight_exocortex_beliefs(
        query_vec=query_vec,
        beliefs=beliefs,
        belief_vectors=belief_vectors,
        now=now_dt,
        exclude_topics=excluded_list,
        params=hp,
    )

    # Étage 3 : résolution située I_eff, dépliage conditionnel K <= 3 & modulation satiété
    regime, unfolded_axes = run_stage2_stage3_budget_routing(
        query_vec=query_vec,
        projector=projector,
        load=load_sig,
        historical_mu_by_axis=historical_mu_by_axis,
        domain_mask=domain_mask,
        params=hp,
    )
    raw_salience = {
        ax.axis_id: abs(ax.mu) + float(np.sqrt(max(0.0, ax.variance)))
        for ax in unfolded_axes
    }
    ordered_ids = select_active_subspace(
        raw_salience=raw_salience,
        satiety=sat_state,
        regime_k=regime.regime_k,
        params=hp,
    )
    by_id = {ax.axis_id: ax for ax in unfolded_axes}
    active_axes = [by_id[aid] for aid in ordered_ids if aid in by_id]

    # Étage 4 : intégrale duale & coutures
    dual_results = evaluate_exocortex_seams(
        active_axes=active_axes,
        historical_mu_by_axis=historical_mu_by_axis,
        weighted_beliefs=weighted,
        decision_stakes=load_sig.decision_stakes,
        params=hp,
        exclude_topics=excluded_list,
        source_branch=active_branch,
        db=db,
        persist_seams=persist_seams,
        now=now_dt,
    )

    # Étage 6 : micro-parallaxe & transfert par isomorphisme (plafonné <= 3)
    axis_labels = {spec.axis_id: spec.short_label for spec in DEFAULT_EXOCORTEX_AXES}
    axis_linked_nodes = {spec.axis_id: spec.linked_node for spec in DEFAULT_EXOCORTEX_AXES}
    evidence_ids = [b.belief_id for b in weighted[:8]]
    belief_topics = {
        b.belief_id: (f"{b.macro_topic}/{b.sub_topic}" if b.sub_topic else b.macro_topic)
        for b in weighted
    }

    # Trame intermédiaire minimale pour la micro-parallaxe de session
    interim_frame = CompiledCognitiveFrame.model_construct(
        schema_version="2.0.0",
        frame_id="frm_interim",
        timestamp=now_dt,
        active_branch=active_branch,
        budget_k=regime.regime_k,
        i_eff=round(float(regime.i_eff), 4),
        active_axes=active_axes,
        hot_dissonance=any(r.hot_dissonance for r in dual_results),
        is_seam=any(r.is_seam for r in dual_results),
        excluded_topics_applied=True,
        differential={},
        evidence_belief_ids=evidence_ids,
    )
    micro_res = evaluate_exocortex_micro_parallax(
        current_state=interim_frame,
        previous_state=previous_frame,
        branch_historical_axes=historical_mu_by_axis,
        axis_linked_nodes=axis_linked_nodes,
        exclude_topics=excluded_list,
        db=db,
        persist_seams=persist_seams,
        now=now_dt,
    )

    iso_alerts: List[IsomorphismAlert] = []
    if macro_delta is not None and candidate_branch_deltas:
        iso_alerts = detect_cross_branch_isomorphisms(
            source_delta=macro_delta,
            candidate_branch_deltas=candidate_branch_deltas,
            lancedb_adapter=lancedb_adapter,
            params=hp,
            exclude_topics=excluded_list,
            max_alerts=3,
            db=db,
            persist_seams=persist_seams,
            now=now_dt,
        )

    # Étage 5/7 : Projecteur de Transmission + budget additif + GBNF optionnelle
    projector_tx = ContextTransmissionProjector(axis_labels=axis_labels)
    frame = projector_tx.build_frame(
        active_branch=active_branch,
        regime=regime,
        active_axes=active_axes,
        dual_results=dual_results,
        micro_parallax=micro_res,
        macro_delta=macro_delta,
        isomorphisms=iso_alerts,
        evidence_belief_ids=evidence_ids,
        now=now_dt,
        exclude_topics=excluded_list,
        max_isomorphisms=3,
        belief_topics=belief_topics,
        axis_linked_nodes=axis_linked_nodes,
    )

    opts = render_options or TransmissionRenderOptions(exclude_topics=excluded_list)
    if excluded_list and not opts.exclude_topics:
        opts = opts.model_copy(update={"exclude_topics": excluded_list})
    rendered = projector_tx.render_header_block(frame, options=opts, axis_labels=axis_labels)

    next_satiety = update_satiety_state(
        state=sat_state,
        activated_axis_ids=[ax.axis_id for ax in frame.active_axes],
        activated_node_ids=[frame.active_branch],
        params=hp,
    )

    gbnf_grammar: Optional[str] = None
    effective_reply_tokens = int(reply_max_tokens)
    if gbnf_schema_model is not None:
        gbnf_grammar = compile_pydantic_to_gbnf(gbnf_schema_model)
        safe_floor = estimate_gbnf_safe_reply_tokens(gbnf_schema_model)
        effective_reply_tokens = max(effective_reply_tokens, safe_floor)

    total_budget = compute_additive_token_budget(
        reply_max_tokens=effective_reply_tokens,
        thinking_budget=regime.thinking_budget,
    )

    meta: Dict[str, Any] = {
        "regime": regime,
        "next_satiety": next_satiety,
        "dual_results": dual_results,
        "micro_parallax": micro_res,
        "isomorphisms": iso_alerts,
        "reply_max_tokens": effective_reply_tokens,
        "thinking_budget": int(regime.thinking_budget),
        "max_tokens_total": total_budget,
        "gbnf_grammar": gbnf_grammar,
    }
    return frame, rendered, meta


class ExocortexContextCompiler:
    """
    Façade opérationnelle pur CPU (`0 Mo VRAM`) du Compilateur de Contexte Topologique
    consommée par `socratic_engine.py`, `drive_compiler.py` et l'API FastAPI `/api/v2/compiler/*`.
    """

    def __init__(
        self,
        db: Any = None,
        embedder: Optional[EmbeddingBridge] = None,
        projector: Optional[BipolarProjector] = None,
        lancedb_adapter: Optional[LanceDBAdapter] = None,
        params: Optional[CompilerHyperparams] = None,
        seed: int = 101,
    ) -> None:
        self.db = db
        self.params = params or CompilerHyperparams()
        self.embedder: EmbeddingBridge = embedder or DeterministicMockBridge(seed=seed)
        self.projector: BipolarProjector = projector or build_exocortex_stage1_projector(
            embedder=self.embedder,
            kappa=self.params.kappa,
            seed=seed,
        )
        self.lancedb_adapter = lancedb_adapter

    def _load_public_beliefs(
        self,
        exclude_topics: Sequence[str],
        now_dt: datetime,
    ) -> Tuple[List[Dict[str, Any]], np.ndarray]:
        excluded = {t.strip() for t in exclude_topics if t and t.strip()}
        raw_rows: List[Dict[str, Any]] = []
        if self.db is not None and hasattr(self.db, "get_beliefs"):
            try:
                raw_rows = list(self.db.get_beliefs(status=None))
            except Exception:
                raw_rows = []

        beliefs: List[Dict[str, Any]] = []
        statements: List[str] = []
        for idx, row in enumerate(raw_rows):
            macro = str(row.get("semantic_topic") or "").strip()
            if not macro or macro == "A_Trier" or macro in excluded:
                continue
            sub = str(row.get("sub_topic") or "").strip() or None
            branch = f"{macro}/{sub}" if sub else macro
            if branch in excluded:
                continue
            stmt = str(row.get("statement") or "").strip()
            if not stmt:
                continue
            raw_ts = row.get("last_seen") or row.get("first_seen")
            try:
                created_dt = (
                    raw_ts
                    if isinstance(raw_ts, datetime)
                    else datetime.fromisoformat(str(raw_ts))
                )
                if created_dt.tzinfo is None:
                    created_dt = created_dt.replace(tzinfo=timezone.utc)
            except Exception:
                created_dt = now_dt
            if created_dt > now_dt:
                created_dt = now_dt
            bid = row.get("id")
            beliefs.append(
                {
                    "belief_id": f"b_{bid}" if bid is not None else f"b_idx_{idx}",
                    "macro_topic": macro,
                    "sub_topic": sub,
                    "created_at": created_dt,
                    "frequency": max(1, int(row.get("mentions") or row.get("frequency") or 1)),
                    "statement": stmt,
                    "stance": str(row.get("stance") or "pour"),
                    "status": str(row.get("status") or "active"),
                    "first_seen": str(row.get("first_seen") or "")[:10],
                }
            )
            statements.append(stmt)

        if not statements:
            return [], np.zeros((0, BGE_M3_DIM), dtype=np.float32)

        vecs = self.embedder.embed_batch(statements)
        return beliefs, vecs

    def compile_text(
        self,
        query_text: str,
        active_branch: Optional[str] = None,
        snapshot_manager: Optional[SnapshotManager] = None,
        previous_frame: Optional[CompiledCognitiveFrame] = None,
        exclude_topics: Optional[Sequence[str]] = None,
        load: Optional[CognitiveLoadSignals] = None,
        satiety: Optional[SatietyState] = None,
        now: Optional[datetime] = None,
        persist_seams: bool = False,
        render_options: Optional[TransmissionRenderOptions] = None,
    ) -> Tuple[CompiledCognitiveFrame, str, Dict[str, Any]]:
        """Compile un texte utilisateur sur les 7 étages CPU (`0 Mo VRAM`) avec repli sans snapshot."""
        now_dt = now or datetime.now(timezone.utc)
        if now_dt.tzinfo is None:
            now_dt = now_dt.replace(tzinfo=timezone.utc)

        excluded_list = list(exclude_topics or ())
        excluded_set = {t.strip() for t in excluded_list if t and t.strip()}
        q_vec = self.embedder.embed_one(query_text or "contexte cognitif")
        beliefs, belief_vecs = self._load_public_beliefs(excluded_list, now_dt)

        # Résolution de la branche active (hors catégories privées)
        resolved_branch = (active_branch or "").strip()
        if resolved_branch:
            macro = resolved_branch.split("/", 1)[0].strip()
            if macro in excluded_set or resolved_branch in excluded_set:
                resolved_branch = ""
        if not resolved_branch and beliefs:
            # Choisir la branche de la croyance publique la plus proche de la requête
            sims = belief_vecs @ q_vec
            best_idx = int(np.argmax(sims))
            b0 = beliefs[best_idx]
            resolved_branch = f"{b0['macro_topic']}/{b0['sub_topic']}" if b0["sub_topic"] else b0["macro_topic"]
        if not resolved_branch:
            resolved_branch = "general"

        # Extraction optionnelle de la macro-parallaxe t1 -> t2 (repli propre si < 2 snapshots)
        macro_delta: Optional[BranchMacroDelta] = None
        candidate_deltas: Dict[str, np.ndarray] = {}
        macro_report = None
        historical_mu_by_axis: Dict[str, float] = {}

        if snapshot_manager is not None:
            try:
                snaps = snapshot_manager.list_snapshots(limit=52)
                if len(snaps) >= 2:
                    latest_id = snaps[0].snapshot_id
                    ref_id = snapshot_manager.select_reference_snapshot(latest_id, lookback_days=30)
                    if ref_id is not None:
                        macro_report = compute_macro_parallax(
                            snapshot_manager=snapshot_manager,
                            snapshot_t1_id=ref_id,
                            snapshot_t2_id=latest_id,
                            min_drift_norm=0.15,
                            exclude_topics=excluded_list,
                        )
                        if resolved_branch in macro_report.all_branch_deltas:
                            macro_delta = macro_report.all_branch_deltas[resolved_branch]
                        elif macro_report.drifted_branches:
                            macro_delta = macro_report.drifted_branches[0]
                            resolved_branch = macro_delta.node_path
                        for bpath, d_obj in macro_report.all_branch_deltas.items():
                            if d_obj.delta_vector is not None:
                                candidate_deltas[bpath] = np.asarray(d_obj.delta_vector, dtype=np.float32)
                        ref_tree = snapshot_manager.get_snapshot_tree(ref_id, exclude_topics=excluded_list)
                        ref_node = ref_tree.get(resolved_branch)
                        if ref_node is not None:
                            historical_mu_by_axis = {
                                aid: float(vals.get("mu", 0.0))
                                for aid, vals in ref_node.polarity_map.items()
                            }
            except Exception:
                macro_delta = None
                candidate_deltas = {}

        # Repli CPU sur les croyances projetées si aucun historique snapshot n'est présent
        if not historical_mu_by_axis and belief_vecs.shape[0] > 0:
            proj_mat = self.projector.project_batch(belief_vecs)
            for idx, spec in enumerate(self.projector.axes):
                historical_mu_by_axis[spec.axis_id] = round(float(np.mean(proj_mat[:, idx])), 6)

        frame, rendered, meta = compile_exocortex_context(
            query_vec=q_vec,
            projector=self.projector,
            active_branch=resolved_branch,
            beliefs=beliefs,
            belief_vectors=belief_vecs,
            historical_mu_by_axis=historical_mu_by_axis,
            now=now_dt,
            previous_frame=previous_frame,
            macro_delta=macro_delta,
            candidate_branch_deltas=candidate_deltas,
            lancedb_adapter=self.lancedb_adapter,
            load=load or CognitiveLoadSignals(query_ambiguity=0.55, decision_stakes=0.70),
            satiety=satiety,
            exclude_topics=excluded_list,
            params=self.params,
            render_options=render_options,
            db=self.db,
            persist_seams=persist_seams,
        )
        meta["macro_report"] = macro_report
        meta["beliefs_used"] = beliefs
        return frame, rendered, meta


# ==============================================================================
# BATTERIE D'AUDIT SPRINT 3 (100 PAYLOADS TRIAGE, GBNF, UNCLOSED_THOUGHT, 200 REQ < 50 MS)
# ==============================================================================

def evaluate_sprint3_transmission_and_latency(
    seeds: Sequence[int] = (101, 102, 103, 104, 105),
    n_payloads: int = 100,
    n_latency_requests: int = 200,
) -> Dict[str, Any]:
    """
    Exécute la batterie mécanique complète S3_T04 (0 Mo VRAM, pur CPU) :
      1. 100 payloads variés (max_chars de 260 à 2400, guillemets injectés dans les labels,
         > 3 isomorphismes, catégories privées dans `exclude_topics`, dissonance à chaud) :
         vérifie `TRUNCATED_SENTENCE = 0`, `QUOTE_LEAK = 0`, `PRIVACY_LEAK = 0`, `ISO_CAP_EXCEEDED = 0`.
      2. Détection `UNCLOSED_THOUGHT` sur 20 sorties malformées (10 Gemma + 10 Qwen) et
         20 sorties propres : exige 100 % de détection et 0 faux positif.
      3. Validation syntaxique GBNF + budget additif sur 3 schémas critiques (Kanban,
         Classification, Audit de cohérence).
      4. Benchmark latence bout-en-bout 7 étages sur 200 requêtes CPU (`p95 < 50 ms`).
    """
    now = datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc)
    excluded = sorted(FORBIDDEN_PUBLIC_TOPICS)
    projector = build_exocortex_stage1_projector(kappa=3.0, seed=seeds[0])

    # 1. Validation GBNF sur les 3 schémas critiques + budget additif
    gbnf_errors: Dict[str, List[str]] = {}
    gbnf_floors: Dict[str, int] = {}
    for cls in (KanbanTaskExtractionSchema, NoteClassificationSchema, CoherenceAuditFindingSchema):
        grammar = compile_pydantic_to_gbnf(cls)
        gbnf_errors[cls.__name__] = validate_gbnf_syntax(grammar)
        gbnf_floors[cls.__name__] = estimate_gbnf_safe_reply_tokens(cls)
    gbnf_valid = all(len(errs) == 0 for errs in gbnf_errors.values())
    budget_k1_exact = compute_additive_token_budget(512, 0) == 512
    budget_k3_exact = compute_additive_token_budget(512, 300) == 812

    # 2. Batterie 20 sorties pensées non fermées + 20 sorties valides
    unclosed_detected = 0
    unclosed_total = 20
    clean_false_positives = 0
    for i in range(10):
        _, rep_g, fl_g = split_thought_and_reply(f"<|channel>thought réflexion interrompue {i}")
        if "UNCLOSED_THOUGHT" in fl_g and rep_g == "":
            unclosed_detected += 1
        _, rep_q, fl_q = split_thought_and_reply(f"<think>analyse incomplète {i}")
        if "UNCLOSED_THOUGHT" in fl_q and rep_q == "":
            unclosed_detected += 1

        th_ok1, rep_ok1, fl_ok1 = split_thought_and_reply(
            f"<|channel>thought raisonnement {i}<channel|>Réponse finale {i}."
        )
        if fl_ok1 or not th_ok1 or rep_ok1 != f"Réponse finale {i}.":
            clean_false_positives += 1
        th_ok2, rep_ok2, fl_ok2 = split_thought_and_reply(
            f"<think>raisonnement {i}</think>Réponse finale {i}."
        )
        if fl_ok2 or not th_ok2 or rep_ok2 != f"Réponse finale {i}.":
            clean_false_positives += 1
    unclosed_detection_rate = unclosed_detected / unclosed_total

    # 3. Batterie 100 payloads variés (triage mécanique + cardinalité + confidentialité)
    rng = np.random.default_rng(seeds[0] + 900)
    base_dir = l2_normalize(rng.normal(size=BGE_M3_DIM).astype(np.float32))
    noisy_labels = {
        spec.axis_id: f'"{spec.short_label}" `test`'
        for spec in DEFAULT_EXOCORTEX_AXES
    }
    tx = ContextTransmissionProjector(axis_labels=noisy_labels)

    truncated_count = 0
    quote_leak_count = 0
    privacy_leak_count = 0
    iso_cap_violations = 0
    max_chars_violations = 0

    beliefs = [
        {
            "belief_id": f"b_{i:02d}",
            "macro_topic": "IA_et_LLM_Local" if i % 4 != 0 else "Sante_et_Pharmacologie",
            "sub_topic": "Compilateur" if i % 4 != 0 else "Sommeil",
            "created_at": now - timedelta(days=i * 3),
            "frequency": 2 + (i % 5),
            "statement": f"croyance architecture déterministe {i}",
        }
        for i in range(16)
    ]
    belief_vecs = np.vstack(
        [l2_normalize(rng.normal(size=BGE_M3_DIM).astype(np.float32)) for _ in beliefs]
    )
    hist_mu = {spec.axis_id: 0.65 if idx % 2 == 0 else -0.60 for idx, spec in enumerate(DEFAULT_EXOCORTEX_AXES)}
    cand_deltas = {
        "Gaming_et_GameDesign/Simulation": 0.90 * base_dir,
        "Philo_et_Epistemologie/Methode": 0.88 * base_dir,
        "Design_et_UX/Systemes": 0.86 * base_dir,
        "Operations_et_Infra/CI": 0.85 * base_dir,
        "Sante_et_Pharmacologie/Sommeil": 0.95 * base_dir,  # privé -> doit être filtré
    }
    macro_d = BranchMacroDelta.model_construct(
        node_path="IA_et_LLM_Local/Compilateur",
        node_level=2,
        snapshot_t1="snap_t1",
        snapshot_t2="snap_t2",
        branch_drift_norm=0.90,
        cosine_stability=0.55,
        primary_shifted_axis="meta_controle_emergence",
        axis_polarity_deltas={"meta_controle_emergence": 0.80},
        axis_variance_deltas={"meta_controle_emergence": 0.02},
        belief_count_delta=2,
        delta_vector=(0.90 * base_dir).tolist(),
    )

    prev_frame: Optional[CompiledCognitiveFrame] = None
    sat = SatietyState()
    for i in range(n_payloads):
        q_vec = l2_normalize(rng.normal(size=BGE_M3_DIM).astype(np.float32))
        max_c = [260, 420, 700, 1200, 2400][i % 5]
        load = CognitiveLoadSignals(
            concurrent_projects=(i % 4),
            context_switches_per_hour=float(i % 5),
            query_ambiguity=round(0.15 * (i % 6), 2),
            decision_stakes=round(0.2 * (i % 5), 2),
        )
        frame, _, meta = compile_exocortex_context(
            query_vec=q_vec,
            projector=projector,
            active_branch="IA_et_LLM_Local/Compilateur",
            beliefs=beliefs,
            belief_vectors=belief_vecs,
            historical_mu_by_axis=hist_mu,
            now=now + timedelta(minutes=i),
            previous_frame=prev_frame,
            macro_delta=macro_d,
            candidate_branch_deltas=cand_deltas,
            load=load,
            satiety=sat,
            exclude_topics=excluded,
            render_options=TransmissionRenderOptions(max_chars=max_c, exclude_topics=excluded),
        )
        # Rendre aussi via `tx` (labels volontairement pollués de guillemets) pour éprouver QUOTE_LEAK = 0
        rendered = tx.render_header_block(
            frame,
            options=TransmissionRenderOptions(max_chars=max_c, exclude_topics=excluded),
            axis_labels=noisy_labels,
        )
        prev_frame = frame
        sat = meta["next_satiety"]

        # Aller-retour JSON strict §5.1
        CompiledCognitiveFrame.model_validate_json(frame.model_dump_json())

        if len(rendered) > max_c:
            max_chars_violations += 1
        flags = audit_transmission_triage(rendered)
        if "TRUNCATED_SENTENCE" in flags:
            truncated_count += 1
        if "QUOTE_LEAK" in flags:
            quote_leak_count += 1
        if any(priv in rendered for priv in excluded) or any(priv in frame.model_dump_json() for priv in excluded):
            privacy_leak_count += 1
        if len(frame.differential.get("isomorphisms") or []) > 3:
            iso_cap_violations += 1

    # 4. Benchmark latence bout-en-bout 7 étages sur 200 requêtes CPU (0 Mo VRAM)
    latencies_ms: List[float] = []
    bench_sat = SatietyState()
    bench_prev: Optional[CompiledCognitiveFrame] = None
    adapter = LanceDBAdapter(
        records=[
            {
                "id": "ev_bench_1",
                "title": "Bench",
                "semantic_topic": "Gaming_et_GameDesign",
                "sub_topic": "Simulation",
                "vector": base_dir.tolist(),
            },
            {
                "id": "ev_bench_2",
                "title": "Bench 2",
                "semantic_topic": "Philo_et_Epistemologie",
                "sub_topic": "Methode",
                "vector": base_dir.tolist(),
            },
        ]
    )
    q_bank = [l2_normalize(rng.normal(size=BGE_M3_DIM).astype(np.float32)) for _ in range(n_latency_requests)]
    for idx in range(n_latency_requests):
        t0 = time.perf_counter()
        fr, _, mt = compile_exocortex_context(
            query_vec=q_bank[idx],
            projector=projector,
            active_branch="IA_et_LLM_Local/Compilateur",
            beliefs=beliefs,
            belief_vectors=belief_vecs,
            historical_mu_by_axis=hist_mu,
            now=now + timedelta(seconds=idx),
            previous_frame=bench_prev,
            macro_delta=macro_d,
            candidate_branch_deltas=cand_deltas,
            lancedb_adapter=adapter,
            load=CognitiveLoadSignals(concurrent_projects=2, query_ambiguity=0.5, decision_stakes=0.7),
            satiety=bench_sat,
            exclude_topics=excluded,
            gbnf_schema_model=CoherenceAuditFindingSchema if idx % 5 == 0 else None,
        )
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)
        bench_prev = fr
        bench_sat = mt["next_satiety"]

    p50_ms = float(np.percentile(latencies_ms, 50))
    p95_ms = float(np.percentile(latencies_ms, 95))

    passed = bool(
        gbnf_valid
        and budget_k1_exact
        and budget_k3_exact
        and unclosed_detection_rate == 1.0
        and clean_false_positives == 0
        and truncated_count == 0
        and quote_leak_count == 0
        and privacy_leak_count == 0
        and iso_cap_violations == 0
        and max_chars_violations == 0
        and p95_ms < 50.0
    )

    return {
        "n_payloads": n_payloads,
        "truncated_sentence_count": truncated_count,
        "quote_leak_count": quote_leak_count,
        "privacy_leak_count": privacy_leak_count,
        "iso_cap_violations": iso_cap_violations,
        "max_chars_violations": max_chars_violations,
        "unclosed_thought_detection_rate": round(unclosed_detection_rate, 4),
        "unclosed_false_positives": clean_false_positives,
        "gbnf_valid": gbnf_valid,
        "gbnf_errors": gbnf_errors,
        "gbnf_safe_reply_floors": gbnf_floors,
        "additive_budget_k1_ok": budget_k1_exact,
        "additive_budget_k3_ok": budget_k3_exact,
        "latency_7_stages_n": n_latency_requests,
        "latency_7_stages_p50_ms": round(p50_ms, 3),
        "latency_7_stages_p95_ms": round(p95_ms, 3),
        "passed": passed,
    }
