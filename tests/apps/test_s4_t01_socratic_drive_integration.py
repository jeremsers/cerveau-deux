"""
Tests hermétiques du ticket S4_T01 — Branchement `socratic_engine.py` (`challenge_idea` v2),
`drive_compiler.py` (bloc dynamique anti-hystérésis `[Dérives & Coutures Actives (Top-3)]`,
Sonde 5), et filtrage confidentialité `MCP_EXCLUDED_TOPICS` / `DRIVE_EXCLUDED_TOPICS`
(`0 Mo VRAM`, coffre `exo_env` temporaire, `Vault_Data/` réel intact).
"""

from __future__ import annotations

import json
import unittest.mock as mock
from datetime import datetime, timedelta, timezone
from pathlib import Path

from apps.exocortex.compiler import (
    DEFAULT_EXOCORTEX_AXES,
    ExocortexContextCompiler,
    compute_macro_parallax,
    detect_cross_branch_isomorphisms,
)
from apps.exocortex.storage.snapshot_manager import SnapshotManager
from packages.memory_topology import DeterministicMockBridge
from packages.memory_topology.sqlite_graph import upsert_cognitive_axis_conn
from packages.schemas import AxisProjectionState, CompiledCognitiveFrame
from scripts.check_boundaries import verify_import_boundaries
from src.config import settings
from src.consolidators import socratic_engine as se
from src.consolidators.drive_compiler import (
    DYNAMIC_SEAMS_END,
    DYNAMIC_SEAMS_START,
    DriveCompiler,
    render_active_seams_block,
    update_cognitive_profile_seams_section,
)
from src.consolidators.social_semantics import record_belief
from src.llm.ollama_client import llm_client

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _seed_axes_and_snapshots(db, bridge: DeterministicMockBridge):
    """Peuple `cognitive_axes` et 2 `tree_snapshots` (t1 -> t2) incluant un pivot public et un pivot privé."""
    with db.get_connection() as conn:
        for spec in DEFAULT_EXOCORTEX_AXES:
            upsert_cognitive_axis_conn(
                conn,
                spec,
                bridge.embed_one(spec.label_pole_neg),
                bridge.embed_one(spec.label_pole_pos),
            )

    t1 = datetime(2026, 10, 1, 9, 0, tzinfo=timezone.utc)
    t2 = t1 + timedelta(days=30)

    def _insert_beliefs(rows):
        with db.get_connection() as conn:
            conn.execute("DELETE FROM beliefs;")
            for stmt, macro, sub in rows:
                conn.execute(
                    """
                    INSERT INTO beliefs (statement, stance, semantic_topic, sub_topic, first_seen, last_seen, status)
                    VALUES (?, 'pour', ?, ?, '2025-09-01 10:00:00', '2026-10-01 10:00:00', 'active');
                    """,
                    (stmt, macro, sub),
                )

    sm = SnapshotManager(db=db, embedder=bridge, kappa=3.0)
    _insert_beliefs(
        [
            (
                "architecture agents orchestrateur contrôle déterministe rigide strict règles vérifiables prévisible figé",
                "IA_et_LLM_Local",
                "Agents",
            ),
            (
                "système factions écologie jeu contrôle déterministe rigide strict règles vérifiables prévisible figé",
                "Gaming_et_GameDesign",
                "Simulation",
            ),
            (
                "protocole sommeil psychiatre sertraline contrôle déterministe rigide strict règles vérifiables prévisible figé",
                "Sante_et_Pharmacologie",
                "Sommeil",
            ),
        ]
    )
    sm.create_snapshot(trigger_type="manual", snapshot_id="snap_t1", now=t1)

    _insert_beliefs(
        [
            (
                "architecture agents orchestrateur émergence exploratoire libre dynamique heuristique adaptatif ouvert",
                "IA_et_LLM_Local",
                "Agents",
            ),
            (
                "système factions écologie jeu émergence exploratoire libre dynamique heuristique adaptatif ouvert",
                "Gaming_et_GameDesign",
                "Simulation",
            ),
            (
                "protocole sommeil psychiatre sertraline émergence exploratoire libre dynamique heuristique adaptatif ouvert",
                "Sante_et_Pharmacologie",
                "Sommeil",
            ),
        ]
    )
    sm.create_snapshot(trigger_type="manual", snapshot_id="snap_t2", now=t2)
    return sm


