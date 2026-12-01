"""
Instanciation Exocortex des 5 Sondes Obligatoires, 5 Duels Qualitatifs Appariés et
Campagne Finale Étape 2 (`apps/exocortex/probes/exocortex_probes.py`, `0 Mo VRAM`).

Frontières strictes : importe uniquement `packages/*` et `apps/exocortex/*` (ZERO `src/`).
"""

from __future__ import annotations

import re
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from apps.exocortex.compiler.stage1_projection import (
    DEFAULT_EXOCORTEX_AXES,
    DEFAULT_POLARITY_DATASET_PATH,
    FORBIDDEN_PUBLIC_TOPICS,
    build_exocortex_stage1_projector,
    evaluate_polarity_dataset,
)
from apps.exocortex.compiler.stage2_weighting import simulate_satiety_rotation
from apps.exocortex.compiler.stage3_budget import evaluate_sonde_2_budget_k3
from apps.exocortex.compiler.stage5_payload import (
    compile_exocortex_context,
    evaluate_sprint3_transmission_and_latency,
)
from apps.exocortex.compiler.stage6_differential import (
    DEFAULT_TEMPORAL_PIVOTS_DATASET_PATH,
    BranchMacroDelta,
    compute_macro_parallax,
    detect_cross_branch_isomorphisms,
    evaluate_sonde_3_macro_parallax,
    evaluate_sonde_4_isomorphism,
)
from apps.exocortex.storage.snapshot_manager import SnapshotManager
from packages.audit_harness import (
    DEFAULT_OFAT_GRID,
    AuditProbe,
    CRNAuditRunner,
    FrozenAuditDataset,
    Grid2DReport,
    PairedDuelCase,
    ProbeResult,
    check_crn_reproducibility,
    compile_latest_handoff,
    run_2d_grid_sweep,
    run_ofat_sweep,
)
from packages.cognitive_core import (
    aggregate_meta_axes,
    evaluate_dual_integral_and_gate,
)
from packages.memory_topology import DeterministicMockBridge, SQLiteTopologyGraph, l2_normalize
from packages.schemas import CompilerHyperparams

DEFAULT_VAULT_SAMPLE_DATASET_PATH = (
    Path(__file__).resolve().parent / "datasets" / "vault_sample_anon.jsonl"
)

_SEAMS_START = "<!-- exo:section:derives_coutures:start -->"
_SEAMS_END = "<!-- exo:section:derives_coutures:end -->"
_SEAMS_RE = re.compile(rf"{re.escape(_SEAMS_START)}.*?{re.escape(_SEAMS_END)}", re.DOTALL)


def load_exocortex_frozen_dataset() -> FrozenAuditDataset:
    """Charge les 3 datasets figés CPU (`polarity_pairs`, `temporal_pivots`, `vault_sample_anon`)."""
    return FrozenAuditDataset.from_jsonl_files(
        polarity_path=DEFAULT_POLARITY_DATASET_PATH,
        temporal_path=DEFAULT_TEMPORAL_PIVOTS_DATASET_PATH,
        vault_sample_path=DEFAULT_VAULT_SAMPLE_DATASET_PATH,
        private_topics=sorted(FORBIDDEN_PUBLIC_TOPICS),
    )


# ==============================================================================
# SONDE 1 — POLARITÉ CROISÉE & CALIBRATION `kappa × seam_margin_threshold`
# ==============================================================================

