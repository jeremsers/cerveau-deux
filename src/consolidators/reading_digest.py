"""
Passe nocturne « Lectures » (v0.7.1).

Les pages réellement lues (contenu principal extrait localement par l'extension après une minute
de lecture active) sont digérées par le 12B : résumé, points clés, pilier, sous-domaine et entités.
Chaque page retenue devient une fiche source dans `04_Sources/Web/` (et non dans `02_Concepts/`,
réservé à vos réflexions), indexée dans la table LanceDB `sources`. Le journal du jour reçoit une
section `lectures` avec les pages lues et les passages surlignés. Le texte brut est effacé après
WEB_CONTENT_RETENTION_DAYS jours.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional

from pydantic import BaseModel, Field

from src.config import AUTHORIZED_SEMANTIC_TOPICS, normalize_to_macro_topic, settings
from src.database.db_manager import DBManager
from src.llm.ollama_client import VRAMInsufficientError, llm_client
from src.llm.prompts import PROMPT_READING_DIGEST_SYSTEM, PROMPT_READING_DIGEST_USER, build_sub_topic_rule
from src.utils.episodic_journal import SECTION_READINGS, write_journal_section
from src.utils.markdown_io import ConceptFrontmatter, ParsedConceptNote, parse_concept_file, taxonomy_frontmatter, write_concept_file

logger = logging.getLogger("Exocortex.ReadingDigest")

PAGE_TEXT_PROMPT_CHARS = 12000
SOURCE_PREFIX = "lecture-"


class ReadingDigestSchema(BaseModel):
    """Sortie structurée de la digestion d'une page lue."""
    is_worth_keeping: bool = Field(description="False si la page n'a pas de contenu de fond (connexion, liste, accueil, erreur).")
    title: str = Field(description="Titre précis de ce que la page traite (peut reprendre le titre de la page s'il est clair).")
    summary_1_line: str = Field(description="Ce que la page apporte, en une phrase dense.")
    key_points: List[str] = Field(default_factory=list, description="3 à 6 points clés, faits, méthodes ou arguments précis.")
    semantic_topic: str = Field(description="Exactement l'une des macro-catégories autorisées.")
    sub_topic: Optional[str] = Field(default=None, description="Sous-domaine précis dans le pilier, de préférence un existant.")
    entities: List[str] = Field(default_factory=list, description="0 à 5 entités nommées précises.")


def _slugify(text: str, max_len: int = 60) -> str:
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")[:max_len].strip("-") or "page"


def _link_label(text: str) -> str:
    """Libellé sûr dans un wikilink ou un lien Markdown (ni crochets ni barre verticale)."""
    return re.sub(r"\s+", " ", re.sub(r"[\[\]|]+", " ", text or "")).strip() or "Page"


def _allowed_taxonomy_block() -> str:
    return "\n".join(f"- `{k}` : {v}" for k, v in AUTHORIZED_SEMANTIC_TOPICS.items() if k != "A_Trier")


def _source_path(page: Dict[str, Any], title: str):
    """Chemin de la fiche source : stable pour une même URL, suffixé en cas d'homonymie."""
    base = f"{SOURCE_PREFIX}{_slugify(title)}"
    candidate = settings.WEB_SOURCES_DIR / f"{base}.md"
    counter = 2
    while candidate.exists():
        try:
            if (parse_concept_file(candidate).frontmatter.model_extra or {}).get("url") == page["url"]:
                return candidate
        except Exception:
            pass
        candidate = settings.WEB_SOURCES_DIR / f"{base}-{counter}.md"
        counter += 1
    return candidate


