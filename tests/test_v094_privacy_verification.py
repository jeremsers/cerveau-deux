"""
Vérification v0.9.4 — Audit v0.9.2, lot 2 : confidentialité (P2 à P9, S1).
Chaque test rejoue une reproduction de l'audit du 25/10/2026 sur un coffre temporaire.
"""

from __future__ import annotations

import json
import subprocess
import sys
import types
import unittest.mock as mock
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from src.config import settings
from src.consolidators import social_semantics as ss
from src.consolidators.drive_compiler import DriveCompiler
from src.daemons.browser_telemetry_receiver import BrowserTelemetryServer
from src.daemons.telemetry_daemon import TelemetryDaemon, WindowSessionState
from src.utils.local_auth import TOKEN_HEADER

_ROOT = Path(__file__).resolve().parent.parent
EXT = "chrome-extension://abcdef"
HEALTH = ("Mon psychiatre a encore augmenté la dose de sertraline, et l'apnée du sommeil me pourrit les nuits : "
          "je dors avec la machine PPC depuis trois semaines, le traitement me fatigue énormément, "
          "et je dois repasser un bilan complet le mois prochain pour vérifier si tout ça tient la route.")
TECH = ("J'ai enfin compris pourquoi mon pipeline RAG ramait : l'index LanceDB était recalculé à chaque requête, "
        "alors qu'il suffisait de garder une instance partagée et d'invalider sur la date de modification des fiches, "
        "ce qui divise la latence par dix sans rien changer à la qualité des réponses obtenues.")


def _units(db, texts, conv="c1", name="Alice", start=datetime(2025, 3, 1, 20, 0)):
    db.insert_social_messages_batch([
        {"source": "messenger", "message_id": f"m:{conv}:{i}", "timestamp": start + timedelta(hours=6 * i), "author": "Moi",
         "is_me": True, "content": t, "conversation_id": conv, "conversation_name": name, "conversation_type": "dm"}
        for i, t in enumerate(texts)
    ])
    ss.refresh_units(db)
    return db.get_social_units()


# ==============================================================================
# P2 — « Votre voix » : filtrage strict de l'export Drive
# ==============================================================================

def test_p2_untagged_gold_example_stays_local(exo_env):
    _units(exo_env.db, [HEALTH])
    ss.write_style_and_lexicon(exo_env.db, use_llm=False)
    assert "sertraline" in settings.STYLE_PROFILE_PATH.read_text(encoding="utf-8")  # local : complet
    core = DriveCompiler(exo_env.db).compile_00_core_identity().read_text(encoding="utf-8")
    assert "sertraline" not in core


def test_p2_tags_are_read_at_export_time(exo_env):
    units = _units(exo_env.db, [HEALTH, TECH])
    ss.write_style_and_lexicon(exo_env.db, use_llm=False)  # cache écrit avant le classement
    by_text = {u["content"][:20]: u for u in units}
    exo_env.db.set_social_unit_tags(by_text[HEALTH[:20]]["unit_id"], "Sante_et_Pharmacologie", None, [])
    exo_env.db.set_social_unit_tags(by_text[TECH[:20]]["unit_id"], "IA_et_LLM_Local", None, [])
    core = DriveCompiler(exo_env.db).compile_00_core_identity().read_text(encoding="utf-8")
    assert "LanceDB" in core and "sertraline" not in core


def test_p2_lexicon_examples_and_unclassified_beliefs_not_exported(exo_env):
    unit = _units(exo_env.db, [TECH])[0]
    exo_env.db.set_social_unit_tags(unit["unit_id"], "IA_et_LLM_Local", None, [])
    cache = {"metrics": ss.compute_style_metrics([TECH]), "synthesis": None, "gold": [], "generated": "2026-10-25",
             "lexicon": [{"expression": "au final", "count": 9, "days": 4, "examples": ["Au final ma voisine Clara a raison"],
                          "definition": "conclusion"}]}
    (settings.SYSTEM_BUFFER_DIR / "social_style_cache.json").write_text(json.dumps(cache), encoding="utf-8")
    unit = {**exo_env.db.get_social_units()[0], "semantic_topic": "A_Trier"}
    ss.record_belief(exo_env.db, "Les antidépresseurs me ralentissent trop", "pour", unit)
    core = DriveCompiler(exo_env.db).compile_00_core_identity().read_text(encoding="utf-8")
    assert "au final" in core and "Clara" not in core
    assert "antidépresseurs" not in core


# ==============================================================================
# P3 — Git n'embarque ni les sources lues ni les specs Kanban
# ==============================================================================