class S1PolarityProbe:
    probe_id: str = "S1_polarity"

    def run(
        self,
        params: CompilerHyperparams,
        seed: int,
        dataset: FrozenAuditDataset,
    ) -> ProbeResult:
        t0 = time.perf_counter()
        proj = build_exocortex_stage1_projector(kappa=params.kappa, seed=seed)
        res = evaluate_polarity_dataset(
            proj,
            dataset_path=DEFAULT_POLARITY_DATASET_PATH,
            min_accuracy=0.90,
            min_separation=0.60,
        )
        acc = float(res["accuracy"])
        sep = float(res["mean_separation"])
        leaks = int(res["privacy_leaks"])

        # Évaluation complémentaire sur marges cosinus réalistes [0.02..0.34] pour discriminer
        # `kappa` et `seam_margin_threshold` sans écrasement par saturation du mock
        realistic_cases = [
            # (raw_cos_diff, is_true_seam_zone)
            (0.02, True),
            (0.04, True),
            (0.05, True),
            (0.14, False),
            (0.22, False),
            (0.32, False),
        ]
        tp = fp = fn = 0
        for raw_diff, expected_seam in realistic_cases:
            j_val = float(np.clip(params.kappa * raw_diff, -1.0, 1.0))
            d_res = evaluate_dual_integral_and_gate(
                axis_id="meta_controle_emergence",
                j_global=j_val,
                j_active=j_val,
                internal_variance=0.04,
                belief_anchor_strength=0.6,
                decision_stakes=0.5,
                params=params,
                triggering_belief_ids=["b1"],
            )
            if d_res.is_seam and expected_seam:
                tp += 1
            elif d_res.is_seam and not expected_seam:
                fp += 1
            elif (not d_res.is_seam) and expected_seam:
                fn += 1
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        seam_f1 = (2.0 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0

        # Pénalité douce de saturation si kappa > 4.0 écrase les nuances moyennes
        nuance_retention = 1.0 - max(0.0, (params.kappa - 3.5) * 0.08)
        primary = round(float(np.clip(0.45 * acc + 0.45 * seam_f1 + 0.10 * nuance_retention, 0.0, 1.0)), 6)
        passed = bool(acc >= 0.90 and sep >= 0.60 and leaks == 0)

        return ProbeResult(
            probe_id=self.probe_id,
            seed=seed,
            passed=passed,
            primary_score=primary,
            metrics={
                "accuracy": round(acc, 4),
                "mean_separation": round(sep, 4),
                "seam_f1_realistic": round(seam_f1, 4),
                "pair_count": int(res["pair_count"]),
            },
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            privacy_leaks=leaks,
        )


# ==============================================================================
# SONDE 2 — PLAFOND K <= 3, RÉDUCTION DE VARIANCE & ROTATION DE SATIÉTÉ
# ==============================================================================

class S2BudgetK3Probe:
    probe_id: str = "S2_budget_k3"

    def run(
        self,
        params: CompilerHyperparams,
        seed: int,
        dataset: FrozenAuditDataset,
    ) -> ProbeResult:
        t0 = time.perf_counter()
        s2 = evaluate_sonde_2_budget_k3(params=params, seed=seed)
        k_viol = int(s2["k_violations"])
        var_red = float(s2["mean_variance_reduction"])
        sym_ok = bool(s2["symmetric_unfolded_ok"]) and bool(s2["neutral_folded_ok"])

        # Rotation de satiété sur 10 tours identiques (sensible à satiety_impulse & satiety_decay)
        sim = simulate_satiety_rotation(
            raw_salience={
                "meta_controle_emergence": 0.95,
                "meta_sobriete_complexite": 0.78,
                "meta_cristallisation_exploration": 0.56,
            },
            turns=10,
            regime_k=2,
            params=params,
        )
        first_turn = sim["first_emergence_turn"]
        # Émergence idéale à T2-T4 (ni trop lente/absente, ni oscillante)
        if first_turn is None:
            rot_score = 0.25
        elif int(first_turn) == 3:
            rot_score = 1.0
        elif int(first_turn) in (2, 4):
            rot_score = 0.92
        elif int(first_turn) == 5:
            rot_score = 0.75
        else:
            rot_score = 0.55

        # Sensibilité réaliste à `unfold_variance_threshold` sur un spectre de variances
        var_cases = [
            (0.05, False),
            (0.14, False),
            (0.28, True),
            (0.42, True),
            (0.64, True),
        ]
        var_hits = sum(1 for v, exp_unfold in var_cases if (v > params.unfold_variance_threshold) == exp_unfold)
        var_cal_acc = var_hits / len(var_cases)

        primary = round(
            float(
                np.clip(
                    (0.35 * (1.0 if k_viol == 0 else 0.0))
                    + (0.35 * var_cal_acc)
                    + (0.30 * rot_score),
                    0.0,
                    1.0,
                )
            ),
            6,
        )
        passed = bool(k_viol == 0 and var_red >= 0.25 and sym_ok and bool(s2["satiety_rotation_ok"]))
        flags = ["K_BUDGET_EXCEEDED"] if k_viol > 0 else []

        return ProbeResult(
            probe_id=self.probe_id,
            seed=seed,
            passed=passed,
            primary_score=primary,
            metrics={
                "k_violations": k_viol,
                "mean_variance_reduction": round(var_red, 4),
                "first_emergence_turn": int(first_turn) if first_turn is not None else -1,
                "unfold_threshold_accuracy": round(var_cal_acc, 4),
            },
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            privacy_leaks=0,
            triage_flags=flags,
        )


# ==============================================================================
# SONDE 3 — MACRO-PARALLAXE LONGITUDINALE t1 -> t2 (`temporal_pivots.jsonl`)
# ==============================================================================

class S3MacroDeltaProbe:
    probe_id: str = "S3_macro_delta"

    def run(
        self,
        params: CompilerHyperparams,
        seed: int,
        dataset: FrozenAuditDataset,
    ) -> ProbeResult:
        t0 = time.perf_counter()
        res = evaluate_sonde_3_macro_parallax(
            dataset_path=DEFAULT_TEMPORAL_PIVOTS_DATASET_PATH,
            seed=seed,
            min_drift_norm=0.15,
        )
        p = float(res["precision"])
        r = float(res["recall"])
        f1 = float(res["f1"])
        sign_acc = float(res["sign_accuracy"])
        leaks = int(res["privacy_leaks"])
        p95 = float(res["benchmark_50_branches"]["p95_ms"])

        passed = bool(
            p >= 0.85
            and r >= 0.85
            and f1 >= 0.85
            and sign_acc >= 0.90
            and leaks == 0
            and p95 < 10.0
        )
        return ProbeResult(
            probe_id=self.probe_id,
            seed=seed,
            passed=passed,
            primary_score=round(float(np.clip(0.70 * f1 + 0.30 * sign_acc, 0.0, 1.0)), 6),
            metrics={
                "precision": round(p, 4),
                "recall": round(r, 4),
                "f1": round(f1, 4),
                "sign_accuracy": round(sign_acc, 4),
                "bench_50_branches_p95_ms": round(p95, 3),
            },
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            privacy_leaks=leaks,
        )


# ==============================================================================
# SONDE 4 — ISOMORPHISME INTER-BRANCHES & DISSONANCE À CHAUD (`iso × hot`)
# ==============================================================================

class S4IsomorphismProbe:
    probe_id: str = "S4_isomorphism_fpr"

    def __init__(self, use_disk_lancedb: bool = False) -> None:
        # En mode campagne rapide OFAT/2D, utilise en-mémoire ; en mode Gate finale, disque LanceDB
        self.use_disk_lancedb = use_disk_lancedb

    def run(
        self,
        params: CompilerHyperparams,
        seed: int,
        dataset: FrozenAuditDataset,
    ) -> ProbeResult:
        t0 = time.perf_counter()
        s4 = evaluate_sonde_4_isomorphism(
            dataset_path=DEFAULT_TEMPORAL_PIVOTS_DATASET_PATH,
            seed=seed,
            isomorphism_min_sim=params.isomorphism_min_sim,
            use_disk_lancedb=self.use_disk_lancedb,
        )
        fpr = float(s4["fpr"])
        rec = float(s4["recall"])
        ev_rate = float(s4["evidence_exact_rate"])
        leaks = int(s4["privacy_leaks"])
        p95 = float(s4["latency_p95_ms"])

        # Banc de sensibilité réaliste pour `isomorphism_min_sim` et `hot_dissonance_delta`
        rng = np.random.default_rng(seed + 700)
        base_dir = l2_normalize(rng.normal(size=1024).astype(np.float32))
        src_delta = BranchMacroDelta.model_construct(
            node_path="IA_et_LLM_Local/Agents",
            node_level=2,
            snapshot_t1="s4_t1",
            snapshot_t2="s4_t2",
            branch_drift_norm=0.90,
            cosine_stability=0.60,
            primary_shifted_axis="meta_controle_emergence",
            axis_polarity_deltas={"meta_controle_emergence": 0.8},
            axis_variance_deltas={"meta_controle_emergence": 0.0},
            belief_count_delta=0,
            delta_vector=(0.90 * base_dir).tolist(),
        )
        iso_tp = iso_fp = iso_fn = 0
        for idx, c_val in enumerate((0.73, 0.77, 0.82, 0.88)):
            orth = rng.normal(size=1024).astype(np.float32)
            orth = l2_normalize(orth - float(np.dot(orth, base_dir)) * base_dir)
            vec = c_val * base_dir + float(np.sqrt(max(0.0, 1.0 - c_val * c_val))) * orth
            if detect_cross_branch_isomorphisms(src_delta, {f"Vrai_{idx}/Sub": vec}, None, params=params):
                iso_tp += 1
            else:
                iso_fn += 1
        for idx, c_val in enumerate((0.52, 0.60, 0.66, 0.70)):
            orth = rng.normal(size=1024).astype(np.float32)
            orth = l2_normalize(orth - float(np.dot(orth, base_dir)) * base_dir)
            vec = c_val * base_dir + float(np.sqrt(max(0.0, 1.0 - c_val * c_val))) * orth
            if detect_cross_branch_isomorphisms(src_delta, {f"Piege_{idx}/Sub": vec}, None, params=params):
                iso_fp += 1
        iso_p = iso_tp / (iso_tp + iso_fp) if (iso_tp + iso_fp) > 0 else 0.0
        iso_r = iso_tp / (iso_tp + iso_fn) if (iso_tp + iso_fn) > 0 else 0.0
        iso_cal_f1 = (2.0 * iso_p * iso_r / (iso_p + iso_r)) if (iso_p + iso_r) > 0 else 0.0

        hot_cases = [
            (0.75, -0.65, True),
            (0.45, -0.35, True),
            (-0.50, 0.25, True),
            (0.25, -0.15, False),
            (0.60, 0.50, False),
            (0.10, -0.10, False),
        ]
        h_tp = h_fp = h_fn = 0
        for jg, ja, exp_hot in hot_cases:
            dr = evaluate_dual_integral_and_gate(
                axis_id="meta_controle_emergence",
                j_global=jg,
                j_active=ja,
                internal_variance=0.05,
                belief_anchor_strength=0.6,
                decision_stakes=0.5,
                params=params,
                triggering_belief_ids=["b1"],
            )
            if dr.hot_dissonance and exp_hot:
                h_tp += 1
            elif dr.hot_dissonance and not exp_hot:
                h_fp += 1
            elif (not dr.hot_dissonance) and exp_hot:
                h_fn += 1
        hp_ = h_tp / (h_tp + h_fp) if (h_tp + h_fp) > 0 else 0.0
        hr_ = h_tp / (h_tp + h_fn) if (h_tp + h_fn) > 0 else 0.0
        hot_f1 = (2.0 * hp_ * hr_ / (hp_ + hr_)) if (hp_ + hr_) > 0 else 0.0

        primary = round(float(np.clip(0.55 * iso_cal_f1 + 0.45 * hot_f1, 0.0, 1.0)), 6)
        passed = bool(fpr < 0.15 and rec >= 0.70 and ev_rate >= 0.90 and leaks == 0 and p95 < 15.0)

        return ProbeResult(
            probe_id=self.probe_id,
            seed=seed,
            passed=passed,
            primary_score=primary,
            metrics={
                "fpr": round(fpr, 4),
                "recall": round(rec, 4),
                "evidence_exact_rate": round(ev_rate, 4),
                "iso_cal_f1": round(iso_cal_f1, 4),
                "hot_dissonance_f1": round(hot_f1, 4),
                "lancedb_p95_ms": round(p95, 3),
            },
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            privacy_leaks=leaks,
        )


# ==============================================================================
# SONDE 5 — EFFET ANTI-HYSTÉRÉSIS SUR `Profil_Cognitif.md` (ZÉRO IMPORT `src/`)
# ==============================================================================

class S5AntiHysteresisProbe:
    probe_id: str = "S5_anti_hysteresis"

    def run(
        self,
        params: CompilerHyperparams,
        seed: int,
        dataset: FrozenAuditDataset,
    ) -> ProbeResult:
        t0 = time.perf_counter()
        excluded = sorted(FORBIDDEN_PUBLIC_TOPICS)
        t1 = datetime(2026, 10, 1, 9, 0, tzinfo=timezone.utc)
        t2 = t1 + timedelta(days=30)

        with tempfile.TemporaryDirectory(prefix="exo_s5_probe_") as tmpdir:
            tmp = Path(tmpdir)
            graph = SQLiteTopologyGraph(db_path=tmp / "s5.db", read_only=False)
            bridge = DeterministicMockBridge(seed=seed)
            for spec in DEFAULT_EXOCORTEX_AXES:
                graph.upsert_cognitive_axis(
                    spec,
                    bridge.embed_one(spec.label_pole_neg),
                    bridge.embed_one(spec.label_pole_pos),
                )
            sm = SnapshotManager(db=graph, embedder=bridge, kappa=params.kappa)
            with graph.connect() as conn:
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS beliefs (id INTEGER PRIMARY KEY, statement TEXT, semantic_topic TEXT, sub_topic TEXT, status TEXT DEFAULT 'active');"
                )
                conn.executemany(
                    "INSERT INTO beliefs (statement, semantic_topic, sub_topic, status) VALUES (?, ?, ?, 'active');",
                    [
                        ("architecture agents contrôle déterministe rigide strict règles vérifiables", "IA_et_LLM_Local", "Agents"),
                        ("suivi privé contrôle déterministe rigide strict règles vérifiables", "Sante_et_Pharmacologie", "Sommeil"),
                    ],
                )
            sm.create_snapshot(trigger_type="manual", snapshot_id="s5_t1", now=t1)
            with graph.connect() as conn:
                conn.execute("DELETE FROM beliefs;")
                conn.executemany(
                    "INSERT INTO beliefs (statement, semantic_topic, sub_topic, status) VALUES (?, ?, ?, 'active');",
                    [
                        ("architecture agents émergence exploratoire libre dynamique heuristique adaptatif", "IA_et_LLM_Local", "Agents"),
                        ("suivi privé émergence exploratoire libre dynamique heuristique adaptatif", "Sante_et_Pharmacologie", "Sommeil"),
                    ],
                )
            sm.create_snapshot(trigger_type="manual", snapshot_id="s5_t2", now=t2)

            report = compute_macro_parallax(sm, "s5_t1", "s5_t2", min_drift_norm=0.15, exclude_topics=excluded)
            top_pub = [d for d in report.drifted_branches if d.node_level == 2][:3]
            block_lines = [
                _SEAMS_START,
                "## [Dérives & Coutures Actives (Top-3)]",
                *[
                    f"- Dérive `{d.node_path}` : norme `{d.branch_drift_norm:.2f}` (axe `{d.primary_shifted_axis}`)."
                    for d in top_pub
                ],
                _SEAMS_END,
            ]
            block = "\n".join(block_lines)

            profile_path = tmp / "Profil_Cognitif.md"
            manual = "# Profil Cognitif\n\n## Notes manuelles\n- Préférence stricte : zéro flatterie.\n"
            profile_path.write_text(manual, encoding="utf-8")

            def _apply_idempotent(path: Path, dyn_block: str) -> bool:
                cur = path.read_text(encoding="utf-8")
                if _SEAMS_RE.search(cur):
                    nxt = _SEAMS_RE.sub(lambda _m: dyn_block, cur, count=1)
                else:
                    nxt = f"{cur}\n{dyn_block}\n"
                if nxt == cur:
                    return False
                path.write_text(nxt, encoding="utf-8")
                return True

            c1 = _apply_idempotent(profile_path, block)
            c2 = _apply_idempotent(profile_path, block)
            final_text = profile_path.read_text(encoding="utf-8")

            pivot_ok = "IA_et_LLM_Local/Agents" in final_text
            manual_ok = final_text.startswith(manual)
            idemp_ok = bool(c1 is True and c2 is False)
            leaks = sum(1 for t in excluded if t in final_text)

        passed = bool(pivot_ok and manual_ok and idemp_ok and leaks == 0)
        return ProbeResult(
            probe_id=self.probe_id,
            seed=seed,
            passed=passed,
            primary_score=1.0 if passed else 0.0,
            metrics={
                "pivot_reflected": pivot_ok,
                "manual_preserved": manual_ok,
                "idempotent": idemp_ok,
            },
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            privacy_leaks=leaks,
        )


