"""
Suite de vérification v0.7.2 — YouTube « Deep Watch » : visionnages réels, transcriptions des vidéos
vraiment regardées, rattachement aux empreintes Takeout, fiches 04_Sources/YouTube, repli réseau
optionnel désactivé par défaut, et GraphRAG interrogeant vos fiches et les sources avec pondération.
"""

from __future__ import annotations

import json
import sqlite3
import sys
import types
import unittest.mock as mock
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.config import settings
from src.database.db_manager import HistoricalFootprintRecord
from src.llm.ollama_client import llm_client
from src.utils.episodic_journal import SECTION_READINGS, read_journal
from src.utils.markdown_io import ConceptFrontmatter, ParsedConceptNote, parse_concept_file, write_concept_file

from tests.test_v070_extension_capture_verification import _node, needs_node, receiver  # noqa: F401

_ROOT = Path(__file__).resolve().parent.parent
EXT = _ROOT / "browser_extension"
IA = "IA_et_LLM_Local"
VID = "dQw4w9WgXcQ"
TRANSCRIPT = "Dans cette vidéo on compare les index HNSW et IVF-PQ pour la recherche vectorielle locale. " * 10


def _watch(db, video_id=VID, pct=80.0, run=300, session="abcdef1234567890", started=None, title="HNSW vs IVF-PQ"):
    db.upsert_video_watch({
        "watch_session_id": session, "video_id": video_id, "url": f"https://www.youtube.com/watch?v={video_id}",
        "title": title, "channel": "Vector Talks", "duration_sec": 1200, "watched_sec": 1200 * pct / 100,
        "watched_pct": pct, "max_continuous_sec": run, "playback_rate": 1.5, "pauses": 2, "seeks": 1,
    }, seen_at=started)


def _digest(**overrides):
    from src.consolidators.reading_digest import ReadingDigestSchema

    base = dict(is_worth_keeping=True, title="HNSW contre IVF-PQ", summary_1_line="HNSW gagne en rappel, IVF-PQ en mémoire.",
                key_points=["HNSW : graphe navigable", "IVF-PQ : quantification"], semantic_topic=IA,
                sub_topic="Bases vectorielles", entities=["HNSW"])
    base.update(overrides)
    return ReadingDigestSchema(**base)


# ==============================================================================
# Base et récepteur
# ==============================================================================

def test_migration_v8_tables(exo_env):
    with sqlite3.connect(settings.DB_PATH) as conn:
        assert conn.execute("PRAGMA user_version;").fetchone()[0] >= 8
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';")}
        assert {"video_watch_sessions", "youtube_videos"} <= tables


def test_video_watch_route_and_deep_watch_rule(receiver, exo_env):
    _, _, post = receiver
    payload = {"watch_session_id": "abcdef1234567890", "video_id": VID, "url": f"https://www.youtube.com/watch?v={VID}&t=30s",
               "title": "HNSW vs IVF-PQ", "channel": "Vector Talks", "duration_sec": 1200, "watched_sec": 300,
               "watched_pct": 25, "max_continuous_sec": 300, "playback_rate": 1.5, "pauses": 1, "seeks": 0}
    assert post("/telemetry/video_watch", payload)[0] == 200
    assert not exo_env.db.is_deep_watch(VID)
    assert post("/telemetry/video_watch", {**payload, "watched_pct": 20, "max_continuous_sec": 650})[0] == 200
    assert exo_env.db.is_deep_watch(VID)  # 10 min continues suffisent
    stats = exo_env.db.get_video_watch_stats(VID)
    assert stats["watched_pct"] == 25 and stats["max_continuous_sec"] == 650
    for bad in ({**payload, "video_id": "court"}, {**payload, "url": "https://evil.example/watch?v=x"},
                {**payload, "playback_rate": 40}, {**payload, "watched_pct": 101}):
        assert post("/telemetry/video_watch", bad)[0] == 400


