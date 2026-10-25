"""
Suite de vérification v0.8.1 — Statistiques et rythmes sociaux : agrégats horaires et par
conversation (incrémentaux), initiations et délais de réponse, phases « burst » / « ermite »,
corrélation avec la production, API et vue « Social » du Command Center.
"""

from __future__ import annotations

import re
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.config import settings
from src.consolidators.social_stats import compute_conversation_stats, refresh_social_stats
from src.database.db_manager import RawActivityRecord
from src.utils.cognitive_metrics import (
    build_weekly_heatmaps,
    daily_social_series,
    detect_social_phases,
    social_production_correlation,
)

WEB = Path(__file__).resolve().parent.parent / "src" / "web_gui"
APP_JS = (WEB / "app.js").read_text(encoding="utf-8")
INDEX_HTML = (WEB / "index.html").read_text(encoding="utf-8")


def _msg(i, ts, is_me, conv="alice", source="messenger", content="message", name="Alice"):
    return {"source": source, "message_id": f"{source}:{conv}:{i}", "timestamp": ts, "author": "moi" if is_me else name,
            "is_me": is_me, "content": content, "conversation_id": conv, "conversation_name": name, "conversation_type": "dm"}


# ==============================================================================
# Statistiques par conversation
# ==============================================================================

def test_conversation_stats_initiations_and_replies():
    t = datetime(2026, 10, 20, 9)
    msgs = [
        _msg(1, t, False), _msg(2, t + timedelta(minutes=10), True), _msg(3, t + timedelta(minutes=12), False),
        _msg(4, t + timedelta(minutes=42), True),
        # 8 h de silence : nouvelle initiation, par moi
        _msg(5, t + timedelta(hours=9), True), _msg(6, t + timedelta(hours=9, minutes=5), True),
        _msg(7, t + timedelta(hours=10), False),
    ]
    for m in msgs:
        m["char_count"] = len(m["content"])
    s = compute_conversation_stats(msgs)
    assert (s["messages_mine"], s["messages_theirs"]) == (4, 3)
    assert (s["initiations_mine"], s["initiations_theirs"]) == (1, 1)
    assert s["avg_reply_min_mine"] == 20.0  # médiane de 10 et 30 min
    assert s["avg_reply_min_theirs"] == 28.5  # médiane de 2 et 55 min
    assert s["active_days"] == 1 and s["first_ts"] == "2026-10-20 09:00:00"


def test_refresh_is_incremental(exo_env, monkeypatch):
    db = exo_env.db
    t = datetime(2026, 10, 20, 21)
    db.insert_social_messages_batch([_msg(1, t, True), _msg(2, t + timedelta(minutes=3), False)])
    assert refresh_social_stats(db) == {"days": 1, "conversations": 1}
    assert refresh_social_stats(db) == {"days": 0, "conversations": 0}
    db.insert_social_messages_batch([_msg(3, t + timedelta(days=1), True, conv="bob", name="Bob")])
    assert refresh_social_stats(db) == {"days": 1, "conversations": 1}
    hourly = db.get_social_hourly_stats()
    assert [(h["day"], h["hour"], h["sent"], h["received"]) for h in hourly] == [("2026-10-20", 21, 1, 1), ("2026-10-21", 21, 1, 0)]
    assert {c["conversation_id"] for c in db.get_social_conversation_stats()} == {"alice", "bob"}


def test_ingest_refreshes_stats_and_exclusion_cleans_them(exo_env):
    from tests.test_v080_social_ingestion_verification import _messenger_export
    from src.ingestors.social_ingestor import ingest_social

    _messenger_export(settings.SOCIAL_RAW_DIR)
    ingest_social(exo_env.db, my_names=["Jérémy Sersoub"], excluded_conversations=[])
    assert len(exo_env.db.get_social_conversation_stats()) == 3
    ingest_social(exo_env.db, my_names=["Jérémy Sersoub"], excluded_conversations=["Projet Homelab"])
    stats = exo_env.db.get_social_conversation_stats()
    assert {c["conversation_name"] for c in stats} == {"Alice Martin", "David"}
    assert all(h["day"] != "2025-12-03" for h in exo_env.db.get_social_hourly_stats())


# ==============================================================================
# Rythmes : cartes, phases, corrélation
# ==============================================================================

def test_weekly_heatmaps():
    hm = build_weekly_heatmaps(
        [{"day": "2026-10-19", "hour": 22, "sent": 3, "received": 2}],  # lundi
        [{"day": "2026-10-21", "hour": 10, "minutes": 45.0}],          # mercredi
    )
    assert hm["days"][0] == "Lundi" and hm["social"][0][22] == 5 and hm["production"][2][10] == 45.0


