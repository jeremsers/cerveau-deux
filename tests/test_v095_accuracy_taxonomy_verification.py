"""
Vérification v0.9.5 — Audit v0.9.2, lot 3 : exactitude et taxonomie (M1, M2, I3, I4, I7, I8, I9, S2).
Chaque test rejoue une reproduction de l'audit du 25/10/2026 sur un coffre temporaire.
"""

from __future__ import annotations

import json
import sqlite3
import subprocess
import unittest.mock as mock
from datetime import date, datetime, timedelta

from src.config import settings
from src.consolidators import social_semantics as ss
from src.consolidators import taxonomy_consolidator as tc
from src.database.db_manager import DailyMetricRecord, DBManager, RawActivityRecord
from src.utils.cognitive_metrics import daily_social_series, social_production_correlation

LONG = ("Réflexion détaillée sur l'architecture des agents logiciels et la façon de les orchestrer proprement dans un "
        "système local, avec des arguments, des contre-exemples et un cas concret tiré de mon propre projet.")


def _messages(db, per_day, start=date(2025, 1, 1), conv="c"):
    msgs = []
    for i, n in enumerate(per_day):
        for k in range(n):
            msgs.append({"source": "messenger", "message_id": f"{conv}{i}-{k}", "timestamp": datetime.combine(start + timedelta(days=i), datetime.min.time()) + timedelta(hours=20, minutes=k),
                         "author": "Moi", "is_me": True, "content": f"message {i} {k}", "conversation_id": conv,
                         "conversation_name": "A", "conversation_type": "dm"})
    db.insert_social_messages_batch(msgs)
    from src.consolidators.social_stats import refresh_social_stats

    refresh_social_stats(db, full=True)


# ==============================================================================
# M1 — Corrélation social ↔ production sur des journées mesurées
# ==============================================================================

def test_m1_estimated_cold_start_days_are_not_production(exo_env):
    db = exo_env.db
    for i in range(10):
        db.upsert_daily_metrics(DailyMetricRecord(
            date=date(2025, 1, 1) + timedelta(days=i), total_screen_sec=3600 * (1 + i % 3), active_production_sec=int(2520 * (1 + i % 3)),
            passive_exploration_sec=0, max_hyperfocus_sec=0, context_switches_per_hour=0, read_vs_write_ratio=0.4,
            top_topics_json="{}", is_estimated=True))
    _messages(db, [1 + (i % 3) * 5 for i in range(10)])
    series = daily_social_series(db.get_social_hourly_stats(), db.get_daily_production_minutes(), db.get_measured_days())
    res = social_production_correlation(series)
    assert db.get_daily_production_minutes() == {}
    assert res["days"] == 0 and res["verdict"] == "données insuffisantes"


def test_m1_zero_production_measured_days_count(exo_env):
    db = exo_env.db
    start = date(2025, 2, 1)
    acts = []
    for i in range(10):
        social_day = i % 2 == 0
        t = datetime.combine(start + timedelta(days=i), datetime.min.time()) + timedelta(hours=9)
        # Jours très sociaux : exploration seulement (production nulle mais journée mesurée par le démon)
        acts.append(RawActivityRecord(timestamp_start=t, timestamp_end=t + timedelta(hours=1), duration_sec=3600,
                                      executable="chrome.exe" if social_day else "Code.exe", window_title="x",
                                      semantic_topic="Dev_et_Architecture_Tech", cognitive_mode="exploration" if social_day else "production",
                                      active_input=True, processed=True))
    db.insert_raw_activities_batch(acts)
    _messages(db, [30 if i % 2 == 0 else 2 for i in range(10)], start=start)
    series = daily_social_series(db.get_social_hourly_stats(), db.get_daily_production_minutes(), db.get_measured_days())
    res = social_production_correlation(series)
    assert res["days"] == 10
    assert res["verdict"] == "procrastination" and res["same_day_r"] < -0.9


# ==============================================================================
# M2 — « Nuancé » n'est pas une position contraire
# ==============================================================================

def test_m2_nuanced_position_adds_evidence_without_revision(exo_env):
    unit = {"unit_id": "u1", "source": "messenger", "start_ts": "2025-01-01 10:00:00", "content": "x", "semantic_topic": "IA_et_LLM_Local"}
    ss.record_belief(exo_env.db, "Les modèles locaux suffisent pour coder", "pour", unit)
    later = {**unit, "unit_id": "u2", "start_ts": "2025-06-01 10:00:00"}
    assert ss.record_belief(exo_env.db, "Les modèles locaux suffisent pour coder", "nuancé", later) == "evidence"
    assert ss.record_belief(exo_env.db, "Les modèles locaux suffisent pour coder", "contre", {**later, "unit_id": "u3"}) == "revised"