def test_transcript_route(receiver, exo_env):
    _, _, post = receiver
    payload = {"video_id": VID, "url": f"https://www.youtube.com/watch?v={VID}", "title": "HNSW vs IVF-PQ",
               "channel": "Vector Talks", "language": "fr", "source": "timedtext", "text": TRANSCRIPT}
    status, body = post("/telemetry/transcript", payload)
    assert status == 200 and json.loads(body)["video_status"] == "pending"
    assert post("/telemetry/transcript", {**payload, "source": "scraper"})[0] == 400
    assert post("/telemetry/transcript", {**payload, "text": "court"})[0] == 400
    assert post("/telemetry/transcript", {**payload, "title": "Mon compte — Boursorama"})[0] == 204
    exo_env.db.mark_youtube_video(VID, "digested", IA, note_slug="video-x")
    assert json.loads(post("/telemetry/transcript", {**payload, "text": TRANSCRIPT * 2})[1])["video_status"] == "digested"


def test_video_session_links_to_takeout_footprint(exo_env):
    db = exo_env.db
    t0 = datetime(2026, 10, 24, 21, 0)
    db.insert_historical_footprints_batch([
        HistoricalFootprintRecord(source="youtube", timestamp=t0 + timedelta(minutes=2), title_or_query="HNSW vs IVF-PQ", channel_or_domain="Vector Talks"),
        HistoricalFootprintRecord(source="youtube", timestamp=t0 - timedelta(days=3), title_or_query="HNSW vs IVF-PQ"),
    ])
    _watch(db, started=t0)
    _watch(db, video_id="AAAAAAAAAAA", session="zzzzzzzz12345678", title="Autre", started=t0)
    assert db.link_video_sessions_to_footprints() == 1
    with db.get_connection() as conn:
        fid = conn.execute("SELECT footprint_id FROM video_watch_sessions WHERE video_id = ?;", (VID,)).fetchone()[0]
        ts = conn.execute("SELECT timestamp FROM historical_footprints WHERE id = ?;", (fid,)).fetchone()[0]
    assert str(ts).startswith("2026-10-24 21:02")


# ==============================================================================
# Digestion des vidéos
# ==============================================================================

def test_video_digest_writes_youtube_source(exo_env, monkeypatch):
    from src.consolidators.video_digest import digest_watched_videos

    db = exo_env.db
    _watch(db, started=datetime(2026, 10, 24, 21))
    db.upsert_youtube_transcript(VID, f"https://www.youtube.com/watch?v={VID}", "HNSW vs IVF-PQ", "Vector Talks", TRANSCRIPT, "fr", "timedtext")
    prompts = []
    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_structured", lambda prompt, **kw: prompts.append(prompt) or _digest())
    assert digest_watched_videos(db)["digested"] == 1
    assert "16 min de visionnage réel, 80 %" in prompts[0] and "Chaîne : Vector Talks" in prompts[0]
    note = parse_concept_file(settings.YOUTUBE_SOURCES_DIR / "video-hnsw-contre-ivf-pq.md")
    extra = note.frontmatter.model_extra
    assert note.frontmatter.origin == ["youtube_watched"] and note.frontmatter.type == "source"
    assert extra["video_id"] == VID and extra["watched_pct"] == 80 and extra["sub_topic"] == "Bases_Vectorielles"
    assert list(settings.CONCEPTS_DIR.glob("*.md")) == []


def test_unqualified_video_waits_and_does_not_block_queue(exo_env, monkeypatch):
    from src.consolidators.video_digest import digest_watched_videos

    db = exo_env.db
    monkeypatch.setattr(settings, "YOUTUBE_DIGEST_MAX_PER_NIGHT", 1)
    _watch(db, video_id="BBBBBBBBBBB", session="bbbbbbbb12345678", pct=10, run=60)
    db.upsert_youtube_transcript("BBBBBBBBBBB", "https://www.youtube.com/watch?v=BBBBBBBBBBB", "Survol", "", TRANSCRIPT, "fr", "timedtext",
                                 received_at=datetime(2026, 10, 1))
    _watch(db)
    db.upsert_youtube_transcript(VID, f"https://www.youtube.com/watch?v={VID}", "HNSW", "", TRANSCRIPT, "fr", "timedtext",
                                 received_at=datetime(2026, 10, 2))
    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_structured", lambda **kw: _digest())
    stats = digest_watched_videos(db)
    assert stats["digested"] == 1 and stats["not_deep"] == 1
    assert [v["video_id"] for v in db.get_pending_youtube_videos()] == ["BBBBBBBBBBB"]


