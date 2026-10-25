"""
Suite de vérification v0.6.2 — Visualisation multi-échelle : hiérarchie Pilier → Sous-domaine →
Entité → Mode, matrice Consommation vs Cristallisation, cycles d'obsession, rattachement des
commits, et contrats API ↔ app.js de la vue « Échelles & Cycles ».
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.config import settings
from src.database.db_manager import ChatSessionRecord, HistoricalFootprintRecord, RawActivityRecord
from src.utils.cognitive_metrics import (
    build_crystallization_matrix,
    build_topic_hierarchy,
    detect_obsession_cycles,
    intensity_rows_by_level,
)
from src.utils.markdown_io import ConceptFrontmatter, ParsedConceptNote, write_concept_file

WEB = Path(__file__).resolve().parent.parent / "src" / "web_gui"
APP_JS = (WEB / "app.js").read_text(encoding="utf-8")
INDEX_HTML = (WEB / "index.html").read_text(encoding="utf-8")

IA = "IA_et_LLM_Local"
DEV = "Dev_et_Architecture_Tech"


@pytest.fixture
def api(exo_env):
    from src.api.server import app

    return TestClient(app, base_url="http://127.0.0.1")


def _act(db, start, minutes, topic, sub, mode, entities=None, active=True, title="x"):
    db.insert_raw_activities_batch([RawActivityRecord(
        timestamp_start=start, timestamp_end=start + timedelta(minutes=minutes), duration_sec=minutes * 60,
        executable="code.exe", window_title=title, active_input=active)])
    rid = max(r["id"] for r in db.get_unprocessed_raw_activities())
    db.mark_raw_activities_processed([(rid, topic, mode, sub, entities)])


# ==============================================================================
# Hiérarchie
# ==============================================================================

def test_hierarchy_levels_sum_to_parents():
    rows = [
        {"semantic_topic": IA, "sub_topic": "Agents_LLM", "entities_json": json.dumps(["Ollama", "LanceDB"]), "cognitive_mode": "production", "total_sec": 1200},
        {"semantic_topic": IA, "sub_topic": "Agents_LLM", "entities_json": None, "cognitive_mode": "exploration", "total_sec": 600},
        {"semantic_topic": DEV, "sub_topic": None, "entities_json": None, "cognitive_mode": "weird", "total_sec": 300},
    ]
    nodes = {n.id: n for n in build_topic_hierarchy(rows)}
    assert nodes[f"t:{IA}"].value == 30.0
    assert nodes[f"t:{IA}|s:Agents_LLM"].value == 30.0
    assert nodes[f"t:{IA}|s:Agents_LLM|e:Ollama"].value == 10.0  # 20 min réparties entre 2 entités
    assert nodes[f"t:{IA}|s:Agents_LLM|e:—|m:exploration"].value == 10.0
    assert nodes[f"t:{DEV}|s:Sans_sous_domaine|e:—|m:non_classe"].value == 5.0
    for n in nodes.values():
        children = [c for c in nodes.values() if c.parent == n.id]
        if children:
            assert abs(sum(c.value for c in children) - n.value) < 0.05, n.id
    assert all(n.parent == "" or n.parent in nodes for n in nodes.values())


def test_hierarchy_uses_entity_aliases():
    rows = [
        {"semantic_topic": IA, "sub_topic": "RAG", "entities_json": json.dumps(["Agents"]), "cognitive_mode": "production", "total_sec": 600},
        {"semantic_topic": IA, "sub_topic": "RAG", "entities_json": json.dumps(["Agent"]), "cognitive_mode": "production", "total_sec": 600},
    ]
    nodes = {n.id: n for n in build_topic_hierarchy(rows, alias_map={"agents": "Agent"})}
    assert nodes[f"t:{IA}|s:RAG|e:Agent"].value == 20.0
    assert f"t:{IA}|s:RAG|e:Agents" not in nodes


# ==============================================================================
# Matrice Consommation vs Cristallisation
# ==============================================================================

def test_crystallization_matrix_weights_and_quadrants():
    rows = build_crystallization_matrix(
        activity_rows=[
            {"semantic_topic": IA, "sub_topic": "Agents", "cognitive_mode": "production", "active_input": 1, "total_sec": 6000},
            {"semantic_topic": IA, "sub_topic": "Agents", "cognitive_mode": "exploration", "active_input": 0, "total_sec": 1200},
            {"semantic_topic": IA, "sub_topic": "Veille", "cognitive_mode": "media", "active_input": 0, "total_sec": 6000},
            {"semantic_topic": DEV, "sub_topic": "CSS", "cognitive_mode": "exploration", "active_input": 0, "total_sec": 300},
            {"semantic_topic": DEV, "sub_topic": "Scripts", "cognitive_mode": "production", "active_input": 0, "total_sec": 600},
        ],
        footprint_rows=[{"semantic_topic": IA, "sub_topic": "Veille", "n": 10}],
        chat_rows=[{"semantic_topic": IA, "sub_topic": "Agents", "turns": 5, "chars": 2000}],
        commit_rows=[{"semantic_topic": IA, "sub_topic": "Agents", "n": 2}, {"semantic_topic": DEV, "sub_topic": "Scripts", "n": 1}],
        note_rows=[
            {"semantic_topic": IA, "sub_topic": "Agents", "created_in_period": True, "minutes": 500},
            {"semantic_topic": IA, "sub_topic": "Agents", "created_in_period": False, "minutes": 30},
        ],
    )
    by = {r.sub_topic: r for r in rows}
    agents = by["Agents"]
    assert agents.consumption_min == 20 + 5 * 2  # exploration + réponses d'IA
    assert agents.crystallization_min == 100 + 2 * 15 + 120 + 15 + 10  # prod + commits + fiche plafonnée + enrichie + 2000/200
    assert agents.quadrant == "forge"
    assert by["Veille"].consumption_min == 100 + 20 and by["Veille"].quadrant == "boulimie"
    # Production sans saisie active : pas comptée comme sortie
    assert by["Scripts"].production_min == 0 and by["Scripts"].crystallization_min == 15 and by["Scripts"].quadrant == "atelier"
    assert by["CSS"].quadrant == "veille"


# ==============================================================================
# Cycles d'obsession
# ==============================================================================

def _cycle_rows(key, start: date, profile, macro=IA):
    return [{"key": key, "macro_topic": macro, "day": (start + timedelta(days=i)).isoformat(), "minutes": m}
            for i, m in enumerate(profile) if m]


def test_obsession_cycles_typical_curve_and_current_position():
    today = datetime(2026, 10, 25)
    rows = []
    rows += _cycle_rows("Rust", date(2026, 3, 1), [60, 90, 120, 120, 80, 40, 20, 15, 10, 10])
    rows += _cycle_rows("Homelab", date(2026, 5, 1), [30, 60, 90, 90, 90, 60, 30, 20, 15, 12])
    rows += _cycle_rows("Bruit", date(2026, 6, 1), [5, 5, 5, 5])  # sous le seuil quotidien : ignoré
    rows += _cycle_rows("Agents", date(2026, 10, 21), [50, 80, 100, 120, 130])  # en cours
    report = detect_obsession_cycles(rows, today=today)
    assert report.completed_cycles == 2 and report.typical_duration_days == 10
    assert len(report.typical_curve) == 20 and max(report.typical_curve) == 1.0
    assert [c.key for c in report.current] == ["Agents"]
    current = report.current[0]
    assert current.position == 0.5 and current.phase == "plateau"
    assert current.expected_end == "2026-10-30"
    assert current.launch_intensity_min == 96.0
    assert f"{IA} / Agents" in report.series


def test_obsession_gap_splits_cycles():
    rows = _cycle_rows("Go", date(2026, 1, 1), [30, 30, 30]) + _cycle_rows("Go", date(2026, 2, 1), [30, 30, 30])
    report = detect_obsession_cycles(rows, today=datetime(2026, 10, 25))
    assert report.completed_cycles == 2
    assert report.current == [] and report.typical_duration_days == 3


def test_intensity_rows_by_level():
    raw = [
        {"day": "2026-10-01", "semantic_topic": IA, "sub_topic": "RAG", "entities_json": json.dumps(["Ollama", "LanceDB"]), "minutes": 30},
        {"day": "2026-10-01", "semantic_topic": "A_Trier", "sub_topic": None, "entities_json": None, "minutes": 30},
        {"day": "2026-10-01", "semantic_topic": IA, "sub_topic": None, "entities_json": None, "minutes": 10},
    ]
    assert intensity_rows_by_level(raw, "sub_topic") == [{"key": "RAG", "macro_topic": IA, "day": "2026-10-01", "minutes": 30.0}]
    ents = intensity_rows_by_level(raw, "entity")
    assert {e["key"] for e in ents} == {"Ollama", "LanceDB"} and all(e["minutes"] == 15 for e in ents)


# ==============================================================================
# Commits rattachés à la production
# ==============================================================================

def test_commit_attribution_from_production(exo_env):
    from src.ingestors.git_history import attribute_commits_to_topics

    db = exo_env.db
    _act(db, datetime(2026, 10, 20, 9), 45, IA, "Agents_LLM", "production")
    _act(db, datetime(2026, 10, 20, 9, 45), 10, DEV, "CSS", "production")
    db.insert_git_commits_batch([
        {"repo_path": "C:/r", "commit_hash": "a1", "timestamp": "2026-10-20 10:00:00", "subject": "x"},
        {"repo_path": "C:/r", "commit_hash": "b2", "timestamp": "2025-01-01 10:00:00", "subject": "ancien"},
    ])
    assert attribute_commits_to_topics(db) == 1
    commits = {c["commit_hash"]: c for c in db.get_git_commits()}
    assert commits["a1"]["semantic_topic"] == IA and commits["a1"]["sub_topic"] == "Agents_LLM"
    assert commits["b2"]["semantic_topic"] == "A_Trier"
    assert db.get_unattributed_commits() == []


# ==============================================================================
# API
# ==============================================================================

def _seed(db):
    now = datetime.now().replace(hour=9, minute=0, second=0, microsecond=0)
    for d in range(4):
        _act(db, now - timedelta(days=d), 60, IA, "Agents_LLM", "production", ["Ollama"])
    _act(db, now, 30, IA, "Agents_LLM", "exploration")
    _act(db, now - timedelta(days=200), 60, DEV, "Ancien", "production")
    db.insert_historical_footprints_batch([HistoricalFootprintRecord(
        timestamp=now, source="youtube", channel_or_domain="youtube.com", title_or_query="ollama agents",
        cluster_id="c1", semantic_topic=IA)])
    db.set_cluster_topic("c1", IA, sub_topic="Agents_LLM")
    db.insert_chat_sessions_batch([ChatSessionRecord(
        session_id="s1", timestamp_start=now, timestamp_end=now, turn_count=4, user_char_count=400)])
    db.update_session_distillation_metadata("s1", [IA], ["n"], sub_topic="Agents_LLM", entities=["Ollama"])
    db.insert_git_commits_batch([{"repo_path": "C:/r", "commit_hash": "c1", "timestamp": now.strftime("%Y-%m-%d %H:30:00")}])
    from src.ingestors.git_history import attribute_commits_to_topics
    attribute_commits_to_topics(db)
    day = now.strftime("%Y-%m-%d")
    fm = ConceptFrontmatter(id="n1", title="Agents locaux", semantic_topic=IA, created_at=day, updated_at=day,
                            total_time_invested_min=45, sub_topic="Agents_LLM")
    write_concept_file(ParsedConceptNote(frontmatter=fm, title_h1=fm.title, body="x"), settings.CONCEPTS_DIR / "agents-locaux.md")


def test_api_hierarchy_period_filter(api, exo_env):
    _seed(exo_env.db)
    nodes = {n["id"]: n for n in api.get("/api/telemetry/hierarchy?days=30").json()["nodes"]}
    assert nodes[f"t:{IA}"]["value"] == 270.0 and f"t:{DEV}" not in nodes
    assert nodes[f"t:{IA}|s:Agents_LLM|e:Ollama"]["level"] == 3
    all_nodes = {n["id"] for n in api.get("/api/telemetry/hierarchy").json()["nodes"]}
    assert f"t:{DEV}" in all_nodes
    assert api.get("/api/telemetry/hierarchy?days=0").status_code == 422


def test_api_crystallization(api, exo_env):
    _seed(exo_env.db)
    data = api.get("/api/telemetry/crystallization?days=30").json()
    row = next(r for r in data["rows"] if r["sub_topic"] == "Agents_LLM")
    assert row["commits"] == 1 and row["notes_created"] == 1 and row["footprints"] == 1 and row["chat_turns"] == 4
    assert row["production_min"] == 240.0 and row["exploration_min"] == 30.0
    assert set(data["quadrants"]) == {"forge", "boulimie", "atelier", "veille"}
    assert data["weights"]["commit_output_min"] == 15.0


def test_api_obsessions(api, exo_env):
    _seed(exo_env.db)
    data = api.get("/api/telemetry/obsessions").json()
    assert [c["key"] for c in data["current"]] == ["Agents_LLM"]
    assert data["current"][0]["ongoing"] and data["level"] == "sub_topic"
    assert api.get("/api/telemetry/obsessions?level=entity").json()["current"][0]["key"] == "Ollama"
    assert api.get("/api/telemetry/obsessions?level=hack").status_code == 422


# ==============================================================================
# Contrats API ↔ app.js
# ==============================================================================

def test_scales_view_wired_in_front():
    assert 'data-view="scales"' in INDEX_HTML and 'id="view-scales"' in INDEX_HTML
    assert 'case "scales":' in APP_JS
    for endpoint in ("/api/telemetry/hierarchy", "/api/telemetry/crystallization", "/api/telemetry/obsessions"):
        assert endpoint in APP_JS
    for element_id in re.findall(r'getElementById\("(scales-[a-z-]+)"\)', APP_JS):
        assert f'id="{element_id}"' in INDEX_HTML, element_id


def test_scales_sunburst_uses_hierarchical_ids():
    block = APP_JS[APP_JS.index("function renderScalesSunburst"):APP_JS.index("async function loadScalesMatrix")]
    assert "ids: nodes.map((n) => n.id)" in block and "parents: nodes.map((n) => n.parent)" in block
    assert 'branchvalues: "total"' in block
    # Libellés échappés : Plotly interprète <b>, <a href> dans le texte des traces
    assert "labels: nodes.map((n) => esc(" in block
    matrix = APP_JS[APP_JS.index("function renderScalesMatrix"):APP_JS.index("async function loadScalesObsessions")]
    assert "text: byQuadrant[q].map((r) => esc(r.sub_topic))" in matrix
    assert "name: esc(name)" in APP_JS


def test_scales_front_reads_contract_fields(api, exo_env):
    _seed(exo_env.db)
    row = api.get("/api/telemetry/crystallization").json()["rows"][0]
    for field in ("consumption_min", "crystallization_min", "ratio", "quadrant", "sub_topic", "macro_topic", "commits"):
        assert field in row and f"r.{field}" in APP_JS, field
    cycle = api.get("/api/telemetry/obsessions").json()["current"][0]
    for field in ("key", "start", "duration_days", "launch_intensity_min", "position", "phase", "expected_end"):
        assert field in cycle and f"c.{field}" in APP_JS, field


def test_scales_renders_untrusted_text_escaped():
    block = APP_JS[APP_JS.index("function renderScalesMatrix"):APP_JS.index("async function loadScalesObsessions")]
    assert "${esc(r.sub_topic)}" in block
    block = APP_JS[APP_JS.index("function renderScalesObsessions"):]
    assert "${esc(c.key)}" in block