def test_p3_gitignore_covers_sources_and_kanban_specs():
    for path in ("Vault_Data/04_Sources/Web/lecture-x.md", "Vault_Data/03_Kanban_Specs/AGENT_QUEUE.md",
                 "Vault_Data/03_Kanban_Specs/exocortex/EXO-001_x.md"):
        assert subprocess.run(["git", "check-ignore", "-q", path], cwd=_ROOT).returncode == 0, path
    tracked = subprocess.run(["git", "ls-files", "Vault_Data/03_Kanban_Specs"], cwd=_ROOT, capture_output=True, text=True).stdout
    assert "AGENT_QUEUE.md" not in tracked


# ==============================================================================
# P4 — Onglet d'un domaine sensible au titre neutre
# ==============================================================================

def _request(url, body=None, headers=None, method="GET"):
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status
    except urllib.error.HTTPError as err:
        return err.code


def test_p4_receiver_flags_sensitive_tab_for_the_daemon(exo_env):
    daemon = TelemetryDaemon(db_manager=exo_env.db)
    daemon.current_state = WindowSessionState("chrome.exe", "Mes remboursements - Google Chrome", 1)
    with BrowserTelemetryServer(db_manager=exo_env.db, daemon=daemon, host="127.0.0.1", port=0) as srv:
        daemon.browser_server = srv
        token = json.loads(urllib.request.urlopen(urllib.request.Request(
            f"{srv.base_url}/auth/token", headers={"Origin": EXT}), timeout=5).read())["token"]
        auth = {"Content-Type": "application/json", TOKEN_HEADER: token, "Origin": EXT}
        ok = json.dumps({"url": "https://example.org/a", "title": "Exemple"}).encode()
        assert _request(f"{srv.base_url}/telemetry/tab", ok, auth, "POST") == 200
        bad = json.dumps({"url": "https://assure.ameli.fr/paiements", "title": "Mes remboursements"}).encode()
        assert _request(f"{srv.base_url}/telemetry/tab", bad, auth, "POST") == 204

        assert daemon.current_state.sensitive is True
        assert srv.last_tab_telemetry is None  # l'URL précédente n'est plus rattachable
        assert daemon.is_blacklisted("chrome.exe", "Mes remboursements - Google Chrome")
        assert not daemon.is_blacklisted("Code.exe", "Mes remboursements")
        assert _request(f"{srv.base_url}/telemetry/tab", ok, auth, "POST") == 200
        assert not daemon.is_blacklisted("chrome.exe", "Mes remboursements - Google Chrome")
    daemon.browser_server = None


def test_p4_sensitive_window_is_neither_recorded_nor_captured(exo_env, tmp_path):
    daemon = TelemetryDaemon(db_manager=exo_env.db)
    shot = tmp_path / "s.webp"
    shot.write_bytes(b"x")
    state = WindowSessionState("chrome.exe", "Espace assuré", 1)
    state.timestamp_start -= timedelta(minutes=10)
    state.screenshot_path, state.sensitive = str(shot), True
    daemon.current_state = state
    daemon.flush_current_window()
    assert exo_env.db.get_activities_for_date(datetime.now().date()) == []
    assert not shot.exists()


def test_p4_common_health_portals_in_title_blacklist():
    from src.utils.privacy import is_sensitive_window

    assert is_sensitive_window("chrome.exe", "Mes remboursements – ameli")
    assert is_sensitive_window("chrome.exe", "Mon espace – caf.fr")
    assert not is_sensitive_window("chrome.exe", "Recette d'Amélie : tarte aux pommes")


# ==============================================================================
# P5 — Conversation exclue après coup : dérivés purgés
# ==============================================================================

def test_p5_excluded_conversation_derivatives_are_purged(exo_env):
    from src.ingestors.social_ingestor import ingest_social

    units = _units(exo_env.db, [HEALTH], conv="secret_thread", name="Thérapeute")
    _units(exo_env.db, [TECH], conv="dev", name="Bob")
    health = next(u for u in exo_env.db.get_social_units() if u["conversation_id"] == "secret_thread")
    ss.record_belief(exo_env.db, "La sertraline me fatigue trop pour continuer", "pour", {**health, "semantic_topic": "Sante_et_Pharmacologie"})
    exo_env.db.insert_idea("Journal de traitement", "", "Sante_et_Pharmacologie", None, [],
                           {"kind": "social", "ref": health["unit_id"], "excerpt": HEALTH[:200]}, "2025-03-01 20:00:00")
    ss.write_style_and_lexicon(exo_env.db, use_llm=False)
    ss.write_axioms(exo_env.db)
    assert "sertraline" in settings.STYLE_PROFILE_PATH.read_text(encoding="utf-8")

    settings.SOCIAL_RAW_DIR.mkdir(parents=True, exist_ok=True)
    stats = ingest_social(exo_env.db, root=settings.SOCIAL_RAW_DIR, excluded_conversations=["secret_thread"])

    assert stats["removed_conversations"] == 1 and len(units) == 1
    assert exo_env.db.get_beliefs(status=None) == [] and exo_env.db.get_ideas() == []
    for path in (settings.STYLE_PROFILE_PATH, settings.AXIOMS_PATH, settings.SYSTEM_BUFFER_DIR / "social_style_cache.json"):
        assert "sertraline" not in path.read_text(encoding="utf-8"), path.name
    assert "LanceDB" in settings.STYLE_PROFILE_PATH.read_text(encoding="utf-8")


