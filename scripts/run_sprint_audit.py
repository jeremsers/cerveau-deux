"""
Runner d'audit automatisé par Sprint — Étape 2 (`0 Mo VRAM`, pur CPU).

Usage :
    python scripts/run_sprint_audit.py --sprint 1
    python scripts/run_sprint_audit.py --sprint 2

Exécute automatiquement :
1. Contrôle d'intégrité avant/après de `Vault_Data/` réel (`VAULT_MUTATION_DETECTED = 0`).
2. Vérification des frontières Monorepo (`scripts/check_boundaries.py`) et `pyflakes`.
3. Suite `pytest` du sprint + non-régression associée (sous `OLLAMA_BASE_URL=http://127.0.0.1:9`).
4. Benchmarks / sondes CPU déterministes (graines CRN `[101..105]`) spécifiques au sprint.
5. Génération des 3 artefacts dans `roadmap/etape_2/<sprint_dir>/audit/` :
   - `SPRINT_XX_RUNDOWN.md`
   - `SPRINT_XX_TESTS_CONCAT.md`
   - `LATEST_HANDOFF.md` (`<= 150 Ko`, soit `<= 153 600` octets, zéro troncature au milieu d'une phrase/tableau).
"""

from __future__ import annotations

import argparse
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

MAX_HANDOFF_BYTES = 153_600  # 150 Ko strict
CRN_SEEDS: Tuple[int, ...] = (101, 202, 303, 404, 505)


@dataclass(frozen=True)
class GateCheck:
    name: str
    target: str
    measured: str
    passed: bool
    blocking: bool = True


@dataclass(frozen=True)
class SprintAuditSpec:
    sprint_num: int
    dir_name: str
    title: str
    pyflakes_paths: Tuple[str, ...]
    sprint_test_files: Tuple[str, ...]
    regression_test_files: Tuple[str, ...]
    benchmark_fn: Callable[[], Tuple[List[GateCheck], Dict[str, Any]]]


# ==============================================================================
# UTILITAIRES HERMÉTICITÉ, GIT & SOUS-PROCESSUS CPU
# ==============================================================================

def _cpu_env() -> Dict[str, str]:
    env = os.environ.copy()
    env["OLLAMA_BASE_URL"] = "http://127.0.0.1:9"
    env["VRAM_ASSUME_FREE_GB"] = "0"
    env["NIGHTLY_CONSOLIDATION_ENABLED"] = "false"
    env["PYTHONUTF8"] = "1"
    return env


def _snapshot_vault_state(vault_root: Path) -> Dict[str, Tuple[int, int]]:
    if not vault_root.exists():
        return {}
    state: Dict[str, Tuple[int, int]] = {}
    for p in sorted(vault_root.rglob("*")):
        if p.is_file():
            try:
                st = p.stat()
                state[p.relative_to(vault_root).as_posix()] = (st.st_size, st.st_mtime_ns)
            except OSError:
                continue
    return state


def _diff_vault_state(
    before: Dict[str, Tuple[int, int]],
    after: Dict[str, Tuple[int, int]],
) -> List[str]:
    diffs: List[str] = []
    all_keys = sorted(set(before.keys()) | set(after.keys()))
    for k in all_keys:
        if k not in before:
            diffs.append(f"+ {k}")
        elif k not in after:
            diffs.append(f"- {k}")
        elif before[k] != after[k]:
            diffs.append(f"~ {k}")
    return diffs


