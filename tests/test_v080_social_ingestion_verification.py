"""
Suite de vérification v0.8.0 — Ingestion brute des logs sociaux : paquet officiel Discord (formats
JSON et CSV), export Messenger (HTML récent et ancien, JSON avec l'encodage latin-1 de Facebook),
identité, exclusions, secrets, dédoublonnage et confinement hors du coffre et de Drive.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

import pytest

from src.config import settings
from src.ingestors.social_ingestor import ingest_social
from src.ingestors.social_parsers import (
    fold_name,
    parse_discord_package,
    parse_messenger_html,
    parse_messenger_json,
    parse_social_date,
)

_ROOT = Path(__file__).resolve().parent.parent


def _discord_package(root: Path) -> Path:
    messages = root / "package" / "messages"
    messages.mkdir(parents=True)
    (messages / "index.json").write_text(json.dumps({
        "111": "Direct Message with alice#0", "222": "général in Serveur Rust", "333": None,
    }), encoding="utf-8")
    dm = messages / "c111"
    dm.mkdir()
    (dm / "channel.json").write_text(json.dumps({"id": "111", "type": "DM", "recipients": ["1", "2"]}), encoding="utf-8")
    (dm / "messages.json").write_text(json.dumps([
        {"ID": 9001, "Timestamp": "2026-10-20 19:30:00", "Contents": "On se fait une session Rust ce soir ?", "Attachments": ""},
        {"ID": 9002, "Timestamp": "2026-10-20 19:31:10", "Contents": "", "Attachments": "https://cdn.discordapp.com/x.png"},
        {"ID": 9003, "Timestamp": "2026-10-20 19:32:00", "Contents": "mon mot de passe : Hunter2!!", "Attachments": ""},
    ]), encoding="utf-8")
    guild = messages / "222"
    guild.mkdir()
    (guild / "channel.json").write_text(json.dumps({"id": "222", "type": 0, "name": "général", "guild": {"id": "9", "name": "Serveur Rust"}}), encoding="utf-8")
    (guild / "messages.csv").write_text(
        "ID,Timestamp,Contents,Attachments\n"
        "8001,2021-05-01 12:34:56.123000+00:00,\"Le borrow checker, c'est une philosophie.\",\n"
        "8002,2021-05-01 12:40:00.000000+00:00,\"Multi\nligne\",\n",
        encoding="utf-8",
    )
    return messages


MESSENGER_NEW = """<!doctype html><html><head><meta charset="utf-8"><title>Alice Martin</title></head><body>
<div role="main">
 <div class="pam _3-95 _2ph- _a6-g uiBoxWhite noborder">
   <div class="_3-95 _2pim _a6-h _a6-i">Alice Martin</div>
   <div class="_3-95 _a6-p"><div><div></div><div>Tu as vu le talk sur les CRDT ?</div><div></div></div></div>
   <div class="_3-94 _a6-o">24 oct. 2026, 21:03</div>
 </div>
 <div class="pam _3-95 _2ph- _a6-g uiBoxWhite noborder">
   <div class="_3-95 _2pim _a6-h _a6-i">Jérémy Sersoub</div>
   <div class="_3-95 _a6-p"><div>Oui&nbsp;! L'idée de fusion sans coordination m'obsède depuis.<br>Je teste Automerge demain.</div></div>
   <div class="_3-94 _a6-o">24 octobre 2026 à 21:05:12</div>
 </div>
 <div class="pam _3-95 _2ph- _a6-g uiBoxWhite noborder">
   <div class="_3-95 _2pim _a6-h _a6-i">Alice Martin</div>
   <div class="_3-95 _a6-p"><div></div></div>
   <div class="_3-94 _a6-o">24 oct. 2026, 21:06</div>
 </div>
