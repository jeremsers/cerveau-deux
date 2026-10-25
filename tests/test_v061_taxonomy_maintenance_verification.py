"""
Suite de vérification v0.6.1 — Rétro-classification, consolidation des sous-domaines, registre
d'entités, document de taxonomie à deux niveaux et historique Git des projets.
"""

from __future__ import annotations

import json
import sqlite3
import subprocess
import unittest.mock as mock
from datetime import date, datetime, timedelta

import pytest

from src.config import settings
from src.database.db_manager import ChatSessionRecord, HistoricalFootprintRecord, RawActivityRecord
from src.llm.ollama_client import llm_client

IA = "IA_et_LLM_Local"
SANTE = "Sante_et_Pharmacologie"


def _activity(db, title, topic=IA, exe="code.exe", hour=9):
    db.insert_raw_activities_batch([RawActivityRecord(
        timestamp_start=datetime(2026, 10, 5, hour), timestamp_end=datetime(2026, 10, 5, hour, 10),
        duration_sec=600, executable=exe, window_title=title)])
    rid = max(r["id"] for r in db.get_unprocessed_raw_activities())
    db.mark_raw_activities_processed([(rid, topic, "production")])
    return rid


# ==============================================================================
# Migration v5
# ==============================================================================

def test_migration_v5_tables(exo_env):
    with sqlite3.connect(settings.DB_PATH) as conn:
        assert conn.execute("PRAGMA user_version;").fetchone()[0] >= 5
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';")}
        assert {"git_commits", "entity_aliases"} <= tables
        assert "merged_at" in {r[1] for r in conn.execute("PRAGMA table_info(sub_topics);")}


# ==============================================================================
# Rétro-classification
# ==============================================================================

def test_backfill_with_llm_writes_levels_and_is_resumable(exo_env, monkeypatch):
    from src.consolidators.taxonomy_consolidator import BackfillBatch, BackfillItem, backfill_taxonomy

    db = exo_env.db
    _activity(db, "agent.py - exocortex")
    _activity(db, "agent.py - exocortex", hour=10)
    _activity(db, "Bloc-notes", topic="A_Trier", exe="notepad.exe")
    calls = []

    def fake_structured(prompt, response_model, **kw):
        calls.append(prompt)
        return BackfillBatch(items=[BackfillItem(item_id="0", sub_topic="Agents LLM", entities=["Ollama"])])

    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_structured", fake_structured)
    stats = backfill_taxonomy(db)
    assert stats["items"] == 1 and stats["rows"] == 2 and len(calls) == 1
    assert "(IA_et_LLM_Local) code.exe : agent.py - exocortex" in calls[0]
    with db.get_connection() as conn:
        rows = conn.execute("SELECT semantic_topic, sub_topic, entities_json FROM raw_activity ORDER BY id;").fetchall()
    assert [r[1] for r in rows] == ["Agents_LLM", "Agents_LLM", None]  # A_Trier n'a pas de niveau 2
    assert json.loads(rows[0][2]) == ["Ollama"]
    # Reprise : plus rien à traiter
    assert backfill_taxonomy(db)["items"] == 0 and len(calls) == 1


def test_backfill_without_usable_proposal_stays_pending(exo_env, monkeypatch):
    """
    v0.9.1 (correctif) : un élément oublié par le modèle ou classé dans un intitulé générique reste
    à classer, au lieu d'être rangé dans « Divers » (le modèle recopiait ensuite « Divers » partout).
    """
    from src.consolidators.taxonomy_consolidator import BackfillBatch, BackfillItem, backfill_taxonomy

    db = exo_env.db
    _activity(db, "fenêtre obscure")
    _activity(db, "autre fenêtre", hour=10)
    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_structured", lambda **kw: BackfillBatch(items=[BackfillItem(item_id="1", sub_topic="Divers")]))
    stats = backfill_taxonomy(db)
    assert stats["items"] == 0 and stats["pending"] == 2
    with db.get_connection() as conn:
        assert {r[0] for r in conn.execute("SELECT sub_topic FROM raw_activity;")} == {None}
    assert db.get_sub_topics(IA) == []


