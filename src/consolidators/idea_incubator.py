"""
Incubateur d'idées zéro friction (v0.9.0).

Chaque nuit, les textes que vous avez écrits depuis le dernier passage — prompts aux IA (sessions live
et récentes), mémos vocaux, messages à vos proches (unités de pensée 0.8.2) — sont lus par le 12B, qui
en extrait les idées (projets, envies, hypothèses). Une idée déjà connue (similarité bge-m3, ou titre
proche) gagne une mention au lieu d'être dupliquée ; à IDEA_INCUBATION_MENTIONS mentions, elle passe de
« inbox » à « incubation ». Les open loops du bootloader arrivent ici aussi, au lieu de devenir des
tickets « radar ». La promotion en tâche Kanban se fait d'un clic depuis le Command Center.
"""

from __future__ import annotations

import json
import logging
import math
from datetime import datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional, Tuple

from pydantic import BaseModel, Field

from src.config import AUTHORIZED_SEMANTIC_TOPICS, normalize_to_macro_topic, settings, stem_token
from src.consolidators.social_semantics import STOPWORDS, words_of
from src.database.db_manager import DBManager
from src.llm.ollama_client import VRAMInsufficientError, llm_client
from src.llm.prompts import PROMPT_IDEA_EXTRACTION_SYSTEM, PROMPT_IDEA_EXTRACTION_USER, build_sub_topic_rule

logger = logging.getLogger("Exocortex.IdeaIncubator")

EXTRACTION_BATCH_SIZE = 10
TITLE_SIMILARITY = 0.6
KIND_LABELS = {"chat": "chat IA", "voice": "mémo vocal", "social": "message", "open_loop": "open loop du bootloader"}


class IdeaCandidate(BaseModel):
    title: str = Field(description="Titre court et précis de l'idée")
    pitch: str = Field(default="", description="Quoi et pourquoi, en deux phrases au plus")
    semantic_topic: str = Field(default="A_Trier", description="L'une des macro-catégories autorisées")
    sub_topic: Optional[str] = Field(default=None, description="Sous-domaine précis dans le pilier")
    entities: List[str] = Field(default_factory=list, description="0 à 5 entités nommées précises")


class IdeaExtractionItem(BaseModel):
    item_id: str
    ideas: List[IdeaCandidate] = Field(default_factory=list)


class IdeaExtractionBatch(BaseModel):
    items: List[IdeaExtractionItem] = Field(default_factory=list)


def _title_tokens(text: str) -> set:
    return {stem_token(w) for w in words_of(text) if w not in STOPWORDS and len(w) > 2}


def _cosine(a: List[float], b: List[float]) -> float:
    num = sum(x * y for x, y in zip(a, b))
    den = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return num / den if den else 0.0


_embedding_failed_at: Optional[datetime] = None


def _embedding(text: str) -> Optional[List[float]]:
    """Embedding bge-m3 ; après un échec, plus d'essai pendant une minute (dédoublonnage par titre seul)."""
    global _embedding_failed_at
    if _embedding_failed_at and datetime.now() - _embedding_failed_at < timedelta(minutes=1):
        return None
    try:
        return llm_client.generate_embeddings(text, keep_alive="5m")
    except Exception as exc:
        logger.debug("Embedding d'idée indisponible : %s", exc)
        _embedding_failed_at = datetime.now()
        return None


def find_duplicate(ideas: List[Dict[str, Any]], title: str, embedding: Optional[List[float]]) -> Optional[Dict[str, Any]]:
    """Idée existante équivalente : titre proche (mots racinisés) ou similarité bge-m3 suffisante."""
    tokens = _title_tokens(title)
    best, best_score = None, 0.0
    for idea in ideas:
        other = _title_tokens(idea["title"])
        if tokens and other and len(tokens & other) / len(tokens | other) >= TITLE_SIMILARITY:
            return idea
        if embedding and idea.get("embedding"):
            score = _cosine(embedding, idea["embedding"])
            if score >= settings.IDEA_DEDUP_SIMILARITY and score > best_score:
                best, best_score = idea, score
    return best