</div></body></html>"""

MESSENGER_OLD = """<html><head><title>Projet Homelab</title></head><body>
<div class="pam _3-95 _2pi0 _2lej uiBoxWhite noborder"><div class="_3-96 _2pio _2lek _2lel">Bob</div>
<div class="_3-96 _2let"><div><div></div><div>Proxmox ou Unraid ?</div></div></div><div class="_3-94 _2lem">déc. 3, 2025 10:15:04 am</div></div>
<div class="pam _3-95 _2pi0 _2lej uiBoxWhite noborder"><div class="_3-96 _2pio _2lek _2lel">Carole</div>
<div class="_3-96 _2let"><div>Proxmox, sans hésiter.</div></div><div class="_3-94 _2lem">déc. 3, 2025 10:16:00 am</div></div>
<div class="pam _3-95 _2pi0 _2lej uiBoxWhite noborder"><div class="_3-96 _2pio _2lek _2lel">Jeremy Sersoub</div>
<div class="_3-96 _2let"><div>Je pars sur Proxmox &amp; ZFS.</div></div><div class="_3-94 _2lem">déc. 3, 2025 10:20:00 am</div></div>
</body></html>"""


def _mojibake(text: str) -> str:
    return text.encode("utf-8").decode("latin-1")


def _messenger_export(root: Path) -> Path:
    inbox = root / "facebook-export" / "your_activity_across_facebook" / "messages" / "inbox"
    (inbox / "alicemartin_123").mkdir(parents=True)
    (inbox / "alicemartin_123" / "message_1.html").write_text(MESSENGER_NEW, encoding="utf-8")
    (inbox / "projethomelab_456").mkdir()
    (inbox / "projethomelab_456" / "message_1.html").write_text(MESSENGER_OLD, encoding="utf-8")
    (inbox / "davidjson_789").mkdir()
    (inbox / "davidjson_789" / "message_1.json").write_text(json.dumps({
        "participants": [{"name": _mojibake("Jérémy Sersoub")}, {"name": "David"}],
        "title": "David",
        "messages": [
            {"sender_name": _mojibake("Jérémy Sersoub"), "timestamp_ms": 1729796400000, "content": _mojibake("Café demain à 9 h ?")},
            {"sender_name": "David", "timestamp_ms": 1729796460000, "content": "Ok"},
            {"sender_name": "David", "timestamp_ms": 1729796470000, "photos": [{"uri": "x.jpg"}]},
        ],
    }), encoding="utf-8")
    return inbox


# ==============================================================================
# Parseurs
# ==============================================================================

@pytest.mark.parametrize("raw,expected", [
    ("24 oct. 2026, 21:03", datetime(2026, 10, 24, 21, 3)),
    ("24 octobre 2026 à 21:05:12", datetime(2026, 10, 24, 21, 5, 12)),
    ("déc. 3, 2025 10:15:04 am", datetime(2025, 12, 3, 10, 15, 4)),
    ("2026-10-20 19:30:00", datetime(2026, 10, 20, 19, 30)),
])
def test_parse_social_date(raw, expected):
    assert parse_social_date(raw) == expected


def test_parse_social_date_converts_utc_offsets():
    dt = parse_social_date("2021-05-01 12:34:56.123000+00:00")
    assert dt is not None and dt.tzinfo is None and dt != datetime(2021, 5, 1, 12, 34, 56, 123000)  # heure locale (Europe/Paris)


def test_discord_package_json_and_csv(tmp_path):
    messages = _discord_package(tmp_path)
    parsed = list(parse_discord_package(messages))
    assert {m.message_id for m in parsed} == {"discord:9001", "discord:9003", "discord:8001", "discord:8002"}  # pièce jointe seule ignorée
    assert all(m.is_me and m.author == "me" and m.source == "discord" for m in parsed)
    dm = next(m for m in parsed if m.message_id == "discord:9001")
    assert dm.conversation_type == "dm" and dm.conversation_name == "Direct Message with alice#0"
    guild = next(m for m in parsed if m.message_id == "discord:8002")
    assert guild.conversation_type == "server" and guild.conversation_name == "général in Serveur Rust"
    assert guild.content == "Multi\nligne"


def test_messenger_html_new_and_old_formats(tmp_path):
    inbox = _messenger_export(tmp_path)
    new = list(parse_messenger_html(inbox / "alicemartin_123" / "message_1.html", ["Jérémy Sersoub"]))
    assert [m.author for m in new] == ["Alice Martin", "Jérémy Sersoub"]  # message vide ignoré
    assert [m.is_me for m in new] == [False, True]
    assert new[1].content == "Oui ! L'idée de fusion sans coordination m'obsède depuis.\nJe teste Automerge demain."
    assert new[1].timestamp == datetime(2026, 10, 24, 21, 5, 12)
    assert new[0].conversation_type == "dm" and new[0].conversation_name == "Alice Martin"
    old = list(parse_messenger_html(inbox / "projethomelab_456" / "message_1.html", ["jeremy sersoub"]))
    assert [m.content for m in old] == ["Proxmox ou Unraid ?", "Proxmox, sans hésiter.", "Je pars sur Proxmox & ZFS."]
    assert old[2].is_me and old[0].conversation_type == "group"  # accents ignorés pour l'identité
    # Identifiants stables d'un import à l'autre
    assert [m.message_id for m in old] == [m.message_id for m in parse_messenger_html(inbox / "projethomelab_456" / "message_1.html", [])]


def test_messenger_json_fixes_facebook_encoding(tmp_path):
    inbox = _messenger_export(tmp_path)
    msgs = list(parse_messenger_json(inbox / "davidjson_789" / "message_1.json", ["Jérémy Sersoub"]))
    assert [m.content for m in msgs] == ["Café demain à 9 h ?", "Ok"]
    assert msgs[0].author == "Jérémy Sersoub" and msgs[0].is_me and not msgs[1].is_me


def test_fold_name():
    assert fold_name("  Jérémy   SERSOUB ") == "jeremy sersoub"


# ==============================================================================
# Ingestion
# ==============================================================================

def test_ingest_social_end_to_end(exo_env):
    root = settings.SOCIAL_RAW_DIR
    _discord_package(root)
    _messenger_export(root)
    stats = ingest_social(exo_env.db, my_names=["Jérémy Sersoub"], excluded_conversations=[])
    assert stats["discord"] == 3 and stats["secrets_dropped"] == 1
    assert stats["messenger"] == 7 and stats["new"] == 10
    assert stats["mine"] == 3 + 3  # Discord : tous ; Messenger : 1 HTML récent, 1 ancien, 1 JSON
    # Réimport : rien de neuf
    assert ingest_social(exo_env.db, my_names=["Jérémy Sersoub"], excluded_conversations=[])["new"] == 0
    rows = exo_env.db.get_social_messages(source="discord")
    assert all(r["is_me"] == 1 for r in rows) and "Hunter2" not in json.dumps(rows)


def test_excluded_conversations_skipped_and_removed(exo_env):
    root = settings.SOCIAL_RAW_DIR
    _messenger_export(root)
    ingest_social(exo_env.db, my_names=["Jérémy Sersoub"], excluded_conversations=[])
    assert any(c["conversation_name"] == "Projet Homelab" for c in exo_env.db.get_social_conversations())
    stats = ingest_social(exo_env.db, my_names=["Jérémy Sersoub"], excluded_conversations=["projet homelab", "davidjson_789"])
    assert stats["excluded"] == 3 + 2 and stats["removed_conversations"] == 2
    names = {c["conversation_name"] for c in exo_env.db.get_social_conversations()}
    assert names == {"Alice Martin"}


def test_ingest_warns_without_identity_and_missing_dir(exo_env, caplog):
    _messenger_export(settings.SOCIAL_RAW_DIR)
    with caplog.at_level("WARNING"):
        stats = ingest_social(exo_env.db, my_names=[], excluded_conversations=[])
    assert stats["mine"] == 0 and "SOCIAL_MY_NAMES est vide" in caplog.text
    assert ingest_social(exo_env.db, root=exo_env.tmp_path / "absent")["new"] == 0


def test_migration_v9_and_confinement(exo_env):
    with sqlite3.connect(settings.DB_PATH) as conn:
        assert conn.execute("PRAGMA user_version;").fetchone()[0] >= 9
        assert "social_raw_messages" in {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';")}
    gitignore = (_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "social_raw/*" in gitignore
    assert settings.SOCIAL_RAW_DIR.resolve() != (_ROOT / "social_raw").resolve()  # tests isolés du vrai dossier
    drive_src = (_ROOT / "src" / "consolidators" / "drive_compiler.py").read_text(encoding="utf-8")
    assert "social_raw_messages" not in drive_src


def test_cli_registered():
    src = (_ROOT / "run_exocortex.py").read_text(encoding="utf-8")
    assert '"--ingest-social"' in src and "run_ingest_social(args.path)" in src
