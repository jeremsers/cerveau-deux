"""
Suite de vérification v0.8.2 — Passe 2 des logs sociaux : unités de pensée (filtre anti-bruit),
tagging à trois niveaux, croyances datées et révisées, profil de style (mesures, Gold Examples),
lexique personnel, Axiomes.md et injection filtrée dans 00_CORE.
"""

from __future__ import annotations

import json
import sqlite3
import unittest.mock as mock
from datetime import date, datetime, timedelta

import pytest

from src.config import settings
from src.consolidators import social_semantics as ss
from src.database.db_manager import ChatMessageRecord, ChatSessionRecord
from src.llm.ollama_client import llm_client

IA = "IA_et_LLM_Local"
SANTE = "Sante_et_Pharmacologie"
LONG_A = ("Je pense vraiment que le typage statique fait gagner plus de temps qu'il n'en coûte, du coup je pars sur "
          "TypeScript pour le front et sur Rust pour le moteur, parce que les erreurs attrapées à la compilation "
          "ne reviennent jamais en production.")
LONG_B = ("En fait le RAG local avec LanceDB tient la route, mais il faut découper les fiches finement, du coup je "
          "vais revoir le chunking et mesurer le rappel sur un jeu de questions réelles avant de toucher au modèle.")


def _msg(i, ts, is_me, content, conv="alice", source="messenger", name="Alice"):
    return {"source": source, "message_id": f"{source}:{conv}:{i}", "timestamp": ts, "author": "moi" if is_me else name,
            "is_me": is_me, "content": content, "conversation_id": conv, "conversation_name": name, "conversation_type": "dm"}


# ==============================================================================
# Unités de pensée
# ==============================================================================

def test_units_merge_bursts_and_filter_noise():
    t = datetime(2026, 10, 20, 21)
    msgs = [
        _msg(1, t, True, LONG_A[:120]), _msg(2, t + timedelta(minutes=2), True, LONG_A[120:]),   # salve fusionnée
        _msg(3, t + timedelta(minutes=3), False, "Ah oui ?"),                                       # interruption
        _msg(4, t + timedelta(minutes=4), True, "https://example.org/un-lien-tres-long-" + "x" * 200),  # lien seul
        _msg(5, t + timedelta(minutes=30), True, "ok j'arrive dans 10 minutes, bouchon sur la route, je me gare au parking "
                                                 "de la gare et j'arrive, rdv devant la porte, merci ok ok à toute heure train bus"),
        _msg(6, t + timedelta(minutes=60), True, "Trop court."),
        _msg(7, t + timedelta(minutes=90), False, LONG_B),                                           # pas de vous
        _msg(8, t + timedelta(minutes=95), True, LONG_B),
    ]
    units = ss.build_units(msgs)
    assert [u["message_count"] for u in units] == [2, 1]
    assert units[0]["content"] == f"{LONG_A[:120]}\n{LONG_A[120:]}" and units[1]["content"] == LONG_B
    assert units[0]["unit_id"] != units[1]["unit_id"]
    assert ss.build_units(msgs)[0]["unit_id"] == units[0]["unit_id"]  # identifiant stable


def test_is_logistics():
    assert ss.is_logistics("ok j'arrive, bouchon, je me gare au parking de la gare")
    assert not ss.is_logistics(LONG_B)


def test_refresh_units_incremental_and_retag_on_change(exo_env):
    db = exo_env.db
    t = datetime(2026, 10, 20, 21)
    db.insert_social_messages_batch([_msg(1, t, True, LONG_A)])
    assert ss.refresh_units(db) == 1 and ss.refresh_units(db) == 0
    unit = db.get_social_units()[0]
    db.set_social_unit_tags(unit["unit_id"], IA, "Typage", [])
    # Un import ultérieur complète la salve : l'unité change et doit être reclassée
    db.insert_social_messages_batch([_msg(2, t + timedelta(minutes=1), True, "Et je garde Python pour les scripts.")])
    assert ss.refresh_units(db) == 1
    unit = db.get_social_units()[0]
    assert unit["tagged"] == 0 and unit["message_count"] == 2


# ==============================================================================
# Tagging et croyances (LLM simulé)
# ==============================================================================