# ==============================================================================
# I3 — Toutes les tables taxonomisées suivent fusions et archivages
# ==============================================================================

def test_i3_merge_and_usage_cover_new_tables(exo_env):
    db = exo_env.db
    sub = db.resolve_sub_topic("IA_et_LLM_Local", "Agents Autonomes")
    db.upsert_social_units([{"unit_id": "u1", "source": "messenger", "conversation_id": "c", "start_ts": "2026-01-01 10:00:00",
                             "end_ts": "2026-01-01 10:00:00", "message_count": 1, "content": "x" * 250}])
    db.set_social_unit_tags("u1", "IA_et_LLM_Local", sub, [])
    idea_id = db.insert_idea("Agent qui trie mes mails", "", "IA_et_LLM_Local", sub, [], {"kind": "chat", "ref": "s"}, "2026-01-01 10:00:00")
    db.upsert_web_page("https://ex.org/a", "ex.org", "A", "t" * 600)
    page_id = db.get_pending_web_pages()[0]["id"]
    db.mark_web_page_digested(page_id, "digested", "IA_et_LLM_Local", sub)
    assert db.get_sub_topic_usage()[("IA_et_LLM_Local", sub)] == 3

    db.merge_sub_topic("IA_et_LLM_Local", sub, "Agents_IA")
    assert db.get_social_units()[0]["sub_topic"] == "Agents_IA"
    assert db.get_idea(idea_id)["sub_topic"] == "Agents_IA"
    with db.get_connection() as conn:
        assert conn.execute("SELECT sub_topic FROM web_pages;").fetchone()[0] == "Agents_IA"


def test_i3_social_only_sub_topic_is_not_archived(exo_env):
    db = exo_env.db
    sub = db.resolve_sub_topic("Philo_et_Epistemologie", "Stoicisme", seen_at=datetime(2025, 1, 1))
    db.upsert_social_units([{"unit_id": "u1", "source": "messenger", "conversation_id": "c", "start_ts": "2025-01-01 10:00:00",
                             "end_ts": "2025-01-01 10:00:00", "message_count": 1, "content": "x" * 250}])
    db.set_social_unit_tags("u1", "Philo_et_Epistemologie", sub, [])
    tc.consolidate_sub_topics(db, use_embeddings=False, now=datetime(2026, 10, 25))
    assert {r["sub_topic"]: r["status"] for r in db.get_sub_topics(active_only=False)}[sub] == "active"


# ==============================================================================
# I4 — Unité oubliée par le modèle : reprise, puis A_Trier après 3 essais
# ==============================================================================

def test_i4_forgotten_unit_is_retried_then_given_up(exo_env):
    db = exo_env.db
    db.insert_social_messages_batch([
        {"source": "messenger", "message_id": f"m{i}", "timestamp": datetime(2025, 5, 1, 9) + timedelta(hours=6 * i), "author": "Moi",
         "is_me": True, "content": f"{LONG} ({i})", "conversation_id": "c1", "conversation_name": "Bob", "conversation_type": "dm"}
        for i in range(3)
    ])
    ss.refresh_units(db)
    first = db.get_social_units()[0]["unit_id"]
    # Le modèle oublie toujours l'unité « (0) » ; au premier passage, il oublie aussi la deuxième
    calls = {"n": 0}

    def answer(prompt, response_model, **kwargs):
        calls["n"] += 1
        items = []
        for line in prompt.splitlines():
            if line.startswith("- [") and "(0)" not in line and not (calls["n"] == 1 and "(1)" in line):
                items.append(ss.SocialTagItem(item_id=line[3:line.index("]")], semantic_topic="IA_et_LLM_Local", sub_topic="Agents"))
        return ss.SocialTagBatch(items=items)

    with mock.patch.object(ss.llm_client, "generate_structured", side_effect=answer):
        ss.tag_units(db)
        untagged = db.get_social_units(tagged=False)
        assert len(untagged) == 2 and all(u["tag_attempts"] == 1 for u in untagged)
        ss.tag_units(db)
        assert [u["unit_id"] for u in db.get_social_units(tagged=False)] == [first]
        ss.tag_units(db)
    units = {u["unit_id"]: u for u in db.get_social_units()}
    assert db.get_social_units(tagged=False) == []
    assert units[first]["semantic_topic"] == "A_Trier" and units[first]["tag_attempts"] == 3
    assert sum(u["semantic_topic"] == "IA_et_LLM_Local" for u in units.values()) == 2