def test_generic_sub_topics_refused_and_hidden_from_prompt(exo_env):
    db = exo_env.db
    for generic in ("Divers", "autre", "Général", "Misc"):
        assert db.resolve_sub_topic(IA, generic) is None
    assert db.resolve_sub_topic(IA, "Agents LLM") == "Agents_LLM"
    with db.get_connection() as conn:
        conn.execute("INSERT INTO sub_topics (macro_topic, sub_topic, created_at, last_seen) VALUES (?, 'Divers', '2026-10-01', '2026-10-01');", (IA,))
    block = db.format_sub_topics_for_prompt()
    assert "Agents_LLM" in block and "Divers" not in block
    from src.llm.prompts import build_sub_topic_rule

    assert "JAMAIS d'intitulé fourre-tout" in build_sub_topic_rule(block)


def test_reset_fallback_sub_topics(exo_env):
    db = exo_env.db
    rid = _activity(db, "x")
    db.insert_chat_sessions_batch([ChatSessionRecord(session_id="s1", timestamp_start=datetime(2026, 10, 1), timestamp_end=datetime(2026, 10, 1),
                                                     turn_count=1, user_char_count=10, summary="x")])
    with db.get_connection() as conn:
        conn.execute("INSERT INTO sub_topics (macro_topic, sub_topic, created_at, last_seen) VALUES (?, 'Divers', '2026-10-01', '2026-10-01');", (IA,))
        conn.execute("UPDATE raw_activity SET sub_topic = 'Divers' WHERE id = ?;", (rid,))
        conn.execute("UPDATE chat_sessions SET sub_topic = 'Divers';")
    counts = db.reset_fallback_sub_topics()
    # v0.9.5 (I3) : toutes les tables taxonomisées sont remises à classer, pas seulement les trois historiques
    assert {k: counts[k] for k in ("raw_activity", "chat_sessions", "historical_footprints", "sub_topics")} == {
        "raw_activity": 1, "chat_sessions": 1, "historical_footprints": 0, "sub_topics": 1}
    assert {"social_units", "web_pages", "youtube_videos", "ideas", "beliefs", "git_commits"} <= set(counts)
    assert db.get_sub_topics() == []


def test_session_candidates_include_note_titles(exo_env):
    db = exo_env.db
    db.insert_chat_sessions_batch([ChatSessionRecord(session_id="s1", timestamp_start=datetime(2026, 10, 1), timestamp_end=datetime(2026, 10, 1),
                                                     turn_count=1, user_char_count=10, summary="les plaisirs difficiles sont ils")])
    db.update_session_distillation_metadata("s1", ["Philo_et_Epistemologie"], ["deconstruction-isomorphisme-effort-souffrance"],
                                            summary="les plaisirs difficiles sont ils")
    item = db.get_taxonomy_backfill_candidates("session")[0]
    assert item["text"] == "les plaisirs difficiles sont ils — Fiche : deconstruction isomorphisme effort souffrance"


def test_backfill_interruption_keeps_progress(exo_env, monkeypatch):
    from src.consolidators.taxonomy_consolidator import BackfillBatch, BackfillItem, backfill_taxonomy
    from src.consolidators import taxonomy_consolidator as tc

    db = exo_env.db
    for h in range(9, 9 + 2 * tc.BACKFILL_BATCH_SIZE):
        _activity(db, f"fenêtre {h}", hour=h % 24)
    calls = []

    def fake(**kw):
        calls.append(1)
        if len(calls) == 2:
            raise KeyboardInterrupt
        return BackfillBatch(items=[BackfillItem(item_id=str(i), sub_topic="Agents LLM") for i in range(tc.BACKFILL_BATCH_SIZE)])

    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_structured", fake)
    stats = backfill_taxonomy(db)
    assert stats["interrupted"] == 1 and stats["items"] == tc.BACKFILL_BATCH_SIZE
    assert len(db.get_taxonomy_backfill_candidates("activity")) == tc.BACKFILL_BATCH_SIZE


def test_backfill_failed_batch_stays_pending(exo_env, monkeypatch):
    from src.consolidators.taxonomy_consolidator import backfill_taxonomy

    db = exo_env.db
    _activity(db, "agent.py")
    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_structured", mock.MagicMock(side_effect=ValueError("JSON invalide")))
    stats = backfill_taxonomy(db)
    assert stats["items"] == 0 and stats["pending"] == 1
    assert db.get_taxonomy_backfill_candidates("activity")