def add_idea(db: DBManager, candidate: IdeaCandidate, source: Dict[str, Any], seen_at: str, use_embeddings: bool = True,
             known: Optional[List[Dict[str, Any]]] = None) -> Tuple[int, bool]:
    """Ajoute une idée ou une mention d'idée existante ; retourne (identifiant, fusionnée)."""
    title = candidate.title.strip()[:160]
    pitch = candidate.pitch.strip()[:600]
    embedding = _embedding(f"{title}. {pitch}") if use_embeddings else None
    pool = known if known is not None else db.get_ideas(with_embeddings=True)
    duplicate = find_duplicate([i for i in pool if i["status"] != "archived"], title, embedding)
    if duplicate:
        db.add_idea_mention(duplicate["id"], source, seen_at, pitch=pitch, incubation_threshold=settings.IDEA_INCUBATION_MENTIONS)
        return duplicate["id"], True
    macro = normalize_to_macro_topic(candidate.semantic_topic)
    sub, entities = db.resolve_taxonomy(macro, candidate.sub_topic, candidate.entities)
    idea_id = db.insert_idea(title, pitch, macro, sub, entities, source, seen_at, embedding)
    if known is not None:
        known.append({"id": idea_id, "title": title, "status": "inbox", "embedding": embedding})
    return idea_id, False


def add_open_loops(db: DBManager, loops: Iterable[Any], date_str: str, use_embeddings: bool = True) -> Dict[str, int]:
    """Open loops du bootloader versés dans l'incubateur (source : la date de consolidation et le titre)."""
    stats = {"new": 0, "merged": 0}
    known = db.get_ideas(with_embeddings=True)
    for loop in loops:
        title = (getattr(loop, "title", "") or "").strip()
        if not title:
            continue
        candidate = IdeaCandidate(title=title, pitch=getattr(loop, "summary_pitch", "") or "", semantic_topic="A_Trier")
        source = {"kind": "open_loop", "ref": f"{date_str}:{title.lower()}", "date": date_str,
                  "excerpt": (getattr(loop, "summary_pitch", "") or title)[:200]}
        _, merged = add_idea(db, candidate, source, f"{date_str} 23:59:00", use_embeddings=use_embeddings, known=known)
        stats["merged" if merged else "new"] += 1
    if loops:
        llm_client.unload_model(settings.MODEL_EMBEDDING)
    return stats


def _allowed_taxonomy_block() -> str:
    return "\n".join(f"- `{k}` : {v}" for k, v in AUTHORIZED_SEMANTIC_TOPICS.items() if k != "A_Trier")


