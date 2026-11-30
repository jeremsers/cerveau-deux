"""
Vérification v0.9.6 — Audit v0.9.2, lot 4 : exploitation et documentation (F1, F2, O1, G1, G3).
"""

from __future__ import annotations

import json
import re
import unittest.mock as mock
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from src import __version__
from src.config import settings
from src.utils import scheduler as sch

_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def enabled(monkeypatch):
    monkeypatch.setattr(settings, "NIGHTLY_CONSOLIDATION_ENABLED", True)
    monkeypatch.setattr(settings, "NIGHTLY_CONSOLIDATION_HOUR", 3)
    monkeypatch.setattr(settings, "NIGHTLY_CONSOLIDATION_IDLE_MIN", 20)


# ==============================================================================
# F1 — Consolidation planifiée
# ==============================================================================

def test_f1_due_rules(enabled):
    day = datetime(2026, 10, 26)
    idle = 25 * 60
    assert not sch.consolidation_due(day.replace(hour=2, minute=59), idle)            # avant l'heure
    assert sch.consolidation_due(day.replace(hour=3, minute=1), idle)                 # heure atteinte, inactif
    assert not sch.consolidation_due(day.replace(hour=3, minute=1), 5 * 60)           # utilisateur actif
    assert sch.consolidation_due(day.replace(hour=12), idle, last=day - timedelta(hours=10))   # PC éteint à 3 h : rattrapage
    assert not sch.consolidation_due(day.replace(hour=12), idle, last=day.replace(hour=3, minute=30))  # déjà faite
    settings.NIGHTLY_CONSOLIDATION_ENABLED = False
    assert not sch.consolidation_due(day.replace(hour=4), idle)


def test_f1_tests_never_schedule_by_default():
    import os

    assert os.environ["NIGHTLY_CONSOLIDATION_ENABLED"] == "false"


def test_f1_scheduler_launches_once_then_waits(exo_env, enabled, monkeypatch):
    scheduler = sch.NightlyScheduler(check_every_sec=0)
    launch = mock.MagicMock(return_value=None)
    monkeypatch.setattr(scheduler, "launch", launch)
    now = datetime(2026, 10, 26, 4, 0)
    assert scheduler.tick(now, idle_seconds=3600) is True
    assert scheduler.tick(now + timedelta(minutes=5), idle_seconds=3600) is False  # délai de relance
    assert launch.call_count == 1


def test_f1_scheduler_skips_while_a_consolidation_runs(exo_env, enabled, monkeypatch):
    from src.consolidators import night_consolidator as nc

    monkeypatch.setattr(nc, "is_consolidation_running", lambda: True)
    scheduler = sch.NightlyScheduler(check_every_sec=0)
    monkeypatch.setattr(scheduler, "launch", mock.MagicMock())
    assert scheduler.tick(datetime(2026, 10, 26, 4, 0), idle_seconds=3600) is False


def test_f1_consolidation_is_recorded_and_exposed(exo_env, monkeypatch):
    from fastapi.testclient import TestClient
    from src.api.server import app
    from src.consolidators import night_consolidator as nc

    status = sch.consolidation_status()
    assert status["last_finished_at"] is None and status["stale"] is True

    monkeypatch.setattr(nc.NightConsolidator, "_consolidate", lambda self, target_date=None: {"cpu_only": True, "processed_dates": ["2026-10-25"]})
    nc.NightConsolidator(exo_env.db).consolidate()
    status = sch.consolidation_status()
    assert status["hours_ago"] is not None and status["hours_ago"] < 1
    assert status["stale"] is False and status["cpu_only"] is True and status["running"] is False

    body = TestClient(app, base_url="http://127.0.0.1").get("/api/system/status").json()
    assert body["consolidation"]["last_finished_at"] == status["last_finished_at"]