def test_socratic_v2_cites_axis_delta_theta_belief_id_and_isomorphism_and_graceful_fallback(exo_env):
    db = exo_env.db
    bridge = DeterministicMockBridge(seed=101)
    compiler = ExocortexContextCompiler(db=db, embedder=bridge)

    # 1. Repli propre sans aucun tree_snapshots (premier démarrage)
    sm_empty = SnapshotManager(db=db, embedder=bridge)
    frame_empty, header_empty = se.build_socratic_differential_context(
        idea_text="Basculer l'orchestrateur d'agents vers une architecture émergente",
        compiler=compiler,
        snapshot_manager=sm_empty,
        exclude_topics=["Sante_et_Pharmacologie"],
        db=db,
    )
    assert isinstance(frame_empty, CompiledCognitiveFrame)
    assert frame_empty.budget_k in (1, 2, 3)
    assert "[CADRE COGNITIF]" in header_empty
    assert frame_empty.differential.get("macro_delta") is None

    # 2. Avec tree_snapshots (t1 -> t2) : cite axe en tension, |Δθ|, belief_id t1 et isomorphisme, 0 fuite privée
    sm = _seed_axes_and_snapshots(db, bridge)
    frame, header = se.build_socratic_differential_context(
        idea_text="architecture agents orchestrateur émergence exploratoire libre dynamique heuristique adaptatif ouvert",
        compiler=compiler,
        snapshot_manager=sm,
        exclude_topics=["Sante_et_Pharmacologie"],
        db=db,
    )
    assert "Sante_et_Pharmacologie" not in header
    assert "sertraline" not in header.lower()
    assert "Sante_et_Pharmacologie" not in frame.model_dump_json()
    assert "|Delta theta|=" in header
    assert "belief_id=b_" in header
    assert "Isomorphisme" in header
    assert "Gaming_et_GameDesign/Simulation" in header


def test_challenge_idea_v2_and_mcp_enforce_privacy_at_0_vram(exo_env, monkeypatch):
    from src.mcp.exocortex_mcp_server import handle_jsonrpc_request

    db = exo_env.db
    bridge = DeterministicMockBridge(seed=101)
    _seed_axes_and_snapshots(db, bridge)

    # Ajout d'un ancien message public pour que gather_past_context renvoie aussi des extraits
    db.upsert_social_units(
        [
            {
                "unit_id": "u_old_pub",
                "source": "messenger",
                "conversation_id": "c1",
                "conversation_name": "Alice",
                "start_ts": "2025-08-01 20:00:00",
                "end_ts": "2025-08-01 20:00:00",
                "message_count": 1,
                "content": "Pour l'architecture agents orchestrateur, le contrôle déterministe strict évite les dérives.",
            },
            {
                "unit_id": "u_old_priv",
                "source": "messenger",
                "conversation_id": "c2",
                "conversation_name": "Doc",
                "start_ts": "2025-08-01 20:00:00",
                "end_ts": "2025-08-01 20:00:00",
                "message_count": 1,
                "content": "Pour le sommeil et la sertraline, garder un protocole strict.",
            },
        ]
    )
    db.set_social_unit_tags("u_old_pub", "IA_et_LLM_Local", "Agents", [])
    db.set_social_unit_tags("u_old_priv", "Sante_et_Pharmacologie", "Sommeil", [])
    pub_u = next(u for u in db.get_social_units() if u["unit_id"] == "u_old_pub")
    record_belief(db, "Un orchestrateur agents doit rester déterministe", "pour", pub_u)

    # 0 Mo VRAM : modèle local coupé -> retourne contexte + differential_frame/header sans erreur GPU
    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=False))
    res = se.challenge_idea(
        db,
        "Je veux rendre l'orchestrateur agents totalement émergent",
        exclude_topics=["Sante_et_Pharmacologie"],
    )
    assert res["differential_frame"] is not None
    assert "|Delta theta|=" in res["differential_header"]
    assert "Sante_et_Pharmacologie" not in res["differential_header"]

    # Appel MCP challenge_idea : applique strictement MCP_EXCLUDED_TOPICS
    rpc = handle_jsonrpc_request(
        {
            "jsonrpc": "2.0",
            "id": 7,
            "method": "tools/call",
            "params": {
                "name": "challenge_idea",
                "arguments": {
                    "idea": "architecture agents orchestrateur émergence sommeil sertraline",
                    "min_age_months": 0,
                },
            },
        },
        db_manager=db,
    )
    raw_mcp = rpc["result"]["content"][0]["text"]
    payload = json.loads(raw_mcp)
    assert payload["differential_frame"] is not None
    exported_data = json.dumps(
        {
            "context": payload["context"],
            "differential_frame": payload["differential_frame"],
            "differential_header": payload["differential_header"],
        },
        ensure_ascii=False,
    )
    assert "Sante_et_Pharmacologie" not in exported_data
    assert "sertraline" not in exported_data.lower()


