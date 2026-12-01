"""
Tests hermétiques du ticket S3_T03 — Transfert par isomorphisme inter-branches via LanceDB CPU
(`Iso(B -> B')`), auto-exclusion stricte (même branche / parent / enfant), rejet des pièges
lexicaux, qualification `high`/`medium` + plafond `max_alerts <= 3`, filtrage confidentialité
`exclude_topics`, persistance non bloquante `seams_log` (`seam_type = 'isomorphism'`),
Sonde 4 (`FPR < 15%`, `R >= 70%`, `< 15 ms` CPU) et calibration OFAT / Grille 2D (`0 Mo VRAM`).
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import numpy as np

from apps.exocortex.compiler import (
    BranchMacroDelta,
    detect_cross_branch_isomorphisms,
    evaluate_sonde_4_isomorphism,
    run_sprint3_isomorphism_calibration,
)
from apps.exocortex.storage.lancedb_adapter import LanceDBAdapter, is_same_taxonomic_lineage
from packages.memory_topology import DeterministicMockBridge, SQLiteTopologyGraph, l2_normalize
from packages.schemas import BipolarAxisSpec, CompilerHyperparams
from scripts.check_boundaries import verify_import_boundaries

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _make_delta(
    node_path: str,
    delta_vec: np.ndarray,
    axis_id: str = "meta_controle_emergence",
) -> BranchMacroDelta:
    return BranchMacroDelta(
        node_path=node_path,
        node_level=2 if "/" in node_path else 1,
        snapshot_t1="snap_t1",
        snapshot_t2="snap_t2",
        branch_drift_norm=round(float(np.linalg.norm(delta_vec)), 6),
        cosine_stability=0.5,
        primary_shifted_axis=axis_id,
        axis_polarity_deltas={axis_id: 0.75},
        axis_variance_deltas={axis_id: 0.0},
        belief_count_delta=1,
        delta_vector=delta_vec.astype(np.float32).tolist(),
    )


def test_lineage_exclusion_threshold_and_max_alerts_cap():
    rng = np.random.default_rng(101)
    base = l2_normalize(rng.normal(size=1024).astype(np.float32))
    orth = rng.normal(size=1024).astype(np.float32)
    orth = l2_normalize(orth - float(np.dot(orth, base)) * base)

    assert is_same_taxonomic_lineage("IA_et_LLM_Local/Agents", "IA_et_LLM_Local/Agents") is True
    assert is_same_taxonomic_lineage("IA_et_LLM_Local/Agents", "IA_et_LLM_Local") is True
    assert is_same_taxonomic_lineage("IA_et_LLM_Local", "IA_et_LLM_Local/Agents") is True
    assert is_same_taxonomic_lineage("IA_et_LLM_Local/Agents", "IA_et_LLM_Local/RAG") is False

    src_delta = _make_delta("IA_et_LLM_Local/Agents", 0.90 * base)

    # 1 même branche, 1 parent direct, 1 enfant direct, 1 sous le seuil, 1 trop faible en norme,
    # + 5 vrais candidats valides (dont certains 'high' >= 0.84 et certains 'medium' in [0.72, 0.84))
    def _mix(cos_val: float, scale: float = 0.80) -> np.ndarray:
        return scale * (cos_val * base + float(np.sqrt(max(0.0, 1.0 - cos_val * cos_val))) * orth)

    candidates: Dict[str, np.ndarray] = {
        "IA_et_LLM_Local/Agents": 0.90 * base,          # self -> exclu
        "IA_et_LLM_Local": 0.90 * base,                 # parent immédiat -> exclu
        "IA_et_LLM_Local/Agents/Sub": 0.90 * base,      # enfant immédiat -> exclu
        "Dev_et_Architecture_Tech/BelowThr": _mix(0.60),  # < tau_iso=0.72 -> exclu
        "Dev_et_Architecture_Tech/Static": 0.05 * base,   # norme < min_delta_norm -> exclu
        "Gaming_et_GameDesign/Sim_High1": _mix(0.95),
        "Philo_et_Epistemologie/Methode_High2": _mix(0.88),
        "Design_et_UX/Systemes_Med1": _mix(0.76),
        "Operations_et_Infra/CI_Med2": _mix(0.74),
        "Science_et_Systemes/Cyber_Med3": _mix(0.73),
    }

    alerts = detect_cross_branch_isomorphisms(
        source_delta=src_delta,
        candidate_branch_deltas=candidates,
        lancedb_adapter=None,
        params=CompilerHyperparams(isomorphism_min_sim=0.72),
        max_alerts=10,  # doit être plafonné à 3
    )

    assert len(alerts) == 3
    assert [a.target_branch for a in alerts] == [
        "Gaming_et_GameDesign/Sim_High1",
        "Philo_et_Epistemologie/Methode_High2",
        "Design_et_UX/Systemes_Med1",
    ]
    assert alerts[0].confidence == "high"
    assert alerts[1].confidence == "high"
    assert alerts[2].confidence == "medium"
    assert all(not is_same_taxonomic_lineage(src_delta.node_path, a.target_branch) for a in alerts)


def test_real_lancedb_disk_privacy_filtering_and_non_blocking_seams_log(tmp_path):
    import lancedb

    rng = np.random.default_rng(202)
    base = l2_normalize(rng.normal(size=1024).astype(np.float32))
    src_delta = _make_delta("IA_et_LLM_Local/Compilateur", 0.85 * base)

    # Table LanceDB réelle dans tmp_path (0 Mo VRAM, Vault_Data/ intact)
    db_dir = tmp_path / "lancedb_iso"
    ldb = lancedb.connect(str(db_dir))
    ldb.create_table(
        "concepts",
        data=[
            {
                "id": "ev_parent_leak",
                "title": "Parent",
                "semantic_topic": "IA_et_LLM_Local",
                "sub_topic": "",
                "vector": base.tolist(),
            },
            {
                "id": "ev_private_sante",
                "title": "Privé",
                "semantic_topic": "Sante_et_Pharmacologie",
                "sub_topic": "Sommeil",
                "vector": base.tolist(),
            },
            {
                "id": "ev_game_1",
                "title": "Preuve Jeu 1",
                "semantic_topic": "Gaming_et_GameDesign",
                "sub_topic": "Simulation",
                "vector": base.tolist(),
            },
            {
                "id": "ev_game_2",
                "title": "Preuve Jeu 2",
                "semantic_topic": "Gaming_et_GameDesign",
                "sub_topic": "Simulation",
                "vector": base.tolist(),
            },
        ],
        mode="overwrite",
    )
    adapter = LanceDBAdapter(store_dir=db_dir, table_name="concepts")

    # Vérifie que LanceDBAdapter.query_by_vector exclut aussi le parent direct
    raw_hits = adapter.query_by_vector(
        base,
        top_k=10,
        exclude_branch="IA_et_LLM_Local/Compilateur",
        exclude_topics=["Sante_et_Pharmacologie"],
    )
    hit_ids = [h["id"] for h in raw_hits]
    assert "ev_parent_leak" not in hit_ids
    assert "ev_private_sante" not in hit_ids
    assert "ev_game_1" in hit_ids

    # SQLite v15 en lecture seule vs écriture pour seams_log (`seam_type = 'isomorphism'`)
    graph_rw = SQLiteTopologyGraph(db_path=tmp_path / "iso_seams.db", read_only=False)
    bridge = DeterministicMockBridge(seed=101)
    graph_rw.upsert_cognitive_axis(
        BipolarAxisSpec(
            axis_id="meta_controle_emergence",
            short_label="Contrôle déterministe vs émergence",
            label_pole_neg="Contrôle",
            label_pole_pos="Émergence",
        ),
        bridge.embed_one("Contrôle"),
        bridge.embed_one("Émergence"),
    )
    graph_ro = SQLiteTopologyGraph(db_path=tmp_path / "iso_seams.db", read_only=True)

    cand_deltas = {
        "Sante_et_Pharmacologie/Sommeil": 0.95 * base,   # privé -> exclu
        "Gaming_et_GameDesign/Simulation": 0.90 * base,  # public -> détecté
    }

    # Source privée -> aucune alerte émise
    priv_src = _make_delta("Sante_et_Pharmacologie/Sommeil", 0.90 * base)
    assert detect_cross_branch_isomorphisms(
        source_delta=priv_src,
        candidate_branch_deltas=cand_deltas,
        lancedb_adapter=adapter,
        exclude_topics=["Sante_et_Pharmacologie"],
    ) == []

    # Appel lecture seule : non bloquant
    alerts_ro = detect_cross_branch_isomorphisms(
        source_delta=src_delta,
        candidate_branch_deltas=cand_deltas,
        lancedb_adapter=adapter,
        exclude_topics=["Sante_et_Pharmacologie"],
        db=graph_ro,
        persist_seams=True,
    )
    assert len(alerts_ro) == 1
    assert alerts_ro[0].target_branch == "Gaming_et_GameDesign/Simulation"
    assert set(alerts_ro[0].supporting_evidence_ids) == {"ev_game_1", "ev_game_2"}
    assert graph_ro.list_seams() == []

    # Appel écriture : enregistre dans seams_log (`seam_type = 'isomorphism'`)
    now_dt = datetime(2026, 12, 1, 2, 0, tzinfo=timezone.utc)
    alerts_rw = detect_cross_branch_isomorphisms(
        source_delta=src_delta,
        candidate_branch_deltas=cand_deltas,
        lancedb_adapter=adapter,
        exclude_topics=["Sante_et_Pharmacologie"],
        db=graph_rw,
        persist_seams=True,
        now=now_dt,
    )
    assert len(alerts_rw) == 1
    seams = graph_rw.list_seams()
    assert len(seams) == 1
    assert seams[0].seam_type == "isomorphism"
    assert seams[0].source_branch == "IA_et_LLM_Local/Compilateur"
    assert seams[0].target_branch == "Gaming_et_GameDesign/Simulation"
    assert set(seams[0].evidence_ids) == {"ev_game_1", "ev_game_2"}


def test_sonde_4_frozen_dataset_and_ofat_2d_calibration():
    res = evaluate_sonde_4_isomorphism(seed=101, isomorphism_min_sim=0.72, use_disk_lancedb=True)
    assert res["trajectory_count"] >= 15
    assert res["privacy_leaks"] == 0
    assert float(res["fpr"]) < 0.15
    assert float(res["recall"]) >= 0.70
    assert float(res["evidence_exact_rate"]) >= 0.90
    assert float(res["latency_p95_ms"]) < 15.0
    assert res["passed"] is True

    cal = run_sprint3_isomorphism_calibration(seeds=(101, 102, 103))
    ofat: List[Dict[str, object]] = cal["ofat_isomorphism_min_sim"]
    assert len(ofat) == 7
    assert cal["ofat_non_flat"] is True
    # À seuil bas (0.55), FPR élevé ; à seuil haut (0.90), rappel réduit
    assert float(ofat[0]["fpr"]) > float(ofat[-1]["fpr"])
    assert float(ofat[0]["recall"]) > float(ofat[-1]["recall"])
    best = cal["best_2d_point"]
    assert float(best["pareto_score"]) >= 0.85
    assert verify_import_boundaries(_REPO_ROOT) == []