def test_f1_daemon_loop_ticks_the_scheduler(exo_env, monkeypatch):
    from src.daemons.telemetry_daemon import TelemetryDaemon

    daemon = TelemetryDaemon(db_manager=exo_env.db)
    monkeypatch.setattr(daemon, "step", lambda: None)
    tick = mock.MagicMock(return_value=False)
    monkeypatch.setattr(daemon.scheduler, "tick", tick)
    daemon.run_loop(max_cycles=2, interval_sec=0.01, enable_browser_receiver=False)
    assert tick.call_count == 2


def test_f1_night_pill_is_wired():
    html = (_ROOT / "src" / "web_gui" / "index.html").read_text(encoding="utf-8")
    js = (_ROOT / "src" / "web_gui" / "app.js").read_text(encoding="utf-8")
    assert all(f'id="{i}"' in html for i in ("topbar-night", "night-dot", "night-val"))
    assert "data.consolidation" in js and "night.stale" in js


# ==============================================================================
# F2 — Captures d'écran conditionnées à la vision
# ==============================================================================

def test_f2_capture_mode(exo_env, monkeypatch):
    from src.daemons.telemetry_daemon import TelemetryDaemon
    from src.llm.ollama_client import llm_client

    daemon = TelemetryDaemon(db_manager=exo_env.db)
    supports = mock.MagicMock(return_value=False)
    monkeypatch.setattr(llm_client, "supports", supports)

    monkeypatch.setattr(settings, "SCREEN_CAPTURE_MODE", "auto")
    assert daemon.screen_capture_enabled() is False          # modèle sans vision : aucune capture
    assert daemon.screen_capture_enabled() is False
    assert supports.call_count == 1                           # revérifié toutes les 30 min seulement
    daemon._vision_checked_at -= 3600
    supports.return_value = True
    assert daemon.screen_capture_enabled() is True

    monkeypatch.setattr(settings, "SCREEN_CAPTURE_MODE", "false")
    assert daemon.screen_capture_enabled() is False
    monkeypatch.setattr(settings, "SCREEN_CAPTURE_MODE", "true")
    supports.return_value = False
    assert daemon.screen_capture_enabled() is True


# ==============================================================================
# O1 — Passes nocturnes bornées
# ==============================================================================

def test_o1_old_unlinked_web_rows_are_not_rescanned(exo_env):
    from src.database.db_manager import RawActivityRecord

    db = exo_env.db
    old, recent = datetime.now() - timedelta(days=45), datetime.now() - timedelta(hours=2)
    for when, sid in ((old, "pageancienne01"), (recent, "pagerecente001")):
        db.insert_raw_activities_batch([RawActivityRecord(
            timestamp_start=when - timedelta(minutes=1), timestamp_end=when + timedelta(minutes=5), duration_sec=360,
            executable="chrome.exe", window_title="Page", processed=True)])
        db.upsert_web_engagement(sid, "https://ex.org/a", "ex.org", "A", 30, 50, 0, seen_at=when)
    # Seule la ligne récente est examinée (et rattachée) ; l'ancienne, hors fenêtre, n'est plus parcourue chaque nuit
    assert db.link_web_rows_to_activities() == 1
    linked = {r["page_session_id"]: r["raw_activity_id"] for r in db.get_web_engagement()}
    assert linked["pagerecente001"] is not None and linked["pageancienne01"] is None
    assert db.link_web_rows_to_activities(max_age_days=60) == 1