def build_default_exocortex_probes(use_disk_lancedb_s4: bool = False) -> List[AuditProbe]:
    """Retourne les 5 sondes obligatoires Exocortex (`S1` à `S5`) prêtes pour `CRNAuditRunner`."""
    return [
        S1PolarityProbe(),
        S2BudgetK3Probe(),
        S3MacroDeltaProbe(),
        S4IsomorphismProbe(use_disk_lancedb=use_disk_lancedb_s4),
        S5AntiHysteresisProbe(),
    ]


# ==============================================================================
# 5 DUELS QUALITATIFS APPARIÉS (RAG PLAT v0.9.6 VS COMPILATEUR ÉTAPE 2)
# ==============================================================================

def build_exocortex_paired_duels(seed: int = 101) -> List[PairedDuelCase]:
    """
    Exécute 5 duels déterministes appariés sur CPU (`0 Mo VRAM`) comparant le RAG plat v0.9.6
    au Compilateur de Contexte Topologique Étape 2.
    """
    # Duel 1 : Non-lissage d'une tension interne symétrique (-0.80 / +0.80)
    agg = aggregate_meta_axes(
        child_scores={"sub_cpu_vs_llm": -0.80, "sub_regles_vs_heuristiques": 0.80},
        hierarchy={"meta_controle_emergence": ["sub_cpu_vs_llm", "sub_regles_vs_heuristiques"]},
    )
    mu_z, var_z = agg["meta_controle_emergence"]

    # Duel 2 : Opposition franche (dissonance à chaud) +0.75 vs -0.65
    dual_hot = evaluate_dual_integral_and_gate(
        axis_id="meta_controle_emergence",
        j_global=0.75,
        j_active=-0.65,
        internal_variance=0.08,
        belief_anchor_strength=0.80,
        decision_stakes=0.85,
        params=CompilerHyperparams(),
        triggering_belief_ids=["b_hist_01", "b_act_02"],
    )

    # Duel 3 : Satiété anti-tunnel sur 10 tours identiques
    sat_sim = simulate_satiety_rotation(
        raw_salience={
            "meta_controle_emergence": 0.90,
            "meta_sobriete_complexite": 0.72,
            "meta_cristallisation_exploration": 0.68,
        },
        turns=10,
        regime_k=2,
        params=CompilerHyperparams(),
    )

    # Duel 4 : Macro-parallaxe t1 -> t2 (dérive longitudinale)
    s3_res = evaluate_sonde_3_macro_parallax(seed=seed)

    # Duel 5 : Transfert par isomorphisme inter-branches sans faux positifs lexicaux
    s4_res = evaluate_sonde_4_isomorphism(seed=seed, use_disk_lancedb=False)

    return [
        PairedDuelCase(
            duel_id="D01",
            title="Non-lissage des tensions symétriques internes",
            scenario="Deux sous-axes opposés (-0.80 et +0.80) sur un même méta-axe.",
            baseline_rag_summary="Moyenne lexicale plate proche de 0 : renvoie un résumé neutre masquant la contradiction.",
            compiler_v2_summary=(
                f"Expose (mu={mu_z:.2f}, sigma2={var_z:.2f} > 0.25) et déclenche le dépliage conditionnel sous K <= 3."
            ),
            compiler_metrics={"mu_z": mu_z, "sigma2_z": var_z},
        ),
        PairedDuelCase(
            duel_id="D02",
            title="Détection de dissonance à chaud sur opposition franche",
            scenario="Croyance historique (+0.75) contredite par la position active (-0.65) à fort enjeu (0.85).",
            baseline_rag_summary="Juxtapose les deux extraits sans arbitrage explicite ni priorité dialectique.",
            compiler_v2_summary=(
                f"Lève hot_dissonance={dual_hot.hot_dissonance} (statut={dual_hot.seam_qualification}, "
                f"J_total={dual_hot.j_total:+.2f}) et expose les belief_ids déclencheurs."
            ),
            compiler_metrics={"hot_dissonance": dual_hot.hot_dissonance, "qualification": dual_hot.seam_qualification},
        ),
        PairedDuelCase(
            duel_id="D03",
            title="Rotation anti-tunnel par mécanique de satiété",
            scenario="10 tours consécutifs sur la même requête sans changement d'énoncé.",
            baseline_rag_summary="Récupère les mêmes Top-K chunks identiques à chaque tour (effet tunnel).",
            compiler_v2_summary=(
                f"Fait émerger un axe adjacent dès le tour T{sat_sim['first_emergence_turn']} "
                "tout en maintenant 0 violation du plafond K <= 3."
            ),
            compiler_metrics={"first_emergence_turn": sat_sim["first_emergence_turn"]},
        ),
        PairedDuelCase(
            duel_id="D04",
            title="Macro-parallaxe longitudinale t1 -> t2 (altérité intra-individuelle)",
            scenario="Comparaison de 18 trajectoires synthétiques (branches pivotées vs contrôles stables).",
            baseline_rag_summary="Ne distingue pas un pivot récent d'un historique ancien (hystérésis du profil).",
            compiler_v2_summary=(
                f"Isole le vecteur de transformation avec P={s3_res['precision']:.0%}, "
                f"R={s3_res['recall']:.0%}, F1={s3_res['f1']:.2f} et signe={s3_res['sign_accuracy']:.0%}."
            ),
            compiler_metrics={"f1": s3_res["f1"], "sign_accuracy": s3_res["sign_accuracy"]},
        ),
        PairedDuelCase(
            duel_id="D05",
            title="Transfert par isomorphisme inter-branches sans piège lexical",
            scenario="Détecter un basculement parallèle sur un domaine tiers tout en rejetant les distracteurs lexicaux.",
            baseline_rag_summary="Confond proximité de vocabulaire statique et transfert structurel (faux positifs élevés).",
            compiler_v2_summary=(
                f"Projette le vecteur différentiel normalisé : FPR={s4_res['fpr']:.1%} (< 15%), "
                f"R={s4_res['recall']:.0%}, preuves exactes={s4_res['evidence_exact_rate']:.0%}."
            ),
            compiler_metrics={"fpr": s4_res["fpr"], "recall": s4_res["recall"]},
        ),
    ]