def _fake_llm(responses):
    def fake(prompt, response_model, **kw):
        handler = responses[response_model.__name__]
        return handler(prompt) if callable(handler) else handler
    return fake


def test_tag_units_three_levels(exo_env, monkeypatch):
    db = exo_env.db
    t = datetime(2026, 10, 20, 21)
    db.insert_social_messages_batch([_msg(1, t, True, LONG_A), _msg(2, t + timedelta(hours=1), True, LONG_B)])
    ss.refresh_units(db)
    batch = ss.SocialTagBatch(items=[ss.SocialTagItem(item_id="0", semantic_topic="Dev_et_Architecture_Tech", sub_topic="Typage", entities=["Rust"]),
                                     ss.SocialTagItem(item_id="1", semantic_topic=IA, sub_topic="RAG local", entities=["LanceDB"])])
    monkeypatch.setattr(llm_client, "generate_structured", _fake_llm({"SocialTagBatch": batch}))
    assert ss.tag_units(db) == 2
    units = {u["content"][:10]: u for u in db.get_social_units()}
    assert units[LONG_B[:10]]["sub_topic"] == "RAG_Local" and json.loads(units[LONG_B[:10]]["entities_json"]) == ["LanceDB"]
    assert db.get_sub_topics_by_conversation() == {"messenger:alice": ["RAG_Local", "Typage"]} or \
        set(db.get_sub_topics_by_conversation()["messenger:alice"]) == {"RAG_Local", "Typage"}


def _unit(db, uid, ts, content, topic=IA):
    db.upsert_social_units([{"unit_id": uid, "source": "messenger", "conversation_id": "alice", "conversation_name": "Alice",
                             "start_ts": ts, "end_ts": ts, "message_count": 1, "content": content}])
    db.set_social_unit_tags(uid, topic, "Typage", [])


def test_beliefs_evidence_and_revision(exo_env):
    db = exo_env.db
    _unit(db, "u1", "2025-03-01 10:00:00", LONG_A)
    _unit(db, "u2", "2025-09-01 10:00:00", LONG_A + " Encore.")
    _unit(db, "u3", "2026-10-01 10:00:00", "Finalement le typage statique coûte plus de temps qu'il n'en fait gagner sur un prototype.")
    units = {u["unit_id"]: u for u in db.get_social_units()}
    statement = "Le typage statique fait gagner plus de temps qu'il n'en coûte"
    assert ss.record_belief(db, statement, "pour", units["u1"]) == "new"
    assert ss.record_belief(db, "Le typage statique fait gagner plus de temps qu'il n'en coûte vraiment", "pour", units["u2"]) == "evidence"
    assert ss.record_belief(db, statement, "contre", units["u3"]) == "revised"
    active = db.get_beliefs()
    assert len(active) == 1 and active[0]["stance"] == "contre" and str(active[0]["first_seen"]).startswith("2026-10-01")
    old = db.get_beliefs(status="revised")[0]
    assert len(old["evidence"]) == 2 and old["revised_by"] == active[0]["id"]
    ss.write_axioms(db)
    text = settings.AXIOMS_PATH.read_text(encoding="utf-8")
    assert f"## {IA}" in text and "— contre · Typage · depuis le 2026-10-01" in text
    assert "Révise : « Le typage statique fait gagner plus de temps qu'il n'en coûte » (pour, du 2025-03-01 au 2025-09-01)" in text


def test_extract_beliefs_batches_and_marks_scanned(exo_env, monkeypatch):
    db = exo_env.db
    _unit(db, "u1", "2026-10-01 10:00:00", LONG_A)
    _unit(db, "u2", "2026-10-02 10:00:00", LONG_B)
    res = ss.BeliefBatch(items=[ss.BeliefItem(item_id="0", statement="Le typage statique fait gagner du temps", stance="pour"),
                                ss.BeliefItem(item_id="9", statement="hors lot", stance="pour"),
                                ss.BeliefItem(item_id="1", statement="court", stance="pour")])
    monkeypatch.setattr(llm_client, "generate_structured", _fake_llm({"BeliefBatch": res}))
    assert ss.extract_beliefs(db) == {"new": 1, "evidence": 0, "revised": 0}
    assert db.get_social_units(beliefs_scanned=False) == []


# ==============================================================================
# Style et lexique
# ==============================================================================

