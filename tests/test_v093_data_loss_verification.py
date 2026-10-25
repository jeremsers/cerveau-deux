"""
Vérification v0.9.3 — Audit v0.9.2, lot 1 : pertes et doublons (I1, I2, I5, I6, I10).
Chaque test rejoue une reproduction de l'audit du 25/10/2026 sur un coffre temporaire.
"""

from __future__ import annotations

import sqlite3
import threading
import time
import unittest.mock as mock
from datetime import date, datetime, timedelta

import pytest

from src.config import settings
from src.consolidators import night_consolidator as nc
from src.database.db_manager import DBManager, RawActivityRecord
from src.llm.ollama_client import HardwareProbe, llm_client
from src.utils.episodic_journal import journal_path, public_journal_text, read_journal, write_journal_section
from src.utils.markdown_io import parse_concept_file


DAY = date(2026, 10, 20)


def _dev_hour(db: DBManager, day: date = DAY, minutes: int = 60) -> None:
    t = datetime.combine(day, datetime.min.time()) + timedelta(hours=9)
    acts = []
    for i in range(minutes // 10):
        acts.append(RawActivityRecord(
            timestamp_start=t, timestamp_end=t + timedelta(minutes=10), duration_sec=600,
            executable="Code.exe", window_title=f"server_{i}.py - cerveau-deux",
            semantic_topic="Dev_et_Architecture_Tech", cognitive_mode="production",
            active_input=True, input_intensity=0.8, processed=True,
        ))
        t += timedelta(minutes=10)
    db.insert_raw_activities_batch(acts)


@pytest.fixture
def night(exo_env, monkeypatch):
    monkeypatch.setattr(HardwareProbe, "get_vram_info", staticmethod(lambda: (16.0, 16.0)))
    monkeypatch.setattr(nc.DriveCompiler, "compile_all", lambda self: {})
    monkeypatch.setattr(llm_client, "force_clear_vram", mock.MagicMock(return_value=16.0))
    return exo_env


def _concepts():
    return sorted(p for p in settings.CONCEPTS_DIR.glob("*.md"))


# ==============================================================================
# I1 — Une date re-consolidée retrouve sa fiche
# ==============================================================================

def test_i1_reconsolidation_reuses_the_note_of_the_day(night):
    _dev_hour(night.db)
    for _ in range(3):
        nc.NightConsolidator(night.db).consolidate(target_date=DAY)
    notes = _concepts()
    assert len(notes) == 1
    fm = parse_concept_file(notes[0]).frontmatter
    assert fm.total_time_invested_min == 60
    assert (fm.model_extra or {}).get("screen_time_by_date") == {"2026-10-20": 60}
    assert (fm.model_extra or {}).get("synthesis") == "fallback"


def test_i1_longer_day_adjusts_the_same_note(night):
    _dev_hour(night.db)
    nc.NightConsolidator(night.db).consolidate(target_date=DAY)
    _dev_hour(night.db, minutes=30)  # la journée s'allonge (activités classées plus tard)
    nc.NightConsolidator(night.db).consolidate(target_date=DAY)
    notes = _concepts()
    assert len(notes) == 1
    assert parse_concept_file(notes[0]).frontmatter.total_time_invested_min == 90


def test_i1_fallback_note_is_resynthesized_in_place_once_llm_answers(night, monkeypatch):
    _dev_hour(night.db)
    nc.NightConsolidator(night.db).consolidate(target_date=DAY)
    path = _concepts()[0]

    synthesis = nc.NightConceptSynthesisSchema(
        concept_title="Durcissement de l'API FastAPI", slug="durcissement-api-fastapi", tags=["fastapi"],
        summary_1_line="Jeton local et CSP.", synthesized_markdown_body="### Contexte & Problématique\nAPI exposée.",
    )

    def structured(prompt, response_model, **kwargs):
        if response_model is nc.NightConceptSynthesisSchema:
            return synthesis
        raise ConnectionError("schéma non simulé")

    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "check_and_select_model", lambda m: m)
    monkeypatch.setattr(llm_client, "generate_text", mock.MagicMock(return_value="Synthèse du jour."))
    monkeypatch.setattr(llm_client, "generate_structured", structured)
    monkeypatch.setattr(llm_client, "supports", lambda model, cap: False)
    nc.NightConsolidator(night.db).consolidate(target_date=DAY)
    nc.NightConsolidator(night.db).consolidate(target_date=DAY)

    assert _concepts() == [path]  # même fichier, aucun lien cassé
    note = parse_concept_file(path)
    assert note.frontmatter.title == "Durcissement de l'API FastAPI"
    assert "synthesis" not in (note.frontmatter.model_extra or {})