def write_source_note(
    page: Dict[str, Any],
    digest: ReadingDigestSchema,
    macro: str,
    sub_topic: Optional[str],
    entities: List[str],
    highlights: List[Dict[str, Any]],
) -> str:
    """Écrit la fiche source `04_Sources/Web/lecture-….md` et retourne son slug."""
    settings.WEB_SOURCES_DIR.mkdir(parents=True, exist_ok=True)
    title = digest.title.strip() or page.get("title") or page["url"]
    path = _source_path(page, title)
    read_day = str(page["first_seen"])[:10]
    active_min = round((page.get("active_sec") or 0) / 60)
    scroll = round(page.get("max_scroll_pct") or 0)

    body = ["### L'essentiel", *[f"- {p.strip()}" for p in digest.key_points if p.strip()]]
    if highlights:
        body += ["", "### Passages surlignés"]
        for h in highlights:
            how = "copié" if h.get("trigger") == "copy" else "sélectionné"
            body += [f"> {h['text']}", f"> — {how} le {str(h['timestamp'])[:16]}", ""]
    byline = f", {page['byline']}" if page.get("byline") else ""
    body += ["", "### Source", f"[{_link_label(page.get('title') or title)}](<{page['url']}>) — {page.get('domain') or ''}{byline}"]

    fm = ConceptFrontmatter(
        id=f"web-{page['id']}",
        title=title,
        type="source",
        origin=["web_read"],
        semantic_topic=macro,
        tags=["lecture", _slugify(page.get("domain") or "web", 40)],
        **taxonomy_frontmatter(sub_topic, entities),
        created_at=read_day,
        updated_at=datetime.now().strftime("%Y-%m-%d"),
        total_time_invested_min=active_min,
        summary_1_line=digest.summary_1_line.strip(),
        url=page["url"],
        domain=page.get("domain") or "",
        scroll_pct=scroll,
    )
    telemetry = [
        "> [!abstract]- Généalogie & Télémétrie (Généré par l'Exocortex)",
        f"> - **Lecture active :** {active_min} min, {scroll} % de la page parcourus",
        f"> - **Lue le :** {read_day} ({page.get('visits') or 1} visite(s))",
        f"> - **Passages surlignés :** {len(highlights)}",
    ]
    write_concept_file(ParsedConceptNote(frontmatter=fm, title_h1=title, body="\n".join(body).strip(), telemetry_lines=telemetry, file_path=path), path)
    return path.stem


def digest_pending_pages(db: DBManager, use_llm: bool = True, max_pages: Optional[int] = None) -> Dict[str, int]:
    """
    Digère au plus WEB_DIGEST_MAX_PER_NIGHT pages en attente. Sans LLM (mode CPU, Ollama absent),
    les pages restent en attente pour la nuit suivante (dans la limite de la rétention du texte).
    """
    stats = {"digested": 0, "skipped": 0, "failed": 0, "pending": 0}
    pages = db.get_pending_web_pages(limit=max_pages or settings.WEB_DIGEST_MAX_PER_NIGHT)
    if not pages:
        return stats
    if not use_llm or not llm_client.is_alive():
        stats["pending"] = len(pages)
        logger.info("Lectures : %d page(s) en attente, digestion reportée (LLM indisponible).", len(pages))
        return stats

    try:
        for page in pages:
            highlights = db.get_web_highlights_for_url(page["url"])
            highlights_block = "\n".join(f"- « {h['text'][:400]} »" for h in highlights) or "(aucun)"
            prompt = PROMPT_READING_DIGEST_USER.format(
                allowed_taxonomy=_allowed_taxonomy_block(),
                sub_topic_rule=build_sub_topic_rule(db.format_sub_topics_for_prompt()),
                date_str=str(page["first_seen"])[:10],
                active_min=round((page.get("active_sec") or 0) / 60),
                scroll_pct=round(page.get("max_scroll_pct") or 0),
                title=page.get("title") or "",
                domain=page.get("domain") or "",
                highlights_block=highlights_block,
                page_text=(page.get("text") or "")[:PAGE_TEXT_PROMPT_CHARS],
            )
            try:
                digest = llm_client.generate_structured(
                    prompt=prompt,
                    response_model=ReadingDigestSchema,
                    system=PROMPT_READING_DIGEST_SYSTEM,
                    model=settings.MODEL_FAST_VISION,
                    keep_alive="5m",
                    enable_thinking=False,
                    num_predict=2048,
                )
            except VRAMInsufficientError:
                raise
            except Exception as exc:
                logger.warning("Digestion de la page %s impossible : %s", page["url"], exc)
                db.mark_web_page_digested(page["id"], "failed")
                stats["failed"] += 1
                continue

            macro = normalize_to_macro_topic(digest.semantic_topic)
            if not digest.is_worth_keeping:
                db.mark_web_page_digested(page["id"], "skipped", semantic_topic=macro, summary=digest.summary_1_line)
                stats["skipped"] += 1
                continue
            seen = datetime.strptime(str(page["first_seen"])[:19], "%Y-%m-%d %H:%M:%S")
            sub_topic, entities = db.resolve_taxonomy(macro, digest.sub_topic, digest.entities, seen)
            slug = write_source_note(page, digest, macro, sub_topic, entities, highlights)
            db.mark_web_page_digested(page["id"], "digested", macro, sub_topic, entities, digest.summary_1_line, slug)
            stats["digested"] += 1
    except VRAMInsufficientError as exc:
        logger.warning("VRAM insuffisante pour la digestion des lectures (%s) : reprise la nuit suivante.", exc)
    finally:
        llm_client.unload_model(settings.MODEL_FAST_VISION)

    if stats["digested"]:
        try:
            from src.database.vector_store import get_sources_store

            get_sources_store().sync_all_concepts(settings.SOURCES_DIR, recursive=True)
        except Exception as exc:
            logger.warning("Indexation LanceDB des sources reportée : %s", exc)
    logger.info("Lectures digérées : %d, écartées : %d, en échec : %d.", stats["digested"], stats["skipped"], stats["failed"])
    return stats


