# Concaténation Tests & Logs — Sprint 04 (`sprint_04_integration_v096_audit`)

- **Date (UTC) :** `2026-12-01T03:07:44+00:00` | **Commit :** `6deca06` | **Mode :** `0 Mo VRAM`

## 1. Sortie brute `scripts/check_boundaries.py`

```text
[BOUNDARIES OK] 0 violation d'import détectée (packages/, apps/, src/).
```

## 2. Sortie brute `pyflakes`

```text
(0 warning / 0 erreur)
```

## 3. Sortie brute `pytest`

```text
============================= test session starts =============================
platform win32 -- Python 3.11.4, pytest-8.3.5, pluggy-1.5.0 -- C:\Python311\python.exe
cachedir: .pytest_cache
metadata: {'Python': '3.11.4', 'Platform': 'Windows-10-10.0.19044-SP0', 'Packages': {'pytest': '8.3.5', 'pluggy': '1.5.0'}, 'Plugins': {'anyio': '4.7.0', 'html': '4.0.2', 'metadata': '3.1.1', 'ordering': '0.6', 'rerunfailures': '15.0', 'xdist': '3.6.1', 'seleniumbase': '4.36.5'}}
rootdir: C:\Users\Jijax\projets\cerveau-deux
plugins: anyio-4.7.0, html-4.0.2, metadata-3.1.1, ordering-0.6, rerunfailures-15.0, xdist-3.6.1, seleniumbase-4.36.5
collecting ... collected 43 items

tests/apps/test_s4_t01_socratic_drive_integration.py::test_socratic_v2_cites_axis_delta_theta_belief_id_and_isomorphism_and_graceful_fallback PASSED [  2%]
tests/apps/test_s4_t01_socratic_drive_integration.py::test_challenge_idea_v2_and_mcp_enforce_privacy_at_0_vram PASSED [  4%]
tests/apps/test_s4_t01_socratic_drive_integration.py::test_sonde_5_anti_hysteresis_profile_idempotence_manual_preservation_and_drive_privacy PASSED [  6%]
tests/apps/test_s4_t02_compiler_api_web_gui.py::test_empty_db_returns_clean_200_ok_on_all_compiler_get_routes PASSED [  9%]
tests/apps/test_s4_t02_compiler_api_web_gui.py::test_compiler_endpoints_privacy_security_validation_and_latency PASSED [ 11%]
tests/apps/test_s4_t02_compiler_api_web_gui.py::test_frontend_api_v2_compiler_contracts_xss_and_streamlit_deprecation PASSED [ 13%]
tests/packages/test_s4_t03_audit_harness.py::test_five_probes_single_command_and_exact_crn_reproducibility PASSED [ 16%]
tests/packages/test_s4_t03_audit_harness.py::test_all_seven_mechanical_triage_flags_detected PASSED [ 18%]
tests/packages/test_s4_t03_audit_harness.py::test_full_campaign_ofat_7_params_3_grids_and_500_traces_handoff_cap PASSED [ 20%]
tests/test_v083_dialectic_engine_verification.py::test_gather_past_context_only_old_and_relevant PASSED [ 23%]
tests/test_v083_dialectic_engine_verification.py::test_challenge_keeps_only_known_sources PASSED [ 25%]
tests/test_v083_dialectic_engine_verification.py::test_challenge_without_model_or_context PASSED [ 27%]
tests/test_v083_dialectic_engine_verification.py::test_api_challenge_requires_token_and_handles_busy_gpu PASSED [ 30%]
tests/test_v083_dialectic_engine_verification.py::test_mcp_exposes_challenge_idea PASSED [ 32%]
tests/test_v083_dialectic_engine_verification.py::test_front_challenge_card_escaped PASSED [ 34%]
tests/test_v083_dialectic_engine_verification.py::test_month_facts_and_report_without_llm PASSED [ 37%]
tests/test_v083_dialectic_engine_verification.py::test_monthly_report_trigger_and_completion PASSED [ 39%]
tests/test_v083_dialectic_engine_verification.py::test_fallback_question_uses_old_belief PASSED [ 41%]
tests/test_v083_dialectic_engine_verification.py::test_bootloader_has_socratic_section PASSED [ 44%]
tests/test_v091_socratic_launcher_kanban_verification.py::test_session_prompt_assembles_all_layers PASSED [ 46%]
tests/test_v091_socratic_launcher_kanban_verification.py::test_session_prompt_without_rag_or_profile PASSED [ 48%]
tests/test_v091_socratic_launcher_kanban_verification.py::test_find_ideas_by_text PASSED [ 51%]
tests/test_v091_socratic_launcher_kanban_verification.py::test_api_socratic_prompt PASSED [ 53%]
tests/test_v091_socratic_launcher_kanban_verification.py::test_mcp_start_socratic_session PASSED [ 55%]
tests/test_v091_socratic_launcher_kanban_verification.py::test_front_session_button PASSED [ 58%]
tests/test_v091_socratic_launcher_kanban_verification.py::test_kanban_drag_and_drop_wiring PASSED [ 60%]
tests/test_v091_socratic_launcher_kanban_verification.py::test_quick_add_by_title_only PASSED [ 62%]
tests/test_v094_privacy_verification.py::test_p2_untagged_gold_example_stays_local PASSED [ 65%]
tests/test_v094_privacy_verification.py::test_p2_tags_are_read_at_export_time PASSED [ 67%]
tests/test_v094_privacy_verification.py::test_p2_lexicon_examples_and_unclassified_beliefs_not_exported PASSED [ 69%]
tests/test_v094_privacy_verification.py::test_p3_gitignore_covers_sources_and_kanban_specs PASSED [ 72%]
tests/test_v094_privacy_verification.py::test_p4_receiver_flags_sensitive_tab_for_the_daemon PASSED [ 74%]
tests/test_v094_privacy_verification.py::test_p4_sensitive_window_is_neither_recorded_nor_captured PASSED [ 76%]
tests/test_v094_privacy_verification.py::test_p4_common_health_portals_in_title_blacklist PASSED [ 79%]
tests/test_v094_privacy_verification.py::test_p5_excluded_conversation_derivatives_are_purged PASSED [ 81%]
tests/test_v094_privacy_verification.py::test_p5_shared_idea_keeps_its_other_sources PASSED [ 83%]
tests/test_v094_privacy_verification.py::test_p6_mcp_hides_private_categories PASSED [ 86%]
tests/test_v094_privacy_verification.py::test_p6_challenge_context_excludes_private_items PASSED [ 88%]
tests/test_v094_privacy_verification.py::test_p7_private_session_lines_and_synthesis_removed_from_drive PASSED [ 90%]
tests/test_v094_privacy_verification.py::test_p7_takeout_session_lines_carry_their_topic PASSED [ 93%]
tests/test_v094_privacy_verification.py::test_p8_injector_clipboard_excluded_from_history PASSED [ 95%]
tests/test_v094_privacy_verification.py::test_p9_wikilink_resolution_stays_in_concepts PASSED [ 97%]
tests/test_v094_privacy_verification.py::test_s1_cross_site_requests_refused PASSED [100%]

============================== warnings summary ===============================
..\..\..\..\Python311\Lib\site-packages\fastapi\testclient.py:1
  C:\Python311\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================= 43 passed, 1 warning in 34.78s ========================
```

