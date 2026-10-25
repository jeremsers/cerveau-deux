"""
Suite de vérification v0.8.3 — Moteur dialectique et métacognition : avocat du diable historique
(contexte du passé, sources vérifiées, API, MCP, Command Center), rapport mensuel de biais et question
socratique du matin dans le bootloader.
"""

from __future__ import annotations

import json
import re
import unittest.mock as mock
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.config import settings
from src.consolidators import socratic_engine as se
from src.consolidators.social_semantics import record_belief
from src.database.db_manager import RawActivityRecord
from src.llm.ollama_client import llm_client
from src.utils.local_auth import TOKEN_HEADER, get_local_token

_ROOT = Path(__file__).resolve().parent.parent
APP_JS = (_ROOT / "src" / "web_gui" / "app.js").read_text(encoding="utf-8")
INDEX_HTML = (_ROOT / "src" / "web_gui" / "index.html").read_text(encoding="utf-8")
DEV = "Dev_et_Architecture_Tech"
NOW = datetime(2026, 10, 25, 12)


def _unit(db, uid, ts, content, topic=DEV):
    db.upsert_social_units([{"unit_id": uid, "source": "messenger", "conversation_id": "alice", "conversation_name": "Alice",
                             "start_ts": ts, "end_ts": ts, "message_count": 1, "content": content}])
    db.set_social_unit_tags(uid, topic, "Rust", [])
    return next(u for u in db.get_social_units() if u["unit_id"] == uid)


def _seed_past(db):
    old = _unit(db, "old", "2025-09-10 21:00:00",
                "Réécrire un backend complet en Rust est un piège : la migration prend toujours trois fois plus de temps, "
                "et on abandonne avant la fin. Je préfère migrer module par module.")
    _unit(db, "recent", "2026-10-20 21:00:00", "Je vais réécrire tout le backend en Rust, c'est décidé, Rust partout.")
    _unit(db, "hors_sujet", "2025-05-01 21:00:00", "La recette du gratin dauphinois de ma grand-mère reste imbattable, crème et ail.")
    record_belief(db, "Réécrire un backend complet en Rust est un piège", "pour", old)


# ==============================================================================
# Avocat du diable
# ==============================================================================

def test_gather_past_context_only_old_and_relevant(exo_env):
    db = exo_env.db
    _seed_past(db)
    ctx = se.gather_past_context(db, "Je vais réécrire tout le backend en Rust ce mois-ci", now=NOW)
    labels = {c["label"]: c for c in ctx["items"]}
    assert ctx["cutoff"] == "2026-04-28"
    assert "M1" in labels and labels["M1"]["date"] == "2025-09-10"  # le message récent est exclu (moins de 6 mois)
    assert all("gratin" not in c["text"] for c in ctx["items"])       # hors sujet écarté
    assert labels["A1"]["kind"] == "croyance" and "toujours affirmée" in labels["A1"]["text"]


def test_challenge_keeps_only_known_sources(exo_env, monkeypatch):
    db = exo_env.db
    _seed_past(db)
    answer = se.ChallengeSchema(
        past_self_verdict="Vous auriez refusé : vous disiez que c'est un piège.",
        counter_arguments=[se.CounterArgument(argument="La migration prend trois fois plus de temps.", sources=["[M1]", "[A1]", "[Z9]"], strength="forte")],
        blind_spots=["Le coût de formation"], question="Quel module migrer en premier ?",
    )
    calls = []
    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_structured", lambda prompt, **kw: calls.append((prompt, kw)) or answer)
    res = se.challenge_idea(db, "Je vais réécrire tout le backend en Rust ce mois-ci", now=NOW)
    assert res["challenge"]["counter_arguments"][0]["sources"] == ["M1", "A1"]  # étiquette inventée retirée
    prompt, kw = calls[0]
    assert kw["model"] == settings.MODEL_HEAVY_SYNTHESIS and "[M1] (message, 2025-09-10)" in prompt
    assert llm_client.unload_model.called


def test_challenge_without_model_or_context(exo_env, monkeypatch):
    db = exo_env.db
    res = se.challenge_idea(db, "Une idée sans aucun lien avec le passé enregistré", now=NOW)
    assert res["challenge"] is None and "Aucun extrait" in res["error"]
    _seed_past(db)
    res = se.challenge_idea(db, "Je vais réécrire tout le backend en Rust", now=NOW)
    assert res["challenge"] is None and "indisponible" in res["error"] and res["context"]


def test_api_challenge_requires_token_and_handles_busy_gpu(exo_env, monkeypatch):
    from src.api import server
    from src.llm.ollama_client import VRAMBusyError

    _seed_past(exo_env.db)
    monkeypatch.setattr(server, "_get_graph_rag", lambda: None)
    api = TestClient(server.app, base_url="http://127.0.0.1")
    body = {"idea": "Je vais réécrire tout le backend en Rust"}
    assert api.post("/api/socratic/challenge", json=body).status_code in (401, 403)
    headers = {TOKEN_HEADER: get_local_token("api")}
    data = api.post("/api/socratic/challenge", json=body, headers=headers).json()
    assert data["context"] and data["error"]  # modèle absent : contexte seul
    assert api.post("/api/socratic/challenge", json={"idea": "court"}, headers=headers).status_code == 422

    class Busy:
        def __enter__(self):
            raise VRAMBusyError("occupé")

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(llm_client, "vram_session", lambda timeout=None: Busy())
    assert api.post("/api/socratic/challenge", json=body, headers=headers).status_code == 503