def test_backfill_cpu_matches_existing_sub_topics_only(exo_env):
    from src.consolidators.taxonomy_consolidator import backfill_taxonomy

    db = exo_env.db
    db.resolve_sub_topic(IA, "Agents LLM")
    _activity(db, "Notes sur les agents LLM locaux")
    _activity(db, "Quantification GGUF", hour=11)
    stats = backfill_taxonomy(db, use_llm=False)
    assert stats["cpu_matched"] == 1 and stats["pending"] == 1
    assert [r["sub_topic"] for r in db.get_sub_topics(IA)] == ["Agents_LLM"]  # aucun sous-domaine créé sans LLM


def test_backfill_respects_limit_and_covers_sessions_and_clusters(exo_env, monkeypatch):
    from src.consolidators.taxonomy_consolidator import BackfillBatch, BackfillItem, backfill_taxonomy

    db = exo_env.db
    db.insert_chat_sessions_batch([ChatSessionRecord(
        session_id="s1", timestamp_start=datetime(2026, 10, 1), timestamp_end=datetime(2026, 10, 1),
        turn_count=1, user_char_count=10, summary="Brancher LanceDB")])
    db.update_session_distillation_metadata("s1", [IA], ["note"], summary="Brancher LanceDB")
    db.insert_historical_footprints_batch([HistoricalFootprintRecord(
        timestamp=datetime(2026, 10, 1, 20, i), source="google_search", channel_or_domain="google.com",
        title_or_query=f"ollama gguf {i}", cluster_id="c1", semantic_topic=IA) for i in range(3)])
    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_structured", lambda **kw: BackfillBatch(
        items=[BackfillItem(item_id="0", sub_topic="RAG local")]))
    assert backfill_taxonomy(db, max_items=1)["items"] == 1  # session seulement
    with db.get_connection() as conn:
        assert conn.execute("SELECT sub_topic FROM chat_sessions WHERE session_id='s1';").fetchone()[0] == "RAG_Local"
        assert conn.execute("SELECT COUNT(*) FROM historical_footprints WHERE sub_topic IS NULL;").fetchone()[0] == 3
    assert backfill_taxonomy(db)["rows"] == 3
    usage = db.get_sub_topic_usage()
    assert usage[(IA, "RAG_Local")] == 4


def test_backfill_cli_registered():
    import run_exocortex

    assert hasattr(run_exocortex, "run_backfill_taxonomy")
    src = open(run_exocortex.__file__, encoding="utf-8").read()
    assert '"--backfill-taxonomy"' in src and '"--reset-divers"' in src
    assert "run_backfill_taxonomy(args.limit, reset_divers=args.reset_divers)" in src


# ==============================================================================
# Consolidation des sous-domaines et entités
# ==============================================================================

def test_consolidation_merges_plural_duplicates(exo_env):
    from src.consolidators.taxonomy_consolidator import consolidate_sub_topics

    db = exo_env.db
    for sub in ("Agents_LLM", "Agent_LLM"):
        with db.get_connection() as conn:
            conn.execute("INSERT INTO sub_topics (macro_topic, sub_topic, created_at, last_seen) VALUES (?, ?, '2026-10-01', '2026-10-20');", (IA, sub))
    a = _activity(db, "a")
    b = _activity(db, "b", hour=10)
    c = _activity(db, "c", hour=11)
    with db.get_connection() as conn:
        conn.execute("UPDATE raw_activity SET sub_topic = 'Agents_LLM' WHERE id IN (?, ?);", (a, b))
        conn.execute("UPDATE raw_activity SET sub_topic = 'Agent_LLM' WHERE id = ?;", (c,))
    stats = consolidate_sub_topics(db, use_embeddings=False, now=datetime(2026, 10, 25))
    assert stats["merged"] == 1
    assert [r["sub_topic"] for r in db.get_sub_topics(IA)] == ["Agents_LLM"]
    with db.get_connection() as conn:
        assert {r[0] for r in conn.execute("SELECT sub_topic FROM raw_activity;")} == {"Agents_LLM"}
    # La forme absorbée est redirigée vers la cible
    assert db.resolve_sub_topic(IA, "Agent LLM") == "Agents_LLM"


