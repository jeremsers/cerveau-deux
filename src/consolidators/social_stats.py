"""
Passe 1 des logs sociaux (v0.8.1) : statistiques et rythmes, 100 % CPU.

`refresh_social_stats` recalcule par incrément, à partir de `social_raw_messages` :
- `social_hourly_stats` : messages envoyés et reçus par jour, heure et source ;
- `social_conversation_stats` : volumes, caractères, initiations et délais de réponse par conversation.
Seuls les jours et conversations touchés par les messages importés depuis le dernier calcul sont
rejoués. Appelée après `--ingest-social` et chaque nuit.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from statistics import median
from typing import Any, Dict, List, Optional

from src.config import settings
from src.database.db_manager import DBManager

logger = logging.getLogger("Exocortex.SocialStats")

# Un message après au moins 6 h de silence ouvre une nouvelle conversation (« initiation »)
INITIATION_GAP_MIN = 360
# Un changement d'auteur dans les 6 h compte comme une réponse (délai mesuré)
REPLY_WINDOW_MIN = 360


def _ts(value: Any) -> datetime:
    return value if isinstance(value, datetime) else datetime.strptime(str(value)[:19], "%Y-%m-%d %H:%M:%S")


def compute_conversation_stats(messages: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Statistiques d'une conversation à partir de ses messages triés par date."""
    msgs = sorted(messages, key=lambda m: (_ts(m["timestamp"]), m.get("id") or 0))
    first = msgs[0]
    out: Dict[str, Any] = {
        "source": first["source"], "conversation_id": first["conversation_id"],
        "conversation_name": first.get("conversation_name"), "conversation_type": first.get("conversation_type"),
        "messages_mine": 0, "messages_theirs": 0, "chars_mine": 0, "chars_theirs": 0,
        "initiations_mine": 0, "initiations_theirs": 0, "avg_reply_min_mine": None, "avg_reply_min_theirs": None,
        "first_ts": str(first["timestamp"])[:19], "last_ts": str(msgs[-1]["timestamp"])[:19],
        "active_days": len({str(m["timestamp"])[:10] for m in msgs}),
    }
    replies: Dict[bool, List[float]] = {True: [], False: []}
    prev = None
    for m in msgs:
        mine = bool(m["is_me"])
        key = "mine" if mine else "theirs"
        out[f"messages_{key}"] += 1
        out[f"chars_{key}"] += int(m.get("char_count") or len(m.get("content") or ""))
        if prev is None:
            out[f"initiations_{key}"] += 1
        else:
            gap = (_ts(m["timestamp"]) - _ts(prev["timestamp"])).total_seconds() / 60
            if gap >= INITIATION_GAP_MIN:
                out[f"initiations_{key}"] += 1
            elif bool(prev["is_me"]) != mine and gap <= REPLY_WINDOW_MIN:
                replies[mine].append(gap)
        prev = m
    for mine, delays in replies.items():
        if delays:
            out["avg_reply_min_mine" if mine else "avg_reply_min_theirs"] = round(median(delays), 1)
    return out


def _state_path():
    return settings.SYSTEM_BUFFER_DIR / "social_stats_state.json"


def refresh_social_stats(db: DBManager, full: bool = False) -> Dict[str, int]:
    """Recalcule les agrégats touchés par les nouveaux messages (ou tout si `full`)."""
    last = None
    if not full:
        try:
            last = json.loads(_state_path().read_text(encoding="utf-8")).get("last_message_id")
        except (FileNotFoundError, ValueError, AttributeError):
            last = None
    days, conversations = db.get_social_changes_since(last)
    if full:
        days = sorted(set(days) | {r["day"] for r in db.get_social_hourly_stats()})
    db.replace_social_hourly_stats(days)
    for source, conv_id in conversations:
        messages = db.get_social_messages(source=source, conversation_id=conv_id)
        if messages:
            db.upsert_social_conversation_stats(compute_conversation_stats(messages))
    latest = db.get_social_max_id()
    if latest:
        _state_path().parent.mkdir(parents=True, exist_ok=True)
        _state_path().write_text(json.dumps({"last_message_id": latest}), encoding="utf-8")
    if days or conversations:
        logger.info("Statistiques sociales : %d jour(s) et %d conversation(s) recalculés.", len(days), len(conversations))
    return {"days": len(days), "conversations": len(conversations)}