def test_style_metrics():
    m = ss.compute_style_metrics([LONG_A, LONG_B, "Grave, c'est ouf ! Tu crois ? 😄"])
    assert m["texts"] == 3 and m["avg_sentence_words"] > 10
    assert "du coup" in m["connectors_per_1000"] and "parce que" in m["connectors_per_1000"]
    assert m["jargon_per_1000"] > 0 and m["slang_per_1000"] > 0 and m["jargon_slang_ratio"] is not None
    assert m["question_pct"] == pytest.approx(33.3, 0.1) and m["emoji_per_1000_chars"] > 0


def test_gold_examples_diversity_and_period_spread():
    units = []
    for q, month in enumerate(["01", "04", "07", "10"]):
        for i in range(30):
            units.append({"unit_id": f"{q}-{i}", "start_ts": f"2025-{month}-0{1 + i % 9} 10:00:00", "sub_topic": f"S{i % 3}",
                          "content": f"Variante {q} {i} " + " ".join(f"mot{q}{i}{k}" for k in range(40 + i))})
    gold = ss.select_gold_examples(units, n=20)
    assert len(gold) == 15  # 3 sous-domaines × 5 au plus
    quarters = {ss._quarter(g["start_ts"]) for g in gold}
    assert len(quarters) >= 3
    assert [g["start_ts"] for g in gold] == sorted(g["start_ts"] for g in gold)


def test_lexicon_candidates():
    texts = []
    suites = ["du module", "du front", "des tests", "du back", "de la base", "du build"]
    for d in range(6):
        texts.append((f"2026-10-0{d + 1}", f"Bon, au final c'est la même. On verra au final. Le vrai sujet c'est la dette technique {suites[d]}."))
    texts.append(("2026-10-09", "au final"))
    lex = ss.extract_lexicon_candidates(texts)
    expressions = {e["expression"]: e for e in lex}
    assert "au final" in expressions and expressions["au final"]["count"] == 13
    assert "dette technique" in expressions and expressions["dette technique"]["days"] == 6
    assert all(e["expression"].split()[-1] not in ss.STOPWORDS for e in lex)
    assert "bon au final" not in expressions  # incluse : « au final » est bien plus fréquente seule
    assert len(set(expressions["au final"]["examples"])) == len(expressions["au final"]["examples"])


def test_write_style_and_lexicon_with_and_without_llm(exo_env, monkeypatch):
    db = exo_env.db
    for i in range(8):
        _unit(db, f"u{i}", f"2026-0{1 + i % 8}-15 10:00:00", (LONG_A if i % 2 else LONG_B) + f" Variante {i}, au final.")
    db.insert_chat_sessions_batch([ChatSessionRecord(session_id="s", timestamp_start=datetime(2026, 1, 1), timestamp_end=datetime(2026, 1, 1), turn_count=1, user_char_count=1)])
    db.insert_chat_messages_batch([ChatMessageRecord(session_id="s", turn_index=i, timestamp=datetime(2026, 1, 1 + i), user_prompt="Au final, fais le chunking.", ai_response="", user_char_count=10) for i in range(5)])
    assert ss.write_style_and_lexicon(db, use_llm=False) == {"style": 1, "lexicon": len(ss.extract_lexicon_candidates(
        [(u["start_ts"], u["content"]) for u in db.get_social_units()] + [(str(p["timestamp"]), p["user_prompt"]) for p in db.get_user_prompt_texts()]))}
    profile = settings.STYLE_PROFILE_PATH.read_text(encoding="utf-8")
    assert "## Mesures" in profile and "Synthèse non générée" in profile and "## Gold Examples" in profile
    monkeypatch.setattr(llm_client, "generate_structured", _fake_llm({
        "StyleSynthesis": ss.StyleSynthesis(markdown="### Registre\nDirect, technique."),
        "LexiconBatch": lambda prompt: ss.LexiconBatch(items=[ss.LexiconItem(item_id="0", keep=True, definition="Marqueur de conclusion.")]),
    }))
    ss.write_style_and_lexicon(db, use_llm=True)
    assert "Direct, technique." in settings.STYLE_PROFILE_PATH.read_text(encoding="utf-8")
    assert "Marqueur de conclusion." in settings.PERSONAL_LEXICON_PATH.read_text(encoding="utf-8")