def test_p5_shared_idea_keeps_its_other_sources(exo_env):
    idea_id = exo_env.db.insert_idea("Agent de tri", "", "IA_et_LLM_Local", None, [], {"kind": "social", "ref": "u-del"}, "2025-01-01 10:00:00")
    exo_env.db.add_idea_mention(idea_id, {"kind": "chat", "ref": "s1"}, "2025-01-02 10:00:00")
    exo_env.db.remove_unit_derivatives(["u-del"])
    idea = exo_env.db.get_idea(idea_id)
    assert [s["ref"] for s in idea["sources"]] == ["s1"] and idea["mentions"] == 1


# ==============================================================================
# P6 — Serveur MCP : catégories privées jamais renvoyées
# ==============================================================================

def _write_note(slug, topic, title):
    from src.utils.markdown_io import ConceptFrontmatter, ParsedConceptNote, write_concept_file

    path = settings.CONCEPTS_DIR / f"{slug}.md"
    write_concept_file(ParsedConceptNote(
        frontmatter=ConceptFrontmatter(id=slug, title=title, semantic_topic=topic, created_at="2026-10-01", updated_at="2026-10-01"),
        title_h1=title, body="Corps de la fiche.", telemetry_lines=[]), path)
    return path


def test_p6_mcp_hides_private_categories(exo_env, monkeypatch):
    from src.mcp import exocortex_mcp_server as mcp

    _write_note("suivi-sommeil", "Sante_et_Pharmacologie", "Suivi du sommeil")
    _write_note("pipeline-rag", "IA_et_LLM_Local", "Pipeline RAG")
    assert mcp.mcp_get_concept_note("suivi-sommeil")["found"] is False
    assert mcp.mcp_get_concept_note("pipeline-rag")["found"] is True

    raw = {"primary_nodes": [{"slug": "suivi-sommeil", "semantic_topic": "Sante_et_Pharmacologie", "session_id": "s1"},
                             {"slug": "pipeline-rag", "semantic_topic": "IA_et_LLM_Local", "session_id": "s2"}],
           "linked_neighbors": [], "source_nodes": [{"slug": "lecture-x", "semantic_topic": "Sante_et_Pharmacologie"}],
           "episodic_traces": [{"session_id": "s1"}, {"session_id": "s2"}]}
    out = mcp.filter_search_result(raw)
    assert [n["slug"] for n in out["primary_nodes"]] == ["pipeline-rag"]
    assert out["source_nodes"] == [] and [t["session_id"] for t in out["episodic_traces"]] == ["s2"]

    with exo_env.db.get_connection() as conn:
        conn.execute("INSERT INTO chat_sessions VALUES ('sess', '2026-10-01 10:00:00', '2026-10-01 11:00:00', 3, 300, "
                     "'[\"Sante_et_Pharmacologie\"]', '[]', 'résumé', 'success', NULL, NULL);")
        conn.execute("INSERT INTO daily_metrics (date, total_screen_sec, active_production_sec, passive_exploration_sec, "
                     "max_hyperfocus_sec, max_hyperfocus_topic, context_switches_per_hour, read_vs_write_ratio, top_topics_json) "
                     f"VALUES ('{datetime.now().date().isoformat()}', 3600, 0, 0, 600, 'Sante_et_Pharmacologie', 1, 1, "
                     "'{\"Sante_et_Pharmacologie\": 2000, \"IA_et_LLM_Local\": 1600}');")
    assert mcp.mcp_get_session_history("sess", exo_env.db)["found"] is False
    telemetry = mcp.mcp_get_recent_telemetry(7, exo_env.db)["metrics"][0]
    assert "Sante_et_Pharmacologie" not in json.dumps(telemetry)
    assert telemetry["top_topics"][mcp.PRIVATE_TOPIC_LABEL] == 2000

    monkeypatch.setattr(settings, "MCP_EXCLUDED_TOPICS", [])
    assert mcp.mcp_get_concept_note("suivi-sommeil")["found"] is True


