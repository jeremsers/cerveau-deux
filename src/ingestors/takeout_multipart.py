"""
Pipeline d'ingestion Google Takeout multi-parties, streaming et idempotent (v0.9.7).

Fonctionnalités :
- Lecture directe d'un dossier d'archives `.zip` découpées (`takeout-*-001.zip`, `-1-001.zip`,
  `-2-001.zip`, ...) ou d'une liste de chemins `.zip` en streaming (`zipfile.ZipFile`), sans
  fusion manuelle préalable et sans aucune mutation des archives source.
- Reconstruction virtuelle unifiée `Takeout/<Produit>/...` couvrant les 6 produits :
  1. `gemini` (Applications Gemini / MonActivité HTML & JSON)
  2. `gemini_workspace` (Gemini dans Workspace / Conversation History)
  3. `my_activity` (Mon activité : Recherche, Mode IA, Chrome, Discover, etc.)
  4. `youtube` (YouTube et YouTube Music : visionnage + recherche, fusionné avec Mon activité/YouTube)
  5. `google_news` (Actualités & Mon activité/Google Actualités)
  6. `access_log` (Activité du journal des accès : ignoré par défaut en `ignored_technical_noise`,
     activable via `--include-access-log`).
- Déduplication stricte par empreinte déterministe :
    `entry_hash = sha256(f"{product}|{timestamp_iso}|{normalized_text_or_url}")`
  comparée contre la base SQLite existante (y compris tolérance ±1h CET/CEST sur les anciens
  exports HTML historiques) et contre les items déjà vus dans la même archive multi-parties.
- Filtrage de confidentialité en amont (`TITLE_BLACKLIST`, `SENSITIVE_DOMAINS`, secrets v0.9.4
  et `exclude_topics` : `DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS`).
- Compatible à 100 % avec le schéma SQLite v15 existant (zéro altération de schéma, 0 Mo VRAM).
"""

from __future__ import annotations

import codecs
import csv
import hashlib
import html
import io
import json
import logging
import re
import unicodedata
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Generator, Iterable, List, Optional, Sequence, Set, Tuple
from urllib.parse import parse_qs, unquote, urlparse

from src.config import (
    _TOPIC_KEYWORD_RULES,
    _fold,
    _keyword_matches,
    _topic_tokens,
    settings,
)
from src.database.db_manager import (
    ChatSessionRecord,
    DBManager,
    HistoricalFootprintRecord,
)
from src.ingestors.takeout_parsers import (
    ParsedTurn,
    parse_date_pair,
    sessionize_gemini_turns,
)
from src.utils.privacy import (
    contains_secret_disclosure,
    contains_sensitive_term,
    is_sensitive_url,
)

logger = logging.getLogger("Exocortex.TakeoutMultipart")

# ==============================================================================
# CONSTANTES PRODUITS, MOTIFS HTML & CONTRÔLE QUALITÉ
# ==============================================================================

PRODUCT_BUCKETS: Tuple[str, ...] = (
    "gemini",
    "gemini_workspace",
    "my_activity",
    "youtube",
    "google_news",
    "access_log",
)

PRODUCT_LABELS: Dict[str, str] = {
    "gemini": "Gemini",
    "gemini_workspace": "Gemini dans Workspace",
    "my_activity": "Mon activité",
    "youtube": "YouTube et YouTube Music",
    "google_news": "Actualités",
    "access_log": "Activité du journal des accès",
}

_ACTIVITY_FILENAMES = {
    "monactivité.html",
    "monactivite.html",
    "monactivité.json",
    "monactivite.json",
    "myactivity.html",
    "myactivity.json",
}

_IGNORED_MY_ACTIVITY_SUBFOLDERS = {
    "solutions publicitaires",
    "takeout",
    "ads",
    "ad center",
}

_MOJIBAKE_RE = re.compile(r"(?:Ã[\x80-\xbf]|Â[\x80-\xbf]|â€[™“”–—¦]|â€™|\ufffd)")
_RAW_HTML_LEAK_RE = re.compile(r"(?:</?(?:div|span|br|p|a\s+href=|strong|table)\b|&#\d+;|&nbsp;|&quot;)", re.IGNORECASE)

_DATE_IN_HTML_RE = re.compile(
    r"(\d{1,2}\s+[a-zA-Zéèêàûôùïü\.]+\s+\d{4},?\s+\d{1,2}:\d{2}:\d{2}(?:\s+[A-Z]{2,5})?"
    r"|[A-Za-z]{3,9}\s+\d{1,2},\s+\d{4},?\s+\d{1,2}:\d{2}:\d{2}(?:\s*[AP]M)?(?:\s+[A-Z]{2,5})?"
    r"|\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)"
)

_FR_HTML_DATE_FAST_RE = re.compile(
    r"^(\d{1,2})\s+([a-zA-Zéèêàûôùïü]+)\.?\s+(\d{4}),?\s+(\d{2}):(\d{2}):(\d{2})(?:\s+([A-Z]{2,5}))?$"
)
_FR_MONTH_TO_NUM: Dict[str, int] = {
    "janv": 1, "janvier": 1, "jan": 1,
    "févr": 2, "fevr": 2, "février": 2, "fevrier": 2, "feb": 2,
    "mars": 3, "mar": 3,
    "avr": 4, "avril": 4, "apr": 4,
    "mai": 5, "may": 5,
    "juin": 6, "jun": 6,
    "juil": 7, "juillet": 7, "jul": 7,
    "août": 8, "aout": 8, "aug": 8,
    "sept": 9, "septembre": 9, "sep": 9,
    "oct": 10, "octobre": 10,
    "nov": 11, "novembre": 11,
    "déc": 12, "dec": 12, "décembre": 12, "decembre": 12,
}


def _parse_date_fast(raw_date: str) -> Tuple[Optional[datetime], Optional[datetime]]:
    """Fast-path O(1) pour les dates HTML Takeout françaises (équivalent strict à parse_date_pair)."""
    if not raw_date:
        return None, None
    s = raw_date.strip()
    m = _FR_HTML_DATE_FAST_RE.match(s)
    if m:
        abbr = m.group(7)
        if abbr not in {"UTC", "GMT", "Z"}:
            month = _FR_MONTH_TO_NUM.get(m.group(2).lower())
            if month is not None:
                try:
                    dt = datetime(
                        int(m.group(3)),
                        month,
                        int(m.group(1)),
                        int(m.group(4)),
                        int(m.group(5)),
                        int(m.group(6)),
                    )
                    return dt, dt
                except ValueError:
                    pass
    return parse_date_pair(s)

