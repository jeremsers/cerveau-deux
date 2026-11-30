"""
Instanciation Exocortex des Étages 4 & 5 — Intégrale duale, détection des dissonances
à chaud & coutures, persistance optionnelle non bloquante dans `seams_log`, pipeline
complet Étages 1–5 et banc de calibration OFAT / Grille 2D à marges cosinus réalistes.

Invariants :
- 0 Mo VRAM (100 % CPU).
- Filtrage `exclude_topics` (`DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS`) appliqué sur
  les `triggering_belief_ids` avant toute sortie externe.
- Journalisation `seams_log` strictement optionnelle et non bloquante (jamais d'échec sur
  une connexion lecture seule).
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import numpy as np

from apps.exocortex.compiler.stage1_projection import build_exocortex_stage1_projector
from apps.exocortex.compiler.stage2_weighting import (
    WeightedBelief,
    simulate_satiety_rotation,
    weight_exocortex_beliefs,
)
from apps.exocortex.compiler.stage3_budget import (
    evaluate_sonde_2_budget_k3,
    run_stage2_stage3_budget_routing,
)
from packages.cognitive_core.bipolar_projection import BipolarProjector
from packages.cognitive_core.pipeline_stages import (
    CognitiveLoadSignals,
    DualIntegralResult,
    SatietyState,
    evaluate_dual_integral_and_gate,
    select_active_subspace,
    update_satiety_state,
)
from packages.memory_topology.embedding_bridge import BGE_M3_DIM, l2_normalize
from packages.memory_topology.sqlite_graph import insert_seam_event_conn
from packages.schemas.contracts import (
    AxisProjectionState,
    CompiledCognitiveFrame,
    CompilerHyperparams,
    SeamEventRecord,
)


def _filter_belief_ids_by_privacy(
    beliefs: Sequence[WeightedBelief],
    exclude_topics: Optional[Sequence[str]],
) -> List[str]:
    excluded: Set[str] = {t.strip() for t in (exclude_topics or ()) if t and t.strip()}
    out: List[str] = []
    for b in beliefs:
        macro = b.macro_topic.strip()
        branch = f"{macro}/{b.sub_topic}" if b.sub_topic else macro
        if macro in excluded or branch in excluded:
            continue
        out.append(b.belief_id)
    return out


def evaluate_exocortex_seams(
    active_axes: Sequence[AxisProjectionState],
    historical_mu_by_axis: Dict[str, float],
    weighted_beliefs: Sequence[WeightedBelief],
    decision_stakes: float = 0.5,
    params: Optional[CompilerHyperparams] = None,
    lambda_eff: float = 0.5,
    base_theta: float = 0.0,
    exclude_topics: Optional[Sequence[str]] = None,
    source_branch: str = "global",
    db: Any = None,
    persist_seams: bool = False,
    now: Optional[datetime] = None,
) -> List[DualIntegralResult]:
    """
    Évalue les Étages 4 & 5 sur chaque axe actif (`K <= 3`), filtre les `triggering_belief_ids`
    contre `exclude_topics`, et journalise optionnellement les coutures/dissonances dans `seams_log`
    sans jamais bloquer un appel lecture-seule.
    """
    hp = params or CompilerHyperparams()
    safe_belief_ids = _filter_belief_ids_by_privacy(weighted_beliefs, exclude_topics)
    anchor_strength = (
        float(np.clip(max(b.frequency_norm for b in weighted_beliefs), 0.0, 1.0))
        if weighted_beliefs
        else 0.6
    )

    results: List[DualIntegralResult] = []
    now_dt = now or datetime.now(timezone.utc)

    for ax in active_axes:
        j_global = float(historical_mu_by_axis.get(ax.axis_id, 0.0))
        res = evaluate_dual_integral_and_gate(
            axis_id=ax.axis_id,
            j_global=j_global,
            j_active=ax.mu,
            internal_variance=ax.variance,
            belief_anchor_strength=anchor_strength,
            decision_stakes=decision_stakes,
            params=hp,
            lambda_eff=lambda_eff,
            base_theta=base_theta,
            triggering_belief_ids=safe_belief_ids[:5],
        )
        results.append(res)

        if persist_seams and db is not None and (res.hot_dissonance or res.is_seam):
            if getattr(db, "read_only", False):
                continue
            seam_type = "hot_dissonance" if res.hot_dissonance else "micro_parallax"
            seam_id = f"seam_{ax.axis_id}_{now_dt.strftime('%Y%m%d%H%M%S')}"
            record = SeamEventRecord(
                seam_id=seam_id,
                detected_at=now_dt,
                seam_type=seam_type,
                source_branch=source_branch,
                axis_id=ax.axis_id,
                delta_theta=res.delta_theta,
                evidence_ids=res.triggering_belief_ids,
                status="open",
                excluded_topics_applied=bool(exclude_topics),
            )
            try:
                if hasattr(db, "insert_seam_event"):
                    db.insert_seam_event(record)
                elif hasattr(db, "connect"):
                    with db.connect() as conn:
                        insert_seam_event_conn(conn, record)
                elif hasattr(db, "get_connection"):
                    with db.get_connection() as conn:
                        insert_seam_event_conn(conn, record)
            except Exception:
                # Non bloquant par invariant (ex. connexion lecture seule ou verrou)
                pass

    return results


def run_stages_1_to_5_pipeline(
    query_vec: np.ndarray,
    projector: BipolarProjector,
    active_branch: str,
    beliefs: Sequence[Dict[str, Any]],
    belief_vectors: np.ndarray,
    historical_mu_by_axis: Dict[str, float],
    now: datetime,
    load: Optional[CognitiveLoadSignals] = None,
    satiety: Optional[SatietyState] = None,
    exclude_topics: Optional[Sequence[str]] = None,
    domain_mask: Optional[Set[str]] = None,
    params: Optional[CompilerHyperparams] = None,
    db: Any = None,
    persist_seams: bool = False,
) -> Tuple[CompiledCognitiveFrame, List[DualIntegralResult], SatietyState]:
    """
    Chaîne complète Étages 1 à 5 pur CPU (`0 Mo VRAM`) produisant un `CompiledCognitiveFrame`
    prêt à être consommé par l'Étage 6 (Moteur Différentiel) et l'Étage 7 (Transmission).
    """
    hp = params or CompilerHyperparams()
    load_sig = load or CognitiveLoadSignals()
    sat_state = satiety or SatietyState()

    # Étages 1, 2 (pondération croyances), 3 (résolution I_eff + dépliage K <= 3 + satiété)
    weighted = weight_exocortex_beliefs(
        query_vec=query_vec,
        beliefs=beliefs,
        belief_vectors=belief_vectors,
        now=now,
        exclude_topics=exclude_topics,
        params=hp,
    )
    regime, unfolded_axes = run_stage2_stage3_budget_routing(
        query_vec=query_vec,
        projector=projector,
        load=load_sig,
        historical_mu_by_axis=historical_mu_by_axis,
        domain_mask=domain_mask,
        params=hp,
    )

    # Modulation finale de l'ordre d'exposition par satiété (toujours <= regime_k <= 3)
    raw_salience = {ax.axis_id: abs(ax.mu) + float(np.sqrt(max(0.0, ax.variance))) for ax in unfolded_axes}
    ordered_ids = select_active_subspace(
        raw_salience=raw_salience,
        satiety=sat_state,
        regime_k=regime.regime_k,
        params=hp,
    )
    by_id = {ax.axis_id: ax for ax in unfolded_axes}
    active_axes = [by_id[aid] for aid in ordered_ids if aid in by_id]

    # Étages 4 & 5 : intégrale duale, dissonance à chaud et porte de décision / coutures
    dual_results = evaluate_exocortex_seams(
        active_axes=active_axes,
        historical_mu_by_axis=historical_mu_by_axis,
        weighted_beliefs=weighted,
        decision_stakes=load_sig.decision_stakes,
        params=hp,
        exclude_topics=exclude_topics,
        source_branch=active_branch,
        db=db,
        persist_seams=persist_seams,
        now=now,
    )

    dual_by_id = {d.axis_id: d for d in dual_results}
    enriched_axes = [
        AxisProjectionState(
            axis_id=ax.axis_id,
            level=ax.level,
            mu=ax.mu,
            variance=ax.variance,
            delta_theta=dual_by_id[ax.axis_id].delta_theta if ax.axis_id in dual_by_id else ax.delta_theta,
            unfolded=ax.unfolded,
            children=ax.children,
        )
        for ax in active_axes
    ]

    next_satiety = update_satiety_state(
        state=sat_state,
        activated_axis_ids=[ax.axis_id for ax in enriched_axes],
        activated_node_ids=[active_branch],
        params=hp,
    )

    frame = CompiledCognitiveFrame(
        frame_id=f"frm_{now.strftime('%Y%m%d_%H%M%S')}",
        timestamp=now,
        active_branch=active_branch,
        budget_k=regime.regime_k,
        i_eff=regime.i_eff,
        active_axes=enriched_axes,
        hot_dissonance=any(d.hot_dissonance for d in dual_results),
        is_seam=any(d.is_seam for d in dual_results),
        excluded_topics_applied=True,
        differential={},
        evidence_belief_ids=[b.belief_id for b in weighted[:5]],
    )
    return frame, dual_results, next_satiety


# ==============================================================================
# BANC DE CALIBRATION OFAT & GRILLE 2D À MARGES COSINUS RÉALISTES (SPRINT 2)
# ==============================================================================

def _make_realistic_margin_bench(seed: int) -> List[Dict[str, Any]]:
    """
    Construit 60 cas géométriques à marges cosinus réalistes `cos(x, e+) - cos(x, e-) in [0.02, 0.34]` :
    - 20 cas franchement positifs (diff in [0.18, 0.34], attendu : hors couture, signe +1)
    - 20 cas franchement négatifs (diff in [-0.34, -0.18], attendu : hors couture, signe -1)
    - 20 cas de couture ambigus (diff in [-0.06, +0.06], attendu : dans la zone de couture `is_seam=True`)
    Évite toute saturation artificielle afin que le balayage OFAT sur `kappa` et la grille 2D
    `kappa × seam_margin_threshold` révèlent un véritable plateau de Pareto.
    """
    rng = np.random.default_rng(seed)
    cases: List[Dict[str, Any]] = []
    for _ in range(20):
        cases.append({"raw_diff": float(rng.uniform(0.18, 0.34)), "expected_seam": False, "expected_sign": 1})
    for _ in range(20):
        cases.append({"raw_diff": float(rng.uniform(-0.34, -0.18)), "expected_seam": False, "expected_sign": -1})
    for _ in range(20):
        cases.append({"raw_diff": float(rng.uniform(-0.06, 0.06)), "expected_seam": True, "expected_sign": 0})
    return cases


def _score_kappa_seam_point(
    kappa: float,
    seam_margin: float,
    cases: Sequence[Dict[str, Any]],
) -> Dict[str, float]:
    """
    Évalue un couple `(kappa, seam_margin_threshold)` sur le banc à marges réalistes :
    - `seam_f1` : F1 de détection des vraies coutures vs signaux tranchés
    - `clip_rate` : taux de saturation dure à ±1.0 (pénalise un kappa excessif)
    - `pareto_score` : compromis F1 - 0.25 * clip_rate
    """
    tp = fp = fn = clipped = 0
    for c in cases:
        s = float(np.clip(kappa * c["raw_diff"], -1.0, 1.0))
        if abs(s) >= 0.999:
            clipped += 1
        pred_seam = abs(s) <= seam_margin
        if pred_seam and c["expected_seam"]:
            tp += 1
        elif pred_seam and not c["expected_seam"]:
            fp += 1
        elif not pred_seam and c["expected_seam"]:
            fn += 1

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    clip_rate = clipped / max(1, len(cases))
    pareto = max(0.0, f1 - 0.25 * clip_rate)
    return {
        "seam_f1": round(f1, 4),
        "clip_rate": round(clip_rate, 4),
        "pareto_score": round(pareto, 4),
    }


def run_sprint2_calibration_and_latency(
    seeds: Sequence[int] = (101, 202, 303, 404, 505),
) -> Dict[str, Any]:
    """
    Exécute la campagne CPU complète du Sprint 2 (`0 Mo VRAM`) :
      1. Rappel de détection `hot_dissonance` sur 20 oppositions franches (cible >= 90 %).
      2. Benchmark latence CPU Étages 1–5 sur 200 compilations enchaînées (cible p95 < 35 ms).
      3. OFAT sur les 6 hyperparamètres du Sprint 2 (`kappa`, `unfold_variance_threshold`,
         `seam_margin_threshold`, `satiety_impulse`, `satiety_decay`, `hot_dissonance_delta`).
      4. Grille 2D critique `kappa × seam_margin_threshold` à marges cosinus réalistes.
    """
    # 1. Rappel dissonance à chaud sur 20 oppositions franches
    dissonance_cases = [
        (0.75, -0.65),
        (-0.80, 0.55),
        (0.60, -0.40),
        (-0.50, 0.45),
        (0.90, -0.20),
    ] * 4
    default_hp = CompilerHyperparams()
    detected_hot = 0
    for jg, ja in dissonance_cases:
        res = evaluate_dual_integral_and_gate(
            axis_id="meta_controle_emergence",
            j_global=jg,
            j_active=ja,
            internal_variance=0.10,
            belief_anchor_strength=0.80,
            decision_stakes=0.50,
            params=default_hp,
        )
        if res.hot_dissonance and res.seam_qualification == "hot_dissonance":
            detected_hot += 1
    hot_dissonance_recall = detected_hot / len(dissonance_cases)

    # 2. Benchmark latence CPU Étages 1–5 sur 200 compilations
    projector = build_exocortex_stage1_projector(kappa=3.0, seed=seeds[0])
    rng = np.random.default_rng(seeds[0])
    now = datetime(2026, 11, 30, 6, 0, tzinfo=timezone.utc)
    beliefs = [
        {
            "id": f"b_{i}",
            "statement": f"Axiome technique {i}",
            "semantic_topic": "IA_et_LLM_Local",
            "sub_topic": "RAG_et_VectorDB",
            "last_seen": now,
            "evidence_count": (i % 5) + 1,
        }
        for i in range(25)
    ]
    belief_vecs = l2_normalize(rng.standard_normal((25, BGE_M3_DIM)).astype(np.float32))
    queries = l2_normalize(rng.standard_normal((200, BGE_M3_DIM)).astype(np.float32))
    hist_mu = {
        "meta_controle_emergence": -0.55,
        "meta_sobriete_complexite": -0.40,
        "meta_cristallisation_exploration": 0.30,
    }
    sat = SatietyState()
    latencies_ms: List[float] = []
    # Warm-up
    _, _, _ = run_stages_1_to_5_pipeline(
        queries[0], projector, "IA_et_LLM_Local/RAG_et_VectorDB", beliefs, belief_vecs, hist_mu, now, satiety=sat
    )
    for i in range(200):
        t0 = time.perf_counter()
        _, _, sat = run_stages_1_to_5_pipeline(
            queries[i], projector, "IA_et_LLM_Local/RAG_et_VectorDB", beliefs, belief_vecs, hist_mu, now, satiety=sat
        )
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)

    p50_ms = round(float(np.percentile(latencies_ms, 50)), 3)
    p95_ms = round(float(np.percentile(latencies_ms, 95)), 3)

    # 3. OFAT sur les 6 hyperparamètres Sprint 2 (banc à marges réalistes, moyenné sur 5 graines CRN)
    all_bench = [c for s in seeds for c in _make_realistic_margin_bench(s)]

    ofat: Dict[str, List[Dict[str, Any]]] = {}
    ofat["kappa"] = [
        {"value": round(k, 2), **_score_kappa_seam_point(k, 0.25, all_bench)}
        for k in [1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 5.5, 6.0]
    ]
    ofat["seam_margin_threshold"] = [
        {"value": round(sm, 2), **_score_kappa_seam_point(3.0, sm, all_bench)}
        for sm in [0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35]
    ]
    ofat["unfold_variance_threshold"] = [
        {
            "value": round(uv, 2),
            "passed": evaluate_sonde_2_budget_k3(CompilerHyperparams(unfold_variance_threshold=uv), seed=seeds[0])["passed"],
            "var_reduction": evaluate_sonde_2_budget_k3(CompilerHyperparams(unfold_variance_threshold=uv), seed=seeds[0])["mean_variance_reduction"],
        }
        for uv in [0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45]
    ]
    ofat["satiety_impulse"] = [
        {
            "value": round(si, 2),
            "first_emergence_turn": simulate_satiety_rotation(
                {"a": 0.85, "b": 0.65, "c": 0.50}, turns=10, regime_k=1, params=CompilerHyperparams(satiety_impulse=si)
            )["first_emergence_turn"],
        }
        for si in [0.10, 0.20, 0.30, 0.40, 0.50, 0.60]
    ]
    ofat["satiety_decay"] = [
        {
            "value": round(sd, 2),
            "first_emergence_turn": simulate_satiety_rotation(
                {"a": 0.85, "b": 0.65, "c": 0.50}, turns=10, regime_k=1, params=CompilerHyperparams(satiety_decay=sd)
            )["first_emergence_turn"],
        }
        for sd in [0.50, 0.60, 0.70, 0.80, 0.85, 0.90, 0.95]
    ]
    ofat["hot_dissonance_delta"] = [
        {
            "value": round(hd, 2),
            "recall": round(
                sum(
                    1
                    for jg, ja in dissonance_cases
                    if evaluate_dual_integral_and_gate(
                        "ax", jg, ja, 0.1, 0.8, 0.5, params=CompilerHyperparams(hot_dissonance_delta=hd)
                    ).hot_dissonance
                )
                / len(dissonance_cases),
                4,
            ),
        }
        for hd in [0.20, 0.25, 0.30, 0.35, 0.45, 0.55, 0.65]
    ]

    # 4. Grille 2D critique : kappa × seam_margin_threshold
    grid_kappas = [1.5, 2.0, 2.5, 3.0, 3.5, 4.5, 5.5]
    grid_seams = [0.10, 0.15, 0.20, 0.25, 0.30, 0.35]
    grid_2d: List[Dict[str, Any]] = []
    for k in grid_kappas:
        for sm in grid_seams:
            metrics = _score_kappa_seam_point(k, sm, all_bench)
            grid_2d.append({"kappa": k, "seam_margin_threshold": sm, **metrics})

    # Sélection du point optimal (meilleur score de Pareto, puis proximité nominale)
    best_2d = max(
        grid_2d,
        key=lambda row: (row["pareto_score"], row["seam_f1"], -abs(row["kappa"] - 3.0)),
    )
    kappa_scores = [row["pareto_score"] for row in ofat["kappa"]]
    kappa_non_flat = (max(kappa_scores) - min(kappa_scores)) > 0.05

    return {
        "hot_dissonance_recall": round(hot_dissonance_recall, 4),
        "latency_p50_ms": p50_ms,
        "latency_p95_ms": p95_ms,
        "ofat": ofat,
        "ofat_kappa_non_flat": kappa_non_flat,
        "grid_2d_kappa_seam": grid_2d,
        "best_2d_point": best_2d,
    }