def test_transcript_api_fallback_is_off_by_default(exo_env, monkeypatch):
    from src.consolidators import video_digest

    fake_module = types.ModuleType("youtube_transcript_api")
    calls = []

    class FakeApi:
        def fetch(self, video_id, languages):
            calls.append((video_id, languages))
            return [types.SimpleNamespace(text=TRANSCRIPT)]

    fake_module.YouTubeTranscriptApi = FakeApi
    monkeypatch.setitem(sys.modules, "youtube_transcript_api", fake_module)
    _watch(exo_env.db)
    assert settings.YOUTUBE_TRANSCRIPT_API_FALLBACK is False
    assert video_digest.digest_watched_videos(exo_env.db, use_llm=False)["fallback"] == 0 and calls == []
    monkeypatch.setattr(settings, "YOUTUBE_TRANSCRIPT_API_FALLBACK", True)
    assert video_digest.digest_watched_videos(exo_env.db, use_llm=False)["fallback"] == 1
    assert calls == [(VID, ["fr", "en"])]
    assert exo_env.db.get_pending_youtube_videos()[0]["transcript_source"] == "transcript_api"


def test_journal_lists_watched_videos_and_purge(exo_env):
    from src.consolidators.reading_digest import run_reading_pass

    db = exo_env.db
    now = datetime.now().replace(microsecond=0)
    _watch(db, started=now)
    db.upsert_youtube_transcript(VID, f"https://www.youtube.com/watch?v={VID}", "HNSW vs IVF-PQ", "Vector Talks", TRANSCRIPT, "fr",
                                 "timedtext", received_at=now - timedelta(days=30))
    stats = run_reading_pass(db, use_llm=False, now=now)
    _, sections = read_journal(now.strftime("%Y-%m-%d"))
    assert "### Vidéos regardées" in sections[SECTION_READINGS]
    assert f"[HNSW vs IVF-PQ](<https://www.youtube.com/watch?v={VID}>) — Vector Talks · 16 min · 80 %" in sections[SECTION_READINGS]
    assert stats["purged"] == 1
    with db.get_connection() as conn:
        assert tuple(conn.execute("SELECT status, transcript FROM youtube_videos;").fetchone()) == ("expired", None)


# ==============================================================================
# GraphRAG : vos fiches et les sources, pondérées
# ==============================================================================

def _source_note(name, folder, **extra):
    fm = ConceptFrontmatter(id=name, title=name.replace("-", " "), type="source", semantic_topic=IA,
                            created_at="2026-10-24", updated_at="2026-10-24", **extra)
    path = folder / f"{name}.md"
    write_concept_file(ParsedConceptNote(frontmatter=fm, title_h1=fm.title, body="Corps de la source."), path)
    return path


def test_graphrag_returns_weighted_sources(exo_env, monkeypatch):
    from src.database.graph_rag import HybridGraphRAG

    video = _source_note("video-hnsw", settings.YOUTUBE_SOURCES_DIR, video_id=VID, url=f"https://www.youtube.com/watch?v={VID}")
    page = _source_note("lecture-ivf", settings.WEB_SOURCES_DIR, url="https://blog.example.org/ivf")
    store = mock.MagicMock()
    store.count.return_value = 2
    store.search.return_value = [
        {"slug": "lecture-ivf", "title": "IVF", "semantic_topic": IA, "file_path": str(page), "score": 0.4},
        {"slug": "video-hnsw", "title": "HNSW", "semantic_topic": IA, "file_path": str(video), "score": 0.2},
    ]
    concepts = mock.MagicMock()
    concepts.count.return_value = 0
    rag = HybridGraphRAG(db_manager=exo_env.db, store=concepts, sources_store=store)
    result = rag.search_hybrid("index vectoriels")
    nodes = result["source_nodes"]
    assert [n["slug"] for n in nodes] == ["video-hnsw", "lecture-ivf"]
    assert nodes[0]["raw_similarity_pct"] == 90 and nodes[0]["similarity_pct"] == 72  # pondération 0,8
    assert nodes[0]["source_kind"] == "youtube" and nodes[1]["source_kind"] == "web"
    assert nodes[1]["url"] == "https://blog.example.org/ivf"
    assert rag.search_hybrid("x", include_sources=False)["source_nodes"] == []


def test_graphrag_without_sources_is_unchanged(exo_env):
    from src.database.graph_rag import HybridGraphRAG

    concepts = mock.MagicMock()
    concepts.count.return_value = 0
    store = mock.MagicMock()
    result = HybridGraphRAG(db_manager=exo_env.db, store=concepts, sources_store=store).search_hybrid("rien")
    assert result["source_nodes"] == [] and store.search.call_count == 0


