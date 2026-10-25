"""
Parseurs des exports de messageries (v0.8.0), en bibliothèque standard uniquement.

- **Discord, paquet de données officiel** (Paramètres → Confidentialité → Demander mes données) :
  `messages/index.json` (identifiant de salon → nom) et un dossier par salon (`c<id>/` ou `<id>/`)
  contenant `channel.json` et `messages.json` (paquets récents) ou `messages.csv` (anciens).
  Le paquet ne contient **que vos propres messages** : ils sont tous marqués `is_me`.
- **Messenger, export Facebook** (« Télécharger vos informations ») : `messages/inbox/<fil>/message_N.html`
  (format HTML, classes `_a6-*` récentes ou `_2l*` anciennes) ou `message_N.json` (format JSON, dont
  l'encodage latin-1 erroné est corrigé). Les deux côtés de la conversation sont présents : vos
  messages sont reconnus par SOCIAL_MY_NAMES.
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional

from src.ingestors.takeout_parsers import parse_date_flexible, to_local_naive

logger = logging.getLogger("Exocortex.SocialParsers")

CONVERSATION_DM = "dm"
CONVERSATION_GROUP = "group"
CONVERSATION_SERVER = "server"

_FRENCH_FULL_MONTHS = {
    "janvier": "Jan", "février": "Feb", "fevrier": "Feb", "mars": "Mar", "avril": "Apr", "mai": "May", "juin": "Jun",
    "juillet": "Jul", "août": "Aug", "aout": "Aug", "septembre": "Sep", "octobre": "Oct", "novembre": "Nov",
    "décembre": "Dec", "decembre": "Dec",
}


@dataclass
class SocialMessage:
    source: str
    message_id: str
    timestamp: datetime
    author: str
    is_me: bool
    content: str
    conversation_id: str
    conversation_name: str
    conversation_type: str

    def as_record(self) -> Dict[str, object]:
        return dict(self.__dict__)


def fold_name(name: str) -> str:
    """Nom comparable : minuscules, sans accents ni espaces superflus."""
    norm = unicodedata.normalize("NFKD", name or "")
    return re.sub(r"\s+", " ", "".join(c for c in norm if not unicodedata.combining(c))).strip().lower()


def parse_social_date(raw: str) -> Optional[datetime]:
    """Dates des exports (« 24 oct. 2026, 21:03 », « 24 octobre 2026 à 21:03:12 », ISO…) en heure locale naïve."""
    if not raw:
        return None
    s = raw.strip()
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return to_local_naive(dt)
    except ValueError:
        pass
    s = re.sub(r"\s+à\s+", " ", s)
    for fr, en in _FRENCH_FULL_MONTHS.items():
        s = re.sub(rf"\b{fr}\b", en, s, flags=re.IGNORECASE)
    if re.search(r"\b\d{1,2}:\d{2}$", s) and not re.search(r"\d{1,2}:\d{2}:\d{2}", s):
        s += ":00"
    return parse_date_flexible(s)


def clean_text(text: str) -> str:
    """Texte de message normalisé : fins de ligne Unix, espaces insécables (fréquents en français) en espaces."""
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ").replace("\u202f", " ")
    return re.sub(r"[ \t]+\n", "\n", text).strip()


def _stable_id(source: str, *parts: str) -> str:
    return f"{source}:" + hashlib.sha1("\x1f".join(parts).encode("utf-8")).hexdigest()[:24]


# ==============================================================================
# DISCORD (PAQUET DE DONNÉES OFFICIEL)
# ==============================================================================

_DISCORD_DM_TYPES = {1, "1", "DM"}
_DISCORD_GROUP_TYPES = {3, "3", "GROUP_DM"}


def find_discord_message_dirs(root: Path) -> List[Path]:
    """Dossiers `messages` d'un ou plusieurs paquets Discord sous `root` (reconnus à leur index.json)."""
    return sorted({p.parent for p in root.rglob("index.json") if p.parent.name.lower() == "messages"})


def _discord_rows(channel_dir: Path) -> Iterator[Dict[str, str]]:
    json_file = channel_dir / "messages.json"
    csv_file = channel_dir / "messages.csv"
    if json_file.exists():
        data = json.loads(json_file.read_text(encoding="utf-8"))
        for row in data if isinstance(data, list) else []:
            yield {"id": str(row.get("ID") or row.get("id") or ""), "timestamp": str(row.get("Timestamp") or row.get("timestamp") or ""),
                   "content": str(row.get("Contents") or row.get("content") or ""), "attachments": str(row.get("Attachments") or "")}
    elif csv_file.exists():
        with csv_file.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                yield {"id": row.get("ID", ""), "timestamp": row.get("Timestamp", ""), "content": row.get("Contents", ""),
                       "attachments": row.get("Attachments", "")}