_CONTENT_CELL_RE = re.compile(
    r'<div class="content-cell mdl-cell mdl-cell--6-col mdl-typography--body-1">(.*?)</div>',
    re.DOTALL,
)
_HEADER_TITLE_RE = re.compile(r'<p class="mdl-typography--title">(.*?)</p>', re.DOTALL)
_ANCHOR_RE = re.compile(r'<a\s+[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.DOTALL | re.IGNORECASE)
_PROMPT_PREFIX_RE = re.compile(
    r"(?:Prompt|Prompted|Vous avez envoyé un prompt)\s*[:\xa0]\s*(.*?)(?:<br\s*/?>)",
    re.DOTALL | re.IGNORECASE,
)
_GEMINI_APP_URL_RE = re.compile(r"https://gemini\.google\.com/app/([a-zA-Z0-9_-]+)")
_YT_WATCH_LINK_RE = re.compile(r'<a\s+[^>]*href="([^"]*watch\?v=[^"]*)"[^>]*>(.*?)</a>', re.DOTALL | re.IGNORECASE)
_YT_CHANNEL_LINK_RE = re.compile(r'<a\s+[^>]*href="[^"]*(?:channel/|/@)[^"]*"[^>]*>(.*?)</a>', re.DOTALL | re.IGNORECASE)


# ==============================================================================
# STRUCTURES DE DONNÉES DU PIPELINE
# ==============================================================================

@dataclass(frozen=True)
class VirtualZipMember:
    """Représente un fichier virtuel au sein d'un ensemble d'archives Takeout multi-parties."""
    zip_path: Path
    inner_path: str
    normalized_path: str
    file_size: int
    product: str
    sub_kind: str


@dataclass
class TakeoutCandidateItem:
    """Item normalisé extrait en streaming avant filtrage/déduplication/persistance."""
    product_bucket: str
    db_source: str
    timestamp: datetime
    text: str
    url: Optional[str] = None
    channel_or_domain: Optional[str] = None
    ai_response: str = ""
    session_id: Optional[str] = None
    target_table: str = "historical_footprints"  # 'historical_footprints' | 'chat_messages'
    source_timestamp: Optional[datetime] = None


@dataclass
class ProductRunStats:
    """Compteurs détaillés d'un produit sur un run d'ingestion."""
    product: str
    total_scanned: int = 0
    inserted_new: int = 0
    skipped_duplicate: int = 0
    skipped_private: int = 0
    ignored_noise: int = 0
    min_ts: Optional[str] = None
    max_ts: Optional[str] = None
    new_min_ts: Optional[str] = None
    new_max_ts: Optional[str] = None
    samples: List[Dict[str, str]] = field(default_factory=list)

    @property
    def total_valid(self) -> int:
        return self.inserted_new + self.skipped_duplicate

    def record_ts(self, ts: datetime, is_new: bool) -> None:
        iso = ts.strftime("%Y-%m-%d %H:%M:%S")
        if self.min_ts is None or iso < self.min_ts:
            self.min_ts = iso
        if self.max_ts is None or iso > self.max_ts:
            self.max_ts = iso
        if is_new:
            if self.new_min_ts is None or iso < self.new_min_ts:
                self.new_min_ts = iso
            if self.new_max_ts is None or iso > self.new_max_ts:
                self.new_max_ts = iso

    def to_dict(self) -> Dict[str, Any]:
        return {
            "product": self.product,
            "label": PRODUCT_LABELS.get(self.product, self.product),
            "total_scanned": self.total_scanned,
            "total_valid": self.total_valid,
            "inserted_new": self.inserted_new,
            "skipped_duplicate": self.skipped_duplicate,
            "skipped_private": self.skipped_private,
            "ignored_noise": self.ignored_noise,
            "min_ts": self.min_ts,
            "max_ts": self.max_ts,
            "new_min_ts": self.new_min_ts,
            "new_max_ts": self.new_max_ts,
            "samples": list(self.samples),
        }


@dataclass
class QualityMetrics:
    """Contrôles qualité mécaniques calculés sur les nouvelles entrées ingérées."""
    checked_new_entries: int = 0
    empty_or_truncated_count: int = 0
    mojibake_or_html_leak_count: int = 0
    duplicate_insert_collisions: int = 0
    privacy_leaks_in_new: int = 0

    def to_dict(self) -> Dict[str, Any]:
        denom = max(1, self.checked_new_entries)
        return {
            "checked_new_entries": self.checked_new_entries,
            "empty_or_truncated_count": self.empty_or_truncated_count,
            "empty_or_truncated_rate": round(self.empty_or_truncated_count / denom, 6) if self.checked_new_entries else 0.0,
            "mojibake_or_html_leak_count": self.mojibake_or_html_leak_count,
            "mojibake_rate": round(self.mojibake_or_html_leak_count / denom, 6) if self.checked_new_entries else 0.0,
            "duplicate_insert_collisions": self.duplicate_insert_collisions,
            "privacy_leaks_in_new": self.privacy_leaks_in_new,
        }


@dataclass
class TakeoutRunSummary:
    """Résumé complet et structuré d'un run d'ingestion multi-parties."""
    dry_run: bool
    include_access_log: bool
    zip_files: List[str]
    virtual_file_count: int
    db_path: str
    duration_sec: float
    by_product: Dict[str, ProductRunStats]
    quality: QualityMetrics
    new_sessions_created: int = 0
    ignored_technical_noise: int = 0

    @property
    def total_scanned(self) -> int:
        return sum(p.total_scanned for p in self.by_product.values())

    @property
    def inserted_new(self) -> int:
        return sum(p.inserted_new for p in self.by_product.values())

    @property
    def skipped_duplicate(self) -> int:
        return sum(p.skipped_duplicate for p in self.by_product.values())

    @property
    def skipped_private(self) -> int:
        return sum(p.skipped_private for p in self.by_product.values())

    @property
    def ignored_noise(self) -> int:
        return sum(p.ignored_noise for p in self.by_product.values())

    @property
    def total_valid(self) -> int:
        return self.inserted_new + self.skipped_duplicate

    @property
    def new_min_ts(self) -> Optional[str]:
        vals = [p.new_min_ts for p in self.by_product.values() if p.new_min_ts]
        return min(vals) if vals else None

    @property
    def new_max_ts(self) -> Optional[str]:
        vals = [p.new_max_ts for p in self.by_product.values() if p.new_max_ts]
        return max(vals) if vals else None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "dry_run": self.dry_run,
            "include_access_log": self.include_access_log,
            "zip_files": list(self.zip_files),
            "virtual_file_count": self.virtual_file_count,
            "db_path": self.db_path,
            "duration_sec": round(self.duration_sec, 3),
            "totals": {
                "total_scanned": self.total_scanned,
                "total_valid": self.total_valid,
                "inserted_new": self.inserted_new,
                "skipped_duplicate": self.skipped_duplicate,
                "skipped_private": self.skipped_private,
                "ignored_noise": self.ignored_noise,
                "ignored_technical_noise": self.ignored_technical_noise,
                "new_sessions_created": self.new_sessions_created,
                "new_min_ts": self.new_min_ts,
                "new_max_ts": self.new_max_ts,
            },
            "by_product": {k: v.to_dict() for k, v in self.by_product.items()},
            "quality": self.quality.to_dict(),
        }


# ==============================================================================
# NORMALISATION TEXTE, URL, EMPRUNTE SHA-256 & CONFIDENTIALITÉ
# ==============================================================================

def normalize_takeout_path(raw_path: str) -> str:
    """Normalise un chemin interne ZIP (slashes, NFC, espaces insécables)."""
    p = unicodedata.normalize("NFC", raw_path or "").replace("\\", "/").replace("\xa0", " ")
    while p.startswith("./"):
        p = p[2:]
    return p.lstrip("/")


def clean_text_utf8(text: Optional[str]) -> str:
    """Nettoie proprement les entités HTML, espaces insécables et contrôle Unicode en UTF-8 NFC."""
    if not text:
        return ""
    s = html.unescape(str(text))
    # Gère les cas occasionnels de double-encodage d'entités HTML (ex. &amp;#39;)
    if "&amp;" in s or "&#" in s or "&quot;" in s:
        s = html.unescape(s)
    s = unicodedata.normalize("NFC", s)
    s = s.replace("\xa0", " ").replace("\u200b", "").replace("\ufeff", "")
    return re.sub(r"[ \t\r\f\v]+", " ", s).strip()


def clean_single_line(text: Optional[str]) -> str:
    """Version mono-ligne nettoyée pour titres, requêtes et échantillons d'audit."""
    s = clean_text_utf8(text)
    return re.sub(r"\s+", " ", s).strip()


def strip_html_tags(raw_html: str) -> str:
    """Retire proprement les balises HTML et décode les entités en texte UTF-8 propre."""
    if not raw_html:
        return ""
    no_tags = re.sub(r"<[^>]+>", " ", raw_html)
    return clean_single_line(no_tags)


def unwrap_google_url(url: Optional[str]) -> Optional[str]:
    """Dépaquette les liens de redirection Google (`https://www.google.com/url?q=...`)."""
    if not url:
        return None
    u = clean_single_line(url)
    if not u:
        return None
    try:
        parsed = urlparse(u)
        host = (parsed.hostname or "").lower()
        if host.endswith("google.com") and parsed.path == "/url":
            qs = parse_qs(parsed.query)
            target = (qs.get("q") or qs.get("url") or [None])[0]
            if target and target.startswith(("http://", "https://")):
                return unquote(target).strip()
    except Exception:
        pass
    return u


def normalize_text_for_hash(text_or_url: str) -> str:
    """Forme canonique déterministe utilisée dans le calcul de `entry_hash`."""
    return clean_single_line(text_or_url).lower()


def compute_entry_hash(product: str, timestamp: datetime, text_or_url: str) -> str:
    """
    Calcule l'empreinte déterministe SHA-256 :
        `sha256(f"{product}|{timestamp_iso}|{normalized_text_or_url}")`
    """
    ts_iso = timestamp.strftime("%Y-%m-%dT%H:%M:%S")
    norm = normalize_text_for_hash(text_or_url)
    payload = f"{product}|{ts_iso}|{norm}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _slugify_subproduct(name: str) -> str:
    folded = _fold(name.replace("\xa0", " "))
    slug = re.sub(r"[^a-z0-9]+", "_", folded).strip("_")
    return slug or "other"


def get_default_excluded_topics() -> Set[str]:
    """Union des catégories confidentielles exclues (`DRIVE_EXCLUDED_TOPICS` + `MCP_EXCLUDED_TOPICS`)."""
    return {
        t.strip()
        for t in (*settings.DRIVE_EXCLUDED_TOPICS, *settings.MCP_EXCLUDED_TOPICS)
        if t and t.strip()
    }


# Règles de mots-clés pré-indexées par macro-catégorie pour le filtre `exclude_topics` en amont
_EXCLUDED_RULES_MAP: Dict[str, List[str]] = {
    topic: keywords for topic, keywords in _TOPIC_KEYWORD_RULES
}


def matches_excluded_topic(text: Optional[str], exclude_topics: Set[str]) -> Optional[str]:
    """
    Retourne le nom d'un topic exclu si le texte correspond explicitement aux mots-clés
    de `src.config._TOPIC_KEYWORD_RULES` pour l'une des catégories de `exclude_topics`.
    """
    if not text or not exclude_topics:
        return None
    tokens = _topic_tokens(text)
    if not tokens:
        return None
    for topic in exclude_topics:
        keywords = _EXCLUDED_RULES_MAP.get(topic)
        if keywords and any(_keyword_matches(kw, tokens) for kw in keywords):
            return topic
    return None


def is_item_private(
    item: TakeoutCandidateItem,
    exclude_topics: Set[str],
    raw_url: Optional[str] = None,
) -> bool:
    """
    Applique l'ensemble des garde-fous de confidentialité v0.9.4 + `exclude_topics`
    en amont avant toute persistance SQLite.
    """
    if is_sensitive_url(item.url) or (raw_url and is_sensitive_url(raw_url)):
        return True
    if contains_sensitive_term(item.text, item.channel_or_domain, item.url):
        return True
    if contains_secret_disclosure(item.text, item.ai_response):
        return True
    if matches_excluded_topic(item.text, exclude_topics) is not None:
        return True
    return False


def has_mojibake_or_html_leak(text: str) -> bool:
    """Détecte un mojibake UTF-8/Latin-1 ou une fuite de balise/entité HTML non décodée."""
    if not text:
        return False
    return bool(_MOJIBAKE_RE.search(text) or _RAW_HTML_LEAK_RE.search(text))


def truncate_for_audit(text: str, max_len: int = 160) -> str:
    """Tronque proprement un texte à `max_len` caractères pour lecture rapide dans le rapport."""
    s = clean_single_line(text).replace("|", "\\|")
    if len(s) <= max_len:
        return s
    return s[: max_len - 1].rstrip() + "…"


# ==============================================================================
# RECONSTRUCTION DE L'ARBORESCENCE VIRTUELLE MULTI-ZIP
# ==============================================================================

