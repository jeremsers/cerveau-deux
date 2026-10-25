"""
Digestion nocturne des vidéos YouTube vraiment regardées (v0.7.2).

Une vidéo est « vraiment regardée » si au moins YOUTUBE_DEEP_WATCH_PCT % de sa durée a été vu, ou
YOUTUBE_DEEP_WATCH_MIN_SEC secondes d'affilée. Sa transcription (piste de sous-titres du lecteur,
envoyée par l'extension) est digérée par le 12B en fiche `04_Sources/YouTube/video-….md`
(`origin: [youtube_watched]`), indexée dans la table LanceDB `sources`.

Repli optionnel, désactivé par défaut : si YOUTUBE_TRANSCRIPT_API_FALLBACK est activé et que le
paquet `youtube-transcript-api` est installé, la transcription d'une vidéo regardée sans
sous-titres reçus est demandée à YouTube (requête réseau).
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from src.config import normalize_to_macro_topic, settings
from src.consolidators.reading_digest import (
    ReadingDigestSchema,
    _allowed_taxonomy_block,
    _link_label,
    _slugify,
)
from src.database.db_manager import DBManager
from src.llm.ollama_client import VRAMInsufficientError, llm_client
from src.llm.prompts import PROMPT_VIDEO_DIGEST_SYSTEM, PROMPT_VIDEO_DIGEST_USER, build_sub_topic_rule
from src.utils.markdown_io import ConceptFrontmatter, ParsedConceptNote, parse_concept_file, taxonomy_frontmatter, write_concept_file

logger = logging.getLogger("Exocortex.VideoDigest")

TRANSCRIPT_PROMPT_CHARS = 14000
VIDEO_PREFIX = "video-"


def fetch_transcript_fallback(video_id: str) -> Optional[Dict[str, str]]:
    """Repli réseau optionnel via youtube-transcript-api ; None s'il est désactivé, absent ou en échec."""
    if not settings.YOUTUBE_TRANSCRIPT_API_FALLBACK:
        return None
    try:
        from youtube_transcript_api import YouTubeTranscriptApi  # type: ignore
    except ImportError:
        logger.info("youtube-transcript-api non installé : repli de transcription ignoré.")
        return None
    try:
        api = YouTubeTranscriptApi()
        fetched = api.fetch(video_id, languages=list(settings.YOUTUBE_TRANSCRIPT_LANGUAGES))
        text = " ".join(snippet.text for snippet in fetched).strip()
        return {"text": text, "language": getattr(fetched, "language_code", "")} if text else None
    except Exception as exc:
        logger.info("Transcription YouTube indisponible pour %s : %s", video_id, exc)
        return None


def _video_path(video: Dict[str, Any], title: str):
    base = f"{VIDEO_PREFIX}{_slugify(title)}"
    candidate = settings.YOUTUBE_SOURCES_DIR / f"{base}.md"
    counter = 2
    while candidate.exists():
        try:
            if (parse_concept_file(candidate).frontmatter.model_extra or {}).get("video_id") == video["video_id"]:
                return candidate
        except Exception:
            pass
        candidate = settings.YOUTUBE_SOURCES_DIR / f"{base}-{counter}.md"
        counter += 1
    return candidate


def write_video_note(video: Dict[str, Any], digest: ReadingDigestSchema, macro: str, sub_topic: Optional[str], entities: List[str]) -> str:
    settings.YOUTUBE_SOURCES_DIR.mkdir(parents=True, exist_ok=True)
    title = digest.title.strip() or video.get("title") or video["video_id"]
    path = _video_path(video, title)
    watched_min = round((video.get("watch_watched_sec") or 0) / 60)
    pct = round(video.get("watch_watched_pct") or 0)
    day = str(video.get("watch_first_watched") or video.get("transcript_received_at") or datetime.now())[:10]
    body = ["### L'essentiel", *[f"- {p.strip()}" for p in digest.key_points if p.strip()], "", "### Source",
            f"[{_link_label(video.get('title') or title)}](<https://www.youtube.com/watch?v={video['video_id']}>)"
            + (f" — {video['channel']}" if video.get("channel") else "")]
    fm = ConceptFrontmatter(
        id=f"yt-{video['video_id']}",
        title=title,
        type="source",
        origin=["youtube_watched"],
        semantic_topic=macro,
        tags=["video", "youtube"],
        **taxonomy_frontmatter(sub_topic, entities),
        created_at=day,
        updated_at=datetime.now().strftime("%Y-%m-%d"),
        total_time_invested_min=watched_min,
        summary_1_line=digest.summary_1_line.strip(),
        url=f"https://www.youtube.com/watch?v={video['video_id']}",
        video_id=video["video_id"],
        channel=video.get("channel") or "",
        watched_pct=pct,
    )
    telemetry = [
        "> [!abstract]- Généalogie & Télémétrie (Généré par l'Exocortex)",
        f"> - **Visionnage réel :** {watched_min} min, {pct} % de la vidéo",
        f"> - **Transcription :** {video.get('transcript_source') or 'inconnue'} ({video.get('transcript_language') or '?'})",
    ]
    write_concept_file(ParsedConceptNote(frontmatter=fm, title_h1=title, body="\n".join(body), telemetry_lines=telemetry, file_path=path), path)
    return path.stem