def test_o1_video_links_examined_once_per_takeout_coverage(exo_env):
    from src.database.db_manager import HistoricalFootprintRecord

    db = exo_env.db
    db.insert_historical_footprints_batch([HistoricalFootprintRecord(
        source="youtube", timestamp=datetime(2026, 10, 1, 20, 0), title_or_query="Vidéo A")])
    session = {"watch_session_id": "watchsess0001", "video_id": "abcdefghijk", "url": "https://www.youtube.com/watch?v=abcdefghijk",
               "title": "Vidéo B", "channel": "", "duration_sec": 100, "watched_sec": 50, "watched_pct": 50,
               "max_continuous_sec": 50, "playback_rate": 1, "pauses": 0, "seeks": 0}
    db.upsert_video_watch(session, seen_at=datetime(2026, 10, 1, 20, 5))
    assert db.link_video_sessions_to_footprints() == 0
    state = json.loads((settings.SYSTEM_BUFFER_DIR / "video_link_state.json").read_text(encoding="utf-8"))
    assert state["max_fp"].startswith("2026-10-01 20:00")
    # Sans nouvel import Takeout, le visionnage non rattaché n'est plus réexaminé ; un import le rattache
    db.insert_historical_footprints_batch([HistoricalFootprintRecord(
        source="youtube", timestamp=datetime(2026, 10, 1, 20, 4), title_or_query="Vidéo B")])
    assert db.link_video_sessions_to_footprints() == 1


def test_o1_beliefs_loaded_once_per_batch(exo_env, monkeypatch):
    from src.consolidators import social_semantics as ss

    db = exo_env.db
    db.upsert_social_units([{"unit_id": f"u{i}", "source": "messenger", "conversation_id": "c", "start_ts": f"2025-01-0{i + 1} 10:00:00",
                             "end_ts": f"2025-01-0{i + 1} 10:00:00", "message_count": 1, "content": "x" * 250} for i in range(5)])
    for i in range(5):
        db.set_social_unit_tags(f"u{i}", "IA_et_LLM_Local", None, [])
    batch = ss.BeliefBatch(items=[ss.BeliefItem(item_id=str(i), statement="Les modèles locaux suffisent pour coder", stance="pour")
                                  for i in range(5)])
    loads = mock.MagicMock(wraps=db.get_beliefs)
    monkeypatch.setattr(db, "get_beliefs", loads)
    with mock.patch.object(ss.llm_client, "generate_structured", return_value=batch):
        stats = ss.extract_beliefs(db)
    assert stats == {"new": 1, "evidence": 4, "revised": 0}
    assert loads.call_count == 2  # chargement initial + rechargement après la création


# ==============================================================================
# G1 / G3 — Documentation et dette
# ==============================================================================

def test_g1_docs_follow_the_code():
    readme = (_ROOT / "README.md").read_text(encoding="utf-8")
    doc = (_ROOT / "roadmap" / "etape_1" / "DOCUMENTATION_FONCTIONNELLE_ET_TECHNIQUE.md").read_text(encoding="utf-8")
    assert f"Version courante : **{__version__}**" in readme
    assert f"**Version actuelle :** v{__version__}" in doc
    from src.mcp.exocortex_mcp_server import MCP_TOOLS_SPEC

    assert f"{len(MCP_TOOLS_SPEC)} outils" in readme
    for cmd in ("--backfill-taxonomy", "--reset-divers", "--ingest-social", "MCP_EXCLUDED_TOPICS", "NIGHTLY_CONSOLIDATION_HOUR"):
        assert cmd in readme, cmd
    assert "Six vues" not in readme and "7 tables" not in readme and "7 tables" not in doc


def test_g1_env_example_documents_new_settings():
    env = (_ROOT / ".env.example").read_text(encoding="utf-8")
    for name in ("SCREEN_VISION_MAX_WAIT_DAYS", "MCP_EXCLUDED_TOPICS", "SCREEN_CAPTURE_MODE", "NIGHTLY_CONSOLIDATION_ENABLED",
                 "NIGHTLY_CONSOLIDATION_HOUR", "NIGHTLY_CONSOLIDATION_IDLE_MIN", "NIGHTLY_CONSOLIDATION_STALE_HOURS"):
        assert re.search(rf"^{name}=", env, re.MULTILINE), name


def test_g3_lancedb_uses_list_tables():
    src = (_ROOT / "src" / "database" / "vector_store.py").read_text(encoding="utf-8")
    assert "list_tables()" in src