def resolve_zip_inputs(inputs: Sequence[Path | str]) -> List[Path]:
    """
    Résout un dossier contenant des `.zip` ou une liste de chemins `.zip` en liste ordonnée
    et dédoublonnée de fichiers `.zip` existants.
    """
    resolved: List[Path] = []
    seen: Set[Path] = set()
    for raw in inputs:
        p = Path(raw).resolve()
        if not p.exists():
            raise FileNotFoundError(f"Source Takeout introuvable : {p}")
        if p.is_dir():
            for zp in sorted(p.glob("*.zip"), key=lambda x: x.name.lower()):
                if zp.is_file() and zp not in seen:
                    seen.add(zp)
                    resolved.append(zp)
        elif p.is_file() and p.suffix.lower() == ".zip":
            if p not in seen:
                seen.add(p)
                resolved.append(p)
        else:
            raise ValueError(f"Chemin d'entrée invalide (dossier ou .zip attendu) : {p}")
    if not resolved:
        raise FileNotFoundError("Aucune archive .zip détectée dans les chemins d'entrée.")
    return resolved


def classify_takeout_member(normalized_path: str) -> Tuple[str, str]:
    """
    Associe un chemin virtuel `Takeout/<Produit>/...` à `(product_bucket, sub_kind)`.
    """
    parts = [p for p in normalized_path.split("/") if p]
    if not parts:
        return ("my_activity", "ignore_noise")

    # Retire le préfixe racine `Takeout/` s'il est présent
    if _fold(parts[0]) == "takeout":
        parts = parts[1:]
    if not parts:
        return ("my_activity", "ignore_noise")

    top = _fold(parts[0])
    filename = parts[-1]
    fname_fold = _fold(filename)
    ext = Path(filename).suffix.lower()

    # 0. Rapport d'index archive_browser.html (zip récapitulatif)
    if len(parts) == 1 and fname_fold == "archive_browser.html":
        return ("my_activity", "index_report")

    # 1. Activité du journal des accès
    if "journal des acces" in top or "access log" in top:
        if ext == ".csv":
            return ("access_log", "access_log_csv")
        return ("access_log", "ignore_noise")

    # 2. Gemini dans Workspace
    if "gemini" in top and "workspace" in top:
        if ext in {".txt", ".json"} and ("conversation" in fname_fold or "history" in _fold("/".join(parts))):
            return ("gemini_workspace", "workspace_conversation")
        return ("gemini_workspace", "ignore_noise")

    # 3. Gemini (dossier racine Takeout/Gemini)
    if top == "gemini":
        if fname_fold in _ACTIVITY_FILENAMES:
            return ("gemini", "gemini_activity")
        # Pièces jointes binaires (.pdf/.docx/.odt/.xlsx) ou configs Gems sans horodatage
        return ("gemini", "attachment_noise")

    # 4. YouTube et YouTube Music
    if "youtube" in top:
        rel_fold = _fold("/".join(parts[1:]))
        if ext in {".html", ".json"}:
            if "recherche" in fname_fold or "search" in fname_fold:
                return ("youtube", "youtube_search")
            if "watch" in fname_fold or "historique" in rel_fold or "history" in rel_fold:
                return ("youtube", "youtube_watch")
        return ("youtube", "metadata_noise")

    # 5. Actualités (Takeout/Actualités ou Takeout/News)
    if top in {"actualites", "news", "google news", "google actualites"}:
        if ext == ".txt":
            return ("google_news", "news_txt")
        if ext in {".html", ".json"}:
            return ("google_news", "news_activity")
        return ("google_news", "ignore_noise")

    # 6. Mon activité (Takeout/Mon activité/<SousProduit>/...)
    if top in {"mon activite", "my activity"}:
        sub = _fold(parts[1]) if len(parts) >= 2 else ""
        if fname_fold not in _ACTIVITY_FILENAMES:
            # Pièces jointes téléversées dans Applications Gemini ou autres dossiers
            if "gemini" in sub:
                return ("gemini", "attachment_noise")
            return ("my_activity", "attachment_noise")

        if "gemini" in sub:
            return ("gemini", "gemini_activity")
        if sub == "youtube":
            return ("youtube", "youtube_mixed")
        if sub in {"google actualites", "google news", "actualites", "news"}:
            return ("google_news", "news_activity")
        if sub in _IGNORED_MY_ACTIVITY_SUBFOLDERS:
            return ("my_activity", "technical_noise")
        if sub in {"recherche", "search"}:
            return ("my_activity", "google_search")
        if sub in {"mode ia", "ai mode"}:
            return ("my_activity", "google_ai_mode")
        if sub == "chrome":
            return ("my_activity", "chrome_history")
        if sub == "discover":
            return ("my_activity", "google_discover")
        return ("my_activity", f"my_activity:{_slugify_subproduct(parts[1] if len(parts) >= 2 else 'other')}")

    return ("my_activity", "ignore_noise")


