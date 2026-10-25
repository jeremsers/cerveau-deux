"""
Suite de vérification v0.7.1 — Lecteur DOM local et digestion nocturne des lectures : réception du
contenu principal, dédoublonnage par URL normalisée, fiches 04_Sources/Web, table LanceDB `sources`,
section `lectures` des journaux (jamais exportée vers Drive), rétention du texte brut.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import unittest.mock as mock
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from src.config import settings
from src.llm.ollama_client import llm_client
from src.utils.episodic_journal import SECTION_READINGS, read_journal, strip_sections, write_journal_section
from src.utils.markdown_io import parse_concept_file

from tests.test_v070_extension_capture_verification import NODE, _node, needs_node, receiver  # noqa: F401

_ROOT = Path(__file__).resolve().parent.parent
EXT = _ROOT / "browser_extension"
IA = "IA_et_LLM_Local"
ARTICLE = "Les index IVF-PQ partitionnent l'espace vectoriel en listes inversées. " * 20


def _page(db, url="https://blog.example.org/ivf-pq", title="Comprendre IVF-PQ", text=ARTICLE, seen=None):
    from urllib.parse import urlparse

    return db.upsert_web_page(url, urlparse(url).hostname, title, text, seen_at=seen)


# ==============================================================================
# Base et récepteur
# ==============================================================================

def test_migration_v7_and_sources_dirs(exo_env):
    with sqlite3.connect(settings.DB_PATH) as conn:
        assert conn.execute("PRAGMA user_version;").fetchone()[0] >= 7
        assert "web_pages" in {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';")}
    assert settings.WEB_SOURCES_DIR.is_dir() and settings.YOUTUBE_SOURCES_DIR.is_dir()
    assert settings.SOURCES_DIR.parent == settings.VAULT_ROOT and settings.SOURCES_DIR != settings.CONCEPTS_DIR


def test_url_normalization_dedupes_pages(exo_env):
    db = exo_env.db
    assert _page(db, url="https://Blog.Example.org/ivf-pq/") == "pending"
    assert _page(db, url="https://blog.example.org/ivf-pq", text=ARTICLE + " Suite plus longue.") == "pending"
    with db.get_connection() as conn:
        rows = conn.execute("SELECT visits, char_count FROM web_pages;").fetchall()
    assert len(rows) == 1 and rows[0][0] == 2 and rows[0][1] == len(ARTICLE + " Suite plus longue.")


def test_digested_page_is_not_redigested(exo_env):
    db = exo_env.db
    _page(db)
    page = db.get_pending_web_pages()[0]
    db.mark_web_page_digested(page["id"], "digested", IA, note_slug="lecture-x")
    assert _page(db, text=ARTICLE * 2) == "digested"
    assert db.get_pending_web_pages() == []


def test_receiver_page_content(receiver, exo_env):
    srv, auth, post = receiver
    payload = {"url": "https://blog.example.org/ivf-pq?utm_medium=rss", "title": "Comprendre IVF-PQ", "text": ARTICLE,
               "byline": "A. Auteur", "site_name": "Blog", "excerpt": "IVF-PQ"}
    status, body = post("/telemetry/page_content", payload)
    assert status == 200 and json.loads(body)["page_status"] == "pending"
    page = exo_env.db.get_pending_web_pages()[0]
    assert page["url"] == "https://blog.example.org/ivf-pq" and page["byline"] == "A. Auteur"
    assert post("/telemetry/page_content", {**payload, "text": "trop court"})[0] == 400
    big = {**payload, "url": "https://blog.example.org/long", "text": "mot " * 40000}
    assert post("/telemetry/page_content", big)[0] == 200
    with exo_env.db.get_connection() as conn:
        assert conn.execute("SELECT MAX(char_count) FROM web_pages;").fetchone()[0] == settings.WEB_CONTENT_MAX_CHARS
    assert post("/telemetry/page_content", {**payload, "url": "https://clients.boursobank.com/doc"})[0] == 204
    secret = {**payload, "url": "https://blog.example.org/s", "text": ARTICLE + " mot de passe : hunter22"}
    assert post("/telemetry/page_content", secret)[0] == 204
    config = json.loads(__import__("urllib.request").request.urlopen(
        __import__("urllib.request").request.Request(f"{srv.base_url}/config", headers=auth)).read())
    assert config["page_content_min_active_sec"] == 60 and config["page_content_max_chars"] == 100000


# ==============================================================================
# Digestion nocturne
# ==============================================================================

def _digest(**overrides):
    from src.consolidators.reading_digest import ReadingDigestSchema

    base = dict(is_worth_keeping=True, title="Index IVF-PQ dans LanceDB", summary_1_line="IVF-PQ partitionne puis quantifie.",
                key_points=["Partition en listes inversées", "Quantification des résidus"], semantic_topic=IA,
                sub_topic="Bases vectorielles", entities=["LanceDB"])
    base.update(overrides)
    return ReadingDigestSchema(**base)


def test_digest_writes_source_note_outside_concepts(exo_env, monkeypatch):
    from src.consolidators import reading_digest as rd

    db = exo_env.db
    seen = datetime(2026, 10, 20, 21, 0)
    _page(db, seen=seen)
    db.upsert_web_engagement("abcdef1234567890", "https://blog.example.org/ivf-pq", "blog.example.org", "x", 540, 85, 0, seen_at=seen)
    db.insert_web_highlight("https://blog.example.org/ivf-pq", "blog.example.org", "x", "listes inversées puis quantifie", "", "copy", seen_at=seen)
    prompts = []
    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_structured", lambda prompt, **kw: prompts.append(prompt) or _digest())
    store = mock.MagicMock()
    monkeypatch.setattr("src.database.vector_store.get_sources_store", lambda: store)

    stats = rd.digest_pending_pages(db)
    assert stats["digested"] == 1
    assert "9 min de lecture active, 85 %" in prompts[0] and "« listes inversées puis quantifie »" in prompts[0]
    note_path = settings.WEB_SOURCES_DIR / "lecture-index-ivf-pq-dans-lancedb.md"
    note = parse_concept_file(note_path)
    extra = note.frontmatter.model_extra
    assert note.frontmatter.type == "source" and note.frontmatter.origin == ["web_read"]
    assert extra["url"] == "https://blog.example.org/ivf-pq" and extra["sub_topic"] == "Bases_Vectorielles"
    assert note.frontmatter.total_time_invested_min == 9
    assert "> listes inversées puis quantifie" in note.body and "[Comprendre IVF-PQ](<https://blog.example.org/ivf-pq>)" in note.body
    assert list(settings.CONCEPTS_DIR.glob("*.md")) == []  # 02_Concepts reste réservé à vos réflexions
    store.sync_all_concepts.assert_called_once_with(settings.SOURCES_DIR, recursive=True)
    page = db.get_web_pages_for_date("2026-10-20")[0]
    assert page["status"] == "digested" and page["note_slug"] == note_path.stem


def test_digest_skips_noise_and_reports_failures(exo_env, monkeypatch):
    from src.consolidators import reading_digest as rd

    db = exo_env.db
    _page(db, url="https://a.org/login")
    _page(db, url="https://a.org/broken")
    answers = iter([_digest(is_worth_keeping=False), ValueError("JSON invalide")])

    def fake(**kw):
        a = next(answers)
        if isinstance(a, Exception):
            raise a
        return a

    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_structured", fake)
    assert rd.digest_pending_pages(db) == {"digested": 0, "skipped": 1, "failed": 1, "pending": 0}
    assert list(settings.WEB_SOURCES_DIR.glob("*.md")) == []


def test_digest_waits_without_llm(exo_env):
    from src.consolidators import reading_digest as rd

    _page(exo_env.db)
    assert rd.digest_pending_pages(exo_env.db, use_llm=False)["pending"] == 1
    assert len(exo_env.db.get_pending_web_pages()) == 1


def test_digest_respects_nightly_cap(exo_env, monkeypatch):
    from src.consolidators import reading_digest as rd

    for i in range(5):
        _page(exo_env.db, url=f"https://a.org/{i}")
    monkeypatch.setattr(settings, "WEB_DIGEST_MAX_PER_NIGHT", 2)
    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_structured", lambda **kw: _digest(is_worth_keeping=False))
    assert rd.digest_pending_pages(exo_env.db)["skipped"] == 2
    assert len(exo_env.db.get_pending_web_pages()) == 3


def test_same_url_reuses_note_and_homonyms_get_suffix(exo_env, monkeypatch):
    from src.consolidators import reading_digest as rd

    db = exo_env.db
    _page(db, url="https://a.org/1")
    _page(db, url="https://b.org/2")
    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_structured", lambda **kw: _digest())
    monkeypatch.setattr("src.database.vector_store.get_sources_store", lambda: mock.MagicMock())
    rd.digest_pending_pages(db)
    names = sorted(p.name for p in settings.WEB_SOURCES_DIR.glob("*.md"))
    assert names == ["lecture-index-ivf-pq-dans-lancedb-2.md", "lecture-index-ivf-pq-dans-lancedb.md"]


# ==============================================================================
# Journal, Drive, rétention
# ==============================================================================

def test_readings_section_and_drive_exclusion(exo_env):
    from src.consolidators.drive_compiler import DriveCompiler
    from src.consolidators.reading_digest import write_readings_sections

    db = exo_env.db
    seen = datetime.now().replace(microsecond=0)
    day = seen.strftime("%Y-%m-%d")
    _page(db, url="https://a.org/lu", title="Article [lu] | test", seen=seen)
    page = db.get_pending_web_pages()[0]
    db.mark_web_page_digested(page["id"], "digested", IA, summary="Ce que j'ai retenu.", note_slug="lecture-article")
    _page(db, url="https://b.org/attente", title="En attente", seen=seen)
    db.insert_web_highlight("https://a.org/lu", "a.org", "Article", "Phrase marquante du jour", "", "hold", seen_at=seen)
    write_journal_section(day, "telemetrie", "## Télémétrie\nJournée de code.")
    assert write_readings_sections(db, [day]) == 1
    _, sections = read_journal(day)
    text = sections[SECTION_READINGS]
    assert "[[lecture-article|Article lu test]] — a.org" in text and "Ce que j'ai retenu." in text
    assert "[En attente](<https://b.org/attente>)" in text and "en attente de digestion" in text
    assert "> Phrase marquante du jour" in text and "[[lecture-article|" in text.split("Passages surlignés")[1]
    assert "Journée de code." in sections["telemetrie"]
    drive = DriveCompiler(db).compile_01_telemetry_7d().read_text(encoding="utf-8")
    assert "Journée de code." in drive and "Phrase marquante" not in drive and "b.org" not in drive


def test_strip_sections_keeps_other_sections():
    raw = ("<!-- exo:section telemetrie -->\nA\n<!-- /exo:section telemetrie -->\n\n"
           "<!-- exo:section lectures -->\nB\n<!-- /exo:section lectures -->\n")
    assert "A" in strip_sections(raw) and "B" not in strip_sections(raw)


def test_reading_pass_purges_text_after_retention(exo_env):
    from src.consolidators.reading_digest import run_reading_pass

    db = exo_env.db
    now = datetime(2026, 10, 25, 3)
    _page(db, url="https://a.org/old", seen=now - timedelta(days=20))
    _page(db, url="https://a.org/new", seen=now - timedelta(days=2))
    stats = run_reading_pass(db, use_llm=False, now=now)
    assert stats["purged"] == 1
    with db.get_connection() as conn:
        rows = dict(conn.execute("SELECT url, status FROM web_pages;").fetchall())
        texts = dict(conn.execute("SELECT url, text IS NULL FROM web_pages;").fetchall())
    assert rows == {"https://a.org/old": "expired", "https://a.org/new": "pending"}
    assert texts == {"https://a.org/old": 1, "https://a.org/new": 0}


def test_sources_store_is_a_separate_table(exo_env):
    from src.database.vector_store import VectorStore, get_sources_store

    store = get_sources_store()
    assert store.table_name == "sources"
    assert store.sync_state_path.name.endswith("_sources_sync_state.json")
    assert VectorStore().sync_state_path != store.sync_state_path


# ==============================================================================
# Extension
# ==============================================================================

def test_readability_vendored_with_license():
    manifest = json.loads((EXT / "manifest.json").read_text(encoding="utf-8"))
    capture = next(cs for cs in manifest["content_scripts"] if "capture_script.js" in cs["js"])
    assert capture["js"] == ["vendor/Readability.js", "capture_script.js"]
    lib = (EXT / "vendor" / "Readability.js").read_text(encoding="utf-8")
    assert "function Readability(doc, options)" in lib
    for forbidden in ("fetch(", "XMLHttpRequest", "eval(", "new Function"):
        assert forbidden not in lib
    assert "Apache License" in (EXT / "vendor" / "Readability-LICENSE.md").read_text(encoding="utf-8")


@needs_node
def test_background_forwards_page_content_only_with_green_light():
    msg = {"action": "PAGE_CONTENT", "payload": {"url": "https://example.org/page", "title": "Doc", "text": "x" * 600}}
    tab = {"url": "https://example.org/page", "title": "Doc", "incognito": False}
    assert _node("background.js", {"store": {"captureEnabled": False}, "tab": tab, "message": msg})["posts"] == []
    posts = _node("background.js", {"store": {"captureEnabled": True}, "tab": tab, "message": msg})["posts"]
    assert [p["url"] for p in posts] == ["http://127.0.0.1:8502/telemetry/page_content"]