# ==============================================================================
# Orchestration, Drive, confidentialité
# ==============================================================================

def test_semantic_pass_cpu_mode_builds_units_only(exo_env):
    db = exo_env.db
    db.insert_social_messages_batch([_msg(1, datetime(2026, 10, 20, 21), True, LONG_A)])
    stats = ss.run_social_semantic_pass(db, use_llm=False, today=date(2026, 10, 25))
    assert stats["units_changed"] == 1 and stats["tagged"] == 0
    assert stats["style"] == {"style": 1, "lexicon": 0}
    # Sans LLM, la date de génération n'est pas retenue : la synthèse sera faite au prochain passage avec modèle
    assert "style_generated" not in ss._load_state()


def test_semantic_pass_weekly_style(exo_env, monkeypatch):
    db = exo_env.db
    db.insert_social_messages_batch([_msg(1, datetime(2026, 10, 20, 21), True, LONG_A)])
    monkeypatch.setattr(llm_client, "is_alive", mock.MagicMock(return_value=True))
    monkeypatch.setattr(llm_client, "generate_structured", _fake_llm({
        "SocialTagBatch": ss.SocialTagBatch(items=[ss.SocialTagItem(item_id="0", semantic_topic=IA, sub_topic="Typage")]),
        "BeliefBatch": ss.BeliefBatch(items=[]),
        "StyleSynthesis": ss.StyleSynthesis(markdown="### Registre\nDirect."),
        "LexiconBatch": ss.LexiconBatch(items=[]),
    }))
    first = ss.run_social_semantic_pass(db, today=date(2026, 10, 25))
    assert first["tagged"] == 1 and first["style"] is not None
    assert ss.run_social_semantic_pass(db, today=date(2026, 10, 28))["style"] is None
    assert ss.run_social_semantic_pass(db, today=date(2026, 11, 1))["style"] is not None


def test_core_sections_filter_excluded_topics_and_names(exo_env, monkeypatch):
    from src.consolidators.drive_compiler import DriveCompiler

    db = exo_env.db
    _unit(db, "u1", "2026-03-01 10:00:00", LONG_A, topic=IA)
    _unit(db, "u2", "2026-04-01 10:00:00", "Mon traitement contre l'insomnie me rend moins concentré l'après-midi, je vais en parler au médecin " * 2, topic=SANTE)
    units = {u["unit_id"]: u for u in db.get_social_units()}
    ss.record_belief(db, "Le typage statique fait gagner du temps", "pour", units["u1"])
    ss.record_belief(db, "La mélatonine aide mon sommeil", "pour", units["u2"])
    ss.write_style_and_lexicon(db, use_llm=False)
    core = DriveCompiler(db).compile_00_core_identity().read_text(encoding="utf-8")
    assert "# VOTRE VOIX : STYLE, LEXIQUE & AXIOMES" in core
    assert "Le typage statique fait gagner du temps" in core
    assert "mélatonine" not in core and "insomnie" not in core  # catégorie exclue
    assert "Alice" not in core  # noms des interlocuteurs jamais exportés
    assert "\n## Profil de style" in core
    monkeypatch.setattr(settings, "DRIVE_INCLUDE_STYLE_PROFILE", False)
    assert "VOTRE VOIX" not in DriveCompiler(db).compile_00_core_identity().read_text(encoding="utf-8")


def test_migration_v11_and_social_view_topics(exo_env):
    with sqlite3.connect(settings.DB_PATH) as conn:
        assert conn.execute("PRAGMA user_version;").fetchone()[0] >= 11
        assert {"social_units", "beliefs"} <= {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';")}
    from pathlib import Path

    app_js = (Path(__file__).resolve().parent.parent / "src" / "web_gui" / "app.js").read_text(encoding="utf-8")
    assert "(c.top_sub_topics || []).map((s) => esc(s))" in app_js


def test_excluding_conversation_removes_units(exo_env):
    db = exo_env.db
    db.insert_social_messages_batch([_msg(1, datetime(2026, 10, 20, 21), True, LONG_A)])
    ss.refresh_units(db)
    db.delete_social_conversation("messenger", "alice")
    assert db.get_social_units() == []