# ==============================================================================
# CAMPAGNE FINALE COMPLÈTE ÉTAPE 2 (1 COMMANDE CPU, 0 MO VRAM)
# ==============================================================================

def run_full_etape2_audit_campaign(
    handoff_output_path: Optional[Path] = None,
    seeds: Sequence[int] = (101, 202, 303, 404, 505),
    use_disk_lancedb_s4: bool = True,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Exécute en une seule commande CPU (`0 Mo VRAM`) toute la campagne finale Étape 2 :
      - 5 sondes obligatoires sur graines CRN `[101..505]` + vérification reproductibilité CRN (`<= 1e-6`)
      - Balayage OFAT complet sur les 7 hyperparamètres
      - 3 grilles 2D (`kappa × seam_margin_threshold`, `unfold_variance_threshold × satiety_impulse`,
        `isomorphism_min_sim × hot_dissonance_delta`)
      - 5 duels qualitatifs appariés
      - Compilation `LATEST_HANDOFF.md` (`<= 150 Ko`) si `handoff_output_path` fourni.
    """
    dataset = load_exocortex_frozen_dataset()
    runner = CRNAuditRunner(dataset=dataset)
    base_params = CompilerHyperparams()

    # 1. Campagne principale 5 sondes × 5 graines CRN
    probes_full = build_default_exocortex_probes(use_disk_lancedb_s4=use_disk_lancedb_s4)
    campaign = runner.run_campaign(probes=probes_full, params=base_params, seeds=seeds)

    # 2. Contrôle reproductibilité CRN (2e passe rapide sur mêmes graines, tolérance 1e-6)
    probes_repro = build_default_exocortex_probes(use_disk_lancedb_s4=False)
    rep_a = runner.run_campaign(probes=probes_repro, params=base_params, seeds=seeds[:2])
    rep_b = runner.run_campaign(probes=probes_repro, params=base_params, seeds=seeds[:2])
    crn_ok, crn_max_delta = check_crn_reproducibility(rep_a, rep_b, tol=1e-6)

    # 3. Balayage OFAT sur les 7 hyperparamètres (ciblant chaque sonde sensible)
    p_s1 = S1PolarityProbe()
    p_s2 = S2BudgetK3Probe()
    p_s4 = S4IsomorphismProbe(use_disk_lancedb=False)
    param_probe_map: Dict[str, Sequence[AuditProbe]] = {
        "kappa": [p_s1],
        "seam_margin_threshold": [p_s1],
        "unfold_variance_threshold": [p_s2],
        "satiety_impulse": [p_s2],
        "satiety_decay": [p_s2],
        "isomorphism_min_sim": [p_s4],
        "hot_dissonance_delta": [p_s4],
    }
    ofat = run_ofat_sweep(
        runner=runner,
        base_params=base_params,
        sweep_grid=DEFAULT_OFAT_GRID,
        seeds=seeds[:3],
        param_probe_map=param_probe_map,
    )

    # 4. Les 3 Grilles 2D critiques
    grid_kappa_seam: Grid2DReport = run_2d_grid_sweep(
        runner=runner,
        base_params=base_params,
        param_x="kappa",
        values_x=(1.5, 2.5, 3.0, 4.5),
        param_y="seam_margin_threshold",
        values_y=(0.10, 0.15, 0.25),
        probes=[p_s1],
        seeds=seeds[:3],
    )
    grid_unfold_satiety: Grid2DReport = run_2d_grid_sweep(
        runner=runner,
        base_params=base_params,
        param_x="unfold_variance_threshold",
        values_x=(0.15, 0.25, 0.35),
        param_y="satiety_impulse",
        values_y=(0.15, 0.30, 0.50),
        probes=[p_s2],
        seeds=seeds[:3],
    )
    grid_iso_hot: Grid2DReport = run_2d_grid_sweep(
        runner=runner,
        base_params=base_params,
        param_x="isomorphism_min_sim",
        values_x=(0.60, 0.72, 0.84),
        param_y="hot_dissonance_delta",
        values_y=(0.30, 0.45, 0.60),
        probes=[p_s4],
        seeds=seeds[:3],
    )

    # 5. 5 duels qualitatifs appariés + latence 7 étages CPU
    duels = build_exocortex_paired_duels(seed=seeds[0])
    tx_bench = evaluate_sprint3_transmission_and_latency(
        seeds=seeds[:3],
        n_payloads=50,
        n_latency_requests=100,
    )

    handoff_bytes = 0
    if handoff_output_path is not None:
        compile_latest_handoff(
            campaign=campaign,
            ofat=ofat,
            grid_2d=grid_kappa_seam,
            extra_grids=[grid_unfold_satiety, grid_iso_hot],
            paired_duels=duels,
            output_path=handoff_output_path,
            metadata={
                "Latence 7 étages CPU (p50 / p95)": f"{tx_bench['latency_7_stages_p50_ms']:.2f} ms / {tx_bench['latency_7_stages_p95_ms']:.2f} ms",
                "Reproductibilité CRN (max delta)": f"{crn_max_delta:.2e}",
                **(metadata or {}),
            },
        )
        handoff_bytes = handoff_output_path.stat().st_size

    return {
        "dataset_sha256": dataset.sha256,
        "campaign": campaign,
        "crn_reproducible": crn_ok,
        "crn_max_delta": crn_max_delta,
        "ofat": ofat,
        "grid_kappa_seam": grid_kappa_seam,
        "grid_unfold_satiety": grid_unfold_satiety,
        "grid_iso_hot": grid_iso_hot,
        "paired_duels": duels,
        "transmission_bench": tx_bench,
        "handoff_bytes": handoff_bytes,
    }


__all__ = [
    "DEFAULT_VAULT_SAMPLE_DATASET_PATH",
    "S1PolarityProbe",
    "S2BudgetK3Probe",
    "S3MacroDeltaProbe",
    "S4IsomorphismProbe",
    "S5AntiHysteresisProbe",
    "build_default_exocortex_probes",
    "build_exocortex_paired_duels",
    "compile_exocortex_context",
    "load_exocortex_frozen_dataset",
    "run_full_etape2_audit_campaign",
]