def extract_ideas(db: DBManager, limit: Optional[int] = None, now: Optional[datetime] = None) -> Dict[str, int]:
    """Lit les nouveaux textes (chats, mémos, messages) et en extrait les idées (LLM requis)."""
    now = now or datetime.now()
    limit = limit or settings.IDEA_SCAN_MAX_ITEMS_PER_NIGHT
    since = (now - timedelta(days=settings.IDEA_LOOKBACK_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    items = db.get_idea_chat_candidates(since, limit=limit)
    items += db.get_idea_social_candidates(limit=max(0, limit - len(items)))
    stats = {"texts": 0, "new": 0, "merged": 0}
    known = db.get_ideas(with_embeddings=True)
    for start in range(0, len(items), EXTRACTION_BATCH_SIZE):
        batch = items[start:start + EXTRACTION_BATCH_SIZE]
        texts = [it for it in batch if it["text"].strip()]
        block = "\n\n".join(f"[{i}] ({KIND_LABELS[it['kind']]}, {it['date'][:10]})\n{it['text']}" for i, it in enumerate(texts))
        if texts:
            try:
                res = llm_client.generate_structured(
                    prompt=PROMPT_IDEA_EXTRACTION_USER.format(
                        allowed_taxonomy=_allowed_taxonomy_block(),
                        sub_topic_rule=build_sub_topic_rule(db.format_sub_topics_for_prompt()),
                        items_block=block,
                    ),
                    response_model=IdeaExtractionBatch,
                    system=PROMPT_IDEA_EXTRACTION_SYSTEM,
                    model=settings.MODEL_FAST_VISION,
                    keep_alive="5m",
                    enable_thinking=False,
                    num_predict=4096,
                )
            except VRAMInsufficientError:
                raise
            except Exception as exc:
                logger.warning("Lot de l'incubateur non lu (%s) : repris la nuit suivante.", exc)
                continue
            for entry in res.items:
                idx = str(entry.item_id).strip("[] ")
                if not idx.isdigit() or int(idx) >= len(texts):
                    continue
                item = texts[int(idx)]
                for candidate in entry.ideas:
                    if len(candidate.title.strip()) < 4:
                        continue
                    source = {"kind": item["kind"], "ref": item["ref"], "date": item["date"][:10], "excerpt": item["text"][:200]}
                    _, merged = add_idea(db, candidate, source, item["date"], known=known)
                    stats["merged" if merged else "new"] += 1
        # Curseurs avancés seulement après lecture réussie du lot
        for it in batch:
            db.set_idea_cursor(it["kind"], it["ref"], it["cursor"])
        stats["texts"] += len(batch)
    return stats


def run_incubator_pass(db: DBManager, use_llm: bool = True) -> Dict[str, int]:
    """Passe nocturne de l'incubateur ; sans modèle, les textes attendent (curseurs inchangés)."""
    if not (use_llm and llm_client.is_alive()):
        return {"texts": 0, "new": 0, "merged": 0}
    try:
        stats = extract_ideas(db)
    except VRAMInsufficientError as exc:
        logger.warning("VRAM insuffisante pour l'incubateur (%s) : reprise la nuit suivante.", exc)
        stats = {"texts": 0, "new": 0, "merged": 0}
    finally:
        llm_client.unload_model(settings.MODEL_FAST_VISION)
        llm_client.unload_model(settings.MODEL_EMBEDDING)
    if stats["new"] or stats["merged"]:
        logger.info("Incubateur : %d idée(s) nouvelle(s), %d mention(s) d'idées connues, %d texte(s) lus.",
                    stats["new"], stats["merged"], stats["texts"])
    return stats


def promote_idea(db: DBManager, idea_id: int, project_id: str = "exocortex", kanban: Any = None) -> str:
    """Crée une tâche Kanban (statut « radar ») à partir d'une idée et la marque « promue »."""
    idea = db.get_idea(idea_id)
    if not idea:
        raise ValueError(f"Idée introuvable : {idea_id}")
    if idea["status"] == "promoted" and idea.get("promoted_task_id"):
        return idea["promoted_task_id"]
    if kanban is None:
        from src.consolidators.kanban_engine import kanban_engine as kanban
    sources = "\n".join(f"- {KIND_LABELS.get(s.get('kind'), s.get('kind'))} du {s.get('date')} : {s.get('excerpt', '')[:120]}"
                        for s in idea["sources"][-5:])
    pitch = f"{idea['pitch']}\n\nIdée mentionnée {idea['mentions']} fois depuis le {str(idea['first_seen'])[:10]}.\n{sources}".strip()
    task_id = kanban.create_task(
        project_id=project_id,
        title=idea["title"],
        component_tag=(idea.get("sub_topic") or "idee").lower(),
        summary_pitch=pitch,
        priority=2,
        complexity="M",
        initial_status="radar",
    )
    db.set_idea_status(idea_id, "promoted", promoted_task_id=task_id)
    return task_id


# ==============================================================================
# LANCEUR DE SESSION SOCRATIQUE (v0.9.1)
# ==============================================================================

SOCRATIC_SESSION_CONTRACT = """Tu es mon partenaire socratique pour faire mûrir une idée. Règles :
1. Une seule question à la fois, et attends ma réponse avant la suivante.
2. Commence par me faire préciser le problème réel que l'idée résout et pour qui.
3. Fais émerger mes hypothèses implicites, puis attaque la plus fragile avec mes propres positions passées (ci-dessous) quand elles la contredisent.
4. Ne valide jamais par politesse : si une réponse est floue, dis-le et reformule la question.
5. Parle comme moi (registre, longueur des phrases, vocabulaire décrits plus bas), sans imiter mes tics à outrance.
6. Quand je tape « bilan », rends une fiche de décision : l'idée reformulée, les hypothèses validées et fragiles, les objections non levées, le plus petit premier pas testable en moins de deux heures, et le critère qui me dirait d'abandonner."""


def _idea_query(idea: Dict[str, Any]) -> str:
    return f"{idea['title']}. {idea.get('pitch') or ''}".strip()


def find_ideas_by_text(db: DBManager, text: str, limit: int = 3) -> List[Dict[str, Any]]:
    """Idées actives dont le titre ou le pitch recoupe le texte (recouvrement de mots racinisés)."""
    query = _title_tokens(text)
    scored = []
    for idea in db.get_ideas():
        if idea["status"] == "archived":
            continue
        other = _title_tokens(_idea_query(idea))
        if query and other:
            score = len(query & other) / math.sqrt(len(query) * len(other))
            if score >= 0.3:
                scored.append((score, idea))
    return [i for _, i in sorted(scored, key=lambda p: -p[0])[:limit]]


def build_socratic_session_prompt(db: DBManager, idea: Dict[str, Any], graph_rag: Any = None,
                                  exclude_topics: Iterable[str] = ()) -> str:
    """
    Prompt prêt à coller dans une IA de conversation (motif du context pack Kanban) : contrat de session,
    l'idée et ses mentions, ce que vous avez déjà écrit, lu ou regardé sur le sujet (GraphRAG), vos
    positions liées, et comment vous pensez et écrivez (profil de style, lexique). `exclude_topics`
    (serveur MCP, v0.9.4) écarte fiches, sources et positions des catégories exclues.
    """
    excluded = set(exclude_topics)
    from src.consolidators.socratic_engine import _overlap, _tokens

    lines = ["# Session socratique — " + idea["title"], "", "## Contrat", "", SOCRATIC_SESSION_CONTRACT, "",
             "## L'idée", "", f"**{idea['title']}**", ""]
    if idea.get("pitch"):
        lines += [idea["pitch"], ""]
    if idea.get("semantic_topic"):
        lines.append(f"- Domaine : {idea['semantic_topic']}" + (f" / {idea['sub_topic']}" if idea.get("sub_topic") else ""))
    if idea.get("first_seen"):
        lines.append(f"- Mentionnée {idea.get('mentions', 1)} fois, du {str(idea['first_seen'])[:10]} au {str(idea['last_seen'])[:10]}")
    for s in idea.get("sources", [])[-8:]:
        lines.append(f"  - {KIND_LABELS.get(s.get('kind'), s.get('kind'))} du {s.get('date', '?')} : « {s.get('excerpt', '')[:240]} »")
    lines.append("")

    if graph_rag is not None:
        try:
            found = graph_rag.search_hybrid(_idea_query(idea), top_k=4, neighbor_k=2)
            notes = [n for n in found.get("primary_nodes", []) + found.get("linked_neighbors", [])
                     if n.get("semantic_topic") not in excluded]
            source_nodes = [n for n in found.get("source_nodes", []) if n.get("semantic_topic") not in excluded]
            if notes:
                lines += ["## Ce que j'ai déjà écrit sur le sujet (mes fiches)", ""]
                lines += [f"### {n.get('title')}\n{(n.get('excerpt') or '')[:500]}\n" for n in notes]
            if source_nodes:
                lines += ["## Ce que j'ai lu ou regardé sur le sujet", ""]
                lines += [f"- {s.get('title')} : {(s.get('excerpt') or '')[:300]}" for s in source_nodes]
                lines.append("")
        except Exception as exc:
            logger.warning("Recherche GraphRAG impossible pour la session socratique : %s", exc)

    query = _tokens(_idea_query(idea))
    beliefs = sorted(((b, _overlap(query, b["statement"])) for b in db.get_beliefs(status=None)
                      if b.get("semantic_topic") not in excluded), key=lambda p: -p[1])
    related = [b for b, score in beliefs if score >= 0.15][:8]
    if related:
        lines += ["## Mes positions passées liées", ""]
        for b in related:
            state = " (révisée depuis)" if b["status"] == "revised" else ""
            lines.append(f"- « {b['statement']} » — {b['stance']}, depuis le {str(b['first_seen'])[:10]}{state}")
        lines.append("")

    try:
        cache = json.loads((settings.SYSTEM_BUFFER_DIR / "social_style_cache.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        cache = {}
    if cache:
        lines += ["## Comment je pense et j'écris", ""]
        if cache.get("synthesis"):
            lines += [cache["synthesis"].strip(), ""]
        metrics = cache.get("metrics") or {}
        if metrics:
            lines.append(f"- Phrases de {metrics.get('avg_sentence_words')} mots en moyenne ; connecteurs favoris : "
                         + ", ".join(list((metrics.get("connectors_per_1000") or {}))[:5]))
        lexicon = [e for e in cache.get("lexicon") or [] if e.get("definition")][:15]
        if lexicon:
            lines.append("- Mon lexique : " + " ; ".join(f"« {e['expression']} » = {e['definition']}" for e in lexicon))
        lines.append("")
    lines += ["## Pour commencer", "", "Pose-moi ta première question."]
    return "\n".join(lines).rstrip() + "\n"