# ==============================================================================
# I7 — Rétro-classification : file qui avance
# ==============================================================================

def _sessions(db, n_atrier=20, n_ok=5):
    with db.get_connection() as conn:
        for i in range(n_ok + n_atrier):
            topic = "A_Trier" if i >= n_ok else "IA_et_LLM_Local"
            day = (date(2026, 1, 1) + timedelta(days=i)).isoformat()
            conn.execute("INSERT INTO chat_sessions VALUES (?,?,?,?,?,?,?,?,?,NULL,NULL)",
                         (f"s{i:02d}", f"{day} 10:00:00", f"{day} 11:00:00", 3, 300, json.dumps([topic]), "[]",
                          f"session {i} sur les agents RAG", "success"))


def test_i7_atrier_sessions_do_not_block_the_queue(exo_env):
    db = exo_env.db
    _sessions(db)
    fake = tc.BackfillBatch(items=[tc.BackfillItem(item_id=str(k), sub_topic="Agents_Rag") for k in range(20)])
    with mock.patch.object(tc.llm_client, "is_alive", return_value=True), \
         mock.patch.object(tc.llm_client, "generate_structured", return_value=fake), \
         mock.patch.object(tc.llm_client, "unload_model", return_value=True):
        stats = tc.backfill_taxonomy(db, max_items=20)
    assert stats["items"] == 5


def test_i7_never_classified_items_leave_the_queue(exo_env):
    db = exo_env.db
    _sessions(db, n_atrier=0, n_ok=6)
    empty = tc.BackfillBatch(items=[])
    with mock.patch.object(tc.llm_client, "is_alive", return_value=True), \
         mock.patch.object(tc.llm_client, "generate_structured", return_value=empty), \
         mock.patch.object(tc.llm_client, "unload_model", return_value=True):
        for _ in range(db.BACKFILL_MAX_ATTEMPTS):
            assert tc.backfill_taxonomy(db, max_items=10)["pending"] == 6
        assert db.get_taxonomy_backfill_candidates("session") == []


def test_i7_cpu_fallback_does_not_burn_attempts(exo_env):
    db = exo_env.db
    _sessions(db, n_atrier=0, n_ok=2)
    for _ in range(4):
        tc.backfill_taxonomy(db, max_items=10, use_llm=False)
    assert len(db.get_taxonomy_backfill_candidates("session")) == 2


# ==============================================================================
# I8 — Messenger HTML puis JSON : pas de doublon
# ==============================================================================

def test_i8_same_thread_in_html_then_json_is_not_duplicated(exo_env):
    from src.ingestors.social_ingestor import ingest_social

    thread = settings.SOCIAL_RAW_DIR / "messages" / "inbox" / "alice_123"
    thread.mkdir(parents=True, exist_ok=True)
    (thread / "message_1.html").write_text(
        "<html><head><title>Alice</title></head><body>"
        "<div class='_a6-g'><div class='_a6-h'>Moi Meme</div><div class='_a6-p'><div>Salut, tu viens demain ?</div></div>"
        "<div class='_a6-o'>24 oct. 2026, 21:03</div></div></body></html>", encoding="utf-8")
    ingest_social(exo_env.db, root=settings.SOCIAL_RAW_DIR, my_names=["Moi Meme"])
    (thread / "message_1.html").unlink()
    ts_ms = int(datetime(2026, 10, 24, 21, 3, 27).timestamp() * 1000)
    (thread / "message_1.json").write_text(json.dumps({
        "title": "Alice", "participants": [{"name": "Alice"}, {"name": "Moi Meme"}],
        "messages": [{"sender_name": "Moi Meme", "timestamp_ms": ts_ms, "content": "Salut, tu viens demain ?"}]}), encoding="utf-8")
    ingest_social(exo_env.db, root=settings.SOCIAL_RAW_DIR, my_names=["Moi Meme"])
    assert len(exo_env.db.get_social_messages()) == 1