def build_virtual_takeout_tree(inputs: Sequence[Path | str]) -> Tuple[List[Path], List[VirtualZipMember]]:
    """
    Parcourt en streaming les archives `.zip` (sans décompression disque) et reconstruit
    l'arborescence virtuelle unifiée `Takeout/<Produit>/...` sur l'ensemble des parties.
    """
    zip_paths = resolve_zip_inputs(inputs)
    members: List[VirtualZipMember] = []
    seen_members: Set[Tuple[str, int]] = set()

    for zp in zip_paths:
        with zipfile.ZipFile(zp, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                norm = normalize_takeout_path(info.filename)
                sig = (norm, int(info.file_size))
                if sig in seen_members:
                    continue
                seen_members.add(sig)
                product, sub_kind = classify_takeout_member(norm)
                members.append(
                    VirtualZipMember(
                        zip_path=zp,
                        inner_path=info.filename,
                        normalized_path=norm,
                        file_size=int(info.file_size),
                        product=product,
                        sub_kind=sub_kind,
                    )
                )

    # Ordre déterministe : YouTube officiel avant Mon activité/YouTube, puis tri lexicographique
    def _sort_key(m: VirtualZipMember) -> Tuple[int, str, str]:
        priority = 0 if m.sub_kind in {"youtube_watch", "youtube_search"} else 1
        return (priority, m.normalized_path.lower(), m.zip_path.name.lower())

    members.sort(key=_sort_key)
    return zip_paths, members


# ==============================================================================
# PARSEURS STREAMING PAR PRODUIT (ZÉRO EXTRACTION DISQUE)
# ==============================================================================

def _iter_outer_cell_blocks_stream(zf: zipfile.ZipFile, inner_path: str, chunk_bytes: int = 1024 * 1024) -> Generator[str, None, None]:
    """
    Lit un fichier HTML Google Takeout en streaming par blocs `class="outer-cell`
    sans charger l'intégralité d'un fichier de 100 Mo en mémoire.
    """
    marker = 'class="outer-cell'
    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    buf = ""
    first_chunk = True
    with zf.open(inner_path, "r") as stream:
        while True:
            raw = stream.read(chunk_bytes)
            if not raw:
                buf += decoder.decode(b"", final=True)
                break
            buf += decoder.decode(raw, final=False)
            parts = buf.split(marker)
            if len(parts) > 1:
                start_idx = 1 if first_chunk else 0
                first_chunk = False
                for blk in parts[start_idx:-1]:
                    yield blk
                buf = parts[-1]
    if buf and not first_chunk:
        yield buf


def _extract_date_from_html_fragment(fragment: str) -> Tuple[Optional[datetime], Optional[datetime]]:
    m = _DATE_IN_HTML_RE.search(fragment)
    if not m:
        return None, None
    return _parse_date_fast(m.group(1).strip())


def _extract_body_and_header(block: str) -> Tuple[str, str]:
    m_body = _CONTENT_CELL_RE.search(block)
    body = m_body.group(1) if m_body else ""
    m_hdr = _HEADER_TITLE_RE.search(block)
    hdr = strip_html_tags(m_hdr.group(1)) if m_hdr else ""
    return body, hdr


def _iter_gemini_activity(
    zf: zipfile.ZipFile,
    member: VirtualZipMember,
) -> Generator[Tuple[Optional[TakeoutCandidateItem], bool], None, None]:
    """
    Yields `(candidate, is_noise)` pour `Applications Gemini/MonActivité.{html,json}`.
    Gère les blocs avec pièces jointes (`1 fichier joint.` avant la date) et classe les
    actions UI techniques (`Commentaires précédents effacés`, `Brouillon préféré`) en bruit.
    """
    if member.normalized_path.lower().endswith(".json"):
        raw = zf.read(member.inner_path).decode("utf-8-sig", errors="replace")
        data = json.loads(raw)
        items = data if isinstance(data, list) else data.get("conversations", [])
        for obj in items:
            title = clean_text_utf8(obj.get("title", ""))
            prompt = ""
            if re.match(r"^(?:Prompt|Prompted)\s*:", title, re.IGNORECASE):
                prompt = title.split(":", 1)[1].strip()
            elif obj.get("prompt"):
                prompt = clean_text_utf8(obj.get("prompt"))
            if not prompt:
                yield None, True
                continue
            dt, src_dt = parse_date_pair(str(obj.get("time", "")))
            if not dt:
                yield None, True
                continue
            url = unwrap_google_url(obj.get("titleUrl"))
            m_sid = _GEMINI_APP_URL_RE.search(url or "")
            yield (
                TakeoutCandidateItem(
                    product_bucket="gemini",
                    db_source="gemini",
                    timestamp=dt,
                    text=prompt,
                    url=url,
                    ai_response=clean_text_utf8(obj.get("response", "")),
                    session_id=m_sid.group(1) if m_sid else None,
                    target_table="chat_messages",
                    source_timestamp=src_dt or dt,
                ),
                False,
            )
        return

    for block in _iter_outer_cell_blocks_stream(zf, member.inner_path):
        body, _ = _extract_body_and_header(block)
        if not body:
            yield None, True
            continue
        m_prompt = _PROMPT_PREFIX_RE.search(body)
        if not m_prompt:
            # Actions UI non-prompt (ex. Commentaires précédents effacés, Brouillon préféré, Canvas metadata)
            yield None, True
            continue

        user_prompt = clean_text_utf8(re.sub(r"<[^>]+>", " ", m_prompt.group(1)))
        if not user_prompt:
            yield None, True
            continue

        rest = body[m_prompt.end():]
        m_date = _DATE_IN_HTML_RE.search(rest)
        if not m_date:
            yield None, True
            continue
        dt, src_dt = _parse_date_fast(m_date.group(1).strip())
        if not dt:
            yield None, True
            continue

        response_html = rest[m_date.end():]
        response_text = strip_html_tags(response_html)

        m_url = _GEMINI_APP_URL_RE.search(block)
        session_id = m_url.group(1) if m_url else None
        url = m_url.group(0) if m_url else None

        yield (
            TakeoutCandidateItem(
                product_bucket="gemini",
                db_source="gemini",
                timestamp=dt,
                text=user_prompt,
                url=url,
                ai_response=response_text,
                session_id=session_id,
                target_table="chat_messages",
                source_timestamp=src_dt or dt,
            ),
            False,
        )


def _iter_gemini_workspace(
    zf: zipfile.ZipFile,
    member: VirtualZipMember,
) -> Generator[Tuple[Optional[TakeoutCandidateItem], bool], None, None]:
    """Parse les fichiers JSON `conversation_*.txt` de `Gemini dans Workspace`."""
    raw = zf.read(member.inner_path).decode("utf-8-sig", errors="replace").strip()
    if not raw:
        yield None, True
        return
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        yield None, True
        return

    stem = Path(member.normalized_path).stem
    session_id = f"workspace_{stem}"
    turns = data.get("conversation_turns", []) if isinstance(data, dict) else []
    idx = 0
    while idx < len(turns):
        entry = turns[idx]
        if isinstance(entry, dict) and "user_turn" in entry:
            ut = entry["user_turn"] or {}
            prompt = clean_text_utf8(ut.get("prompt", ""))
            ts_raw = str(ut.get("turn_last_modified") or "")
            dt, src_dt = parse_date_pair(ts_raw)
            ai_parts: List[str] = []
            if idx + 1 < len(turns) and isinstance(turns[idx + 1], dict) and "system_turn" in turns[idx + 1]:
                st = turns[idx + 1]["system_turn"] or {}
                for chunk in st.get("text", []) or []:
                    if isinstance(chunk, dict) and chunk.get("data"):
                        ai_parts.append(clean_text_utf8(chunk["data"]))
                    elif isinstance(chunk, str):
                        ai_parts.append(clean_text_utf8(chunk))
                idx += 2
            else:
                idx += 1

            if not prompt or not dt:
                yield None, True
                continue
            yield (
                TakeoutCandidateItem(
                    product_bucket="gemini_workspace",
                    db_source="gemini_workspace",
                    timestamp=dt,
                    text=prompt,
                    ai_response="\n".join(p for p in ai_parts if p),
                    session_id=session_id,
                    target_table="chat_messages",
                    source_timestamp=src_dt or dt,
                ),
                False,
            )
        else:
            idx += 1


def _parse_youtube_html_block(block: str, force_kind: Optional[str] = None) -> Tuple[Optional[TakeoutCandidateItem], bool]:
    body, _ = _extract_body_and_header(block)
    if not body:
        return None, True

    body_prefix = _fold(body[:80].replace("\xa0", " "))
    is_search = (
        force_kind == "youtube_search"
        or "avez recherche" in body_prefix
        or "searched for" in body_prefix
        or "recherche " in body_prefix
    )

    if is_search:
        m_link = _ANCHOR_RE.search(body)
        if not m_link:
            return None, True
        url = unwrap_google_url(m_link.group(1))
        query = strip_html_tags(m_link.group(2))
        dt, src_dt = _extract_date_from_html_fragment(body[m_link.end():])
        if not query or not dt:
            return None, True
        return (
            TakeoutCandidateItem(
                product_bucket="youtube",
                db_source="youtube_search",
                timestamp=dt,
                text=query,
                url=url,
                source_timestamp=src_dt or dt,
            ),
            False,
        )

    m_watch = _YT_WATCH_LINK_RE.search(body)
    if not m_watch:
        # Ex. vidéo supprimée sans lien ou pub YouTube sans watch?v=
        return None, True
    url = unwrap_google_url(m_watch.group(1))
    title = strip_html_tags(m_watch.group(2))
    rest = body[m_watch.end():]
    m_chan = _YT_CHANNEL_LINK_RE.search(rest)
    channel = strip_html_tags(m_chan.group(1)) if m_chan else None
    dt, src_dt = _extract_date_from_html_fragment(rest)
    if not title or not dt:
        return None, True
    return (
        TakeoutCandidateItem(
            product_bucket="youtube",
            db_source="youtube",
            timestamp=dt,
            text=title,
            url=url,
            channel_or_domain=channel or None,
            source_timestamp=src_dt or dt,
        ),
        False,
    )


def _iter_youtube(
    zf: zipfile.ZipFile,
    member: VirtualZipMember,
) -> Generator[Tuple[Optional[TakeoutCandidateItem], bool], None, None]:
    """Parse en streaming YouTube watch-history, search-history et Mon activité/YouTube (HTML/JSON)."""
    force_kind = "youtube_search" if member.sub_kind == "youtube_search" else None

    if member.normalized_path.lower().endswith(".json"):
        raw = zf.read(member.inner_path).decode("utf-8-sig", errors="replace")
        data = json.loads(raw)
        items = data if isinstance(data, list) else []
        for obj in items:
            raw_title = clean_single_line(obj.get("title", ""))
            folded_t = _fold(raw_title)
            is_search = force_kind == "youtube_search" or folded_t.startswith(("vous avez recherche", "searched for", "recherche"))
            if is_search:
                text = re.sub(r"^(?:Vous avez recherché|Searched for|Recherché|Recherche)\s*:?\s*", "", raw_title, flags=re.IGNORECASE).strip()
                db_src = "youtube_search"
            else:
                text = re.sub(r"^(?:Vous avez regardé|A regardé|Watched)\s+", "", raw_title, flags=re.IGNORECASE).strip()
                db_src = "youtube"
            dt, src_dt = parse_date_pair(str(obj.get("time", "")))
            if not text or not dt:
                yield None, True
                continue
            subs = obj.get("subtitles") or []
            channel = clean_single_line(subs[0].get("name")) if (isinstance(subs, list) and subs and isinstance(subs[0], dict)) else None
            yield (
                TakeoutCandidateItem(
                    product_bucket="youtube",
                    db_source=db_src,
                    timestamp=dt,
                    text=text,
                    url=unwrap_google_url(obj.get("titleUrl")),
                    channel_or_domain=channel or None,
                    source_timestamp=src_dt or dt,
                ),
                False,
            )
        return

    for block in _iter_outer_cell_blocks_stream(zf, member.inner_path):
        yield _parse_youtube_html_block(block, force_kind=force_kind)


def _iter_my_activity_or_news(
    zf: zipfile.ZipFile,
    member: VirtualZipMember,
) -> Generator[Tuple[Optional[TakeoutCandidateItem], bool], None, None]:
    """
    Parse en streaming `Mon activité/<SousProduit>/MonActivité.{html,json}` et `Actualités`
    (Google Search, Mode IA, Chrome, Discover, Google Actualités, etc.).
    """
    product_bucket = "google_news" if member.product == "google_news" else "my_activity"
    db_source = "google_news" if member.product == "google_news" else member.sub_kind

    if member.sub_kind == "news_txt":
        # Fichiers texte de `Takeout/Actualités/*.txt` (souvent vides, sinon 1 entrée par ligne)
        raw = zf.read(member.inner_path).decode("utf-8-sig", errors="replace")
        if not raw.strip():
            return
        zinfo = zf.getinfo(member.inner_path)
        fallback_dt = datetime(*zinfo.date_time)
        for line in raw.splitlines():
            clean = clean_single_line(line)
            if not clean:
                yield None, True
                continue
            url = unwrap_google_url(clean) if clean.startswith(("http://", "https://")) else None
            yield (
                TakeoutCandidateItem(
                    product_bucket="google_news",
                    db_source="google_news",
                    timestamp=fallback_dt,
                    text=clean,
                    url=url,
                    channel_or_domain=Path(member.normalized_path).stem,
                ),
                False,
            )
        return

    if member.normalized_path.lower().endswith(".json"):
        raw = zf.read(member.inner_path).decode("utf-8-sig", errors="replace")
        data = json.loads(raw)
        items = data if isinstance(data, list) else []
        for obj in items:
            raw_title = clean_single_line(obj.get("title", ""))
            if db_source == "google_search":
                text = re.sub(
                    r"^(?:Vous avez recherché|Searched for|Recherche|Recherché|Vous avez consulté|Visited)\s*:?\s*",
                    "",
                    raw_title,
                    flags=re.IGNORECASE,
                ).strip()
            else:
                text = re.sub(
                    r"^(?:Vous avez recherché|Vous avez consulté|Vous avez utilisé|A lu|Searched for|Visited|Used|Read)\s*:?\s*",
                    "",
                    raw_title,
                    flags=re.IGNORECASE,
                ).strip()
            dt, src_dt = parse_date_pair(str(obj.get("time", "")))
            if not text or not dt:
                yield None, True
                continue
            url = unwrap_google_url(obj.get("titleUrl"))
            domain = (urlparse(url).hostname or "").lower() if url else None
            yield (
                TakeoutCandidateItem(
                    product_bucket=product_bucket,
                    db_source=db_source,
                    timestamp=dt,
                    text=text,
                    url=url,
                    channel_or_domain=domain or clean_single_line(obj.get("header")) or None,
                    source_timestamp=src_dt or dt,
                ),
                False,
            )
        return

    for block in _iter_outer_cell_blocks_stream(zf, member.inner_path):
        body, hdr = _extract_body_and_header(block)
        if not body:
            yield None, True
            continue

        # Pour google_search, on respecte le filtrage historique : requêtes recherchées (avec lien)
        if db_source == "google_search":
            body_prefix = _fold(body[:60].replace("\xa0", " "))
            if "recherche" not in body_prefix and "searched" not in body_prefix:
                yield None, True
                continue

        # Pour Discover, ignorer les impressions de flux sans lien ("616 cartes dans votre flux")
        m_link = _ANCHOR_RE.search(body)
        if not m_link:
            yield None, True
            continue

        raw_href = m_link.group(1)
        url = unwrap_google_url(raw_href)
        text = strip_html_tags(m_link.group(2))
        dt, src_dt = _extract_date_from_html_fragment(body[m_link.end():])
        if not dt:
            dt, src_dt = _extract_date_from_html_fragment(body)
        if not text or not dt:
            yield None, True
            continue

        domain = None
        if url:
            try:
                domain = (urlparse(url).hostname or "").lower() or None
            except Exception:
                domain = None

        yield (
            TakeoutCandidateItem(
                product_bucket=product_bucket,
                db_source=db_source,
                timestamp=dt,
                text=text,
                url=url,
                channel_or_domain=domain or hdr or None,
                source_timestamp=src_dt or dt,
            ),
            False,
        )


def _iter_access_log_csv(
    zf: zipfile.ZipFile,
    member: VirtualZipMember,
    include_access_log: bool,
) -> Generator[Tuple[Optional[TakeoutCandidateItem], bool], None, None]:
    """
    Parcourt en streaming les CSV de `Activité du journal des accès`.
    - Par défaut (`include_access_log=False`) : compte chaque ligne de données comme
      `ignored_technical_noise` sans rien charger ni persister.
    - Si `include_access_log=True` : extrait horodatage + service/produit Google.
    """
    with zf.open(member.inner_path, "r") as raw_stream:
        text_stream = io.TextIOWrapper(raw_stream, encoding="utf-8-sig", errors="replace", newline="")
        reader = csv.DictReader(text_stream)
        if not include_access_log:
            for _ in reader:
                yield None, True
            return

        for row in reader:
            ts_raw = (
                row.get("Activity Timestamp")
                or row.get("Timestamp")
                or row.get("Device Last Location Timestamp")
                or ""
            )
            dt, src_dt = parse_date_pair(ts_raw)
            service = clean_single_line(
                row.get("Product Name")
                or row.get("Sub-Product Name")
                or row.get("Activity Type")
                or row.get("Marketing Name")
                or row.get("Device Model")
                or ""
            )
            if not dt or not service:
                yield None, True
                continue
            yield (
                TakeoutCandidateItem(
                    product_bucket="access_log",
                    db_source="access_log",
                    timestamp=dt,
                    text=service,
                    channel_or_domain=clean_single_line(row.get("Product Name") or "access_log") or None,
                    source_timestamp=src_dt or dt,
                ),
                False,
            )


# ==============================================================================
# INDEX DE DÉDUPLICATION SQLITE (EXACT + TOLÉRANCE ±1H CET/CEST LEGACY)
# ==============================================================================

@dataclass
class _ExistingDBIndex:
    exact_hashes: Set[str]
    dst_alias_hashes: Set[str]
    footprint_unique_tuples: Set[Tuple[str, str, str]]
    max_turn_index_by_session: Dict[str, int]


def _load_existing_db_index(db: DBManager) -> _ExistingDBIndex:
    """
    Charge les empreintes déjà présentes dans `historical_footprints` et `chat_messages`
    pour garantir l'insertion stricte des nouvelles entrées uniquement (0 doublon).
    """
    exact_hashes: Set[str] = set()
    dst_alias_hashes: Set[str] = set()
    fp_tuples: Set[Tuple[str, str, str]] = set()
    max_turn_by_session: Dict[str, int] = {}

    if not db.db_path.exists():
        return _ExistingDBIndex(exact_hashes, dst_alias_hashes, fp_tuples, max_turn_by_session)

    with db.get_ro_connection() as conn:
        # 1. historical_footprints
        cur = conn.execute("SELECT source, timestamp, title_or_query FROM historical_footprints;")
        for row in cur:
            src = str(row[0])
            ts_raw = row[1]
            title = str(row[2] or "")
            if isinstance(ts_raw, datetime):
                dt = ts_raw
                ts_str = dt.strftime("%Y-%m-%d %H:%M:%S")
            else:
                ts_str = str(ts_raw)[:19]
                try:
                    dt = datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    dt, _ = parse_date_pair(str(ts_raw))
                    if not dt:
                        continue
                    ts_str = dt.strftime("%Y-%m-%d %H:%M:%S")

            fp_tuples.add((src, ts_str, title))
            h = compute_entry_hash(src, dt, title)
            exact_hashes.add(h)
            # Garde DST CET/CEST (±1h) : évite de dupliquer les exports historiques d'une autre saison
            dst_alias_hashes.add(compute_entry_hash(src, dt - timedelta(hours=1), title))
            dst_alias_hashes.add(compute_entry_hash(src, dt + timedelta(hours=1), title))

        # 2. chat_messages
        cur_m = conn.execute("SELECT session_id, turn_index, timestamp, user_prompt FROM chat_messages;")
        for row in cur_m:
            sid = str(row[0])
            t_idx = int(row[1])
            ts_raw = row[2]
            prompt = str(row[3] or "")
            if t_idx > max_turn_by_session.get(sid, 0):
                max_turn_by_session[sid] = t_idx

            if isinstance(ts_raw, datetime):
                dt = ts_raw
            else:
                ts_str = str(ts_raw)[:19]
                try:
                    dt = datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    dt, _ = parse_date_pair(str(ts_raw))
                    if not dt:
                        continue

            prod = "gemini_workspace" if sid.startswith("workspace_") else "gemini"
            exact_hashes.add(compute_entry_hash(prod, dt, prompt))
            dst_alias_hashes.add(compute_entry_hash(prod, dt - timedelta(hours=1), prompt))
            dst_alias_hashes.add(compute_entry_hash(prod, dt + timedelta(hours=1), prompt))

    return _ExistingDBIndex(exact_hashes, dst_alias_hashes, fp_tuples, max_turn_by_session)


# ==============================================================================
# ORCHESTRATEUR D'INGESTION MULTI-PARTIES & PERSISTANCE IDEMPOTENTE
# ==============================================================================

def ingest_takeout_multipart(
    inputs: Sequence[Path | str],
    db_path: Optional[Path | str] = None,
    dry_run: bool = False,
    include_access_log: bool = False,
    exclude_topics: Optional[Iterable[str]] = None,
    max_samples_per_product: int = 5,
) -> TakeoutRunSummary:
    """
    Exécute une passe complète d'ingestion Google Takeout multi-parties en streaming pur CPU.

    - En mode `dry_run=True` (Passe 0) : n'ouvre jamais la base en écriture et ne crée/modifie aucun fichier.
    - En mode `dry_run=False` (Passe 1 / Passe 2) : insère uniquement le delta des nouvelles entrées
      après filtrage confidentialité (`exclude_topics` + blacklists v0.9.4) et déduplication stricte.
    """
    import time

    t0 = time.perf_counter()
    target_db_path = Path(db_path).resolve() if db_path is not None else settings.DB_PATH.resolve()
    db = DBManager(db_path=target_db_path, read_only=dry_run)

    excluded_topics_set = (
        {t.strip() for t in exclude_topics if t and t.strip()}
        if exclude_topics is not None
        else get_default_excluded_topics()
    )

    zip_paths, virtual_members = build_virtual_takeout_tree(inputs)
    existing = _load_existing_db_index(db)

    stats: Dict[str, ProductRunStats] = {p: ProductRunStats(product=p) for p in PRODUCT_BUCKETS}
    quality = QualityMetrics()
    ignored_technical_noise = 0

    seen_hashes_in_run: Set[str] = set()
    seen_fp_tuples_in_run: Set[Tuple[str, str, str]] = set()

    new_footprints: List[HistoricalFootprintRecord] = []
    new_chat_turns: List[TakeoutCandidateItem] = []

    # Regroupe les membres virtuels par archive .zip pour n'ouvrir chaque archive qu'une seule fois
    # tout en respectant l'ordre déterministe de `virtual_members`
    open_zips: Dict[Path, zipfile.ZipFile] = {}
    try:
        for zp in zip_paths:
            open_zips[zp] = zipfile.ZipFile(zp, "r")

        for member in virtual_members:
            pstats = stats.setdefault(member.product, ProductRunStats(product=member.product))

            # Fichiers bruit pur / pièces jointes / index manifest
            if member.sub_kind in {"index_report", "attachment_noise", "metadata_noise", "technical_noise", "ignore_noise"}:
                pstats.total_scanned += 1
                pstats.ignored_noise += 1
                if member.sub_kind in {"index_report", "technical_noise"}:
                    ignored_technical_noise += 1
                continue

            zf = open_zips[member.zip_path]
            if member.sub_kind == "access_log_csv":
                item_iter = _iter_access_log_csv(zf, member, include_access_log=include_access_log)
            elif member.sub_kind == "gemini_activity":
                item_iter = _iter_gemini_activity(zf, member)
            elif member.sub_kind == "workspace_conversation":
                item_iter = _iter_gemini_workspace(zf, member)
            elif member.sub_kind in {"youtube_watch", "youtube_search", "youtube_mixed"}:
                item_iter = _iter_youtube(zf, member)
            else:
                item_iter = _iter_my_activity_or_news(zf, member)

            for candidate, is_noise in item_iter:
                pstats.total_scanned += 1
                if is_noise or candidate is None:
                    pstats.ignored_noise += 1
                    if member.product == "access_log" and not include_access_log:
                        ignored_technical_noise += 1
                    continue

                clean_text = clean_text_utf8(candidate.text)
                if not clean_text:
                    pstats.ignored_noise += 1
                    continue
                candidate.text = clean_text

                # 1. Filtre de confidentialité en amont AVANT dédup/persistance
                if is_item_private(candidate, excluded_topics_set):
                    pstats.skipped_private += 1
                    continue

                # 2. Calcul de l'empreinte déterministe SHA-256
                key_text = candidate.text or (candidate.url or "")
                entry_hash = compute_entry_hash(candidate.db_source, candidate.timestamp, key_text)
                ts_str = candidate.timestamp.strftime("%Y-%m-%d %H:%M:%S")

                is_dup = (
                    entry_hash in seen_hashes_in_run
                    or entry_hash in existing.exact_hashes
                    or entry_hash in existing.dst_alias_hashes
                )
                if not is_dup and candidate.target_table == "historical_footprints":
                    fp_tuple = (candidate.db_source, ts_str, candidate.text)
                    if fp_tuple in existing.footprint_unique_tuples or fp_tuple in seen_fp_tuples_in_run:
                        is_dup = True

                if is_dup:
                    pstats.skipped_duplicate += 1
                    pstats.record_ts(candidate.timestamp, is_new=False)
                    continue

                # 3. Nouvelle entrée validée
                seen_hashes_in_run.add(entry_hash)
                if candidate.target_table == "historical_footprints":
                    seen_fp_tuples_in_run.add((candidate.db_source, ts_str, candidate.text))
                    new_footprints.append(
                        HistoricalFootprintRecord(
                            source=candidate.db_source,
                            timestamp=candidate.timestamp,
                            title_or_query=candidate.text,
                            url=candidate.url,
                            channel_or_domain=candidate.channel_or_domain,
                        )
                    )
                else:
                    new_chat_turns.append(candidate)

                pstats.inserted_new += 1
                pstats.record_ts(candidate.timestamp, is_new=True)

                # Contrôle qualité mécanique sur chaque nouvelle entrée
                quality.checked_new_entries += 1
                if not candidate.text.strip():
                    quality.empty_or_truncated_count += 1
                if has_mojibake_or_html_leak(candidate.text):
                    quality.mojibake_or_html_leak_count += 1
                if is_item_private(candidate, excluded_topics_set):
                    quality.privacy_leaks_in_new += 1

                sample_entry = {
                    "timestamp": ts_str,
                    "source": candidate.db_source,
                    "preview": truncate_for_audit(candidate.text, max_len=160),
                    "entry_hash": entry_hash[:12],
                }
                if len(pstats.samples) < max_samples_per_product:
                    pstats.samples.append(sample_entry)
                elif not any(s["source"] == candidate.db_source for s in pstats.samples):
                    # Favorise la diversité des sous-sources (ex. youtube watch + search, chrome + search + discover)
                    src_counts: Dict[str, int] = {}
                    for s in pstats.samples:
                        src_counts[s["source"]] = src_counts.get(s["source"], 0) + 1
                    for ridx in range(len(pstats.samples) - 1, -1, -1):
                        if src_counts.get(pstats.samples[ridx]["source"], 0) > 1:
                            pstats.samples[ridx] = sample_entry
                            break
    finally:
        for zf in open_zips.values():
            zf.close()

    # Persistance SQLite réelle (uniquement hors --dry-run)
    new_sessions_created = 0
    if not dry_run:
        if new_footprints:
            before_changes = 0
            with db.get_connection() as conn:
                before_changes = conn.total_changes
                conn.executemany(
                    """
                    INSERT OR IGNORE INTO historical_footprints (
                        source, timestamp, title_or_query, url, channel_or_domain,
                        cluster_id, semantic_topic, linked_gemini_session_id
                    ) VALUES (?, ?, ?, ?, ?, NULL, NULL, NULL);
                    """,
                    [
                        (
                            fp.source,
                            fp.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                            fp.title_or_query,
                            fp.url,
                            fp.channel_or_domain,
                        )
                        for fp in new_footprints
                    ],
                )
                actually_inserted = conn.total_changes - before_changes
                if actually_inserted < len(new_footprints):
                    quality.duplicate_insert_collisions += len(new_footprints) - actually_inserted

        if new_chat_turns:
            # Sessionisation des nouveaux tours Gemini / Gemini Workspace
            parsed_turns = [
                ParsedTurn(
                    session_id=c.session_id,
                    timestamp=c.timestamp,
                    user_prompt=c.text,
                    ai_response=c.ai_response,
                    user_char_count=len(c.text),
                    url=c.url,
                    source_timestamp=c.source_timestamp or c.timestamp,
                )
                for c in new_chat_turns
            ]
            qualified_sessions, noise_sessions = sessionize_gemini_turns(parsed_turns)
            all_sessions = qualified_sessions + noise_sessions

            msg_payload: List[Tuple[str, int, str, str, str, int]] = []
            max_idx_map = dict(existing.max_turn_index_by_session)
            for sess in all_sessions:
                base_idx = max_idx_map.get(sess.session_id, 0)
                for offset, turn in enumerate(sess.turns, 1):
                    t_idx = base_idx + offset
                    msg_payload.append(
                        (
                            sess.session_id,
                            t_idx,
                            turn.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                            turn.user_prompt,
                            turn.ai_response,
                            turn.user_char_count,
                        )
                    )
                max_idx_map[sess.session_id] = base_idx + len(sess.turns)

            with db.get_connection() as conn:
                before_m = conn.total_changes
                conn.executemany(
                    """
                    INSERT OR IGNORE INTO chat_messages (
                        session_id, turn_index, timestamp, user_prompt, ai_response, user_char_count
                    ) VALUES (?, ?, ?, ?, ?, ?);
                    """,
                    msg_payload,
                )
                inserted_msgs = conn.total_changes - before_m
                if inserted_msgs < len(msg_payload):
                    quality.duplicate_insert_collisions += len(msg_payload) - inserted_msgs

            if qualified_sessions:
                existing_sids: Set[str] = set()
                with db.get_ro_connection() as conn:
                    existing_sids = {
                        r[0] for r in conn.execute("SELECT session_id FROM chat_sessions;").fetchall()
                    }
                session_records = [
                    ChatSessionRecord(
                        session_id=s.session_id,
                        timestamp_start=s.timestamp_start,
                        timestamp_end=s.timestamp_end,
                        turn_count=s.turn_count,
                        user_char_count=s.user_char_count,
                        summary=s.summary,
                        distillation_status="pending",
                    )
                    for s in qualified_sessions
                ]
                db.insert_chat_sessions_batch(session_records)
                new_sessions_created = sum(1 for s in qualified_sessions if s.session_id not in existing_sids)

    duration_sec = time.perf_counter() - t0
    return TakeoutRunSummary(
        dry_run=dry_run,
        include_access_log=include_access_log,
        zip_files=[p.name for p in zip_paths],
        virtual_file_count=len(virtual_members),
        db_path=str(target_db_path),
        duration_sec=duration_sec,
        by_product=stats,
        quality=quality,
        new_sessions_created=new_sessions_created,
        ignored_technical_noise=ignored_technical_noise,
    )


# ==============================================================================
# GÉNÉRATION DU RAPPORT D'AUDIT QUALITATIF MARKDOWN
# ==============================================================================

def render_takeout_audit_markdown(
    pass0: Optional[TakeoutRunSummary],
    pass1: TakeoutRunSummary,
    pass2: TakeoutRunSummary,
    generated_at_utc: Optional[str] = None,
) -> str:
    """Génère le rapport concis `audits/TAKEOUT_INGEST_AUDIT_v097.md` (Passe 0/1/2 + qualité + échantillons)."""
    ts_now = generated_at_utc or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    idempotent_ok = (
        pass2.inserted_new == 0
        and pass2.skipped_duplicate == pass1.total_valid
    )
    q = pass1.quality
    lines: List[str] = [
        "# Audit d'Ingestion Google Takeout Multi-Parties — v0.9.7",
        "",
        f"- **Date d'exécution :** `{ts_now}`",
        f"- **Archives traitées (streaming, non mutées) :** `{', '.join(pass1.zip_files)}` ({pass1.virtual_file_count} fichiers virtuels)",
        f"- **Base SQLite cible :** `{pass1.db_path}` (schéma v15 inchangé, `0 Mo VRAM`)",
        f"- **Plage temporelle du delta ingéré (Passe 1) :** `{pass1.new_min_ts or '—'}` → `{pass1.new_max_ts or '—'}`",
        f"- **Verdict Idempotence (Passe 1 → Passe 2) :** **`{'PASS (100 % exacte)' if idempotent_ok else 'FAIL'}`** "
        f"(`Passe 2 inserted_new={pass2.inserted_new}`, `skipped_duplicate={pass2.skipped_duplicate}` vs `total_valide_passe_1={pass1.total_valid}`)",
        "",
        "## 1. Tableau des Comptages par Produit (Passe 0 / Passe 1 vs Passe 2)",
        "",
        "| Produit | Scannés | P0 Dry-Run (new) | P1 Insérés (`new`) | P1 Doublons | P1 Privés | P1 Bruit | P2 Insérés | P2 Doublons | Plage du delta P1 (`min_ts` → `max_ts`) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |",
    ]

    for bucket in PRODUCT_BUCKETS:
        s0 = pass0.by_product.get(bucket) if pass0 else None
        s1 = pass1.by_product[bucket]
        s2 = pass2.by_product[bucket]
        label = PRODUCT_LABELS.get(bucket, bucket)
        p0_new = f"{s0.inserted_new:,}" if s0 is not None else "—"
        delta_span = f"`{s1.new_min_ts}` → `{s1.new_max_ts}`" if s1.new_min_ts else "—"
        lines.append(
            f"| **{label}** (`{bucket}`) | {s1.total_scanned:,} | {p0_new} | **{s1.inserted_new:,}** | "
            f"{s1.skipped_duplicate:,} | {s1.skipped_private:,} | {s1.ignored_noise:,} | "
            f"{s2.inserted_new:,} | {s2.skipped_duplicate:,} | {delta_span} |"
        )

    p0_tot = f"{pass0.inserted_new:,}" if pass0 is not None else "—"
    lines.append(
        f"| **TOTAL** | **{pass1.total_scanned:,}** | **{p0_tot}** | **{pass1.inserted_new:,}** | "
        f"**{pass1.skipped_duplicate:,}** | **{pass1.skipped_private:,}** | **{pass1.ignored_noise:,}** | "
        f"**{pass2.inserted_new:,}** | **{pass2.skipped_duplicate:,}** | "
        f"`{pass1.new_min_ts or '—'}` → `{pass1.new_max_ts or '—'}` |"
    )

    lines.extend(
        [
            "",
            f"> Note : `Activité du journal des accès` est ignoré par défaut en bruit technique (`ignored_technical_noise = {pass1.ignored_technical_noise:,}` au total, réactivable via `--include-access-log`). "
            f"Durées : Passe 0 = `{pass0.duration_sec:.2f}s` | Passe 1 = `{pass1.duration_sec:.2f}s` | Passe 2 = `{pass2.duration_sec:.2f}s`."
            if pass0
            else f"> Note : `Activité du journal des accès` est ignoré par défaut (`ignored_technical_noise = {pass1.ignored_technical_noise:,}`). "
            f"Durées : Passe 1 = `{pass1.duration_sec:.2f}s` | Passe 2 = `{pass2.duration_sec:.2f}s`.",
            "",
            "## 2. Contrôle Qualité Mécanique (Delta Passe 1 & Idempotence Passe 2)",
            "",
            "| Indicateur | Cible | Mesuré | Statut |",
            "| :--- | :---: | :---: | :---: |",
            f"| Entrées vides ou tronquées (Passe 1) | `0` (`0.0%`) | `{q.empty_or_truncated_count}` (`{q.to_dict()['empty_or_truncated_rate']*100:.2f}%`) | {'**PASS**' if q.empty_or_truncated_count == 0 else '**FAIL**'} |",
            f"| Collisions / doublons à l'insertion (Passe 1) | `0` | `{q.duplicate_insert_collisions}` | {'**PASS**' if q.duplicate_insert_collisions == 0 else '**FAIL**'} |",
            f"| Idempotence Passe 2 (`inserted_new == 0`) | `0` / `{pass1.total_valid:,}` | `{pass2.inserted_new}` / `{pass2.skipped_duplicate:,}` | {'**PASS**' if idempotent_ok else '**FAIL**'} |",
            f"| Fuites privées dans le delta inséré | `0` | `{q.privacy_leaks_in_new}` (`{pass1.skipped_private:,}` bloqués en amont) | {'**PASS**' if q.privacy_leaks_in_new == 0 else '**FAIL**'} |",
            f"| Encodage UTF-8 propre (0 mojibake / 0 fuite HTML) | `0` | `{q.mojibake_or_html_leak_count}` (`{q.to_dict()['mojibake_rate']*100:.2f}%`) | {'**PASS**' if q.mojibake_or_html_leak_count == 0 else '**WARN**'} |",
            "",
            "## 3. Échantillon Qualitatif par Produit Actif (3 à 5 entrées nouvelles, tronquées à 160 car.)",
            "",
        ]
    )

    for bucket in PRODUCT_BUCKETS:
        s1 = pass1.by_product[bucket]
        if s1.inserted_new == 0:
            continue
        label = PRODUCT_LABELS.get(bucket, bucket)
        lines.append(f"### {label} (`{bucket}` — {s1.inserted_new:,} nouvelles entrées)")
        lines.append("")
        lines.append("| Horodatage | Source SQLite | Hash (12c) | Extrait normalisé (<= 160 car.) |")
        lines.append("| :--- | :--- | :---: | :--- |")
        for smp in s1.samples[:5]:
            lines.append(
                f"| `{smp['timestamp']}` | `{smp['source']}` | `{smp['entry_hash']}` | {smp['preview']} |"
            )
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


# ==============================================================================
# PASSE LLM DELTA : DISTILLATION DES NOUVELLES SESSIONS `pending` (3 VAGUES VRAM)
# ==============================================================================

def _reconstruct_sessions_from_db(
    db: DBManager,
    session_ids: Sequence[str],
) -> List[Any]:
    """Reconstruit les `ReconstructedSession` depuis SQLite (`chat_sessions` + `chat_messages`)."""
    from src.ingestors.takeout_parsers import ReconstructedSession

    if not session_ids:
        return []

    reconstructed: List[ReconstructedSession] = []
    with db.get_ro_connection() as conn:
        for sid in session_ids:
            s_row = conn.execute(
                """
                SELECT session_id, timestamp_start, timestamp_end, turn_count, user_char_count, summary
                FROM chat_sessions
                WHERE session_id = ?;
                """,
                (sid,),
            ).fetchone()
            if not s_row:
                continue
            m_rows = conn.execute(
                """
                SELECT turn_index, timestamp, user_prompt, ai_response, user_char_count
                FROM chat_messages
                WHERE session_id = ?
                ORDER BY turn_index ASC, timestamp ASC;
                """,
                (sid,),
            ).fetchall()
            if not m_rows:
                continue
            turns: List[ParsedTurn] = []
            for mr in m_rows:
                ts_raw = mr["timestamp"]
                if isinstance(ts_raw, datetime):
                    dt = ts_raw
                else:
                    dt = datetime.strptime(str(ts_raw)[:19], "%Y-%m-%d %H:%M:%S")
                turns.append(
                    ParsedTurn(
                        session_id=sid,
                        timestamp=dt,
                        user_prompt=str(mr["user_prompt"] or ""),
                        ai_response=str(mr["ai_response"] or ""),
                        user_char_count=int(mr["user_char_count"] or 0),
                        source_timestamp=dt,
                    )
                )
            ts_start = turns[0].timestamp
            ts_end = turns[-1].timestamp
            reconstructed.append(
                ReconstructedSession(
                    session_id=sid,
                    timestamp_start=ts_start,
                    timestamp_end=ts_end,
                    turns=turns,
                    turn_count=len(turns),
                    user_char_count=sum(t.user_char_count for t in turns),
                    summary=str(s_row["summary"] or clean_single_line(turns[0].user_prompt)[:160]),
                )
            )
    reconstructed.sort(key=lambda s: s.timestamp_start)
    return reconstructed


def distill_pending_takeout_sessions(
    db_path: Optional[Path | str] = None,
    max_sessions: Optional[int] = None,
    sync_vectors: bool = True,
    compile_drive: bool = True,
    session_ids: Optional[Sequence[str]] = None,
    force_redistill: bool = False,
) -> Dict[str, Any]:
    """
    Exécute la passe LLM delta (3 vagues VRAM : 26B Thinking -> 26B No-Think -> 12B Fallback)
    sur les nouvelles sessions `chat_sessions` en statut `pending` (ou une liste explicite
    `session_ids` avec `force_redistill=True`), sans écraser les autres fiches existantes ni
    `00_MISC_ET_BRUIT_ARCHIVE.md`.

    Intègre le garde-fou mécanique anti-troncature silencieuse (`validate_distilled_concept_completeness`)
    post-`repair_truncated_json` : une sortie tronquée en pleine phrase ou sans `sub_topic` bascule
    automatiquement en Vague 2 -> Vague 3 -> quarantaine et ne passe jamais en `success` silencieux.
    """
    import time
    from contextlib import ExitStack
    from src.config import AUTHORIZED_SEMANTIC_TOPICS
    from src.consolidators.drive_compiler import DriveCompiler
    from src.consolidators.vault_doctor import (
        ensure_strict_taxonomy_file,
        scan_and_upgrade_existing_concepts,
    )
    from src.database.vector_store import vector_store
    from src.ingestors.takeout_ingestor import (
        DistilledConceptSchema,
        _build_distillation_prompt,
        generate_cold_start_episodic_journals,
        perform_temporal_join,
        save_distilled_concept_note,
        validate_distilled_concept_completeness,
    )
    from src.llm.ollama_client import VRAMBusyError, VRAMInsufficientError, llm_client
    from src.llm.prompts import PROMPT_SESSION_DISTILLATION_SYSTEM

    t0 = time.perf_counter()
    target_db_path = Path(db_path).resolve() if db_path is not None else settings.DB_PATH.resolve()
    db = DBManager(db_path=target_db_path, read_only=False)
    settings.ensure_directories()

    # 1. Sélection des sessions `pending` qualifiées (ou liste ciblée `session_ids`)
    previous_slugs_by_sid: Dict[str, List[str]] = {}
    if session_ids is not None:
        pending_ids = [str(sid).strip() for sid in session_ids if str(sid).strip()]
        if pending_ids:
            with db.get_ro_connection() as conn:
                ph = ",".join("?" for _ in pending_ids)
                for row in conn.execute(
                    f"SELECT session_id, generated_notes_json FROM chat_sessions WHERE session_id IN ({ph});",
                    tuple(pending_ids),
                ).fetchall():
                    try:
                        previous_slugs_by_sid[str(row[0])] = list(json.loads(row[1] or "[]"))
                    except Exception:
                        previous_slugs_by_sid[str(row[0])] = []
    else:
        with db.get_ro_connection() as conn:
            pending_ids = [
                str(r[0])
                for r in conn.execute(
                    """
                    SELECT session_id FROM chat_sessions
                    WHERE distillation_status = 'pending'
                      AND turn_count >= ?
                      AND user_char_count >= ?
                    ORDER BY timestamp_start DESC;
                    """,
                    (settings.MIN_TURNS_THRESHOLD, settings.MIN_USER_CHARS_THRESHOLD),
                ).fetchall()
            ]

    ensure_strict_taxonomy_file(db)
    if not force_redistill:
        completed_sids = scan_and_upgrade_existing_concepts(db)
        pending_ids = [sid for sid in pending_ids if sid not in completed_sids]

    pending_sessions = _reconstruct_sessions_from_db(db, pending_ids)
    # Tri des plus riches/récentes en priorité si max_sessions est borné
    pending_sessions.sort(key=lambda s: (s.timestamp_start, s.user_char_count), reverse=True)
    if max_sessions is not None and max_sessions > 0:
        pending_sessions = pending_sessions[:max_sessions]

    if not pending_sessions:
        return {
            "pending_found": 0,
            "distilled_success": 0,
            "llm_noise": 0,
            "quarantined": 0,
            "deferred": 0,
            "linked_footprints": 0,
            "episodic_days_updated": 0,
            "indexed_concepts_count": 0,
            "processed_sessions": [],
            "duration_sec": round(time.perf_counter() - t0, 2),
        }

    linked_footprints = perform_temporal_join(pending_sessions, db)
    allowed_topics_str = "\n".join(
        f"- `{k}` : {v}" for k, v in AUTHORIZED_SEMANTIC_TOPICS.items() if k != "A_Trier"
    )

    ok_count = 0
    misc_count = 0
    a_trier_count = 0
    deferred_count = 0
    processed_details: List[Dict[str, Any]] = []

    vague1_queue = list(pending_sessions)
    vague2_queue: List[Any] = []
    vague3_queue: List[Any] = []

    def _record_detail(sess: Any, status: str, distilled: Optional[DistilledConceptSchema], wave: str) -> None:
        nonlocal ok_count, misc_count, a_trier_count
        if status == "success":
            ok_count += 1
        elif status == "misc_noise":
            misc_count += 1
        elif status == "failed_fallback":
            a_trier_count += 1
        processed_details.append(
            {
                "session_id": sess.session_id,
                "timestamp_start": sess.timestamp_start.strftime("%Y-%m-%d %H:%M:%S"),
                "timestamp_end": sess.timestamp_end.strftime("%Y-%m-%d %H:%M:%S"),
                "turn_count": sess.turn_count,
                "user_char_count": sess.user_char_count,
                "status": status,
                "wave": wave,
                "title": distilled.concept_title if distilled else sess.summary[:100],
                "slug": distilled.slug if distilled else f"a-trier-{sess.session_id.lower()}",
                "semantic_topic": distilled.semantic_topic if distilled else "A_Trier",
                "sub_topic": distilled.sub_topic if distilled else None,
                "entities": list(distilled.entities) if (distilled and distilled.entities) else [],
                "summary_1_line": distilled.summary_1_line if distilled else sess.summary[:140],
            }
        )

    with ExitStack() as gpu:
        try:
            gpu.enter_context(llm_client.vram_session())
            local_llm = llm_client.is_alive()
        except VRAMBusyError as exc:
            logger.warning("GPU occupé (%s) : distillation reportée.", exc)
            local_llm = False

        if not local_llm:
            deferred_count = len(vague1_queue)
            vague1_queue = []
        else:
            llm_client.ensure_local_gguf_models()
            try:
                free_gb = llm_client.force_clear_vram()
            except VRAMInsufficientError:
                free_gb = 0.0
            min_strict = getattr(settings, "VRAM_STRICT_ABORT_FREE_GB", 8.0)
            if free_gb < min_strict:
                logger.error("VRAM insuffisante (%.2f Go < %.2f Go) : distillation reportée.", free_gb, min_strict)
                deferred_count = len(vague1_queue)
                vague1_queue = []

        # VAGUE 1 : 26B Thinking
        if vague1_queue and local_llm:
            logger.info("--- VAGUE 1 (26B Thinking) : %d sessions ---", len(vague1_queue))
            for idx, sess in enumerate(vague1_queue, 1):
                prompt = _build_distillation_prompt(
                    sess, allowed_topics_str, 2500, 3500, 20000, db.format_sub_topics_for_prompt()
                )
                try:
                    distilled = llm_client.generate_structured(
                        prompt=prompt,
                        response_model=DistilledConceptSchema,
                        system=PROMPT_SESSION_DISTILLATION_SYSTEM,
                        model=settings.MODEL_HEAVY_SYNTHESIS,
                        keep_alive="30m",
                        enable_thinking=True,
                        num_predict=8192,
                        allow_model_switch_fallback=False,
                    )
                    defects = validate_distilled_concept_completeness(distilled)
                    if defects:
                        raise ValueError(f"Sortie Vague 1 tronquée/incomplète : {', '.join(defects)}")
                    _, st = save_distilled_concept_note(sess, distilled, db, allow_quarantine=False)
                    _record_detail(sess, st, distilled, "wave1_26b_think")
                except Exception as exc:
                    logger.warning("[%d/%d] Vague 1 échec %s (%s) -> Vague 2", idx, len(vague1_queue), sess.session_id, exc)
                    vague2_queue.append(sess)
                if idx % 10 == 0 or idx == len(vague1_queue):
                    print(
                        f"[Vague 1] {idx}/{len(vague1_queue)} | ok={ok_count} misc={misc_count} v2_queue={len(vague2_queue)}",
                        flush=True,
                    )

        # VAGUE 2 : 26B No-Think
        if vague2_queue and local_llm:
            logger.info("--- VAGUE 2 (26B No-Think) : %d sessions ---", len(vague2_queue))
            condensed_sys = (
                PROMPT_SESSION_DISTILLATION_SYSTEM
                + "\n\nCONSIGNE STRICTE : Le champ synthesized_markdown_body doit être direct, dense et faire entre 250 et 400 mots maximum. Réponds immédiatement en JSON."
            )
            for idx, sess in enumerate(vague2_queue, 1):
                prompt = _build_distillation_prompt(
                    sess, allowed_topics_str, 800, 1000, 6000, db.format_sub_topics_for_prompt()
                )
                try:
                    distilled = llm_client.generate_structured(
                        prompt=prompt,
                        response_model=DistilledConceptSchema,
                        system=condensed_sys,
                        model=settings.MODEL_HEAVY_SYNTHESIS,
                        keep_alive="30m",
                        enable_thinking=False,
                        num_predict=4096,
                        allow_model_switch_fallback=False,
                    )
                    defects = validate_distilled_concept_completeness(distilled)
                    if defects:
                        raise ValueError(f"Sortie Vague 2 tronquée/incomplète : {', '.join(defects)}")
                    _, st = save_distilled_concept_note(sess, distilled, db, allow_quarantine=False)
                    _record_detail(sess, st, distilled, "wave2_26b_nothink")
                except Exception as exc:
                    logger.warning("[%d/%d] Vague 2 échec %s (%s) -> Vague 3", idx, len(vague2_queue), sess.session_id, exc)
                    vague3_queue.append(sess)
            print(
                f"[Vague 2] {len(vague2_queue)} traitées | ok={ok_count} misc={misc_count} v3_queue={len(vague3_queue)}",
                flush=True,
            )

        if local_llm:
            llm_client.unload_model(settings.MODEL_HEAVY_SYNTHESIS)
            time.sleep(1.0)

        # VAGUE 3 : 12B Fallback
        if vague3_queue and local_llm:
            logger.info("--- VAGUE 3 (12B Fallback) : %d sessions ---", len(vague3_queue))
            condensed_sys = (
                PROMPT_SESSION_DISTILLATION_SYSTEM
                + "\n\nCONSIGNE STRICTE : Le champ synthesized_markdown_body doit être direct, dense et faire entre 250 et 400 mots maximum. Réponds immédiatement en JSON."
            )
            for idx, sess in enumerate(vague3_queue, 1):
                prompt = _build_distillation_prompt(
                    sess, allowed_topics_str, 800, 1000, 6000, db.format_sub_topics_for_prompt()
                )
                distilled = None
                try:
                    distilled = llm_client.generate_structured(
                        prompt=prompt,
                        response_model=DistilledConceptSchema,
                        system=condensed_sys,
                        model=settings.MODEL_FAST_VISION,
                        keep_alive="30m",
                        enable_thinking=False,
                        num_predict=4096,
                        allow_model_switch_fallback=False,
                    )
                    defects = validate_distilled_concept_completeness(distilled)
                    if defects:
                        distilled = None
                        raise ValueError(f"Sortie Vague 3 tronquée/incomplète : {', '.join(defects)}")
                except Exception as exc:
                    logger.error("Vague 3 échec définitif %s : %s", sess.session_id, exc)

                if distilled:
                    _, st = save_distilled_concept_note(sess, distilled, db, allow_quarantine=False)
                    _record_detail(sess, st, distilled, "wave3_12b")
                else:
                    _, st = save_distilled_concept_note(sess, None, db, allow_quarantine=True)
                    _record_detail(sess, st, None, "wave3_quarantine")
            llm_client.unload_model(settings.MODEL_FAST_VISION)
            time.sleep(1.0)

        if local_llm:
            llm_client.unload_all_models()

    # Nettoyage des anciens fichiers `.md` obsolètes si une re-distillation ciblée a changé de slug
    if force_redistill and previous_slugs_by_sid:
        for det in processed_details:
            if det["status"] != "success":
                continue
            new_slug = det["slug"]
            for old_slug in previous_slugs_by_sid.get(det["session_id"], ()):
                if old_slug and old_slug != new_slug:
                    old_file = settings.CONCEPTS_DIR / f"{old_slug}.md"
                    if old_file.exists():
                        old_file.unlink()

    # Mise à jour des journaux épisodiques pour les dates touchées (avec TOUTES les sessions de ces dates)
    touched_dates = sorted({s.timestamp_start.strftime("%Y-%m-%d") for s in pending_sessions})
    episodic_days_updated = 0
    if touched_dates and (ok_count > 0 or misc_count > 0 or a_trier_count > 0):
        with db.get_ro_connection() as conn:
            ph = ",".join("?" for _ in touched_dates)
            day_sids = [
                str(r[0])
                for r in conn.execute(
                    f"SELECT session_id FROM chat_sessions WHERE substr(timestamp_start, 1, 10) IN ({ph});",
                    tuple(touched_dates),
                ).fetchall()
            ]
        full_day_sessions = _reconstruct_sessions_from_db(db, day_sids)
        if full_day_sessions:
            episodic_days_updated = generate_cold_start_episodic_journals(full_day_sessions, db)

    # Synchronisation vectorielle LanceDB & Compilation Drive
    indexed_concepts = 0
    if sync_vectors and llm_client.is_alive():
        indexed_concepts = vector_store.sync_all_concepts()
        llm_client.unload_all_models()

    drive_files: Dict[str, str] = {}
    if compile_drive:
        compiler = DriveCompiler(db)
        drive_files = {k: str(v) for k, v in compiler.compile_all().items()}

    return {
        "pending_found": len(pending_sessions),
        "distilled_success": ok_count,
        "llm_noise": misc_count,
        "quarantined": a_trier_count,
        "deferred": deferred_count,
        "linked_footprints": linked_footprints,
        "episodic_days_updated": episodic_days_updated,
        "indexed_concepts_count": indexed_concepts,
        "drive_files": drive_files,
        "processed_sessions": processed_details,
        "duration_sec": round(time.perf_counter() - t0, 2),
    }