def parse_discord_package(messages_dir: Path) -> Iterator[SocialMessage]:
    """Messages d'un dossier `messages` de paquet Discord (tous les vôtres)."""
    try:
        index = json.loads((messages_dir / "index.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        index = {}
    for channel_dir in sorted(p for p in messages_dir.iterdir() if p.is_dir() and re.fullmatch(r"c?\d+", p.name)):
        try:
            channel = json.loads((channel_dir / "channel.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            channel = {}
        channel_id = str(channel.get("id") or channel_dir.name.lstrip("c"))
        ctype = channel.get("type")
        if ctype in _DISCORD_DM_TYPES:
            conv_type = CONVERSATION_DM
        elif ctype in _DISCORD_GROUP_TYPES:
            conv_type = CONVERSATION_GROUP
        else:
            conv_type = CONVERSATION_SERVER
        guild = (channel.get("guild") or {}).get("name")
        name = index.get(channel_id) or (f"{channel.get('name')} in {guild}" if guild else channel.get("name")) or channel_id
        for row in _discord_rows(channel_dir):
            content = clean_text(row["content"])
            ts = parse_social_date(row["timestamp"])
            if not content or not row["id"] or ts is None:
                continue
            yield SocialMessage("discord", f"discord:{row['id']}", ts, "me", True, content, channel_id, str(name), conv_type)


# ==============================================================================
# MESSENGER (EXPORT FACEBOOK HTML / JSON)
# ==============================================================================

class _Node:
    __slots__ = ("tag", "classes", "children", "text_parts", "parent")

    def __init__(self, tag: str, classes: str, parent: Optional["_Node"]) -> None:
        self.tag, self.classes, self.parent = tag, classes, parent
        self.children: List["_Node"] = []
        self.text_parts: List[object] = []

    def text(self) -> str:
        out: List[str] = []
        for part in self.text_parts:
            if isinstance(part, _Node):
                inner = part.text()
                out.append(f"\n{inner}\n" if part.tag in ("div", "p", "li") else inner)
            elif part == "\n":
                out.append("\n")
            else:
                out.append(str(part))
        return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", "".join(out))).strip()

    def find_all(self, predicate) -> Iterator["_Node"]:
        for child in self.children:
            if predicate(child):
                yield child
            yield from child.find_all(predicate)


class _TreeBuilder(HTMLParser):
    VOID = {"br", "img", "meta", "link", "input", "hr", "source", "wbr"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node("root", "", None)
        self.current = self.root
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag == "br":
            self.current.text_parts.append("\n")
            return
        if tag == "title":
            self._in_title = True
        if tag in self.VOID:
            return
        node = _Node(tag, dict(attrs).get("class") or "", self.current)
        self.current.children.append(node)
        self.current.text_parts.append(node)
        self.current = node

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        node = self.current
        while node is not self.root and node.tag != tag:
            node = node.parent
        if node is not self.root:
            self.current = node.parent

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        self.current.text_parts.append(data)


def _has_class(node: _Node, *names: str) -> bool:
    classes = set(node.classes.split())
    return any(n in classes for n in names)


def parse_messenger_html(file_path: Path, my_names: Iterable[str]) -> Iterator[SocialMessage]:
    builder = _TreeBuilder()
    builder.feed(file_path.read_text(encoding="utf-8", errors="replace"))
    thread_id = file_path.parent.name
    title = builder.title.strip() or thread_id
    mine = {fold_name(n) for n in my_names if n}

    blocks = list(builder.root.find_all(lambda n: n.tag == "div" and (_has_class(n, "_a6-g") or (_has_class(n, "pam") and _has_class(n, "uiBoxWhite")))))
    parsed = []
    for block in blocks:
        def first(*names):
            return next(block.find_all(lambda n: n.tag == "div" and _has_class(n, *names)), None)

        sender, content, date = first("_a6-h", "_2pio"), first("_a6-p", "_2let"), first("_a6-o", "_2lem")
        if not sender or not content or not date:
            continue
        ts = parse_social_date(date.text())
        text = clean_text(content.text())
        if ts is None or not text:
            continue
        parsed.append((clean_text(sender.text()), ts, text))

    others = {fold_name(a) for a, _, _ in parsed} - mine
    conv_type = CONVERSATION_GROUP if len(others) > 1 else CONVERSATION_DM
    for author, ts, text in parsed:
        yield SocialMessage(
            "messenger", _stable_id("messenger", thread_id, ts.isoformat(), author, text), ts, author,
            fold_name(author) in mine, text, thread_id, title, conv_type,
        )


def _fix_facebook_mojibake(text: str) -> str:
    """Les exports JSON de Facebook encodent l'UTF-8 octet par octet en latin-1 (« Ã© » pour « é »)."""
    try:
        return text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def parse_messenger_json(file_path: Path, my_names: Iterable[str]) -> Iterator[SocialMessage]:
    data = json.loads(file_path.read_text(encoding="utf-8"))
    thread_id = file_path.parent.name
    title = _fix_facebook_mojibake(str(data.get("title") or thread_id))
    participants = [_fix_facebook_mojibake(p.get("name", "")) for p in data.get("participants") or []]
    conv_type = CONVERSATION_GROUP if len(participants) > 2 else CONVERSATION_DM
    mine = {fold_name(n) for n in my_names if n}
    for m in data.get("messages") or []:
        text = clean_text(_fix_facebook_mojibake(str(m.get("content") or "")))
        if not text or "timestamp_ms" not in m:
            continue
        author = _fix_facebook_mojibake(str(m.get("sender_name") or ""))
        ts = to_local_naive(datetime.fromtimestamp(int(m["timestamp_ms"]) / 1000, tz=timezone.utc))
        yield SocialMessage(
            "messenger", _stable_id("messenger", thread_id, ts.isoformat(), author, text), ts, author,
            fold_name(author) in mine, text, thread_id, title, conv_type,
        )


def find_messenger_threads(root: Path) -> List[Path]:
    """Fichiers message_N.html / .json des fils Messenger sous `root` (inbox, archived_threads, etc.)."""
    files = [p for p in root.rglob("message_*.*") if p.suffix.lower() in (".html", ".json") and "messages" in {part.lower() for part in p.parts}]
    return sorted(files)


def parse_messenger_export(root: Path, my_names: Iterable[str]) -> Iterator[SocialMessage]:
    my_names = list(my_names)
    for file_path in find_messenger_threads(root):
        try:
            parser = parse_messenger_html if file_path.suffix.lower() == ".html" else parse_messenger_json
            yield from parser(file_path, my_names)
        except Exception as exc:
            logger.warning("Fil Messenger illisible %s : %s", file_path, exc)
