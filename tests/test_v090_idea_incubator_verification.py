"""
Suite de vérification v0.9.0 — Incubateur d'idées : extraction depuis chats IA, mémos vocaux et
messages (curseurs de lecture), dédoublonnage par titre et par similarité bge-m3, passage en
incubation, open loops du bootloader, promotion en tâche Kanban, API et vue « Incubateur ».
"""

from __future__ import annotations

import re
import sqlite3
import unittest.mock as mock
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.config import settings
from src.consolidators import idea_incubator as inc
from src.database.db_manager import ChatMessageRecord, ChatSessionRecord
from src.llm.ollama_client import llm_client
from src.utils.local_auth import TOKEN_HEADER, get_local_token

_ROOT = Path(__file__).resolve().parent.parent
APP_JS = (_ROOT / "src" / "web_gui" / "app.js").read_text(encoding="utf-8")
INDEX_HTML = (_ROOT / "src" / "web_gui" / "index.html").read_text(encoding="utf-8")
IA = "IA_et_LLM_Local"
NOW = datetime.now().replace(hour=3, minute=0, second=0, microsecond=0)


@pytest.fixture(autouse=True)
def _reset_embedding_backoff(monkeypatch):
    """Le délai de garde après un échec d'embedding est un état de module : remis à zéro à chaque test."""
    monkeypatch.setattr(inc, "_embedding_failed_at", None)


def _session(db, sid, ts, prompts):
    db.insert_chat_sessions_batch([ChatSessionRecord(session_id=sid, timestamp_start=ts, timestamp_end=ts, turn_count=len(prompts), user_char_count=1)])
    db.insert_chat_messages_batch([ChatMessageRecord(session_id=sid, turn_index=i, timestamp=ts, user_prompt=p, ai_response="r", user_char_count=len(p))
                                   for i, p in enumerate(prompts)])


def _cand(title, pitch="", topic=IA, sub="Agents LLM"):
    return inc.IdeaCandidate(title=title, pitch=pitch, semantic_topic=topic, sub_topic=sub)


# ==============================================================================
# Sources et curseurs
# ==============================================================================