def test_sonde_5_anti_hysteresis_profile_idempotence_manual_preservation_and_drive_privacy(exo_env):
    db = exo_env.db
    bridge = DeterministicMockBridge(seed=101)
    sm = _seed_axes_and_snapshots(db, bridge)

    # Profil manuel riche avec contenu avant et après
    manual_before = (
        "# Profil Cognitif\n\n"
        "## Règles Manuelles Utilisateur\n"
        "- Garder des réponses directes, sourcées et sans flatterie.\n"
        "- Ne jamais modifier cette note personnelle : café noir le matin.\n"
    )
    settings.PROFIL_COGNITIF_PATH.parent.mkdir(parents=True, exist_ok=True)
    settings.PROFIL_COGNITIF_PATH.write_text(manual_before, encoding="utf-8")

    excluded = list(settings.DRIVE_EXCLUDED_TOPICS)
    macro_report = compute_macro_parallax(sm, "snap_t1", "snap_t2", min_drift_norm=0.15, exclude_topics=excluded)
    import numpy as np

    cand_deltas = {
        p: np.asarray(d.delta_vector, dtype=np.float32)
        for p, d in macro_report.all_branch_deltas.items()
        if d.delta_vector is not None
    }
    isos = detect_cross_branch_isomorphisms(
        source_delta=macro_report.drifted_branches[0],
        candidate_branch_deltas=cand_deltas,
        lancedb_adapter=None,
        exclude_topics=excluded,
        max_alerts=3,
    )
    top_axes = [
        AxisProjectionState(axis_id="meta_controle_emergence", level=1, mu=0.72, variance=0.28, delta_theta=0.80),
    ]
    seams_block = render_active_seams_block(
        macro_report=macro_report,
        isomorphisms=isos,
        top_axes=top_axes,
        exclude_topics=excluded,
        max_items=3,
    )

    assert DYNAMIC_SEAMS_START in seams_block and DYNAMIC_SEAMS_END in seams_block
    assert "## [Dérives & Coutures Actives (Top-3)]" in seams_block
    assert "IA_et_LLM_Local/Agents" in seams_block
    assert "Sante_et_Pharmacologie" not in seams_block
    assert "sertraline" not in seams_block.lower()

    # 1er passage : insère le bloc et préserve 100 % du manuel à l'octet près
    changed_1 = update_cognitive_profile_seams_section(settings.PROFIL_COGNITIF_PATH, seams_block)
    assert changed_1 is True
    content_1 = settings.PROFIL_COGNITIF_PATH.read_text(encoding="utf-8")
    assert content_1.startswith(manual_before)

    # 2e passage : strictement idempotent (contenu identique à l'octet près, retourne False)
    changed_2 = update_cognitive_profile_seams_section(settings.PROFIL_COGNITIF_PATH, seams_block)
    assert changed_2 is False
    content_2 = settings.PROFIL_COGNITIF_PATH.read_text(encoding="utf-8")
    assert content_2 == content_1

    # Export Drive 00_CORE_IDENTITE_ET_STYLE.md : reflète le pivot public, 0 fuite privée dans la section dynamique
    core_path = DriveCompiler(db).compile_00_core_identity()
    core_text = core_path.read_text(encoding="utf-8")
    assert "## [Dérives & Coutures Actives (Top-3)]" in core_text
    assert "IA_et_LLM_Local/Agents" in core_text
    # Extraire strictement la section dynamique exportée pour vérifier 0 fuite DRIVE_EXCLUDED_TOPICS
    dyn_start = core_text.index(DYNAMIC_SEAMS_START)
    dyn_end = core_text.index(DYNAMIC_SEAMS_END) + len(DYNAMIC_SEAMS_END)
    dyn_section = core_text[dyn_start:dyn_end]
    for priv in excluded:
        assert priv not in dyn_section
    assert "sertraline" not in core_text.lower()
    assert verify_import_boundaries(_REPO_ROOT) == []