def test_consolidation_uses_embeddings_for_synonyms(exo_env, monkeypatch):
    from src.consolidators.taxonomy_consolidator import consolidate_sub_topics

    db = exo_env.db
    db.resolve_sub_topic(IA, "Bases vectorielles", seen_at=datetime(2026, 10, 24))
    db.resolve_sub_topic(IA, "Vector stores", seen_at=datetime(2026, 10, 24))
    db.resolve_sub_topic(IA, "Fine tuning", seen_at=datetime(2026, 10, 24))
    vectors = {"Bases Vectorielles": [1.0, 0.0], "Vector Stores": [0.99, 0.05], "Fine Tuning": [0.0, 1.0]}
    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_embeddings", lambda text, **kw: vectors[text])
    stats = consolidate_sub_topics(db, use_embeddings=True, now=datetime(2026, 10, 25))
    assert stats["merged"] == 1
    assert {r["sub_topic"] for r in db.get_sub_topics(IA)} == {"Bases_Vectorielles", "Fine_Tuning"}


def test_consolidation_archives_empty_old_and_reactivates(exo_env):
    from src.consolidators.taxonomy_consolidator import consolidate_sub_topics

    db = exo_env.db
    db.resolve_sub_topic(IA, "Ancien sujet", seen_at=datetime(2026, 8, 1))
    db.resolve_sub_topic(IA, "Sujet recent", seen_at=datetime(2026, 10, 24))
    stats = consolidate_sub_topics(db, use_embeddings=False, now=datetime(2026, 10, 25))
    assert stats["archived"] == 1
    assert [r["sub_topic"] for r in db.get_sub_topics(IA)] == ["Sujet_Recent"]
    assert db.resolve_sub_topic(IA, "Ancien sujet") == "Ancien_Sujet"
    assert "Ancien_Sujet" in {r["sub_topic"] for r in db.get_sub_topics(IA)}


def test_entity_plural_merge_and_alias_redirect(exo_env):
    from src.consolidators.taxonomy_consolidator import consolidate_entities

    db = exo_env.db
    assert db.register_entities(["Agent", "agent"], IA) == ["Agent"]  # une mention par élément
    db.register_entities(["Agent"], IA)
    db.register_entities(["Agents"], IA)
    assert consolidate_entities(db) == 1
    ents = db.get_entities()
    assert len(ents) == 1 and ents[0]["name"] == "Agent" and ents[0]["mention_count"] == 3
    # Les mentions futures de la forme absorbée alimentent la cible
    assert db.register_entities(["agents"], IA) == ["Agent"]
    assert db.entity_alias_map()["agents"] == "Agent"


def test_maintain_taxonomy_is_weekly_and_writes_document(exo_env):
    from src.consolidators import taxonomy_consolidator as tc

    db = exo_env.db
    db.resolve_sub_topic(IA, "Agents LLM", seen_at=datetime(2026, 10, 24))
    assert tc.maintain_taxonomy(db, use_embeddings=False, today=date(2026, 10, 25))["consolidated"]
    assert not tc.maintain_taxonomy(db, use_embeddings=False, today=date(2026, 10, 28))["consolidated"]
    assert tc.maintain_taxonomy(db, use_embeddings=False, today=date(2026, 11, 1))["consolidated"]
    text = settings.TAXONOMIE_TAGS_PATH.read_text(encoding="utf-8")
    assert f"- **`{IA}`**" in text and "  - `Agents_LLM` (0)" in text


# ==============================================================================
# Document de taxonomie et export Drive
# ==============================================================================

def test_taxonomy_document_levels_and_merge_log(exo_env):
    from src.consolidators.taxonomy_consolidator import render_taxonomy_markdown

    db = exo_env.db
    db.resolve_sub_topic(IA, "Agents LLM")
    db.resolve_sub_topic(SANTE, "Sommeil")
    db.resolve_sub_topic(IA, "Agentique")
    db.merge_sub_topic(IA, "Agentique", "Agents_LLM", merged_at=datetime(2026, 10, 25))
    text = render_taxonomy_markdown(db)
    assert text.startswith("# Taxonomie Maîtresse des Tags (Liste Fermée)")
    assert "  - `Agents_LLM` (0)" in text and "  - `Sommeil` (0)" in text
    assert "2026-10-25 : `IA_et_LLM_Local` / `Agentique` → `Agents_LLM`" in text
    drive = render_taxonomy_markdown(db, exclude_topics={SANTE}, include_log=False)
    assert "Sommeil" not in drive and "Journal des fusions" not in drive and "Agents_LLM" in drive


