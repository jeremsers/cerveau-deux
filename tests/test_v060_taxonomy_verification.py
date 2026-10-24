"""
Suite de vérification v0.6.0 — Taxonomie fractale à 3 niveaux (pilier → sous-domaine → entités).

Migration v4, normalisation et plafond des sous-domaines, registre d'entités avec alias,
classification nocturne, distillation Takeout, mémos vocaux et rafales écrivant les 3 niveaux.
"""

from __future__ import annotations

import json
import sqlite3
import unittest.mock as mock
from datetime import datetime

import pytest

from src.config import (
    canonical_sub_topic,
    entity_key,
    match_sub_topic,
    normalize_entity,
    settings,
)
from src.database.db_manager import DBManager, RawActivityRecord
from src.llm.ollama_client import llm_client
from src.utils.markdown_io import parse_concept_file

IA = "IA_et_LLM_Local"
DEV = "Dev_et_Architecture_Tech"


# ==============================================================================
# Migration v4
# ==============================================================================

def test_migration_v4_adds_columns_and_tables(exo_env):
    with sqlite3.connect(settings.DB_PATH) as conn:
        assert conn.execute("PRAGMA user_version;").fetchone()[0] >= 4
        for table in ("raw_activity", "chat_sessions", "historical_footprints"):
            cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table});")}
            assert {"sub_topic", "entities_json"} <= cols, table
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';")}
        assert {"sub_topics", "entities"} <= tables


def test_migration_v4_upgrades_v3_database(tmp_path):
    db_path = tmp_path / "old.db"
    DBManager(db_path=db_path)
    with sqlite3.connect(db_path) as conn:
        conn.execute("DROP TABLE sub_topics;")
        conn.execute("DROP TABLE entities;")
        conn.execute("PRAGMA user_version = 3;")
    DBManager(db_path=db_path)  # rejoue la migration v4 sans erreur sur des colonnes déjà présentes
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("PRAGMA user_version;").fetchone()[0] >= 4
        assert conn.execute("SELECT COUNT(*) FROM sub_topics;").fetchone()[0] == 0


# ==============================================================================
# Normalisation
# ==============================================================================

def test_canonical_sub_topic_forms():
    assert canonical_sub_topic("rag & vector db") == "Rag_Vector_Db"
    assert canonical_sub_topic("Agents LLM locaux") == "Agents_LLM_Locaux"
    assert canonical_sub_topic("Réseau domestique") == "Reseau_Domestique"
    assert canonical_sub_topic("   ") is None
    assert canonical_sub_topic("un deux trois quatre cinq") == "Un_Deux_Trois_Quatre"


def test_match_sub_topic_whole_words():
    existing = ["Agents_LLM", "Homelab_Docker"]
    assert match_sub_topic("llm agents", existing) == "Agents_LLM"
    assert match_sub_topic("agents_llm", existing) == "Agents_LLM"
    # « Dock » n'est pas « Docker » : correspondance par mots entiers, pas par sous-chaîne
    assert match_sub_topic("Dock", existing) is None
    assert match_sub_topic("Finetuning", existing) is None


def test_entity_normalization_and_keys():
    assert entity_key("Lance-DB") == entity_key("lancedb")
    assert entity_key("C++") != entity_key("C")
    assert normalize_entity("  `Ollama`  ") == "Ollama"
    assert normalize_entity("python") is None
    assert normalize_entity("x") is None


# ==============================================================================
# Registre des sous-domaines et entités
# ==============================================================================

def test_resolve_sub_topic_reuses_existing(exo_env):
    db = exo_env.db
    assert db.resolve_sub_topic(IA, "Agents LLM") == "Agents_LLM"
    assert db.resolve_sub_topic(IA, "llm agents") == "Agents_LLM"
    assert [r["sub_topic"] for r in db.get_sub_topics(IA)] == ["Agents_LLM"]
    # Un même nom sous un autre pilier est un sous-domaine distinct
    assert db.resolve_sub_topic(DEV, "Agents LLM") == "Agents_LLM"
    assert len(db.get_sub_topics()) == 2
    # Pilier non classé : pas de niveau 2
    assert db.resolve_sub_topic("A_Trier", "Quelque chose") is None
    assert db.resolve_sub_topic(IA, None) is None


def test_sub_topic_cap_attaches_to_nearest_or_fallback(exo_env, monkeypatch):
    monkeypatch.setattr(settings, "SUB_TOPIC_MAX_PER_MACRO", 3)
    db = exo_env.db
    for name in ("Agents LLM", "Fine Tuning", "Embeddings Locaux"):
        db.resolve_sub_topic(IA, name)
    # Plafond atteint : rattachement au plus proche (« Embeddings ») puis « Divers »
    assert db.resolve_sub_topic(IA, "Embeddings Multimodaux") == "Embeddings_Locaux"
    assert db.resolve_sub_topic(IA, "Quantification GGUF") == "Divers"
    names = {r["sub_topic"] for r in db.get_sub_topics(IA)}
    assert names == {"Agents_LLM", "Fine_Tuning", "Embeddings_Locaux", "Divers"}
    # « Divers » ne compte pas dans le plafond et ne bloque pas les autres piliers
    assert db.resolve_sub_topic(DEV, "Packaging Python") == "Packaging_Python"