def test_i1_dated_enrichment_is_found_without_bm25(night):
    from src.utils.markdown_io import ConceptFrontmatter, ParsedConceptNote, write_concept_file

    # Fiche Takeout enrichie le 20/10 dont le titre ne partage aucun mot avec les fenêtres du jour
    target = settings.CONCEPTS_DIR / "reflexion-ancienne.md"
    note = ParsedConceptNote(
        frontmatter=ConceptFrontmatter(id="x", title="Réflexion ancienne", semantic_topic="Dev_et_Architecture_Tech",
                                       created_at="2026-09-01", updated_at="2026-09-01", total_time_invested_min=30),
        title_h1="Réflexion ancienne", body="Corps.", telemetry_lines=[],
    )
    note.append_or_replace_daily_session("2026-10-20", 60, "1h00", "### Session du 2026-10-20\nTravail.")
    write_concept_file(note, target)
    _dev_hour(night.db)
    nc.NightConsolidator(night.db).consolidate(target_date=DAY)
    assert _concepts() == [target]
    assert parse_concept_file(target).frontmatter.total_time_invested_min == 90


# ==============================================================================
# I2 — Notes manuelles des journaux conservées
# ==============================================================================

def test_i2_manual_notes_survive_section_rewrites(exo_env):
    write_journal_section("2026-10-20", "telemetrie", "## Télémétrie\n- 2 h d'écran", source="screen_telemetry")
    path = journal_path("2026-10-20")
    path.write_text(path.read_text(encoding="utf-8") + "\n## Mes notes du soir\nÉcrit à la main.\n", encoding="utf-8")

    write_journal_section("2026-10-20", "lectures", "## Lectures\n- une page", source="browser_extension")
    write_journal_section("2026-10-20", "telemetrie", "## Télémétrie\n- 3 h d'écran", source="screen_telemetry")

    text = path.read_text(encoding="utf-8")
    assert text.count("Écrit à la main.") == 1
    assert "<!-- exo:section notes -->" in text
    assert "3 h d'écran" in text and "2 h d'écran" not in text

    # Une seconde note écrite plus tard s'ajoute à la première
    path.write_text(text + "\nAutre idée.\n", encoding="utf-8")
    write_journal_section("2026-10-20", "lectures", "## Lectures\n- deux pages")
    notes = read_journal("2026-10-20")[1]["notes"]
    assert "Écrit à la main." in notes and "Autre idée." in notes


def test_i2_manual_notes_and_readings_never_exported(exo_env):
    write_journal_section("2026-10-21", "telemetrie", "## Télémétrie\n- 1 h")
    write_journal_section("2026-10-21", "lectures", "## Lectures\n- page privée")
    path = journal_path("2026-10-21")
    path.write_text(path.read_text(encoding="utf-8") + "\nNote intime.\n", encoding="utf-8")
    public = public_journal_text("2026-10-21")
    assert "1 h" in public
    assert "Note intime" not in public and "page privée" not in public


# ==============================================================================
# I5 — Ollama éteint : captures conservées, aucun résumé factice
# ==============================================================================

def test_i5_screenshots_wait_when_ollama_is_off(night, monkeypatch):
    img = settings.SCREEN_STAGING_DIR / "screen_recent.webp"
    img.write_bytes(b"webp")
    t = datetime.now() - timedelta(hours=5)
    night.db.insert_raw_activities_batch([RawActivityRecord(
        timestamp_start=t, timestamp_end=t + timedelta(minutes=5), duration_sec=300,
        executable="Code.exe", window_title="app.py", screenshot_path=str(img.resolve()))])
    vision = mock.MagicMock(return_value="[Capture screen_recent.webp]")
    monkeypatch.setattr(llm_client, "generate_vision", vision)

    nc.NightConsolidator(night.db).run_pass_1_vision_and_tagging()

    vision.assert_not_called()
    assert img.exists()
    row = night.db.get_unprocessed_activities_with_screenshots()[0]
    assert row["ocr_snippet"] is None and row["processed"] == 0


def test_i5_stale_screenshots_released_without_placeholder(night):
    img = settings.SCREEN_STAGING_DIR / "screen_old.webp"
    img.write_bytes(b"webp")
    t = datetime.now() - timedelta(days=settings.SCREEN_VISION_MAX_WAIT_DAYS + 1)
    night.db.insert_raw_activities_batch([RawActivityRecord(
        timestamp_start=t, timestamp_end=t + timedelta(minutes=5), duration_sec=300,
        executable="Code.exe", window_title="app.py", screenshot_path=str(img.resolve()))])
    nc.NightConsolidator(night.db).run_pass_1_vision_and_tagging()
    assert not img.exists()
    row = night.db.get_activities_for_date(t.date())[0]
    assert row["ocr_snippet"] is None and row["processed"] == 1


def test_i5_vision_fallback_text_is_never_stored(night, monkeypatch):
    img = settings.SCREEN_STAGING_DIR / "screen_fail.webp"
    img.write_bytes(b"webp")
    t = datetime.now() - timedelta(hours=2)
    night.db.insert_raw_activities_batch([RawActivityRecord(
        timestamp_start=t, timestamp_end=t + timedelta(minutes=5), duration_sec=300,
        executable="Code.exe", window_title="app.py", ocr_snippet="h1", screenshot_path=str(img.resolve()))])
    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "supports", lambda model, cap: True)
    monkeypatch.setattr(llm_client, "generate_vision", mock.MagicMock(return_value="[Capture screen_fail.webp]"))
    monkeypatch.setattr(llm_client, "generate_structured", mock.MagicMock(side_effect=ConnectionError("x")))
    nc.NightConsolidator(night.db).run_pass_1_vision_and_tagging()
    assert night.db.get_activities_for_date(t.date())[0]["ocr_snippet"] == "h1"