def render_readings_section(
    pages: List[Dict[str, Any]],
    highlights: List[Dict[str, Any]],
    slug_by_url: Dict[str, str],
    videos: Optional[List[Dict[str, Any]]] = None,
) -> str:
    """Section `lectures` d'un journal : pages lues, vidéos regardées (v0.7.2) et passages surlignés."""
    lines = ["## 📚 Lectures & surlignages", ""]
    for p in pages:
        minutes = round((p.get("active_sec") or 0) / 60)
        meta = f"{p.get('domain') or ''} · {minutes} min · {round(p.get('max_scroll_pct') or 0)} %"
        label = _link_label(p.get("title") or p["url"])
        if p.get("note_slug"):
            lines.append(f"- [[{p['note_slug']}|{label}]] — {meta} — {p.get('summary') or ''}".rstrip(" —"))
        else:
            state = {"pending": "en attente de digestion", "skipped": "sans contenu de fond", "failed": "digestion en échec",
                     "expired": "texte expiré"}.get(p.get("status"), p.get("status") or "")
            lines.append(f"- [{label}](<{p['url']}>) — {meta} ({state})")
    if videos:
        lines += ["", "### Vidéos regardées", ""]
        for v in videos:
            meta = f"{v.get('channel') or 'YouTube'} · {round((v.get('watched_sec') or 0) / 60)} min · {round(v.get('watched_pct') or 0)} %"
            label = _link_label(v.get("title") or v["video_id"])
            if v.get("note_slug"):
                lines.append(f"- [[{v['note_slug']}|{label}]] — {meta} — {v.get('summary') or ''}".rstrip(" —"))
            else:
                lines.append(f"- [{label}](<https://www.youtube.com/watch?v={v['video_id']}>) — {meta}")
    if highlights:
        lines += ["", "### Passages surlignés", ""]
        for h in highlights:
            text = h["text"] if len(h["text"]) <= 300 else h["text"][:300].rstrip() + "…"
            source = slug_by_url.get(h["url"])
            ref = f"[[{source}|{_link_label(h.get('title') or h['url'])}]]" if source else f"[{_link_label(h.get('title') or h['url'])}](<{h['url']}>)"
            how = "copié" if h.get("trigger") == "copy" else "sélectionné"
            lines += [f"> {text}", f"> — {ref} · {how} à {str(h['timestamp'])[11:16]}", ""]
    return "\n".join(lines).strip()


def write_readings_sections(db: DBManager, dates: Iterable[str]) -> int:
    """(Ré)écrit la section `lectures` du journal de chaque date ayant des pages lues ou des surlignages."""
    written = 0
    for day in sorted(set(dates)):
        pages = db.get_web_pages_for_date(day)
        highlights = db.get_web_highlights(day)
        videos = db.get_videos_watched_on(day)
        if not pages and not highlights and not videos:
            continue
        slug_by_url = {p["url"]: p["note_slug"] for p in pages if p.get("note_slug")}
        for h in highlights:
            if h["url"] not in slug_by_url:
                known = db.get_web_page_by_url(h["url"])
                if known and known.get("note_slug"):
                    slug_by_url[h["url"]] = known["note_slug"]
        write_journal_section(day, SECTION_READINGS, render_readings_section(pages, highlights, slug_by_url, videos), source="browser_extension")
        written += 1
    return written


def run_reading_pass(db: DBManager, use_llm: bool = True, now: Optional[datetime] = None) -> Dict[str, int]:
    """Passe nocturne complète : digestion, sections de journal sur la période de rétention, purge du texte brut."""
    from src.consolidators.video_digest import digest_watched_videos

    now = now or datetime.now()
    stats = digest_pending_pages(db, use_llm=use_llm)
    db.link_video_sessions_to_footprints()
    videos = digest_watched_videos(db, use_llm=use_llm)
    stats["videos_digested"] = videos["digested"]
    if videos["digested"]:
        try:
            from src.database.vector_store import get_sources_store

            get_sources_store().sync_all_concepts(settings.SOURCES_DIR, recursive=True)
        except Exception as exc:
            logger.warning("Indexation LanceDB des vidéos reportée : %s", exc)
    cutoff = (now - timedelta(days=settings.WEB_CONTENT_RETENTION_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    dates = set(db.get_web_activity_dates(since=cutoff[:10])) | set(db.get_video_watch_dates(since=cutoff[:10]))
    stats["journals"] = write_readings_sections(db, dates)
    stats["purged"] = db.purge_web_page_texts(older_than=cutoff) + db.purge_youtube_transcripts(older_than=cutoff)
    return stats