def test_p6_challenge_context_excludes_private_items(exo_env):
    from src.consolidators.socratic_engine import gather_past_context

    unit = _units(exo_env.db, [HEALTH], start=datetime(2024, 1, 1, 20, 0))[0]
    exo_env.db.set_social_unit_tags(unit["unit_id"], "Sante_et_Pharmacologie", None, [])
    idea = "Arrêter la sertraline et dormir sans la machine PPC"
    assert any(i["kind"] == "message" for i in gather_past_context(exo_env.db, idea)["items"])
    private = gather_past_context(exo_env.db, idea, exclude_topics={"Sante_et_Pharmacologie"})["items"]
    assert not any(i["kind"] == "message" for i in private)


# ==============================================================================
# P7 — Journaux exportés : sessions et synthèse d'une catégorie privée retirées
# ==============================================================================

def test_p7_private_session_lines_and_synthesis_removed_from_drive(exo_env):
    from src.utils.episodic_journal import write_journal_section

    day = datetime.now().date().isoformat()
    write_journal_section(day, "sessions_ia", "## Sessions IA\n"
                          "- **10:00 - 11:00** (3 tours, 40 min) — `s1` : *Dosage de la mélatonine* <!-- exo:topic Sante_et_Pharmacologie -->\n"
                          "- **14:00 - 15:00** (3 tours, 40 min) — `s2` : *Index LanceDB* <!-- exo:topic IA_et_LLM_Local -->")
    write_journal_section(day, "telemetrie", "## Télémétrie\n### Synthèse des Tunnels de Concentration\n"
                          "<!-- exo:topics IA_et_LLM_Local,Sante_et_Pharmacologie -->\nLecture longue sur l'apnée du sommeil.\n<!-- /exo:topics -->")
    text = DriveCompiler(exo_env.db).compile_01_telemetry_7d().read_text(encoding="utf-8")
    assert "Index LanceDB" in text
    assert "mélatonine" not in text and "apnée" not in text
    assert "catégorie privée" in text


def test_p7_takeout_session_lines_carry_their_topic(exo_env):
    import inspect

    from src.ingestors import takeout_ingestor

    assert "<!-- exo:topic {s_topic} -->" in inspect.getsource(takeout_ingestor.generate_cold_start_episodic_journals)


# ==============================================================================
# P8 — Injecteur : presse-papier hors historique Windows
# ==============================================================================

def test_p8_injector_clipboard_excluded_from_history(monkeypatch):
    from src.daemons import hippocampus_hotkey as hk

    calls = []
    fake = types.SimpleNamespace(
        OpenClipboard=lambda: calls.append("open"), CloseClipboard=lambda: calls.append("close"),
        EmptyClipboard=lambda: calls.append("empty"),
        SetClipboardData=lambda fmt, data: calls.append((fmt, data)),
        RegisterClipboardFormat=lambda name: name,
    )
    monkeypatch.setitem(sys.modules, "win32clipboard", fake)
    monkeypatch.setitem(sys.modules, "win32con", types.SimpleNamespace(CF_UNICODETEXT=13))
    assert hk.copy_private_to_clipboard("contexte privé")
    formats = {c[0]: c[1] for c in calls if isinstance(c, tuple)}
    assert formats[13] == "contexte privé"
    assert formats["CanIncludeInClipboardHistory"] == b"\x00\x00\x00\x00"
    assert formats["CanUploadToCloudClipboard"] == b"\x00\x00\x00\x00"
    assert "ExcludeClipboardContentFromMonitorProcessing" in formats
    assert calls[-1] == "close"


# ==============================================================================
# P9 — Résolution de fiche confinée à 02_Concepts
# ==============================================================================

def test_p9_wikilink_resolution_stays_in_concepts(exo_env):
    from src.database.graph_rag import HybridGraphRAG

    (settings.VAULT_ROOT / "secret.md").write_text("hors coffre de fiches", encoding="utf-8")
    rag = HybridGraphRAG(concepts_dir=settings.CONCEPTS_DIR)
    assert rag.resolve_wikilink_to_path("../secret") is None
    assert rag.resolve_wikilink_to_path(str(settings.VAULT_ROOT / "secret")) is None


# ==============================================================================
# S1 — Requêtes inter-sites refusées sur /api/*
# ==============================================================================

def test_s1_cross_site_requests_refused(exo_env):
    from fastapi.testclient import TestClient
    from src.api.server import app

    client = TestClient(app, base_url="http://127.0.0.1")
    for path in ("/api/graphrag/search?q=x", "/api/ideas", "/api/epistemic/chats"):
        assert client.get(path, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403, path
    assert client.get("/api/ideas", headers={"Sec-Fetch-Site": "same-origin"}).status_code == 200
    dev = settings.WEB_GUI_CORS_ORIGINS[0]
    assert client.get("/api/ideas", headers={"Sec-Fetch-Site": "same-site", "Origin": dev}).status_code == 200
