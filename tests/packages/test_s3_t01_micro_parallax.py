"""
Tests hermétiques du ticket S3_T01 — Micro-parallaxe de session (Delta P_session entre
S(T) et S(T-1)), premier tour (`previous_state is None`), stabilité, revirement de polarité
(+0.6 -> -0.5), détection d'angles morts filtrés contre `exclude_topics` et journalisation
non bloquante dans `seams_log`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from apps.exocortex.compiler import evaluate_exocortex_micro_parallax
from packages.cognitive_core import compute_micro_parallax
from packages.memory_topology import DeterministicMockBridge, SQLiteTopologyGraph
from packages.schemas import AxisProjectionState, BipolarAxisSpec, CompiledCognitiveFrame
from scripts.check_boundaries import verify_import_boundaries

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _make_frame(frame_id: str, axes: list[AxisProjectionState], branch: str = "IA_et_LLM_Local/RAG") -> CompiledCognitiveFrame:
    return CompiledCognitiveFrame(
        frame_id=frame_id,
        timestamp=datetime(2026, 11, 30, 6, 0, tzinfo=timezone.utc),
        active_branch=branch,
        budget_k=3,
        i_eff=0.75,
        active_axes=axes,
        evidence_belief_ids=["b_01"],
    )


def test_first_turn_previous_none_computes_blind_spots_only():
    cur = _make_frame(
        "frm_t1",
        [AxisProjectionState(axis_id="ax_active", level=1, mu=0.65, variance=0.05, delta_theta=0.0)],
    )
    hist = {
        "ax_active": 0.70,
        "ax_blind_absent": 0.80,
        "ax_weak_hist": 0.20,  # sous historical_salience_min (0.50) -> pas un angle mort
    }
    res = compute_micro_parallax(cur, previous_state=None, branch_historical_axes=hist)
    assert res.shift_magnitude == 0.0
    assert res.pivot_detected is False
    assert res.polarity_reversals == []
    assert res.entered_axes == [] and res.exited_axes == []
    assert res.blind_spots == ["ax_blind_absent"]


def test_identical_turns_produce_zero_shift_and_no_pivot():
    axes = [
        AxisProjectionState(axis_id="ax_a", level=1, mu=0.55, variance=0.04, delta_theta=0.0),
        AxisProjectionState(axis_id="ax_b", level=1, mu=-0.40, variance=0.02, delta_theta=0.0),
    ]
    f1 = _make_frame("frm_1", axes)
    f2 = _make_frame("frm_2", axes)
    res = compute_micro_parallax(f2, f1, branch_historical_axes={"ax_a": 0.55, "ax_b": -0.40})
    assert res.shift_magnitude == 0.0
    assert res.pivot_detected is False
    assert res.polarity_reversals == []
    assert res.entered_axes == [] and res.exited_axes == []
    assert res.blind_spots == []


def test_polarity_reversal_and_axis_rotation_trigger_pivot_and_blind_spot():
    prev = _make_frame(
        "frm_prev",
        [
            AxisProjectionState(axis_id="ax_flip", level=1, mu=0.60, variance=0.05, delta_theta=0.0),
            AxisProjectionState(axis_id="ax_exit", level=1, mu=0.50, variance=0.02, delta_theta=0.0),
        ],
    )
    cur = _make_frame(
        "frm_cur",
        [
            AxisProjectionState(axis_id="ax_flip", level=1, mu=-0.50, variance=0.05, delta_theta=0.0),
            AxisProjectionState(axis_id="ax_enter", level=1, mu=0.45, variance=0.02, delta_theta=0.0),
            AxisProjectionState(axis_id="ax_low_proj", level=1, mu=0.05, variance=0.01, delta_theta=0.0),
        ],
    )
    hist = {"ax_flip": 0.60, "ax_low_proj": 0.70, "ax_missing": -0.65}
    res = compute_micro_parallax(cur, prev, branch_historical_axes=hist, projection_threshold=0.15)

    assert res.pivot_detected is True
    assert res.polarity_reversals == ["ax_flip"]
    assert res.entered_axes == ["ax_enter", "ax_low_proj"]
    assert res.exited_axes == ["ax_exit"]
    assert res.blind_spots == ["ax_low_proj", "ax_missing"]
    assert res.shift_magnitude > 0.35


def test_exocortex_micro_parallax_privacy_blind_spots_and_non_blocking_seams_log(tmp_path):
    db_path = tmp_path / "micro_seams.db"
    graph_rw = SQLiteTopologyGraph(db_path=db_path, read_only=False)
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
    graph_ro = SQLiteTopologyGraph(db_path=db_path, read_only=True)

    prev = _make_frame(
        "frm_p1",
        [AxisProjectionState(axis_id="meta_controle_emergence", level=1, mu=0.60, variance=0.05, delta_theta=0.0)],
    )
    cur = _make_frame(
        "frm_p2",
        [AxisProjectionState(axis_id="meta_controle_emergence", level=1, mu=-0.50, variance=0.05, delta_theta=0.0)],
    )
    hist = {
        "meta_controle_emergence": 0.60,
        "ax_public_blind": 0.75,
        "ax_private_sante": 0.85,
    }
    linked_nodes = {
        "meta_controle_emergence": None,
        "ax_public_blind": "Dev_et_Architecture_Tech",
        "ax_private_sante": "Sante_et_Pharmacologie/Sommeil",
    }

    # Lecture seule : non bloquant + filtrage confidentialité des angles morts
    res_ro = evaluate_exocortex_micro_parallax(
        current_state=cur,
        previous_state=prev,
        branch_historical_axes=hist,
        axis_linked_nodes=linked_nodes,
        exclude_topics=["Sante_et_Pharmacologie"],
        db=graph_ro,
        persist_seams=True,
    )
    assert res_ro.pivot_detected is True
    assert res_ro.blind_spots == ["ax_public_blind"]
    assert "ax_private_sante" not in res_ro.blind_spots
    assert graph_ro.list_seams() == []

    # Écriture : enregistre dans seams_log avec seam_type='micro_parallax'
    res_rw = evaluate_exocortex_micro_parallax(
        current_state=cur,
        previous_state=prev,
        branch_historical_axes=hist,
        axis_linked_nodes=linked_nodes,
        exclude_topics=["Sante_et_Pharmacologie"],
        db=graph_rw,
        persist_seams=True,
    )
    assert res_rw.pivot_detected is True
    seams = graph_rw.list_seams()
    assert len(seams) == 1
    assert seams[0].seam_type == "micro_parallax"
    assert seams[0].axis_id == "meta_controle_emergence"
    assert verify_import_boundaries(_REPO_ROOT) == []