def test_merged_sub_topic_redirects(exo_env):
    db = exo_env.db
    db.resolve_sub_topic(IA, "Agents LLM")
    with db.get_connection() as conn:
        conn.execute(
            "INSERT INTO sub_topics (macro_topic, sub_topic, status, merged_into, created_at, last_seen) "
            "VALUES (?, 'Agentique', 'merged', 'Agents_LLM', '2026-10-01', '2026-10-01');",
            (IA,),
        )
    assert db.resolve_sub_topic(IA, "agentique") == "Agents_LLM"


def test_register_entities_unifies_aliases(exo_env):
    db = exo_env.db
    assert db.register_entities(["LanceDB", "Ollama", "python"], IA, "Agents_LLM") == ["LanceDB", "Ollama"]
    assert db.register_entities(["lance-db"], IA) == ["LanceDB"]
    with db.get_connection() as conn:
        row = conn.execute("SELECT name, aliases_json, mention_count, sub_topic FROM entities WHERE entity_key = 'lancedb';").fetchone()
    assert row[0] == "LanceDB" and json.loads(row[1]) == ["lance-db"] and row[2] == 2 and row[3] == "Agents_LLM"


def test_prompt_block_lists_sub_topics(exo_env):
    from src.llm.prompts import build_sub_topic_rule

    db = exo_env.db
    assert "aucun sous-domaine" in db.format_sub_topics_for_prompt()
    db.resolve_sub_topic(IA, "Agents LLM")
    db.resolve_sub_topic(IA, "Fine tuning")
    block = build_sub_topic_rule(db.format_sub_topics_for_prompt())
    assert f"- {IA} : Agents_LLM, Fine_Tuning" in block
    assert "`sub_topic`" in block and "`entities`" in block


# ==============================================================================
# Pipelines : les 3 niveaux sont écrits
# ==============================================================================

def test_night_classification_writes_three_levels(exo_env, monkeypatch):
    from src.consolidators.night_consolidator import NightConsolidator, WindowClassification

    db = exo_env.db
    db.insert_raw_activities_batch([
        RawActivityRecord(timestamp_start=datetime(2026, 10, 5, 9), timestamp_end=datetime(2026, 10, 5, 9, 10),
                          duration_sec=600, executable="code.exe", window_title="agent.py - exocortex"),
        RawActivityRecord(timestamp_start=datetime(2026, 10, 5, 9, 10), timestamp_end=datetime(2026, 10, 5, 9, 20),
                          duration_sec=600, executable="code.exe", window_title="agent.py - exocortex"),
    ])
    prompts = []

    def fake_structured(prompt, response_model, **kwargs):
        prompts.append(prompt)
        return WindowClassification(semantic_topic=IA, cognitive_mode="production",
                                    sub_topic="Agents LLM", entities=["Ollama", "lance-db", "code"])

    monkeypatch.setattr(llm_client, "generate_structured", fake_structured)
    unprocessed = db.get_unprocessed_raw_activities()
    assert NightConsolidator(db_manager=db)._classify_activity_batch(unprocessed, True) == 2
    assert len(prompts) == 1 and "`sub_topic`" in prompts[0]
    with db.get_connection() as conn:
        rows = conn.execute("SELECT semantic_topic, sub_topic, entities_json, processed FROM raw_activity;").fetchall()
    assert all(r[0] == IA and r[1] == "Agents_LLM" and r[3] == 1 for r in rows)
    assert json.loads(rows[0][2]) == ["Ollama", "lance-db"]


def test_night_heuristic_fallback_leaves_level_two_empty(exo_env):
    from src.consolidators.night_consolidator import NightConsolidator

    db = exo_env.db
    db.insert_raw_activities_batch([RawActivityRecord(
        timestamp_start=datetime(2026, 10, 5, 9), timestamp_end=datetime(2026, 10, 5, 9, 10),
        duration_sec=600, executable="code.exe", window_title="main.py")])
    NightConsolidator(db_manager=db)._classify_activity_batch(db.get_unprocessed_raw_activities(), False)
    with db.get_connection() as conn:
        sub, ents = conn.execute("SELECT sub_topic, entities_json FROM raw_activity;").fetchone()
    assert sub is None and ents is None


def _session(session_id="sess-1"):
    from src.ingestors.takeout_parsers import ParsedTurn, ReconstructedSession

    t0 = datetime(2026, 10, 2, 14)
    turn = ParsedTurn(timestamp=t0, user_prompt="Comment brancher LanceDB sur Ollama ?", ai_response="Ainsi.")
    return ReconstructedSession(session_id=session_id, timestamp_start=t0, timestamp_end=t0, turns=[turn],
                                turn_count=1, user_char_count=40, summary="LanceDB")