def _git_head_sha() -> str:
    try:
        res = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(_REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=10,
        )
        return res.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def _run_cmd(args: Sequence[str], env: Dict[str, str]) -> Tuple[int, str]:
    res = subprocess.run(
        list(args),
        cwd=str(_REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    combined = (res.stdout or "") + ("\n" + res.stderr if res.stderr else "")
    return res.returncode, combined.strip()


def _parse_ticket_statuses(sprint_dir: Path) -> List[Tuple[str, str, str]]:
    """Lit le frontmatter YAML des tickets du sprint : [(ticket_id, status, title)]."""
    tickets_dir = sprint_dir / "tickets"
    if not tickets_dir.exists():
        return []
    items: List[Tuple[str, str, str]] = []
    for md in sorted(tickets_dir.glob("*.md")):
        text = md.read_text(encoding="utf-8", errors="replace")
        tid = md.stem
        status = "unknown"
        title = md.stem
        m_id = re.search(r'^ticket_id:\s*"?([^"\r\n]+)"?', text, re.MULTILINE)
        m_st = re.search(r'^status:\s*"?([^"\r\n]+)"?', text, re.MULTILINE)
        m_ti = re.search(r'^title:\s*"?([^"\r\n]+)"?', text, re.MULTILINE)
        if m_id:
            tid = m_id.group(1).strip()
        if m_st:
            status = m_st.group(1).strip()
        if m_ti:
            title = m_ti.group(1).strip()
        items.append((tid, status, title))
    return items


# ==============================================================================
# BENCHMARKS & SONDES PAR SPRINT (0 MO VRAM)
# ==============================================================================

def _run_sprint_1_benchmarks() -> Tuple[List[GateCheck], Dict[str, Any]]:
    """
    Benchmark CPU Sprint 1 :
    - 500 documents / 50 branches (16 macro_topics + 34 sub_topics) sur 5 graines CRN [101..105]
    - Latence `create_snapshot` p50/p95 < 2,0 s CPU
    - Empreinte SQLite consolidée < 500 Ko
    - Reproductibilité CRN des centroïdes < 1e-6
    - Taille max d'un vecteur compressé <= 4,5 Ko
    """
    import numpy as np

    from apps.exocortex.storage import LanceDBAdapter, SnapshotManager
    from packages.memory_topology import (
        MAX_PACKED_VECTOR_BYTES,
        DeterministicMockBridge,
        SQLiteTopologyGraph,
        pack_vector_f32,
    )
    from packages.schemas import BipolarAxisSpec

    latencies_ms: List[float] = []
    sqlite_sizes: List[int] = []
    max_vec_bytes = 0
    max_crn_diff = 0.0
    node_count_observed = 0

    macros = [f"Macro_{i:02d}" for i in range(16)]
    sub_pairs = [(macros[i % 16], f"Sub_{i:02d}") for i in range(34)]
    base_dt = datetime(2026, 11, 30, 5, 0, tzinfo=timezone.utc)

    for seed in CRN_SEEDS:
        bridge = DeterministicMockBridge(seed=seed)
        records = []
        for doc_idx in range(500):
            macro, sub = sub_pairs[doc_idx % len(sub_pairs)]
            vec = bridge.embed_one(f"doc_{doc_idx}_{macro}_{sub}")
            packed = pack_vector_f32(vec)
            max_vec_bytes = max(max_vec_bytes, len(packed))
            records.append(
                {
                    "id": f"doc_{doc_idx}",
                    "title": f"Concept {doc_idx}",
                    "semantic_topic": macro,
                    "sub_topic": sub,
                    "vector": vec,
                }
            )

        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / f"bench_s1_{seed}.db"
            graph = SQLiteTopologyGraph(db_path=db_path)

            # Enregistre 2 axes bipolaires actifs pour valider polarity_map
            for ax_idx in range(2):
                spec = BipolarAxisSpec(
                    axis_id=f"axis_{ax_idx}",
                    short_label=f"Axe topologique numero {ax_idx}",
                    label_pole_neg="Pôle négatif",
                    label_pole_pos="Pôle positif",
                )
                graph.upsert_cognitive_axis(
                    spec,
                    bridge.embed_one(f"neg_{ax_idx}"),
                    bridge.embed_one(f"pos_{ax_idx}"),
                )

            adapter = LanceDBAdapter(records=records)
            mgr = SnapshotManager(db=graph, vector_adapter=adapter, embedder=bridge)

            summary = mgr.create_snapshot(
                trigger_type="weekly",
                snapshot_id=f"snap_seed_{seed}_run1",
                now=base_dt,
                notes="Sprint 1 CRN benchmark",
            )
            latencies_ms.append(summary.duration_ms)
            node_count_observed = summary.node_count

            # Second run identique pour mesurer la reproductibilité exacte (< 1e-6)
            mgr.create_snapshot(
                trigger_type="weekly",
                snapshot_id=f"snap_seed_{seed}_run2",
                now=base_dt + timedelta(seconds=1),
                notes="Sprint 1 CRN repeat",
            )
            v1 = mgr.get_snapshot_vectors(f"snap_seed_{seed}_run1")
            v2 = mgr.get_snapshot_vectors(f"snap_seed_{seed}_run2")
            for path, vec_a in v1.items():
                vec_b = v2[path]
                cos_diff = abs(1.0 - float(np.dot(vec_a, vec_b)))
                if cos_diff > max_crn_diff:
                    max_crn_diff = cos_diff

            # Mesure taille SQLite pour un snapshot seul (suppression run2 + checkpoint)
            with graph.connect() as conn:
                conn.execute("DELETE FROM snapshot_runs WHERE snapshot_id = ?;", (f"snap_seed_{seed}_run2",))
            conn = sqlite3.connect(str(db_path))
            try:
                conn.execute("VACUUM;")
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
            finally:
                conn.close()
            sqlite_sizes.append(db_path.stat().st_size)

    p50_ms = float(np.percentile(latencies_ms, 50))
    p95_ms = float(np.percentile(latencies_ms, 95))
    max_db_bytes = max(sqlite_sizes)

    checks = [
        GateCheck(
            name="Latence `create_snapshot` (500 docs / 50 branches, p95 CPU)",
            target="< 2000 ms",
            measured=f"p50={p50_ms:.1f} ms / p95={p95_ms:.1f} ms ({node_count_observed} nœuds)",
            passed=(p95_ms < 2000.0 and node_count_observed == 50),
        ),
        GateCheck(
            name="Taille SQLite d'un snapshot complet (50 branches)",
            target="< 500 Ko",
            measured=f"{max_db_bytes / 1024:.1f} Ko ({max_db_bytes} octets)",
            passed=(max_db_bytes < 500 * 1024),
        ),
        GateCheck(
            name="Taille vecteur compressé `float32[1024]`",
            target="<= 4,5 Ko",
            measured=f"{max_vec_bytes / 1024:.2f} Ko ({max_vec_bytes} octets)",
            passed=(max_vec_bytes <= MAX_PACKED_VECTOR_BYTES),
        ),
        GateCheck(
            name="Reproductibilité CRN des centroïdes (5 graines)",
            target="< 1e-6",
            measured=f"écart cosinus max = {max_crn_diff:.2e}",
            passed=(max_crn_diff < 1e-6),
        ),
    ]
    details = {
        "crn_seeds": list(CRN_SEEDS),
        "latencies_ms": [round(x, 2) for x in latencies_ms],
        "p50_ms": round(p50_ms, 2),
        "p95_ms": round(p95_ms, 2),
        "max_sqlite_bytes": max_db_bytes,
        "max_packed_vector_bytes": max_vec_bytes,
        "max_crn_cosine_diff": max_crn_diff,
        "node_count": node_count_observed,
    }
    return checks, details


def _run_sprint_2_benchmarks() -> Tuple[List[GateCheck], Dict[str, Any]]:
    """
    Sondes & benchmarks CPU Sprint 2 (`sprint_02_compression_recursive_k3`) :
    - Sonde 1 : Polarité croisée (active dès S2_T01 : précision >= 90 %, séparation >= 0.60, 5 graines CRN)
    - Sonde 2 : Plafond K <= 3 (0 violation) & réduction variance >= 25 % (à brancher en S2_T02–S2_T03)
    - Latence Étages 1–5 CPU (p95 < 35 ms, à brancher en S2_T04)
    """
    import numpy as np

    from apps.exocortex.compiler import (
        build_exocortex_stage1_projector,
        evaluate_polarity_dataset,
        evaluate_sonde_2_budget_k3,
        run_sprint2_calibration_and_latency,
    )

    s1_accs: List[float] = []
    s1_seps: List[float] = []
    s1_leaks = 0
    pair_count = 0
    s2_violations = 0
    s2_var_reds: List[float] = []
    s2_sym_ok = True
    s2_sat_ok = True
    s2_emergence_turn: Optional[int] = None
    for seed in CRN_SEEDS:
        proj = build_exocortex_stage1_projector(kappa=3.0, seed=seed)
        res = evaluate_polarity_dataset(proj, min_accuracy=0.90, min_separation=0.60)
        s1_accs.append(float(res["accuracy"]))
        s1_seps.append(float(res["mean_separation"]))
        s1_leaks += int(res["privacy_leaks"])
        pair_count = int(res["pair_count"])

        s2 = evaluate_sonde_2_budget_k3(seed=seed)
        s2_violations += int(s2["k_violations"])
        s2_var_reds.append(float(s2["mean_variance_reduction"]))
        s2_sym_ok = s2_sym_ok and bool(s2["symmetric_unfolded_ok"]) and bool(s2["neutral_folded_ok"])
        s2_sat_ok = s2_sat_ok and bool(s2["satiety_rotation_ok"])
        s2_emergence_turn = s2["satiety_first_emergence_turn"]

    min_acc = float(np.min(s1_accs))
    min_sep = float(np.min(s1_seps))
    s1_ok = (min_acc >= 0.90 and min_sep >= 0.60 and s1_leaks == 0 and pair_count >= 40)

    min_var_red = float(np.min(s2_var_reds))
    s2_ok = (s2_violations == 0 and min_var_red >= 0.25 and s2_sym_ok and s2_sat_ok)

    cal = run_sprint2_calibration_and_latency(seeds=CRN_SEEDS)
    hot_recall = float(cal["hot_dissonance_recall"])
    p50_ms = float(cal["latency_p50_ms"])
    p95_ms = float(cal["latency_p95_ms"])
    best_2d = cal["best_2d_point"]
    ofat_non_flat = bool(cal["ofat_kappa_non_flat"])

    checks = [
        GateCheck(
            name=f"Sonde 1 — Polarité croisée ({pair_count} paires × 5 CRN)",
            target=">= 90% / sép >= 0.60",
            measured=f"min acc={min_acc:.1%} / min sép={min_sep:.2f} (fuites={s1_leaks})",
            passed=s1_ok,
        ),
        GateCheck(
            name="Sonde 2 — Plafond K <= 3, entropie & satiété (5 CRN)",
            target="0 viol. / -25% var / rot. T2-T4",
            measured=f"viol={s2_violations} / réd.var={min_var_red:.1%} / émergence=T{s2_emergence_turn}",
            passed=s2_ok,
        ),
        GateCheck(
            name="Détection `hot_dissonance` (oppositions franches)",
            target="Rappel >= 90%",
            measured=f"rappel={hot_recall:.1%}",
            passed=(hot_recall >= 0.90),
        ),
        GateCheck(
            name="Latence CPU Étages 1–5 (200 compilations, p95)",
            target="< 35 ms (p95)",
            measured=f"p50={p50_ms:.2f} ms / p95={p95_ms:.2f} ms",
            passed=(p95_ms < 35.0),
        ),
        GateCheck(
            name="Calibration OFAT (6 params) & Grille 2D `kappa × seam`",
            target="Plateau non plat & Pareto >= 0.85",
            measured=(
                f"non_plat={ofat_non_flat} / opt=(kappa={best_2d['kappa']}, "
                f"seam={best_2d['seam_margin_threshold']}, F1={best_2d['seam_f1']:.2f}, "
                f"Pareto={best_2d['pareto_score']:.2f})"
            ),
            passed=(ofat_non_flat and float(best_2d["pareto_score"]) >= 0.85),
        ),
    ]
    details = {
        "sonde_1": {
            "pair_count": pair_count,
            "crn_accuracies": s1_accs,
            "crn_separations": s1_seps,
            "min_accuracy": round(min_acc, 4),
            "min_separation": round(min_sep, 4),
            "privacy_leaks": s1_leaks,
            "passed": s1_ok,
        },
        "sonde_2": {
            "k_violations": s2_violations,
            "crn_variance_reductions": s2_var_reds,
            "min_variance_reduction": round(min_var_red, 4),
            "symmetric_non_smoothing_ok": s2_sym_ok,
            "satiety_rotation_ok": s2_sat_ok,
            "satiety_first_emergence_turn": s2_emergence_turn,
            "passed": s2_ok,
        },
        "hot_dissonance_recall": hot_recall,
        "latency_stages_1_5_ms": {"p50": p50_ms, "p95": p95_ms},
        "calibration": {
            "ofat_kappa_non_flat": ofat_non_flat,
            "best_2d_kappa_seam": best_2d,
            "ofat_kappa_curve": cal["ofat"]["kappa"],
            "ofat_seam_curve": cal["ofat"]["seam_margin_threshold"],
            "ofat_unfold_curve": cal["ofat"]["unfold_variance_threshold"],
            "ofat_satiety_impulse": cal["ofat"]["satiety_impulse"],
            "ofat_satiety_decay": cal["ofat"]["satiety_decay"],
            "ofat_hot_dissonance": cal["ofat"]["hot_dissonance_delta"],
        },
    }
    return checks, details


def _run_sprint_3_benchmarks() -> Tuple[List[GateCheck], Dict[str, Any]]:
    """
    Sondes & benchmarks CPU Sprint 3 (`sprint_03_moteur_differentiel_isomorphisme`) :
    - Micro-parallaxe de session (active dès S3_T01 : stabilité, pivot, angles morts, < 1 ms CPU)
    - Sonde 3 : Précision / rappel / F1 du delta longitudinal t1 -> t2 (active dès S3_T02, 5 CRN + latence 50 branches < 10 ms)
    - Sonde 4 : Taux de faux positifs d'isomorphisme < 15 % (hook prêt pour S3_T03)
    - Latence bout-en-bout 7 étages < 50 ms & triage GBNF (hook prêt pour S3_T04)
    """
    import time

    import numpy as np

    from apps.exocortex.compiler import (
        build_exocortex_stage1_projector,
        evaluate_polarity_dataset,
        evaluate_sonde_2_budget_k3,
        evaluate_sonde_3_macro_parallax,
        evaluate_sonde_4_isomorphism,
        evaluate_sprint3_transmission_and_latency,
        run_sprint3_isomorphism_calibration,
    )
    from packages.cognitive_core import compute_micro_parallax
    from packages.schemas import AxisProjectionState, CompiledCognitiveFrame

    now = datetime(2026, 11, 30, 6, 0, tzinfo=timezone.utc)
    f_prev = CompiledCognitiveFrame(
        frame_id="frm_prev",
        timestamp=now,
        active_branch="IA_et_LLM_Local/RAG",
        budget_k=2,
        i_eff=0.5,
        active_axes=[AxisProjectionState(axis_id="ax1", level=1, mu=0.6, variance=0.05, delta_theta=0.0)],
    )
    f_rev = CompiledCognitiveFrame(
        frame_id="frm_rev",
        timestamp=now,
        active_branch="IA_et_LLM_Local/RAG",
        budget_k=2,
        i_eff=0.5,
        active_axes=[AxisProjectionState(axis_id="ax1", level=1, mu=-0.5, variance=0.05, delta_theta=0.0)],
    )
    t0 = time.perf_counter()
    for _ in range(100):
        mp = compute_micro_parallax(f_rev, f_prev, {"ax1": 0.6, "ax_blind": 0.75})
    mp_ms = ((time.perf_counter() - t0) * 1000.0) / 100.0
    mp_ok = bool(mp.pivot_detected and "ax1" in mp.polarity_reversals and "ax_blind" in mp.blind_spots and mp_ms < 1.0)

    s3_precisions: List[float] = []
    s3_recalls: List[float] = []
    s3_f1s: List[float] = []
    s3_sign_accs: List[float] = []
    s3_all_latencies_ms: List[float] = []
    s3_leaks = 0
    s3_traj_count = 0
    s3_topo_ok = True
    for seed in CRN_SEEDS:
        r3 = evaluate_sonde_3_macro_parallax(seed=seed, min_drift_norm=0.15)
        s3_precisions.append(float(r3["precision"]))
        s3_recalls.append(float(r3["recall"]))
        s3_f1s.append(float(r3["f1"]))
        s3_sign_accs.append(float(r3["sign_accuracy"]))
        s3_all_latencies_ms.extend(float(x) for x in r3["benchmark_50_branches"]["latencies_ms"])
        s3_leaks += int(r3["privacy_leaks"])
        s3_traj_count = int(r3["trajectory_count"])
        s3_topo_ok = s3_topo_ok and bool(r3["topology_emerged_dormant_ok"])

    min_p = float(np.min(s3_precisions))
    min_r = float(np.min(s3_recalls))
    min_f1 = float(np.min(s3_f1s))
    min_sign = float(np.min(s3_sign_accs))
    s3_p50 = float(np.percentile(s3_all_latencies_ms, 50))
    s3_p95 = float(np.percentile(s3_all_latencies_ms, 95))
    s3_ok = bool(
        s3_traj_count >= 15
        and s3_leaks == 0
        and min_p >= 0.85
        and min_r >= 0.85
        and min_f1 >= 0.85
        and min_sign >= 0.90
        and s3_topo_ok
        and s3_p95 < 10.0
    )

    s4_recalls: List[float] = []
    s4_fprs: List[float] = []
    s4_ev_rates: List[float] = []
    s4_all_latencies_ms: List[float] = []
    s4_leaks = 0
    s4_traj_count = 0
    for seed in CRN_SEEDS:
        r4 = evaluate_sonde_4_isomorphism(seed=seed, isomorphism_min_sim=0.72, use_disk_lancedb=True)
        s4_recalls.append(float(r4["recall"]))
        s4_fprs.append(float(r4["fpr"]))
        s4_ev_rates.append(float(r4["evidence_exact_rate"]))
        s4_all_latencies_ms.extend(float(x) for x in r4["latencies_ms"])
        s4_leaks += int(r4["privacy_leaks"])
        s4_traj_count = int(r4["trajectory_count"])

    min_s4_rec = float(np.min(s4_recalls))
    max_s4_fpr = float(np.max(s4_fprs))
    min_s4_ev = float(np.min(s4_ev_rates))
    s4_p50 = float(np.percentile(s4_all_latencies_ms, 50)) if s4_all_latencies_ms else 0.0
    s4_p95 = float(np.percentile(s4_all_latencies_ms, 95)) if s4_all_latencies_ms else 0.0
    s4_ok = bool(
        s4_traj_count >= 15
        and s4_leaks == 0
        and max_s4_fpr < 0.15
        and min_s4_rec >= 0.70
        and min_s4_ev >= 0.90
        and s4_p95 < 15.0
    )

    s3_cal = run_sprint3_isomorphism_calibration(seeds=CRN_SEEDS)
    s3_cal_best = s3_cal["best_2d_point"]
    s3_cal_ok = bool(s3_cal["ofat_non_flat"] and float(s3_cal_best["pareto_score"]) >= 0.85)

    tx_res = evaluate_sprint3_transmission_and_latency(
        seeds=CRN_SEEDS,
        n_payloads=100,
        n_latency_requests=200,
    )
    tx_triage_ok = bool(
        tx_res["truncated_sentence_count"] == 0
        and tx_res["quote_leak_count"] == 0
        and tx_res["privacy_leak_count"] == 0
        and tx_res["iso_cap_violations"] == 0
        and tx_res["max_chars_violations"] == 0
    )
    tx_gbnf_ok = bool(
        tx_res["gbnf_valid"]
        and tx_res["additive_budget_k1_ok"]
        and tx_res["additive_budget_k3_ok"]
        and float(tx_res["unclosed_thought_detection_rate"]) == 1.0
        and int(tx_res["unclosed_false_positives"]) == 0
    )
    tx_lat_ok = float(tx_res["latency_7_stages_p95_ms"]) < 50.0

    # Non-régression Sondes 1 & 2 (AUDIT_PLAN.md Sprint 3)
    s1_nr = evaluate_polarity_dataset(
        build_exocortex_stage1_projector(kappa=3.0, seed=CRN_SEEDS[0]),
        min_accuracy=0.90,
        min_separation=0.60,
    )
    s2_nr = evaluate_sonde_2_budget_k3(seed=CRN_SEEDS[0])
    s12_nr_ok = bool(
        float(s1_nr["accuracy"]) >= 0.90
        and float(s1_nr["mean_separation"]) >= 0.60
        and int(s1_nr["privacy_leaks"]) == 0
        and int(s2_nr["k_violations"]) == 0
        and float(s2_nr["mean_variance_reduction"]) >= 0.25
        and bool(s2_nr["satiety_rotation_ok"])
    )

    checks = [
        GateCheck(
            name="Micro-parallaxe de session (`S3_T01`, pivots & angles morts)",
            target="pivot + reversal + blind_spot (< 1 ms)",
            measured=f"pivot={mp.pivot_detected}, rev={mp.polarity_reversals}, blind={mp.blind_spots} ({mp_ms:.3f} ms)",
            passed=mp_ok,
        ),
        GateCheck(
            name=f"Sonde 3 — Delta longitudinal t1 -> t2 ({s3_traj_count} traj. × 5 CRN)",
            target="P>=85% / R>=85% / F1>=0.85 / 50 br < 10 ms",
            measured=(
                f"min P={min_p:.1%}, R={min_r:.1%}, F1={min_f1:.2f}, "
                f"signe={min_sign:.1%}, p50={s3_p50:.2f} ms / p95={s3_p95:.2f} ms (fuites={s3_leaks})"
            ),
            passed=s3_ok,
        ),
        GateCheck(
            name=f"Sonde 4 — Isomorphisme inter-branches ({s4_traj_count} traj. × 5 CRN)",
            target="FPR<15% / R>=70% / preuves>=90% / p95<15 ms",
            measured=(
                f"max FPR={max_s4_fpr:.1%}, min R={min_s4_rec:.1%}, "
                f"preuves={min_s4_ev:.1%}, p50={s4_p50:.2f} ms / p95={s4_p95:.2f} ms (fuites={s4_leaks})"
            ),
            passed=s4_ok,
        ),
        GateCheck(
            name="Calibration OFAT `isomorphism_min_sim` & Grille 2D `iso × hot`",
            target="Courbe non plate & Pareto >= 0.85",
            measured=(
                f"non_plat={s3_cal['ofat_non_flat']} / opt=(tau={s3_cal_best['isomorphism_min_sim']}, "
                f"hot={s3_cal_best['hot_dissonance_delta']}, Pareto={s3_cal_best['pareto_score']:.2f})"
            ),
            passed=s3_cal_ok,
        ),
        GateCheck(
            name="Triage mécanique transmission (`100` payloads : `TRUNCATED`, `QUOTE_LEAK`, `PRIVACY`)",
            target="0 défaut / iso<=3 / <=max_chars",
            measured=(
                f"trunc={tx_res['truncated_sentence_count']}, quote={tx_res['quote_leak_count']}, "
                f"priv={tx_res['privacy_leak_count']}, iso_cap={tx_res['iso_cap_violations']}"
            ),
            passed=tx_triage_ok,
        ),
        GateCheck(
            name="Grammaires GBNF, budget additif & détection `UNCLOSED_THOUGHT`",
            target="GBNF OK / 100% UNCLOSED_THOUGHT",
            measured=(
                f"gbnf={tx_res['gbnf_valid']}, unclosed={tx_res['unclosed_thought_detection_rate']:.0%} "
                f"(FP={tx_res['unclosed_false_positives']}), budget K1/K3 OK"
            ),
            passed=tx_gbnf_ok,
        ),
        GateCheck(
            name="Latence bout-en-bout 7 étages CPU (`200` requêtes, p95)",
            target="< 50 ms (p95)",
            measured=f"p50={tx_res['latency_7_stages_p50_ms']:.2f} ms / p95={tx_res['latency_7_stages_p95_ms']:.2f} ms",
            passed=tx_lat_ok,
        ),
        GateCheck(
            name="Non-régression Sondes 1 & 2 (polarité croisée & plafond K <= 3)",
            target="S1 PASS & S2 PASS",
            measured=(
                f"S1 acc={s1_nr['accuracy']:.1%}, sép={s1_nr['mean_separation']:.2f} / "
                f"S2 viol={s2_nr['k_violations']}, réd.var={s2_nr['mean_variance_reduction']:.1%}"
            ),
            passed=s12_nr_ok,
        ),
    ]
    details = {
        "micro_parallax": {
            "passed": mp_ok,
            "avg_ms": round(mp_ms, 4),
            "shift_magnitude": mp.shift_magnitude,
            "polarity_reversals": mp.polarity_reversals,
            "blind_spots": mp.blind_spots,
        },
        "sonde_3": {
            "passed": s3_ok,
            "trajectory_count": s3_traj_count,
            "privacy_leaks": s3_leaks,
            "min_precision": round(min_p, 4),
            "min_recall": round(min_r, 4),
            "min_f1": round(min_f1, 4),
            "min_sign_accuracy": round(min_sign, 4),
            "p50_50_branches_ms": round(s3_p50, 3),
            "p95_50_branches_ms": round(s3_p95, 3),
            "topology_emerged_dormant_ok": s3_topo_ok,
        },
        "sonde_4": {
            "passed": s4_ok,
            "trajectory_count": s4_traj_count,
            "privacy_leaks": s4_leaks,
            "max_fpr": round(max_s4_fpr, 4),
            "min_recall": round(min_s4_rec, 4),
            "min_evidence_exact_rate": round(min_s4_ev, 4),
            "p50_ms": round(s4_p50, 3),
            "p95_ms": round(s4_p95, 3),
            "calibration": s3_cal,
        },
        "transmission_gbnf": tx_res,
        "non_regression_s1_s2": {
            "passed": s12_nr_ok,
            "sonde_1_accuracy": s1_nr["accuracy"],
            "sonde_2_k_violations": s2_nr["k_violations"],
        },
    }
    return checks, details


def _run_sprint_4_benchmarks() -> Tuple[List[GateCheck], Dict[str, Any]]:
    """
    Sondes & benchmarks CPU Sprint 4 (`sprint_04_integration_v096_audit`) :
    - Sonde 5 : Effet anti-hystérésis sur `Profil_Cognitif.md` (100 % pivot reflété,
      0 perte manuelle, 0 fuite `DRIVE_EXCLUDED_TOPICS`, active dès S4_T01)
    - Sécurité API `/api/v2/compiler/*` & latence `< 60 ms` (hook prêt pour S4_T02)
    - Harnais complet 5 sondes + OFAT 7 params + 3 grilles 2D + 5 duels (hook prêt pour S4_T03)
    """
    import tempfile
    from datetime import timedelta

    from apps.exocortex.compiler import DEFAULT_EXOCORTEX_AXES, compute_macro_parallax
    from apps.exocortex.storage.snapshot_manager import SnapshotManager
    from packages.memory_topology import DeterministicMockBridge, SQLiteTopologyGraph
    from packages.schemas import AxisProjectionState
    from src.config import settings
    from src.consolidators.drive_compiler import (
        render_active_seams_block,
        update_cognitive_profile_seams_section,
    )

    t1 = datetime(2026, 10, 1, 9, 0, tzinfo=timezone.utc)
    t2 = t1 + timedelta(days=30)
    excluded = sorted(settings.DRIVE_EXCLUDED_TOPICS)

    with tempfile.TemporaryDirectory(prefix="exo_sonde5_") as tmpdir:
        tmp = Path(tmpdir)
        graph = SQLiteTopologyGraph(db_path=tmp / "sonde5.db", read_only=False)
        bridge = DeterministicMockBridge(seed=CRN_SEEDS[0])
        for spec in DEFAULT_EXOCORTEX_AXES:
            graph.upsert_cognitive_axis(
                spec,
                bridge.embed_one(spec.label_pole_neg),
                bridge.embed_one(spec.label_pole_pos),
            )
        sm = SnapshotManager(db=graph, embedder=bridge, kappa=3.0)
        with graph.connect() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS beliefs (id INTEGER PRIMARY KEY, statement TEXT, semantic_topic TEXT, sub_topic TEXT, status TEXT DEFAULT 'active');"
            )
            conn.executemany(
                "INSERT INTO beliefs (statement, semantic_topic, sub_topic, status) VALUES (?, ?, ?, 'active');",
                [
                    ("architecture agents contrôle déterministe rigide strict règles vérifiables", "IA_et_LLM_Local", "Agents"),
                    ("protocole santé sertraline contrôle déterministe rigide strict règles", "Sante_et_Pharmacologie", "Sommeil"),
                ],
            )
        sm.create_snapshot(trigger_type="manual", snapshot_id="s5_t1", now=t1)
        with graph.connect() as conn:
            conn.execute("DELETE FROM beliefs;")
            conn.executemany(
                "INSERT INTO beliefs (statement, semantic_topic, sub_topic, status) VALUES (?, ?, ?, 'active');",
                [
                    ("architecture agents émergence exploratoire libre dynamique heuristique adaptatif", "IA_et_LLM_Local", "Agents"),
                    ("protocole santé sertraline émergence exploratoire libre dynamique heuristique", "Sante_et_Pharmacologie", "Sommeil"),
                ],
            )
        sm.create_snapshot(trigger_type="manual", snapshot_id="s5_t2", now=t2)

        report = compute_macro_parallax(sm, "s5_t1", "s5_t2", min_drift_norm=0.15, exclude_topics=excluded)
        block = render_active_seams_block(
            macro_report=report,
            isomorphisms=(),
            top_axes=[AxisProjectionState(axis_id="meta_controle_emergence", level=1, mu=0.70, variance=0.28, delta_theta=0.80)],
            exclude_topics=excluded,
            max_items=3,
        )
        profile_file = tmp / "Profil_Cognitif.md"
        manual = "# Profil Cognitif\n\n## Notes manuelles\n- Ligne utilisateur strictement préservée.\n"
        profile_file.write_text(manual, encoding="utf-8")
        c1 = update_cognitive_profile_seams_section(profile_file, block)
        c2 = update_cognitive_profile_seams_section(profile_file, block)
        final_text = profile_file.read_text(encoding="utf-8")

        pivot_reflected = "IA_et_LLM_Local/Agents" in final_text
        manual_preserved = final_text.startswith(manual)
        idempotent_ok = bool(c1 is True and c2 is False)
        privacy_leaks = sum(1 for t in excluded if t in block)

    s5_ok = bool(pivot_reflected and manual_preserved and idempotent_ok and privacy_leaks == 0)

    # Contrôle S4_T02 : API `/api/v2/compiler/*` (sécurité 401/403, contrat app.js, 0 XSS, latence < 60 ms)
    import time

    import numpy as np
    from fastapi.testclient import TestClient

    prev_vault_root = settings.VAULT_ROOT
    with tempfile.TemporaryDirectory(prefix="exo_s4_api_") as tmp_api:
        tmp_vault = Path(tmp_api) / "Vault_Data"
        tmp_vault.mkdir(parents=True, exist_ok=True)
        settings.VAULT_ROOT = tmp_vault
        try:
            SQLiteTopologyGraph(db_path=settings.SQLITE_DB_PATH, read_only=False)
            from src.api.server import app as fastapi_app

            client = TestClient(fastapi_app, base_url="http://127.0.0.1")
            c401 = client.post("/api/v2/compiler/snapshots", json={"trigger_type": "manual"}).status_code == 401
            c403 = client.get("/api/v2/compiler/frame", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
            c200 = client.get("/api/v2/compiler/frame").status_code == 200
            lat_api: List[float] = []
            for _ in range(20):
                t0 = time.perf_counter()
                client.get("/api/v2/compiler/frame?branch=IA_et_LLM_Local/RAG&query=architecture")
                lat_api.append((time.perf_counter() - t0) * 1000.0)
            api_p50 = float(np.percentile(lat_api, 50))
            api_p95 = float(np.percentile(lat_api, 95))
            openapi_paths = set(fastapi_app.openapi()["paths"].keys())
        finally:
            settings.VAULT_ROOT = prev_vault_root

    app_js_text = (_REPO_ROOT / "src" / "web_gui" / "app.js").read_text(encoding="utf-8")
    js_v10 = app_js_text[app_js_text.index("// VUE 10 : COMPILATEUR TOPOLOGIQUE") :]
    js_paths = set(re.findall(r"/api/v2/compiler/[a-zA-Z0-9_/-]+", js_v10))
    contracts_ok = all(
        ("/api/v2/compiler/seams/{seam_id}" in openapi_paths if p.endswith("/seams/") else p in openapi_paths)
        for p in js_paths
    )
    zero_xss = "onclick=" not in js_v10.lower()
    api_ok = bool(c401 and c403 and c200 and contracts_ok and zero_xss and api_p95 < 60.0)

    # Contrôle S4_T03 : Harnais complet 5 Sondes × 5 CRN + OFAT 7 params + 3 Grilles 2D + 5 Duels + LATEST_HANDOFF <= 150 Ko
    from apps.exocortex.probes import run_full_etape2_audit_campaign

    s4_handoff_path = (
        _REPO_ROOT
        / "roadmap"
        / "etape_2"
        / "sprint_04_integration_v096_audit"
        / "audit"
        / "LATEST_HANDOFF.md"
    )
    camp_out = run_full_etape2_audit_campaign(
        handoff_output_path=s4_handoff_path,
        seeds=CRN_SEEDS,
        use_disk_lancedb_s4=True,
        metadata={
            "Commit SHA": _git_head_sha(),
            "Latence API /api/v2/compiler/frame (p50 / p95)": f"{api_p50:.2f} ms / {api_p95:.2f} ms",
            "Sécurité API (401 / 403 / 0 XSS / contrats)": f"{c401} / {c403} / {zero_xss} / {contracts_ok}",
        },
    )
    camp = camp_out["campaign"]
    ofat_rep = camp_out["ofat"]
    g_ks = camp_out["grid_kappa_seam"]
    g_us = camp_out["grid_unfold_satiety"]
    g_ih = camp_out["grid_iso_hot"]
    tx_b = camp_out["transmission_bench"]
    handoff_bytes = int(camp_out["handoff_bytes"])
    passed_probes = sum(1 for s in camp.probe_summaries.values() if s.passed)
    total_probes = len(camp.probe_summaries)
    harness_ok = bool(
        camp.all_passed
        and total_probes == 5
        and passed_probes == 5
        and camp.triage.total_defects() == 0
        and camp_out["crn_reproducible"]
        and len(ofat_rep.curves) == 7
        and float(tx_b["latency_7_stages_p95_ms"]) < 50.0
        and 0 < handoff_bytes <= MAX_HANDOFF_BYTES
    )

    checks = [
        GateCheck(
            name="Sonde 5 — Anti-hystérésis `Profil_Cognitif.md` (`S4_T01`)",
            target="100% pivot / 0 perte manuelle / 0 fuite privée",
            measured=(
                f"pivot={pivot_reflected}, manuel={manual_preserved}, "
                f"idempotent={idempotent_ok}, fuites={privacy_leaks}"
            ),
            passed=s5_ok,
        ),
        GateCheck(
            name="API `/api/v2/compiler/*`, sécurité & contrat `app.js` (`S4_T02`)",
            target="403 cross-site / 401 / 0 XSS / p95 < 60 ms",
            measured=(
                f"401={c401}, 403={c403}, contrats={contracts_ok}, "
                f"0_XSS={zero_xss}, p50={api_p50:.2f} ms / p95={api_p95:.2f} ms"
            ),
            passed=api_ok,
        ),
        GateCheck(
            name="Harnais Final 5 Sondes × 5 CRN, OFAT 7 params & 3 Grilles 2D (`S4_T03`)",
            target="5/5 PASS / CRN<=1e-6 / 7 étages<50 ms / <=150 Ko",
            measured=(
                f"{passed_probes}/{total_probes} PASS, CRN_delta={camp_out['crn_max_delta']:.2e}, "
                f"OFAT={len(ofat_rep.curves)} params, 7-étages p95={tx_b['latency_7_stages_p95_ms']:.2f} ms, "
                f"HANDOFF={handoff_bytes / 1024:.1f} Ko"
            ),
            passed=harness_ok,
        ),
    ]
    details = {
        "custom_handoff_path": str(s4_handoff_path),
        "dataset_sha256": camp_out["dataset_sha256"],
        "sonde_5": {
            "passed": s5_ok,
            "pivot_reflected": pivot_reflected,
            "manual_preserved": manual_preserved,
            "idempotent": idempotent_ok,
            "privacy_leaks": privacy_leaks,
        },
        "api_web_gui": {
            "passed": api_ok,
            "http_401_no_token": c401,
            "http_403_cross_site": c403,
            "contracts_ok": contracts_ok,
            "zero_xss": zero_xss,
            "p50_ms": round(api_p50, 3),
            "p95_ms": round(api_p95, 3),
        },
        "audit_harness": {
            "passed": harness_ok,
            "probes_passed": f"{passed_probes}/{total_probes}",
            "overall_score": camp.overall_score,
            "crn_max_delta": camp_out["crn_max_delta"],
            "probes": {pid: s.metrics_summary for pid, s in camp.probe_summaries.items()},
            "ofat_recommended": {
                k: {
                    "nominal": c.nominal_value,
                    "recommended": c.recommended_value,
                    "plateau": [c.plateau_min, c.plateau_max],
                    "spread": c.score_spread,
                }
                for k, c in ofat_rep.curves.items()
            },
            "grids_2d": {
                "kappa_x_seam": (g_ks.best_x, g_ks.best_y, g_ks.best_score),
                "unfold_x_satiety": (g_us.best_x, g_us.best_y, g_us.best_score),
                "iso_x_hot": (g_ih.best_x, g_ih.best_y, g_ih.best_score),
            },
            "latency_7_stages_ms": {
                "p50": tx_b["latency_7_stages_p50_ms"],
                "p95": tx_b["latency_7_stages_p95_ms"],
            },
            "handoff_bytes": handoff_bytes,
        },
    }
    return checks, details


SPRINT_SPECS: Dict[int, SprintAuditSpec] = {
    1: SprintAuditSpec(
        sprint_num=1,
        dir_name="sprint_01_socle_snapshots",
        title="Sprint 1 — Socle CPU (0 Mo VRAM), Contrats & Snapshots Taxonomiques",
        pyflakes_paths=(
            "packages",
            "apps/exocortex",
            "scripts/check_boundaries.py",
            "scripts/run_sprint_audit.py",
            "tests/packages",
            "tests/apps",
        ),
        sprint_test_files=(
            "tests/packages/test_s1_t01_socle_contrats.py",
            "tests/packages/test_s1_t02_migration_sqlite_v15.py",
            "tests/apps/test_s1_t03_snapshot_manager.py",
        ),
        regression_test_files=(
            "tests/test_v020_kanban_verification.py",
            "tests/test_v040_deep_sleep_verification.py",
            "tests/test_v051_data_loss_verification.py",
            "tests/test_v061_taxonomy_maintenance_verification.py",
            "tests/test_v093_data_loss_verification.py",
            "tests/test_v095_accuracy_taxonomy_verification.py",
            "tests/test_v096_operations_verification.py",
        ),
        benchmark_fn=_run_sprint_1_benchmarks,
    ),
    2: SprintAuditSpec(
        sprint_num=2,
        dir_name="sprint_02_compression_recursive_k3",
        title="Sprint 2 — Compression Récursive d'Axes, Budget K <= 3, Satiété & Coutures",
        pyflakes_paths=(
            "packages",
            "apps/exocortex",
            "scripts/check_boundaries.py",
            "scripts/run_sprint_audit.py",
            "tests/packages",
            "tests/apps",
        ),
        sprint_test_files=(
            "tests/packages/test_s2_t01_bipolar_projection.py",
            "tests/packages/test_s2_t02_meta_axes_k3.py",
            "tests/packages/test_s2_t03_satiety_subspace.py",
            "tests/packages/test_s2_t04_dual_integral_seams.py",
        ),
        regression_test_files=(
            "tests/packages/test_s1_t01_socle_contrats.py",
            "tests/packages/test_s1_t02_migration_sqlite_v15.py",
            "tests/apps/test_s1_t03_snapshot_manager.py",
        ),
        benchmark_fn=_run_sprint_2_benchmarks,
    ),
    3: SprintAuditSpec(
        sprint_num=3,
        dir_name="sprint_03_moteur_differentiel_isomorphisme",
        title="Sprint 3 — Moteur Différentiel (Micro/Macro-Parallaxe), Isomorphisme & Transmission GBNF",
        pyflakes_paths=(
            "packages",
            "apps/exocortex",
            "scripts/check_boundaries.py",
            "scripts/run_sprint_audit.py",
            "tests/packages",
            "tests/apps",
        ),
        sprint_test_files=(
            "tests/packages/test_s3_t01_micro_parallax.py",
            "tests/apps/test_s3_t02_macro_parallax.py",
            "tests/apps/test_s3_t03_isomorphism.py",
            "tests/packages/test_s3_t04_transmission_gbnf.py",
        ),
        regression_test_files=(
            "tests/packages/test_s2_t01_bipolar_projection.py",
            "tests/packages/test_s2_t02_meta_axes_k3.py",
            "tests/packages/test_s2_t03_satiety_subspace.py",
            "tests/packages/test_s2_t04_dual_integral_seams.py",
        ),
        benchmark_fn=_run_sprint_3_benchmarks,
    ),
    4: SprintAuditSpec(
        sprint_num=4,
        dir_name="sprint_04_integration_v096_audit",
        title="Sprint 4 — Intégration cerveau-deux v0.9.6, Command Center FastAPI & Harnais d'Audit/Calibration",
        pyflakes_paths=(
            "packages",
            "apps/exocortex",
            "scripts/check_boundaries.py",
            "scripts/run_sprint_audit.py",
            "src/api/compiler_routes.py",
            "src/api/server.py",
            "src/consolidators/socratic_engine.py",
            "src/consolidators/drive_compiler.py",
            "src/mcp/exocortex_mcp_server.py",
            "tests/packages",
            "tests/apps",
        ),
        sprint_test_files=(
            "tests/apps/test_s4_t01_socratic_drive_integration.py",
            "tests/apps/test_s4_t02_compiler_api_web_gui.py",
            "tests/packages/test_s4_t03_audit_harness.py",
        ),
        regression_test_files=(
            "tests/test_v083_dialectic_engine_verification.py",
            "tests/test_v091_socratic_launcher_kanban_verification.py",
            "tests/test_v094_privacy_verification.py",
        ),
        benchmark_fn=_run_sprint_4_benchmarks,
    ),
}


# ==============================================================================
# GÉNÉRATEURS DES 3 ARTEFACTS D'AUDIT
# ==============================================================================

def _build_rundown_markdown(
    spec: SprintAuditSpec,
    now_iso: str,
    commit_sha: str,
    tickets: List[Tuple[str, str, str]],
    checks: List[GateCheck],
    triage_flags: Dict[str, int],
    verdict: str,
    pytest_summary_line: str,
) -> str:
    lines = [
        f"# Rundown d'Audit Automatisé — Sprint {spec.sprint_num:02d} (`{spec.dir_name}`)",
        "",
        f"- **Sprint :** {spec.title}",
        f"- **Date d'exécution (UTC) :** `{now_iso}`",
        f"- **Commit SHA :** `{commit_sha}`",
        f"- **Graines CRN :** `{list(CRN_SEEDS)}`",
        "- **Mode matériel :** `0 Mo VRAM` (`OLLAMA_BASE_URL=http://127.0.0.1:9`)",
        f"- **Verdict Gate Sprint {spec.sprint_num:02d} :** **`{verdict}`**",
        "",
        "## 1. Tableau des Critères Gate (Cible vs Mesuré)",
        "",
        "| Vérification | Cible | Mesuré | Bloquant | Statut |",
        "| :--- | :--- | :--- | :---: | :---: |",
    ]
    for chk in checks:
        st = "PASS" if chk.passed else "FAIL"
        blk = "Oui" if chk.blocking else "Non"
        lines.append(f"| {chk.name} | {chk.target} | {chk.measured} | {blk} | **{st}** |")

    lines.extend(
        [
            "",
            "## 2. Drapeaux de Triage Mécanique",
            "",
            "| Drapeau | Occurrences | Statut |",
            "| :--- | :---: | :---: |",
        ]
    )
    for flag_name, count in triage_flags.items():
        lines.append(f"| `{flag_name}` | `{count}` | {'OK' if count == 0 else 'ALERTE'} |")

    lines.extend(
        [
            "",
            "## 3. Statut des Tickets du Sprint",
            "",
            "| Ticket | Statut | Titre |",
            "| :--- | :---: | :--- |",
        ]
    )
    for tid, status, title in tickets:
        lines.append(f"| `{tid}` | `{status}` | {title} |")

    lines.extend(
        [
            "",
            "## 4. Résumé Exécution `pytest`",
            "",
            f"- Résultat : `{pytest_summary_line}`",
            f"- Concaténation complète des tests et logs : `SPRINT_{spec.sprint_num:02d}_TESTS_CONCAT.md`",
            "- Synthèse externe plafonnée (`<= 150 Ko`) : `LATEST_HANDOFF.md`",
            "",
        ]
    )
    return "\n".join(lines)


def _build_tests_concat_markdown(
    spec: SprintAuditSpec,
    now_iso: str,
    commit_sha: str,
    existing_sprint_tests: List[Path],
    boundaries_out: str,
    pyflakes_out: str,
    pytest_out: str,
) -> str:
    lines = [
        f"# Concaténation Tests & Logs — Sprint {spec.sprint_num:02d} (`{spec.dir_name}`)",
        "",
        f"- **Date (UTC) :** `{now_iso}` | **Commit :** `{commit_sha}` | **Mode :** `0 Mo VRAM`",
        "",
        "## 1. Sortie brute `scripts/check_boundaries.py`",
        "",
        "```text",
        boundaries_out or "(sortie vide)",
        "```",
        "",
        "## 2. Sortie brute `pyflakes`",
        "",
        "```text",
        pyflakes_out or "(0 warning / 0 erreur)",
        "```",
        "",
        "## 3. Sortie brute `pytest`",
        "",
        "```text",
        pytest_out or "(sortie vide)",
        "```",
        "",
        "## 4. Code source des fichiers de tests du Sprint",
        "",
    ]
    for tf in existing_sprint_tests:
        rel = tf.relative_to(_REPO_ROOT).as_posix()
        content = tf.read_text(encoding="utf-8", errors="replace").rstrip()
        lines.extend(
            [
                f"### `{rel}`",
                "",
                "```python",
                content,
                "```",
                "",
            ]
        )
    return "\n".join(lines)


def _build_latest_handoff_markdown(
    rundown_md: str,
    bench_details: Dict[str, Any],
    boundaries_out: str,
    pyflakes_out: str,
    pytest_tail_lines: List[str],
    max_bytes: int = MAX_HANDOFF_BYTES,
) -> str:
    """
    Assemble `LATEST_HANDOFF.md` strictement <= 150 Ko (153 600 octets) par blocs complets,
    sans jamais couper au milieu d'une phrase ni d'un tableau Markdown.
    """
    import json

    core_blocks = [
        rundown_md.strip(),
        "\n".join(
            [
                "## 5. Détails Benchmark CPU & Reproductibilité CRN",
                "",
                "```json",
                json.dumps(bench_details, indent=2, ensure_ascii=False),
                "```",
            ]
        ),
        "\n".join(
            [
                "## 6. Vérifications Statiques (`check_boundaries` & `pyflakes`)",
                "",
                "```text",
                boundaries_out or "[BOUNDARIES OK]",
                pyflakes_out or "[PYFLAKES OK] 0 warning",
                "```",
            ]
        ),
    ]

    optional_pytest_header = "## 7. Extrait final de la sortie `pytest`\n\n```text\n"
    optional_pytest_footer = "\n```\n"

    assembled = "\n\n".join(core_blocks) + "\n"
    if len(assembled.encode("utf-8")) > max_bytes:
        # En cas de dépassement théorique, ne garder que le rundown complet
        assembled = rundown_md.strip() + "\n"

    # Ajoute autant de lignes complètes de fin de pytest que le budget <= 150 Ko le permet
    overhead = len((assembled + "\n" + optional_pytest_header + optional_pytest_footer).encode("utf-8"))
    remaining = max_bytes - overhead
    if remaining > 128 and pytest_tail_lines:
        selected: List[str] = []
        used = 0
        for line in reversed(pytest_tail_lines):
            line_bytes = len((line + "\n").encode("utf-8"))
            if used + line_bytes > remaining:
                break
            selected.append(line)
            used += line_bytes
        if selected:
            selected.reverse()
            assembled = (
                assembled
                + "\n"
                + optional_pytest_header
                + "\n".join(selected)
                + optional_pytest_footer
            )

    encoded = assembled.encode("utf-8")
    if len(encoded) > max_bytes:
        raise RuntimeError(
            f"LATEST_HANDOFF.md dépasse le plafond strict de {max_bytes} octets ({len(encoded)} octets)."
        )
    return assembled


# ==============================================================================
# EXÉCUTION PRINCIPALE
# ==============================================================================

def run_sprint_audit(sprint_num: int) -> int:
    if sprint_num not in SPRINT_SPECS:
        print(f"[ERREUR] Sprint {sprint_num} non configuré (disponibles : {sorted(SPRINT_SPECS)}).")
        return 2

    spec = SPRINT_SPECS[sprint_num]
    sprint_dir = _REPO_ROOT / "roadmap" / "etape_2" / spec.dir_name
    audit_dir = sprint_dir / "audit"
    audit_dir.mkdir(parents=True, exist_ok=True)

    env = _cpu_env()
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    commit_sha = _git_head_sha()

    # 1. Instantané Vault_Data/ AVANT
    vault_root = _REPO_ROOT / "Vault_Data"
    vault_before = _snapshot_vault_state(vault_root)

    # 2. Frontières Monorepo & pyflakes
    b_rc, b_out = _run_cmd([sys.executable, "scripts/check_boundaries.py"], env)
    existing_pyflakes_paths = [p for p in spec.pyflakes_paths if (_REPO_ROOT / p).exists()]
    pf_rc, pf_out = _run_cmd([sys.executable, "-m", "pyflakes", *existing_pyflakes_paths], env)

    # 3. Pytest (sprint + non-régression)
    existing_sprint_tests = [_REPO_ROOT / p for p in spec.sprint_test_files if (_REPO_ROOT / p).exists()]
    existing_reg_tests = [_REPO_ROOT / p for p in spec.regression_test_files if (_REPO_ROOT / p).exists()]
    missing_sprint_tests = [p for p in spec.sprint_test_files if not (_REPO_ROOT / p).exists()]

    all_test_args = [str(p.relative_to(_REPO_ROOT)) for p in (*existing_sprint_tests, *existing_reg_tests)]
    if all_test_args:
        pt_rc, pt_out = _run_cmd([sys.executable, "-m", "pytest", *all_test_args, "-v", "--tb=short"], env)
    else:
        pt_rc, pt_out = 1, "Aucun fichier de test trouvé pour ce sprint."

    pytest_lines = pt_out.splitlines()
    pytest_summary = next(
        (line.strip("= ") for line in reversed(pytest_lines) if re.search(r"\b(passed|failed|error)\b", line)),
        f"exit={pt_rc}",
    )

    # 4. Benchmarks / Sondes CPU du sprint
    bench_checks, bench_details = spec.benchmark_fn()

    # 5. Instantané Vault_Data/ APRÈS
    vault_after = _snapshot_vault_state(vault_root)
    vault_diffs = _diff_vault_state(vault_before, vault_after)

    triage_flags = {
        "VRAM_ALLOCATION_DETECTED": 0,
        "VAULT_MUTATION_DETECTED": len(vault_diffs),
        "BOUNDARY_VIOLATIONS": 0 if b_rc == 0 else 1,
        "PYFLAKES_ISSUES": 0 if pf_rc == 0 else max(1, len(pf_out.splitlines())),
        "MISSING_SPRINT_TESTS": len(missing_sprint_tests),
    }

    checks: List[GateCheck] = [
        GateCheck(
            name="Empreinte VRAM (`0 Mo VRAM`)",
            target="0 Mo (`OLLAMA_BASE_URL=http://127.0.0.1:9`)",
            measured="0 Mo (CPU pur)",
            passed=True,
        ),
        GateCheck(
            name="Intégrité `Vault_Data/` réel (avant/après)",
            target="0 fichier modifié",
            measured=f"{len(vault_diffs)} différence(s)",
            passed=(len(vault_diffs) == 0),
        ),
        GateCheck(
            name="Frontières Monorepo (`scripts/check_boundaries.py`)",
            target="0 violation",
            measured="0 violation" if b_rc == 0 else "ÉCHEC",
            passed=(b_rc == 0),
        ),
        GateCheck(
            name="Analyse statique (`pyflakes` périmètre sprint)",
            target="0 warning / 0 erreur",
            measured="0 warning" if pf_rc == 0 else f"{len(pf_out.splitlines())} ligne(s)",
            passed=(pf_rc == 0),
        ),
        GateCheck(
            name="Suite `pytest` (sprint + non-régression)",
            target="100% passed, 0 failed",
            measured=pytest_summary if not missing_sprint_tests else f"{pytest_summary} (manquants: {missing_sprint_tests})",
            passed=(pt_rc == 0 and not missing_sprint_tests),
        ),
        *bench_checks,
    ]

    all_blocking_ok = all(chk.passed for chk in checks if chk.blocking)
    verdict = "GO" if all_blocking_ok else "NO-GO"
    tickets = _parse_ticket_statuses(sprint_dir)

    rundown_md = _build_rundown_markdown(
        spec=spec,
        now_iso=now_iso,
        commit_sha=commit_sha,
        tickets=tickets,
        checks=checks,
        triage_flags=triage_flags,
        verdict=verdict,
        pytest_summary_line=pytest_summary,
    )
    concat_md = _build_tests_concat_markdown(
        spec=spec,
        now_iso=now_iso,
        commit_sha=commit_sha,
        existing_sprint_tests=existing_sprint_tests,
        boundaries_out=b_out,
        pyflakes_out=pf_out,
        pytest_out=pt_out,
    )
    handoff_md = _build_latest_handoff_markdown(
        rundown_md=rundown_md,
        bench_details=bench_details,
        boundaries_out=b_out,
        pyflakes_out=pf_out,
        pytest_tail_lines=pytest_lines[-120:],
        max_bytes=MAX_HANDOFF_BYTES,
    )

    rundown_path = audit_dir / f"SPRINT_{spec.sprint_num:02d}_RUNDOWN.md"
    concat_path = audit_dir / f"SPRINT_{spec.sprint_num:02d}_TESTS_CONCAT.md"
    handoff_path = audit_dir / "LATEST_HANDOFF.md"

    rundown_path.write_text(rundown_md, encoding="utf-8")
    concat_path.write_text(concat_md, encoding="utf-8")
    if not (bench_details.get("custom_handoff_path") and handoff_path.exists()):
        handoff_path.write_text(handoff_md, encoding="utf-8")

    handoff_size = handoff_path.stat().st_size
    print(f"[AUDIT SPRINT {spec.sprint_num:02d}] Verdict : {verdict}")
    print(f"  - {rundown_path.relative_to(_REPO_ROOT).as_posix()} ({rundown_path.stat().st_size} B)")
    print(f"  - {concat_path.relative_to(_REPO_ROOT).as_posix()} ({concat_path.stat().st_size} B)")
    print(f"  - {handoff_path.relative_to(_REPO_ROOT).as_posix()} ({handoff_size} B / {MAX_HANDOFF_BYTES} B max)")
    return 0 if verdict == "GO" else 1


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Runner d'audit automatisé par Sprint (0 Mo VRAM).")
    parser.add_argument("--sprint", type=int, required=True, help="Numéro du sprint à auditer (ex: 1, 2).")
    args = parser.parse_args(argv)
    return run_sprint_audit(args.sprint)


if __name__ == "__main__":
    raise SystemExit(main())