## 4. Code source des fichiers de tests du Sprint

### `tests/apps/test_s4_t01_socratic_drive_integration.py`

```python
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
```

### `tests/apps/test_s4_t02_compiler_api_web_gui.py`

```python
"""
Tests hermétiques du ticket S4_T02 — Endpoints FastAPI `/api/v2/compiler/*`, étanchéité
confidentialité `exclude_topics`, états vides `200 OK` sur base neuve, sécurité locale
(`401` sans jeton, `403` `Sec-Fetch-Site: cross-site`, `422` statut inconnu), latence CPU
`GET /api/v2/compiler/frame` `< 60 ms` p95 (`0 Mo VRAM`), contrat strict API <-> `app.js`
(motif `v0.5.4`), zéro XSS et dépréciation documentée de Streamlit.
"""

from __future__ import annotations

import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from apps.exocortex.compiler import (
    DEFAULT_EXOCORTEX_AXES,
    BranchMacroDelta,
    IsomorphismAlert,
    MacroParallaxReport,
)
from apps.exocortex.storage.snapshot_manager import SnapshotManager
from packages.memory_topology import DeterministicMockBridge
from packages.memory_topology.sqlite_graph import (
    insert_seam_event_conn,
    upsert_cognitive_axis_conn,
)
from packages.schemas import (
    AxisProjectionState,
    CompiledCognitiveFrame,
    SeamEventRecord,
    SnapshotRunRecord,
    SnapshotSummary,
)
from scripts.check_boundaries import verify_import_boundaries
from src.utils.local_auth import TOKEN_HEADER, get_local_token

_REPO_ROOT = Path(__file__).resolve().parents[2]
_WEB_DIR = _REPO_ROOT / "src" / "web_gui"
_APP_JS = (_WEB_DIR / "app.js").read_text(encoding="utf-8")
_INDEX_HTML = (_WEB_DIR / "index.html").read_text(encoding="utf-8")
_STREAMLIT = (_REPO_ROOT / "src" / "dashboard" / "app.py").read_text(encoding="utf-8")


def _seed_compiler_state(db):
    bridge = DeterministicMockBridge(seed=101)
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
            ("architecture agents orchestrateur contrôle déterministe rigide strict règles vérifiables", "IA_et_LLM_Local", "Agents"),
            ("système factions écologie jeu contrôle déterministe rigide strict règles vérifiables", "Gaming_et_GameDesign", "Simulation"),
            ("protocole santé sertraline contrôle déterministe rigide strict règles vérifiables", "Sante_et_Pharmacologie", "Sommeil"),
        ]
    )
    sm.create_snapshot(trigger_type="manual", snapshot_id="api_t1", now=t1)

    _insert_beliefs(
        [
            ("architecture agents orchestrateur émergence exploratoire libre dynamique heuristique adaptatif", "IA_et_LLM_Local", "Agents"),
            ("système factions écologie jeu émergence exploratoire libre dynamique heuristique adaptatif", "Gaming_et_GameDesign", "Simulation"),
            ("protocole santé sertraline émergence exploratoire libre dynamique heuristique adaptatif", "Sante_et_Pharmacologie", "Sommeil"),
        ]
    )
    sm.create_snapshot(trigger_type="manual", snapshot_id="api_t2", now=t2)

    with db.get_connection() as conn:
        insert_seam_event_conn(
            conn,
            SeamEventRecord(
                seam_id="seam_pub_1",
                detected_at=t2,
                seam_type="hot_dissonance",
                source_branch="IA_et_LLM_Local/Agents",
                axis_id="meta_controle_emergence",
                delta_theta=0.72,
                evidence_ids=["b_1"],
                status="open",
            ),
        )
        insert_seam_event_conn(
            conn,
            SeamEventRecord(
                seam_id="seam_priv_1",
                detected_at=t2,
                seam_type="hot_dissonance",
                source_branch="Sante_et_Pharmacologie/Sommeil",
                axis_id="meta_controle_emergence",
                delta_theta=0.88,
                evidence_ids=["b_priv"],
                status="open",
            ),
        )


def test_empty_db_returns_clean_200_ok_on_all_compiler_get_routes(exo_env):
    from src.api.server import app

    client = TestClient(app, base_url="http://127.0.0.1")

    r_frame = client.get("/api/v2/compiler/frame")
    assert r_frame.status_code == 200
    frame = CompiledCognitiveFrame.model_validate(r_frame.json())
    assert frame.budget_k in (1, 2, 3)

    r_snaps = client.get("/api/v2/compiler/snapshots")
    assert r_snaps.status_code == 200
    assert r_snaps.json() == []

    r_delta = client.get("/api/v2/compiler/delta")
    assert r_delta.status_code == 200
    rep = MacroParallaxReport.model_validate(r_delta.json())
    assert rep.drifted_branches == []

    r_iso = client.get("/api/v2/compiler/isomorphisms")
    assert r_iso.status_code == 200
    assert r_iso.json() == []

    r_seams = client.get("/api/v2/compiler/seams?status=open")
    assert r_seams.status_code == 200
    assert r_seams.json() == []


def test_compiler_endpoints_privacy_security_validation_and_latency(exo_env):
    from src.api.server import app

    _seed_compiler_state(exo_env.db)
    client = TestClient(app, base_url="http://127.0.0.1")
    headers = {TOKEN_HEADER: get_local_token("api")}

    # 1. Sécurité : 401 sans jeton sur écritures + 403 Sec-Fetch-Site: cross-site
    assert client.post("/api/v2/compiler/snapshots", json={"trigger_type": "manual"}).status_code == 401
    assert client.patch("/api/v2/compiler/seams/seam_pub_1", json={"status": "acknowledged"}).status_code == 401
    assert client.get(
        "/api/v2/compiler/frame",
        headers={"Sec-Fetch-Site": "cross-site"},
    ).status_code == 403
    assert client.post(
        "/api/v2/compiler/snapshots",
        json={"trigger_type": "manual"},
        headers={**headers, "Sec-Fetch-Site": "cross-site"},
    ).status_code == 403

    # 2. Validation stricte Enum (422 sur statut inconnu)
    assert client.get("/api/v2/compiler/seams?status=unknown_status").status_code == 422
    assert client.patch("/api/v2/compiler/seams/seam_pub_1", json={"status": "unknown_status"}, headers=headers).status_code == 422

    # 3. Étanchéité confidentialité en amont sur toutes les routes GET
    r_frame = client.get("/api/v2/compiler/frame?branch=Sante_et_Pharmacologie/Sommeil&query=sertraline")
    assert r_frame.status_code == 200
    assert "Sante_et_Pharmacologie" not in r_frame.text
    frame = CompiledCognitiveFrame.model_validate(r_frame.json())
    assert frame.active_branch != "Sante_et_Pharmacologie/Sommeil"

    r_snaps = client.get("/api/v2/compiler/snapshots")
    assert r_snaps.status_code == 200
    snaps = [SnapshotRunRecord.model_validate(x) for x in r_snaps.json()]
    assert len(snaps) == 2

    r_delta = client.get("/api/v2/compiler/delta?t1=api_t1&t2=api_t2")
    assert r_delta.status_code == 200
    assert "Sante_et_Pharmacologie" not in r_delta.text
    delta_rep = MacroParallaxReport.model_validate(r_delta.json())
    assert any(b.node_path == "IA_et_LLM_Local/Agents" for b in delta_rep.drifted_branches)

    r_iso = client.get("/api/v2/compiler/isomorphisms?t1=api_t1&t2=api_t2")
    assert r_iso.status_code == 200
    assert "Sante_et_Pharmacologie" not in r_iso.text
    iso_list = [IsomorphismAlert.model_validate(x) for x in r_iso.json()]
    assert 1 <= len(iso_list) <= 3

    r_seams = client.get("/api/v2/compiler/seams?status=open")
    assert r_seams.status_code == 200
    seams = [SeamEventRecord.model_validate(x) for x in r_seams.json()]
    assert [s.seam_id for s in seams] == ["seam_pub_1"]

    # 4. PATCH couture privée -> 404 ; PATCH couture publique -> 200 OK
    assert client.patch("/api/v2/compiler/seams/seam_priv_1", json={"status": "acknowledged"}, headers=headers).status_code == 404
    r_patch = client.patch("/api/v2/compiler/seams/seam_pub_1", json={"status": "acknowledged"}, headers=headers)
    assert r_patch.status_code == 200
    patched = SeamEventRecord.model_validate(r_patch.json())
    assert patched.status == "acknowledged"

    # 5. POST /snapshots avec jeton valide (0 Mo VRAM)
    r_post_snap = client.post("/api/v2/compiler/snapshots", json={"trigger_type": "manual", "notes": "test s4"}, headers=headers)
    assert r_post_snap.status_code == 200
    summary = SnapshotSummary.model_validate(r_post_snap.json())
    assert summary.node_count >= 1

    # 6. Latence CPU /api/v2/compiler/frame < 60 ms (p95 sur 25 requêtes)
    client.get("/api/v2/compiler/frame?branch=IA_et_LLM_Local/Agents&query=architecture")  # warmup
    lat_ms = []
    for _ in range(25):
        t0 = time.perf_counter()
        resp = client.get("/api/v2/compiler/frame?branch=IA_et_LLM_Local/Agents&query=architecture")
        assert resp.status_code == 200
        lat_ms.append((time.perf_counter() - t0) * 1000.0)
    assert float(np.percentile(lat_ms, 95)) < 60.0


def test_frontend_api_v2_compiler_contracts_xss_and_streamlit_deprecation():
    from src.api.server import app

    # 1. Toutes les routes /api/v2/compiler/* appelées par app.js existent dans FastAPI (OpenAPI)
    registered = set(app.openapi()["paths"].keys())
    js_block = _APP_JS[_APP_JS.index("// VUE 10 : COMPILATEUR TOPOLOGIQUE") :]
    called_paths = set(re.findall(r"/api/v2/compiler/[a-zA-Z0-9_/-]+", js_block))
    assert called_paths, "Aucune route /api/v2/compiler/* trouvée dans app.js"
    for p in called_paths:
        if p.endswith("/seams/"):
            assert "/api/v2/compiler/seams/{seam_id}" in registered
        else:
            assert p in registered, f"Route manquante dans FastAPI : {p}"

    # 2. Tous les éléments DOM référencés dans Vue 10 existent dans index.html
    assert 'data-view="compiler"' in _INDEX_HTML
    assert 'id="view-compiler"' in _INDEX_HTML
    for el_id in re.findall(r'getElementById\("((?:btn-)?compiler-[a-z0-9-]+)"\)', _APP_JS):
        assert f'id="{el_id}"' in _INDEX_HTML, f"ID DOM manquant dans index.html : {el_id}"

    # 3. Contrats clés JSON lus dans app.js <-> modèles Pydantic
    assert set(re.findall(r"\bframe\.([a-z0-9_]+)", js_block)) <= set(CompiledCognitiveFrame.model_fields)
    assert set(re.findall(r"\bax\.([a-z0-9_]+)", js_block)) <= set(AxisProjectionState.model_fields)
    assert set(re.findall(r"\bch\.([a-z0-9_]+)", js_block)) <= set(AxisProjectionState.model_fields)
    assert set(re.findall(r"\bs\.([a-z0-9_]+)", js_block)) <= set(SnapshotRunRecord.model_fields)
    assert set(re.findall(r"\breport\.([a-z0-9_]+)", js_block)) <= set(MacroParallaxReport.model_fields)
    assert set(re.findall(r"\bb\.([a-z0-9_]+)", js_block)) <= set(BranchMacroDelta.model_fields)
    assert set(re.findall(r"\ba\.([a-z0-9_]+)", js_block)) <= set(IsomorphismAlert.model_fields)
    assert set(re.findall(r"\bseam\.([a-z0-9_]+)", js_block)) <= set(SeamEventRecord.model_fields)

    # 4. Zéro XSS : aucun handler inline onclick= et toutes les interpolations clés échappées par esc(...)
    assert "onclick=" not in js_block.lower()
    html_section = _INDEX_HTML[_INDEX_HTML.index('id="view-compiler"') : _INDEX_HTML.index("</main>")]
    assert "onclick=" not in html_section.lower()
    for expr in ("esc(ax.axis_id)", "esc(b.node_path)", "esc(a.source_branch)", "esc(a.target_branch)", "esc(seam.seam_type)", "esc(seam.source_branch)"):
        assert expr in js_block, f"Échappement XSS manquant : {expr}"

    # 5. Dépréciation explicite de Streamlit documentée dans src/dashboard/app.py
    assert "DÉPRÉCIÉ" in _STREAMLIT and "src/web_gui/" in _STREAMLIT
    assert verify_import_boundaries(_REPO_ROOT) == []
```

### `tests/packages/test_s4_t03_audit_harness.py`

```python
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
```