def _series(volumes, production=None, start=date(2026, 1, 1)):
    rows = [{"day": (start + timedelta(days=i)).isoformat(), "hour": 12, "sent": v, "received": 0} for i, v in enumerate(volumes) if v]
    prod = {(start + timedelta(days=i)).isoformat(): p for i, p in enumerate(production or [])}
    series = daily_social_series(rows, prod)
    return series


def test_daily_series_fills_gaps():
    series = _series([5, 0, 0, 7])
    assert [s["sent"] for s in series] == [5, 0, 0, 7] and len(series) == 4


def test_detect_burst_and_hermit_phases():
    volumes = [10] * 14 + [60] * 7 + [10] * 14 + [1] * 10 + [10] * 7
    series = _series(volumes)
    phases = detect_social_phases(series)
    kinds = [p["phase"] for p in phases]
    assert kinds == ["burst", "ermite"]
    burst = phases[0]
    assert (burst["start"], burst["end"], burst["days"]) == ("2026-01-15", "2026-01-21", 7)
    assert (phases[1]["start"], phases[1]["days"]) == ("2026-02-05", 10)
    assert {s["phase"] for s in series} == {"normal", "burst", "ermite"}


@pytest.mark.parametrize("production,verdict", [
    ([300 - 4 * v for v in [10, 60, 15, 50, 5, 55, 20, 45, 10, 60]], "procrastination"),
    ([60 + 4 * v for v in [10, 60, 15, 50, 5, 55, 20, 45, 10, 60]], "validation"),
])
def test_social_production_correlation(production, verdict):
    series = _series([10, 60, 15, 50, 5, 55, 20, 45, 10, 60], production)
    corr = social_production_correlation(series)
    assert corr["verdict"] == verdict and corr["days"] == 10
    assert corr["next_day_r"] is not None
    if verdict == "procrastination":
        assert corr["peak_days_production_min"] < corr["other_days_production_min"]


def test_correlation_needs_enough_days():
    assert social_production_correlation(_series([10, 20, 30], [60, 60, 60]))["verdict"] == "données insuffisantes"


# ==============================================================================
# API et vue
# ==============================================================================

@pytest.fixture
def api(exo_env):
    from src.api.server import app

    return TestClient(app, base_url="http://127.0.0.1")


def test_api_social_overview(api, exo_env):
    db = exo_env.db
    today = datetime.now().replace(hour=21, minute=0, second=0, microsecond=0)
    msgs = []
    for d in range(10):
        ts = today - timedelta(days=d)
        msgs += [_msg(f"{d}a", ts, True), _msg(f"{d}b", ts + timedelta(minutes=4), False)]
        msgs.append(_msg(f"{d}c", ts, True, conv="111", source="discord", name="Direct Message with x"))
        db.insert_raw_activities_batch([RawActivityRecord(
            timestamp_start=ts.replace(hour=10), timestamp_end=ts.replace(hour=11), duration_sec=3600,
            executable="code.exe", window_title="x", semantic_topic="Dev_et_Architecture_Tech", cognitive_mode="production",
            active_input=True, processed=True)])
    db.insert_social_messages_batch(msgs)
    refresh_social_stats(db)
    data = api.get("/api/social/overview?days=30").json()
    assert data["totals"] == {"sent": 20, "received": 10, "conversations": 2}
    assert sum(sum(r) for r in data["heatmaps"]["social"]) == 30
    assert sum(sum(r) for r in data["heatmaps"]["production"]) == 600.0
    assert data["daily"][-1]["production_min"] == 60.0 and data["outbound_only_sources"] == ["discord"]
    alice = next(c for c in data["conversations"] if c["conversation_id"] == "alice")
    assert alice["avg_reply_min_theirs"] == 4.0
    assert api.get("/api/social/overview?days=0").status_code == 422


def test_social_view_wired_and_escaped():
    assert 'data-view="social"' in INDEX_HTML and 'id="view-social"' in INDEX_HTML and 'case "social":' in APP_JS
    assert "/api/social/overview" in APP_JS
    for element_id in re.findall(r'getElementById\("(social-[a-z-]+)"\)', APP_JS):
        assert f'id="{element_id}"' in INDEX_HTML, element_id
    block = APP_JS[APP_JS.index("function renderSocialView"):APP_JS.index("// VUE 5 : EXPLORATEUR")]
    assert "${esc(c.conversation_name || c.conversation_id)}" in block
    assert "outbound_only_sources" in block  # Discord : pas de ratio ni de délais


def test_migration_v10(exo_env):
    with sqlite3.connect(settings.DB_PATH) as conn:
        assert conn.execute("PRAGMA user_version;").fetchone()[0] >= 10
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';")}
        assert {"social_hourly_stats", "social_conversation_stats"} <= tables