def test_drive_core_excludes_sensitive_sub_topics(exo_env):
    from src.consolidators.drive_compiler import DriveCompiler

    db = exo_env.db
    db.resolve_sub_topic(IA, "Agents LLM")
    db.resolve_sub_topic(SANTE, "Traitement Confidentiel")
    core = DriveCompiler(db).compile_00_core_identity().read_text(encoding="utf-8")
    assert "Agents_LLM" in core and "Traitement_Confidentiel" not in core


def test_vault_doctor_keeps_level_two(exo_env):
    from src.consolidators.vault_doctor import ensure_strict_taxonomy_file

    exo_env.db.resolve_sub_topic(IA, "Agents LLM")
    ensure_strict_taxonomy_file(exo_env.db)
    assert "Agents_LLM" in settings.TAXONOMIE_TAGS_PATH.read_text(encoding="utf-8")
    ensure_strict_taxonomy_file()
    assert "Liste stricte des 16" in settings.TAXONOMIE_TAGS_PATH.read_text(encoding="utf-8")


# ==============================================================================
# Historique Git
# ==============================================================================

def test_parse_git_log_numstat():
    from src.ingestors.git_history import parse_git_log

    out = (
        "\x1eabc123\x1f2026-10-24T22:10:00+02:00\x1fJérémy\x1fme@example.org\x1fAjoute la migration v5\n"
        "\n12\t3\tsrc/a.py\n-\t-\tlogo.png\n"
        "\x1edef456\x1f2026-10-23T08:00:00+00:00\x1fBot\x1fbot@example.org\x1fChore\n"
        "\n1\t0\tREADME.md\n"
    )
    commits = parse_git_log(out)
    assert [c["commit_hash"] for c in commits] == ["abc123", "def456"]
    assert commits[0]["files_changed"] == 2 and commits[0]["insertions"] == 12 and commits[0]["deletions"] == 3
    assert commits[0]["subject"] == "Ajoute la migration v5"
    assert len(commits[1]["timestamp"]) == 19


def _git(repo, *args, env=None):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, env=env)


@pytest.fixture
def git_repo(tmp_path):
    import os

    repo = tmp_path / "proj"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "me@example.org")
    _git(repo, "config", "user.name", "Moi")
    _git(repo, "config", "commit.gpgsign", "false")
    (repo / "a.py").write_text("print(1)\n", encoding="utf-8")
    _git(repo, "add", "a.py")
    _git(repo, "commit", "-q", "-m", "Premier commit")
    (repo / "b.py").write_text("x = 1\ny = 2\n", encoding="utf-8")
    _git(repo, "add", "b.py")
    env = {**os.environ, "GIT_AUTHOR_NAME": "Autre", "GIT_AUTHOR_EMAIL": "other@example.org",
           "GIT_COMMITTER_NAME": "Autre", "GIT_COMMITTER_EMAIL": "other@example.org"}
    _git(repo, "commit", "-q", "-m", "Commit d'un tiers", env=env)
    return repo


def test_collect_git_commits_incremental(exo_env, git_repo, monkeypatch):
    from src.database.db_manager import ProjectRecord
    from src.ingestors.git_history import collect_git_commits

    db = exo_env.db
    # Seuls les projets du test (la base contient aussi le projet « exocortex » par défaut)
    all_projects = db.get_projects
    monkeypatch.setattr(db, "get_projects", lambda: [p for p in all_projects() if p["project_id"] in ("proj", "ghost")])
    db.upsert_project(ProjectRecord(project_id="proj", name="Proj", prefix="PRJ", repo_path=str(git_repo),
                                    description="", created_at=datetime(2026, 10, 1)))
    db.upsert_project(ProjectRecord(project_id="ghost", name="Ghost", prefix="GHO", repo_path=str(git_repo / "absent"),
                                    description="", created_at=datetime(2026, 10, 2)))
    stats = collect_git_commits(db)
    assert stats["new_commits"] == 2 and stats["repos"] == 1 and stats["skipped_repos"] == 1
    mine = db.get_git_commits()
    assert [c["subject"] for c in mine] == ["Premier commit"] and mine[0]["insertions"] == 1
    assert len(db.get_git_commits(only_mine=False)) == 2
    assert collect_git_commits(db)["new_commits"] == 0