def test_i5_migration_v13_cleans_existing_placeholders(tmp_path):
    db_path = tmp_path / "legacy.db"
    DBManager(db_path=db_path)
    with sqlite3.connect(db_path) as conn:
        conn.executemany(
            "INSERT INTO raw_activity (timestamp_start, timestamp_end, duration_sec, executable, window_title, ocr_snippet, processed) "
            "VALUES ('2026-10-22 10:00:00', '2026-10-22 10:05:00', 300, 'x.exe', 't', ?, 1);",
            [("[Capture screen_1.webp]",), ("Titre H1 | [Visuel] [Capture screen_2.webp]",), ("Résumé réel",)],
        )
        conn.execute("PRAGMA user_version = 12;")
    DBManager(db_path=db_path)
    with sqlite3.connect(db_path) as conn:
        snippets = [r[0] for r in conn.execute("SELECT ocr_snippet FROM raw_activity ORDER BY id;")]
        assert conn.execute("PRAGMA user_version;").fetchone()[0] >= 13
    assert snippets == [None, "Titre H1", "Résumé réel"]


# ==============================================================================
# I6 — Une seule consolidation à la fois
# ==============================================================================

def test_i6_second_consolidation_is_refused(night, monkeypatch):
    started, release = threading.Event(), threading.Event()

    def slow(self, target_date=None):
        started.set()
        release.wait(5)
        return {"cpu_only": self.cpu_only}

    monkeypatch.setattr(nc.NightConsolidator, "_consolidate", slow)
    first = threading.Thread(target=lambda: nc.NightConsolidator(night.db).consolidate())
    first.start()
    started.wait(5)
    try:
        assert nc.is_consolidation_running()
        with pytest.raises(nc.ConsolidationRunningError):
            nc.NightConsolidator(night.db).consolidate()
    finally:
        release.set()
        first.join()
    assert not nc.is_consolidation_running()
    assert nc.NightConsolidator(night.db).consolidate() == {"cpu_only": False}


def test_i6_second_consolidation_from_another_process_is_refused(night):
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    holder = (
        "import sys, time; sys.path.insert(0, sys.argv[1]);"
        "from pathlib import Path; from src.llm.ollama_client import InterProcessVRAMLock;"
        "lock = InterProcessVRAMLock(Path(sys.argv[2])); lock.acquire(5); print('ok', flush=True); time.sleep(4)"
    )
    proc = subprocess.Popen([sys.executable, "-c", holder, str(root), str(settings.SYSTEM_BUFFER_DIR / "consolidation.lock")],
                            stdout=subprocess.PIPE, text=True)
    try:
        assert proc.stdout.readline().strip() == "ok"
        assert nc.is_consolidation_running()
        with pytest.raises(nc.ConsolidationRunningError):
            nc.NightConsolidator(night.db).consolidate()
    finally:
        proc.wait(10)


def test_i6_api_answers_409_while_running(night, monkeypatch):
    from fastapi.testclient import TestClient
    from src.api import server
    from src.utils.local_auth import TOKEN_HEADER, get_local_token

    monkeypatch.setattr(server, "is_consolidation_running", lambda: True)
    client = TestClient(server.app, base_url="http://127.0.0.1")
    res = client.post("/api/system/trigger-consolidate", headers={TOKEN_HEADER: get_local_token("api")})
    assert res.status_code == 409


# ==============================================================================
# I10 — Mémo sans transcription : ni session ni fiche, l'audio attend
# ==============================================================================

def test_i10_untranscribable_memo_stays_in_inbox(exo_env, monkeypatch):
    from src.ingestors.voice_ingestor import VoiceIngestor

    audio = settings.VOICE_INBOX_DIR / "20261020_101500_idee.m4a"
    audio.write_bytes(b"audio")
    structured = mock.MagicMock()
    monkeypatch.setattr(llm_client, "generate_structured", structured)
    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))

    ingestor = VoiceIngestor(db_manager=exo_env.db)
    monkeypatch.setattr(ingestor, "transcribe_audio", lambda p: None)  # faster-whisper absent
    result = ingestor.run()

    assert result["processed_count"] == 0 and result["pending"] == [audio.name]
    assert audio.exists()
    assert _concepts() == []
    assert exo_env.db.get_chat_sessions() == []
    structured.assert_not_called()


def test_i10_transcription_failure_returns_none(exo_env, monkeypatch):
    import builtins

    from src.ingestors.voice_ingestor import VoiceIngestor

    real_import = builtins.__import__

    def no_whisper(name, *args, **kwargs):
        if name == "faster_whisper":
            raise ImportError("absent")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_whisper)
    audio = settings.VOICE_INBOX_DIR / "memo.wav"
    audio.write_bytes(b"x")
    assert VoiceIngestor(db_manager=exo_env.db).transcribe_audio(audio) is None