def test_chat_voice_and_social_candidates_with_cursors(exo_env):
    db = exo_env.db
    _session(db, "gemini_abc", NOW - timedelta(days=1), ["Et si je faisais un agent qui trie mes mails ?", "Comment l'héberger ?"])
    _session(db, "voice_20261024_x", NOW - timedelta(days=1), ["Idée : un podcast sur les outils locaux."])
    _session(db, "vieille", NOW - timedelta(days=90), ["Ancienne session"])
    social_ts = (NOW - timedelta(days=5)).replace(hour=21).strftime("%Y-%m-%d %H:%M:%S")
    db.upsert_social_units([{"unit_id": "u1", "source": "messenger", "conversation_id": "a", "conversation_name": "A",
                             "start_ts": social_ts, "end_ts": social_ts, "message_count": 1, "content": "x" * 250}])
    since = (NOW - timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
    items = db.get_idea_chat_candidates(since)
    assert {(i["kind"], i["ref"], i["cursor"]) for i in items} == {("chat", "gemini_abc", "1"), ("voice", "voice_20261024_x", "0")}
    assert "trie mes mails" in next(i for i in items if i["ref"] == "gemini_abc")["text"]
    db.set_idea_cursor("chat", "gemini_abc", "1")
    db.insert_chat_messages_batch([ChatMessageRecord(session_id="gemini_abc", turn_index=2, timestamp=NOW, user_prompt="Nouveau tour", ai_response="", user_char_count=5)])
    again = {i["ref"]: i for i in db.get_idea_chat_candidates(since)}
    assert again["gemini_abc"]["text"] == "Nouveau tour" and again["gemini_abc"]["cursor"] == "2"
    assert [u["ref"] for u in db.get_idea_social_candidates()] == ["u1"]
    db.set_idea_cursor("social", "u1", "1")
    assert db.get_idea_social_candidates() == []


# ==============================================================================
# Dédoublonnage et statuts
# ==============================================================================

def test_dedupe_by_title_and_mentions_promote_to_incubation(exo_env):
    db = exo_env.db
    src1 = {"kind": "chat", "ref": "s1", "date": "2026-10-01", "excerpt": "a"}
    src2 = {"kind": "voice", "ref": "v1", "date": "2026-10-05", "excerpt": "b"}
    id1, merged = inc.add_idea(db, _cand("Agent de tri des mails", "Trier automatiquement."), src1, "2026-10-01 10:00:00", use_embeddings=False)
    assert not merged
    id2, merged = inc.add_idea(db, _cand("Agent tri mails", "Trier automatiquement les mails entrants par priorité."), src2,
                               "2026-10-05 10:00:00", use_embeddings=False)
    assert merged and id2 == id1
    idea = db.get_idea(id1)
    assert idea["mentions"] == 2 and idea["status"] == "incubation"
    assert idea["pitch"] == "Trier automatiquement les mails entrants par priorité."  # pitch le plus riche gardé
    assert str(idea["first_seen"]).startswith("2026-10-01") and str(idea["last_seen"]).startswith("2026-10-05")
    # Même source : pas de nouvelle mention
    inc.add_idea(db, _cand("Agent de tri des mails"), src2, "2026-10-05 10:00:00", use_embeddings=False)
    assert db.get_idea(id1)["mentions"] == 2
    assert db.get_idea(id1)["sub_topic"] == "Agents_LLM"


def test_dedupe_by_embedding_similarity(exo_env, monkeypatch):
    db = exo_env.db
    vectors = {"Podcast sur l'IA locale. ": [1.0, 0.0], "Émission audio autour des LLM hors ligne. ": [0.97, 0.1],
               "Recette de pain au levain. ": [0.0, 1.0]}
    monkeypatch.setattr(llm_client, "generate_embeddings", lambda text, **kw: vectors[text])
    a, _ = inc.add_idea(db, _cand("Podcast sur l'IA locale"), {"kind": "chat", "ref": "1"}, "2026-10-01 10:00:00")
    b, merged = inc.add_idea(db, _cand("Émission audio autour des LLM hors ligne"), {"kind": "chat", "ref": "2"}, "2026-10-02 10:00:00")
    c, merged_c = inc.add_idea(db, _cand("Recette de pain au levain", topic="Nutrition_et_Cuisine", sub=None), {"kind": "chat", "ref": "3"}, "2026-10-02 10:00:00")
    assert merged and b == a and not merged_c and c != a


def test_archived_ideas_do_not_absorb_new_ones(exo_env):
    db = exo_env.db
    a, _ = inc.add_idea(db, _cand("Agent de tri des mails"), {"kind": "chat", "ref": "1"}, "2026-10-01 10:00:00", use_embeddings=False)
    db.set_idea_status(a, "archived")
    b, merged = inc.add_idea(db, _cand("Agent de tri des mails"), {"kind": "chat", "ref": "2"}, "2026-10-09 10:00:00", use_embeddings=False)
    assert not merged and b != a
    with pytest.raises(ValueError):
        db.set_idea_status(a, "inconnu")


# ==============================================================================
# Extraction nocturne
# ==============================================================================

def test_extract_ideas_end_to_end(exo_env, monkeypatch):
    db = exo_env.db
    _session(db, "gemini_abc", NOW - timedelta(days=1), ["Et si je faisais un agent qui trie mes mails ?"])
    _session(db, "voice_x", NOW - timedelta(days=1), ["Rappel : acheter du pain."])
    prompts = []

    def fake(prompt, response_model, **kw):
        prompts.append(prompt)
        idx = "0" if prompt.index("trie mes mails") < prompt.index("Rappel") else "1"
        return inc.IdeaExtractionBatch(items=[inc.IdeaExtractionItem(item_id=idx, ideas=[_cand("Agent de tri des mails", "Trier.")]),
                                              inc.IdeaExtractionItem(item_id="7", ideas=[_cand("Hors lot")])])

    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_structured", fake)
    monkeypatch.setattr(llm_client, "generate_embeddings", mock.MagicMock(side_effect=ConnectionError("hors ligne")))
    stats = inc.run_incubator_pass(db)
    assert stats == {"texts": 2, "new": 1, "merged": 0}
    yesterday_str = (NOW - timedelta(days=1)).strftime("%Y-%m-%d")
    assert f"(chat IA, {yesterday_str})" in prompts[0] and f"(mémo vocal, {yesterday_str})" in prompts[0]
    ideas = db.get_ideas()
    assert [i["title"] for i in ideas] == ["Agent de tri des mails"] and ideas[0]["sources"][0]["ref"] == "gemini_abc"
    # Second passage : curseurs avancés, rien à relire
    assert inc.run_incubator_pass(db)["texts"] == 0


def test_failed_batch_keeps_cursors_and_cpu_mode_waits(exo_env, monkeypatch):
    db = exo_env.db
    _session(db, "gemini_abc", NOW - timedelta(days=1), ["Une idée"])
    assert inc.run_incubator_pass(db, use_llm=False) == {"texts": 0, "new": 0, "merged": 0}
    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_structured", mock.MagicMock(side_effect=ValueError("JSON invalide")))
    inc.run_incubator_pass(db)
    assert db.get_idea_cursor("chat", "gemini_abc") is None


def test_open_loops_feed_incubator_idempotently(exo_env):
    from src.consolidators.night_consolidator import OpenLoopItem

    db = exo_env.db
    loops = [OpenLoopItem(title="Support SSE pour Cursor", summary_pitch="Étudier un transport SSE.")]
    assert inc.add_open_loops(db, loops, "2026-10-24", use_embeddings=False) == {"new": 1, "merged": 0}
    assert inc.add_open_loops(db, loops, "2026-10-24", use_embeddings=False) == {"new": 0, "merged": 1}
    idea = db.get_ideas()[0]
    assert idea["mentions"] == 1 and idea["sources"][0]["kind"] == "open_loop"
    inc.add_open_loops(db, loops, "2026-10-25", use_embeddings=False)  # revenu le lendemain : nouvelle mention
    assert db.get_ideas()[0]["mentions"] == 2 and db.get_ideas()[0]["status"] == "incubation"


# ==============================================================================
# Promotion, API, vue
# ==============================================================================

def test_promote_idea_creates_radar_task(exo_env):
    from src.consolidators.kanban_engine import kanban_engine

    db = exo_env.db
    idea_id, _ = inc.add_idea(db, _cand("Agent de tri des mails", "Trier."), {"kind": "chat", "ref": "s", "date": "2026-10-01", "excerpt": "mails"},
                              "2026-10-01 10:00:00", use_embeddings=False)
    task_id = inc.promote_idea(db, idea_id, kanban=kanban_engine)
    task = next(t for t in db.get_kanban_tasks(project_id="exocortex") if t["task_id"] == task_id)
    assert task["status"] == "radar" and task["title"] == "Agent de tri des mails" and task["component_tag"] == "agents_llm"
    assert "chat IA du 2026-10-01" in task["summary_pitch"]
    assert db.get_idea(idea_id)["status"] == "promoted" and db.get_idea(idea_id)["promoted_task_id"] == task_id
    assert inc.promote_idea(db, idea_id, kanban=kanban_engine) == task_id  # pas de second ticket


def test_api_ideas(exo_env):
    from src.api.server import app

    db = exo_env.db
    a, _ = inc.add_idea(db, _cand("Agent de tri des mails"), {"kind": "chat", "ref": "1"}, "2026-10-01 10:00:00", use_embeddings=False)
    inc.add_idea(db, _cand("Podcast IA locale", sub="Vulgarisation"), {"kind": "voice", "ref": "2"}, "2026-10-02 10:00:00", use_embeddings=False)
    api = TestClient(app, base_url="http://127.0.0.1")
    data = api.get("/api/ideas").json()
    assert data["counts"]["inbox"] == 2 and len(data["ideas"]) == 2
    headers = {TOKEN_HEADER: get_local_token("api")}
    assert api.post(f"/api/ideas/{a}/status", json={"status": "archived"}).status_code in (401, 403)
    assert api.post(f"/api/ideas/{a}/status", json={"status": "archived"}, headers=headers).json()["status"] == "archived"
    assert api.post(f"/api/ideas/{a}/status", json={"status": "promoted"}, headers=headers).status_code == 422
    assert api.get("/api/ideas?status=archived").json()["ideas"][0]["id"] == a
    res = api.post(f"/api/ideas/{a}/promote", json={}, headers=headers).json()
    assert res["status"] == "promoted" and res["task_id"].startswith("EXO-")
    assert api.post("/api/ideas/9999/promote", json={}, headers=headers).status_code == 404


def test_ideas_view_wired_and_escaped():
    assert 'data-view="ideas"' in INDEX_HTML and 'id="view-ideas"' in INDEX_HTML and 'case "ideas":' in APP_JS
    for element_id in re.findall(r'getElementById\("(ideas-[a-z-]+)"\)', APP_JS):
        assert f'id="{element_id}"' in INDEX_HTML
    block = APP_JS[APP_JS.index("function renderIdeaCard"):APP_JS.index("async function promoteIdea")]
    for field in ("idea.title", "idea.pitch", "s.excerpt"):
        assert f"esc({field}" in block or f"esc(({field}" in block, field
    assert 'case "idea-promote":' in APP_JS and 'case "idea-status":' in APP_JS


def test_migration_v12(exo_env):
    with sqlite3.connect(settings.DB_PATH) as conn:
        assert conn.execute("PRAGMA user_version;").fetchone()[0] >= 12
        assert {"ideas", "idea_scan_cursor"} <= {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';")}