def test_i8_migration_v14_deduplicates_existing_rows(tmp_path):
    db_path = tmp_path / "legacy.db"
    DBManager(db_path=db_path)
    with sqlite3.connect(db_path) as conn:
        conn.execute("DROP INDEX idx_social_dedup;")
        conn.execute("UPDATE social_raw_messages SET dedup_key = NULL;")
        rows = [("messenger", "messenger:a", "2026-10-24 21:03:00"), ("messenger", "messenger:b", "2026-10-24 21:03:27"),
                ("discord", "discord:1", "2026-10-24 21:03:00"), ("discord", "discord:2", "2026-10-24 21:03:10")]
        conn.executemany(
            "INSERT INTO social_raw_messages (source, message_id, timestamp, author, is_me, content, char_count, conversation_id, "
            "conversation_name, conversation_type, imported_at) VALUES (?, ?, ?, 'Moi', 1, 'Salut !', 7, 't', 'A', 'dm', '2026-10-25');",
            rows)
        conn.execute("PRAGMA user_version = 13;")
    DBManager(db_path=db_path)
    with sqlite3.connect(db_path) as conn:
        assert [r[0] for r in conn.execute("SELECT source FROM social_raw_messages ORDER BY id;")] == ["messenger", "discord", "discord"]
        assert conn.execute("PRAGMA user_version;").fetchone()[0] >= 14


# ==============================================================================
# I9 — Historique Git : marge de relecture, fuseau, réattribution
# ==============================================================================

def test_i9_git_since_has_a_margin_and_atrier_commits_are_retried(exo_env, monkeypatch):
    from src.ingestors import git_history

    db = exo_env.db
    captured = {}

    def fake_git(repo, args, timeout=30.0):
        if args[0] == "log":
            captured["since"] = next(a for a in args if a.startswith("--since="))
        return ""

    db.insert_git_commits_batch([{"repo_path": "R", "commit_hash": "h1", "timestamp": "2026-10-20 10:00:00", "is_me": True}])
    monkeypatch.setattr(git_history, "validate_repo_path", lambda p: p)
    monkeypatch.setattr(git_history, "_run_git", fake_git)
    monkeypatch.setattr(db, "get_projects", lambda: [{"project_id": "p", "repo_path": "R"}])
    git_history.collect_git_commits(db, now=datetime(2026, 10, 25))
    assert captured["since"] == "--since=2026-10-06 10:00:00"

    # Le commit est rangé A_Trier faute d'activité, puis rattaché quand l'activité de l'heure précédente est classée
    assert db.get_git_commits()[0]["semantic_topic"] == "A_Trier"
    db.insert_raw_activities_batch([RawActivityRecord(
        timestamp_start=datetime(2026, 10, 20, 9, 30), timestamp_end=datetime(2026, 10, 20, 9, 55), duration_sec=1500,
        executable="Code.exe", window_title="x", semantic_topic="Dev_et_Architecture_Tech", cognitive_mode="production",
        active_input=True, processed=True)])
    git_history.attribute_commits_to_topics(db, now=datetime(2026, 10, 25))
    assert db.get_git_commits()[0]["semantic_topic"] == "Dev_et_Architecture_Tech"


def test_i9_git_timestamps_use_local_timezone(monkeypatch):
    from src.ingestors import git_history

    monkeypatch.setattr(settings, "LOCAL_TIMEZONE", "Europe/Paris")
    assert git_history._to_local_naive("2026-07-01T10:00:00+00:00") == "2026-07-01 12:00:00"


# ==============================================================================
# S2 — Statut Kanban fermé
# ==============================================================================

def test_s2_unknown_kanban_status_rejected(exo_env):
    from fastapi.testclient import TestClient
    from src.api.server import app
    from src.consolidators.kanban_engine import kanban_engine
    from src.utils.local_auth import TOKEN_HEADER, get_local_token

    task_id = kanban_engine.create_task(project_id="exocortex", title="Test")
    client = TestClient(app, base_url="http://127.0.0.1")
    auth = {TOKEN_HEADER: get_local_token("api")}
    assert client.patch(f"/api/kanban/tasks/{task_id}/status", json={"status": "n_importe_quoi"}, headers=auth).status_code == 422
    assert client.patch(f"/api/kanban/tasks/{task_id}/status", json={"status": "done"}, headers=auth).status_code == 200
    assert client.post("/api/kanban/tasks", json={"title": "x", "initial_status": "bidon"}, headers=auth).status_code == 422