def test_mcp_exposes_challenge_idea(exo_env):
    from src.mcp.exocortex_mcp_server import MCP_TOOLS_SPEC, build_tool_functions, handle_jsonrpc_request

    assert "challenge_idea" in [s["name"] for s in MCP_TOOLS_SPEC]
    assert "challenge_idea" in build_tool_functions()
    _seed_past(exo_env.db)
    res = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                  "params": {"name": "challenge_idea", "arguments": {"idea": "Tout réécrire en Rust", "min_age_months": 0}}},
                                 db_manager=exo_env.db)
    payload = json.loads(res["result"]["content"][0]["text"])
    assert payload["idea"] == "Tout réécrire en Rust" and payload["context"]


def test_front_challenge_card_escaped():
    assert 'id="btn-socratic-challenge"' in INDEX_HTML and 'id="socratic-idea-input"' in INDEX_HTML
    assert '"/api/socratic/challenge"' in APP_JS
    for element_id in re.findall(r'getElementById\("(socratic-[a-z-]+)"\)', APP_JS):
        assert f'id="{element_id}"' in INDEX_HTML
    block = APP_JS[APP_JS.index("function renderSocraticChallenge"):APP_JS.index("// VUE 5 : EXPLORATEUR")]
    for field in ("ch.past_self_verdict", "a.argument", "ch.question", "c.text", "b)"):
        assert f"esc({field}" in block, field


# ==============================================================================
# Rapport mensuel de biais
# ==============================================================================

def _seed_month(db):
    for d in range(1, 29):
        ts = datetime(2026, 9, d, 21)
        db.insert_raw_activities_batch([RawActivityRecord(
            timestamp_start=ts, timestamp_end=ts + timedelta(minutes=90), duration_sec=5400, executable="chrome.exe",
            window_title="Rust", active_input=False)])
        rid = max(r["id"] for r in db.get_unprocessed_raw_activities())
        db.mark_raw_activities_processed([(rid, DEV, "exploration", "Rust", None)])


def test_month_facts_and_report_without_llm(exo_env):
    db = exo_env.db
    _seed_month(db)
    facts = se.compute_month_facts(db, date(2026, 9, 1))
    assert facts["month"] == "2026-09" and facts["commits"] == 0
    assert [r.sub_topic for r in facts["consumption_without_output"]] == ["Rust"]
    assert facts["ratio"][0] == 0.0 and facts["ratio"][1] == 28 * 90
    path = se.generate_bias_report(db, date(2026, 9, 1), use_llm=False)
    text = path.read_text(encoding="utf-8")
    assert path.name == "Biais_2026-09.md" and path.parent == settings.REPORTS_DIR
    assert "Consommation sans aucune production : Rust (2520 min)" in text and se.LLM_PENDING_MARKER in text


def test_monthly_report_trigger_and_completion(exo_env, monkeypatch):
    db = exo_env.db
    _seed_month(db)
    assert se.maybe_generate_monthly_report(db, today=date(2026, 10, 1), use_llm=False) is not None
    assert se.maybe_generate_monthly_report(db, today=date(2026, 10, 2), use_llm=False) is None  # en attente du modèle
    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_structured", lambda **kw: se.BiasReportSchema(
        summary="Beaucoup de veille Rust, aucune production.",
        biases=[se.BiasItem(name="Procrastination productive", evidence="2520 min de lecture Rust, 0 commit", suggestion="Un prototype en 2 h.")]))
    path = se.maybe_generate_monthly_report(db, today=date(2026, 10, 3))
    text = path.read_text(encoding="utf-8")
    assert "### Procrastination productive" in text and se.LLM_PENDING_MARKER not in text
    assert se.maybe_generate_monthly_report(db, today=date(2026, 10, 4)) is None


# ==============================================================================
# Question socratique du matin
# ==============================================================================

def test_fallback_question_uses_old_belief(exo_env):
    db = exo_env.db
    assert "défendu" in se.socratic_fallback_question(db, today=date(2026, 10, 25))
    _seed_past(db)
    q = se.socratic_fallback_question(db, today=date(2026, 10, 25))
    assert "Réécrire un backend complet en Rust est un piège" in q and "2025-09-10" in q


def test_bootloader_has_socratic_section(exo_env, monkeypatch):
    from src.consolidators.night_consolidator import ExecutiveBootloaderSchema, NightConsolidator
    from src.database.db_manager import DailyMetricRecord

    db = exo_env.db
    _seed_past(db)
    metric = DailyMetricRecord(date=date(2026, 10, 24), total_screen_sec=3600, active_production_sec=1800, passive_exploration_sec=0,
                               max_hyperfocus_sec=0, max_hyperfocus_topic=None, context_switches_per_hour=0.0, read_vs_write_ratio=0.0,
                               top_topics_json="{}")
    consolidator = NightConsolidator(db_manager=db)
    consolidator.generate_executive_bootloader(date(2026, 10, 24), metric, settings.MODEL_FAST_VISION)
    text = settings.BOOTLOADER_PATH.read_text(encoding="utf-8")
    assert "## 5. Question Socratique du Matin" in text and "pensez-vous toujours que" in text

    prompts = []
    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_structured", lambda prompt, **kw: prompts.append(prompt) or ExecutiveBootloaderSchema(
        last_active_state="Arrêt sur main.rs", immediate_next_steps=["a", "b", "c"], socratic_question="Pourquoi Rust maintenant ?"))
    db.insert_raw_activities_batch([RawActivityRecord(timestamp_start=datetime(2026, 10, 24, 20), timestamp_end=datetime(2026, 10, 24, 21),
                                                      duration_sec=3600, executable="code.exe", window_title="main.rs")])
    consolidator.generate_executive_bootloader(date(2026, 10, 24), metric, settings.MODEL_FAST_VISION)
    assert "> Pourquoi Rust maintenant ?" in settings.BOOTLOADER_PATH.read_text(encoding="utf-8")
    assert "Réécrire un backend complet en Rust est un piège" in prompts[0]