def test_api_graphrag_and_source_endpoint(exo_env, monkeypatch):
    from src.api import server

    _source_note("video-hnsw", settings.YOUTUBE_SOURCES_DIR, video_id=VID)
    fake = mock.MagicMock()
    fake.search_hybrid.return_value = {"primary_nodes": [], "linked_neighbors": [], "episodic_traces": [],
                                       "source_nodes": [{"slug": "video-hnsw", "title": "HNSW", "semantic_topic": IA, "similarity_pct": 72,
                                                         "source_kind": "youtube", "url": "", "excerpt": "x"}]}
    monkeypatch.setattr(server, "_get_graph_rag", lambda: fake)
    api = TestClient(server.app, base_url="http://127.0.0.1")
    data = api.get("/api/graphrag/search?q=hnsw").json()
    assert data["source_nodes"][0]["slug"] == "video-hnsw"
    assert {"id": "source:video-hnsw", "type": "source"}.items() <= data["nodes"][0].items()
    source = api.get("/api/sources/video-hnsw")
    assert source.status_code == 200 and source.json()["frontmatter"]["video_id"] == VID
    assert api.get("/api/sources/..%5C..%5Csecret").status_code in (400, 404)
    assert api.get("/api/sources/inconnue").status_code == 404


def test_front_renders_sources_escaped():
    app_js = (_ROOT / "src" / "web_gui" / "app.js").read_text(encoding="utf-8")
    block = app_js[app_js.index("// Sources lues ou regardées (v0.7.2)"):app_js.index("// Rendu Cartes Hop 1")]
    assert "${esc(n.title)}" in block and "${esc(n.excerpt)}" in block and 'card.dataset.action = "open-source"' in block
    assert 'case "open-source":' in app_js and "/api/sources/${encodeURIComponent(slug)}" in app_js


def test_hotkey_injects_sources(exo_env):
    from src.daemons.hippocampus_hotkey import HippocampusInjector

    injector = HippocampusInjector.__new__(HippocampusInjector)
    injector.db = exo_env.db
    injector.graph_rag = mock.MagicMock()
    injector.graph_rag.search_hybrid.return_value = {
        "primary_nodes": [{"slug": "a", "title": "Note A", "semantic_topic": IA, "similarity_pct": 80, "excerpt": "Ma fiche."}],
        "linked_neighbors": [],
        "source_nodes": [{"title": "HNSW contre IVF-PQ", "source_kind": "youtube", "similarity_pct": 72, "excerpt": "Comparatif."}],
    }
    out = injector.build_enriched_payload("Quel index choisir pour LanceDB ?")
    assert "### Sources lues ou regardées (pondérées) :" in out and "Vidéo : **HNSW contre IVF-PQ** (~72%)" in out


# ==============================================================================
# Extension
# ==============================================================================

def test_manifest_youtube_bridge():
    manifest = json.loads((EXT / "manifest.json").read_text(encoding="utf-8"))
    bridge = next(cs for cs in manifest["content_scripts"] if cs["js"] == ["youtube_main_world.js"])
    assert bridge["world"] == "MAIN" and bridge["matches"] == ["https://www.youtube.com/*"]
    src = (EXT / "youtube_main_world.js").read_text(encoding="utf-8")
    assert "fetch(" not in src and "chrome." not in src and "event.source !== window" in src
    capture = (EXT / "capture_script.js").read_text(encoding="utf-8")
    assert 't.baseUrl.startsWith("https://www.youtube.com/api/timedtext")' in capture


@needs_node
def test_background_forwards_video_messages_only_with_green_light():
    tab = {"url": f"https://www.youtube.com/watch?v={VID}", "title": "HNSW - YouTube", "incognito": False}
    for action, path in (("VIDEO_WATCH", "/telemetry/video_watch"), ("TRANSCRIPT", "/telemetry/transcript")):
        msg = {"action": action, "payload": {"url": tab["url"], "title": "HNSW", "video_id": VID}}
        assert _node("background.js", {"store": {"captureEnabled": False}, "tab": tab, "message": msg})["posts"] == []
        posts = _node("background.js", {"store": {"captureEnabled": True}, "tab": tab, "message": msg})["posts"]
        assert [p["url"] for p in posts] == [f"http://127.0.0.1:8502{path}"]