def test_takeout_distillation_writes_frontmatter_and_session(exo_env):
    from src.database.db_manager import ChatSessionRecord
    from src.ingestors.takeout_ingestor import DistilledConceptSchema, save_distilled_concept_note

    db = exo_env.db
    sess = _session()
    db.insert_chat_sessions_batch([ChatSessionRecord(
        session_id=sess.session_id, timestamp_start=sess.timestamp_start, timestamp_end=sess.timestamp_end,
        turn_count=1, user_char_count=40)])
    distilled = DistilledConceptSchema(
        is_worth_indexing=True, concept_title="Pipeline RAG LanceDB", slug="pipeline-rag-lancedb",
        semantic_topic=IA, tags=["rag"], summary_1_line="Brancher LanceDB.", synthesized_markdown_body="### Contexte\nx",
        sub_topic="RAG local", entities=["LanceDB", "Ollama"])
    ok, status = save_distilled_concept_note(sess, distilled, db)
    assert ok and status == "success"
    fm = parse_concept_file(exo_env.concepts_dir / "pipeline-rag-lancedb.md").frontmatter
    assert fm.model_extra["sub_topic"] == "RAG_Local"
    assert fm.model_extra["entities"] == ["LanceDB", "Ollama"]
    with db.get_connection() as conn:
        sub, ents = conn.execute("SELECT sub_topic, entities_json FROM chat_sessions WHERE session_id = 'sess-1';").fetchone()
    assert sub == "RAG_Local" and json.loads(ents) == ["LanceDB", "Ollama"]


def test_frontmatter_omits_empty_taxonomy(exo_env):
    from src.ingestors.takeout_ingestor import DistilledConceptSchema, save_distilled_concept_note

    distilled = DistilledConceptSchema(
        is_worth_indexing=True, concept_title="Note Sans Niveau", slug="note-sans-niveau", semantic_topic=IA,
        summary_1_line="x", synthesized_markdown_body="y")
    save_distilled_concept_note(_session("sess-2"), distilled, exo_env.db)
    text = (exo_env.concepts_dir / "note-sans-niveau.md").read_text(encoding="utf-8")
    assert "sub_topic" not in text and "entities" not in text


def test_distillation_prompt_carries_sub_topics(exo_env):
    from src.ingestors.takeout_ingestor import _build_distillation_prompt

    exo_env.db.resolve_sub_topic(IA, "Agents LLM")
    prompt = _build_distillation_prompt(_session(), "- `IA`", 100, 100, 1000, exo_env.db.format_sub_topics_for_prompt())
    assert "Agents_LLM" in prompt
    assert "`sub_topic`" not in _build_distillation_prompt(_session(), "- `IA`", 100, 100, 1000)


def test_voice_memo_writes_three_levels(exo_env, monkeypatch):
    from src.ingestors.voice_ingestor import VoiceIngestor, VoiceMemoSchema

    ingestor = VoiceIngestor(db_manager=exo_env.db)
    audio = exo_env.tmp_path / "memo.m4a"
    audio.write_bytes(b"audio")
    monkeypatch.setattr(ingestor, "transcribe_audio", lambda p: "Idée : brancher Whisper sur l'injecteur pour dicter les prompts.")
    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_structured", lambda **kw: VoiceMemoSchema(
        concept_title="Dictée des prompts", semantic_topic=IA, tags=["voix"], summary_1_line="Dicter.",
        synthesized_markdown_body="### Idée\nx", sub_topic="Interfaces vocales", entities=["Whisper"]))
    note = ingestor.process_file(audio)
    extra = parse_concept_file(note).frontmatter.model_extra
    assert extra["sub_topic"] == "Interfaces_Vocales" and extra["entities"] == ["Whisper"]


def test_burst_clusters_get_sub_topic(exo_env, monkeypatch):
    from src.database.db_manager import HistoricalFootprintRecord
    from src.ingestors.takeout_ingestor import BurstBatchClassification, BurstTopicItem, classify_burst_clusters

    db = exo_env.db
    db.insert_historical_footprints_batch([
        HistoricalFootprintRecord(timestamp=datetime(2026, 10, 1, 20, i), source="google_search",
                                  channel_or_domain="google.com", title_or_query=f"ollama quantization {i}", cluster_id="c1")
        for i in range(5)
    ])
    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_structured", lambda **kw: BurstBatchClassification(clusters=[
        BurstTopicItem(cluster_id="c1", semantic_topic=IA, sub_topic="Quantification", entities=["Ollama"])]))
    assert classify_burst_clusters(db, min_events=5) == 1
    with db.get_connection() as conn:
        rows = conn.execute("SELECT semantic_topic, sub_topic, entities_json FROM historical_footprints;").fetchall()
    assert {r[0] for r in rows} == {IA} and {r[1] for r in rows} == {"Quantification"}
    assert json.loads(rows[0][2]) == ["Ollama"]


def test_legacy_three_tuple_updates_still_accepted(exo_env):
    db = exo_env.db
    db.insert_raw_activities_batch([RawActivityRecord(
        timestamp_start=datetime(2026, 10, 5, 9), timestamp_end=datetime(2026, 10, 5, 9, 10),
        duration_sec=600, executable="code.exe", window_title="x")])
    rid = db.get_unprocessed_raw_activities()[0]["id"]
    assert db.mark_raw_activities_processed([(rid, IA, "production")]) == 1
    assert db.get_unprocessed_raw_activities() == []