def digest_watched_videos(db: DBManager, use_llm: bool = True) -> Dict[str, int]:
    """Digère au plus YOUTUBE_DIGEST_MAX_PER_NIGHT vidéos vraiment regardées dont la transcription est disponible."""
    stats = {"digested": 0, "skipped": 0, "failed": 0, "not_deep": 0, "fallback": 0}
    limit = settings.YOUTUBE_DIGEST_MAX_PER_NIGHT

    for missing in db.get_deep_watched_without_transcript(limit=limit):
        fallback = fetch_transcript_fallback(missing["video_id"])
        if fallback:
            db.upsert_youtube_transcript(missing["video_id"], missing["url"], missing["title"] or "", missing["channel"] or "",
                                         fallback["text"][: settings.YOUTUBE_TRANSCRIPT_MAX_CHARS], fallback["language"], "transcript_api")
            stats["fallback"] += 1

    # Plus de candidates que le plafond : celles dont le visionnage n'est pas qualifié sont passées
    videos = db.get_pending_youtube_videos(limit=limit * 5)
    if not videos or not use_llm or not llm_client.is_alive():
        return stats
    try:
        for video in videos:
            if stats["digested"] + stats["skipped"] + stats["failed"] >= limit:
                break
            if not db.is_deep_watch(video["video_id"]):
                # Visionnage pas (encore) qualifié : réévalué chaque nuit jusqu'à l'expiration de la transcription
                stats["not_deep"] += 1
                continue
            prompt = PROMPT_VIDEO_DIGEST_USER.format(
                allowed_taxonomy=_allowed_taxonomy_block(),
                sub_topic_rule=build_sub_topic_rule(db.format_sub_topics_for_prompt()),
                watched_min=round((video.get("watch_watched_sec") or 0) / 60),
                watched_pct=round(video.get("watch_watched_pct") or 0),
                title=video.get("title") or "",
                channel=video.get("channel") or "",
                transcript=(video.get("transcript") or "")[:TRANSCRIPT_PROMPT_CHARS],
            )
            try:
                digest = llm_client.generate_structured(
                    prompt=prompt,
                    response_model=ReadingDigestSchema,
                    system=PROMPT_VIDEO_DIGEST_SYSTEM,
                    model=settings.MODEL_FAST_VISION,
                    keep_alive="5m",
                    enable_thinking=False,
                    num_predict=2048,
                )
            except VRAMInsufficientError:
                raise
            except Exception as exc:
                logger.warning("Digestion de la vidéo %s impossible : %s", video["video_id"], exc)
                db.mark_youtube_video(video["video_id"], "failed")
                stats["failed"] += 1
                continue
            macro = normalize_to_macro_topic(digest.semantic_topic)
            if not digest.is_worth_keeping:
                db.mark_youtube_video(video["video_id"], "skipped", semantic_topic=macro, summary=digest.summary_1_line)
                stats["skipped"] += 1
                continue
            sub_topic, entities = db.resolve_taxonomy(macro, digest.sub_topic, digest.entities)
            slug = write_video_note(video, digest, macro, sub_topic, entities)
            db.mark_youtube_video(video["video_id"], "digested", macro, sub_topic, entities, digest.summary_1_line, slug)
            stats["digested"] += 1
    except VRAMInsufficientError as exc:
        logger.warning("VRAM insuffisante pour la digestion des vidéos (%s) : reprise la nuit suivante.", exc)
    finally:
        llm_client.unload_model(settings.MODEL_FAST_VISION)
    logger.info("Vidéos digérées : %d, écartées : %d, non regardées en profondeur : %d.", stats["digested"], stats["skipped"], stats["not_deep"])
    return stats
