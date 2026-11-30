"""
Consolidation de la taxonomie fractale (v0.6.1).

- Rétro-classification : précise le sous-domaine et les entités de l'historique déjà classé au
  niveau 1 (activités, sessions distillées, rafales Search/YouTube), par lots, reprenable.
- Consolidation hebdomadaire : fusion des sous-domaines quasi-doublons (mots racinisés, puis
  similarité bge-m3), archivage des sous-domaines vides, unification des entités singulier/pluriel.
- Document `00_Meta/Taxonomie_Tags.md` à deux niveaux, avec le journal des fusions.
"""

from __future__ import annotations

import json
import logging
import math
from contextlib import nullcontext
from datetime import date, datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional, Tuple

from pydantic import BaseModel, Field

from src.config import (
    AUTHORIZED_SEMANTIC_TOPICS,
    SUB_TOPIC_FALLBACK,
    _sub_topic_signature,
    settings,
    stem_token,
    text_tokens,
)
from src.database.db_manager import DBManager
from src.llm.ollama_client import VRAMBusyError, VRAMInsufficientError, llm_client
from src.llm.prompts import PROMPT_TAXONOMY_BACKFILL_SYSTEM, PROMPT_TAXONOMY_BACKFILL_USER, build_sub_topic_rule
from src.utils.atomic_io import atomic_write_text

logger = logging.getLogger("Exocortex.TaxonomyConsolidator")

BACKFILL_KINDS = ("activity", "session", "cluster")
BACKFILL_BATCH_SIZE = 20
TAXONOMY_TITLE = "# Taxonomie Maîtresse des Tags (Liste Fermée)"


class BackfillItem(BaseModel):
    item_id: str = Field(description="Numéro de l'élément, tel qu'indiqué entre crochets")
    sub_topic: Optional[str] = Field(default=None, description="Sous-domaine précis dans le pilier de l'élément")
    entities: List[str] = Field(default_factory=list, description="0 à 5 entités nommées précises")


class BackfillBatch(BaseModel):
    items: List[BackfillItem] = Field(default_factory=list)


# ==============================================================================
# RÉTRO-CLASSIFICATION
# ==============================================================================

def cpu_match_sub_topic(text: str, existing: Iterable[str]) -> Optional[str]:
    """
    Repli sans LLM : retient le sous-domaine existant dont tous les mots (racinisés) figurent
    dans le texte ; à égalité, le plus spécifique (le plus de mots). Aucun sous-domaine créé.
    """
    words = {stem_token(t) for t in text_tokens(text)}
    best, best_len = None, 0
    for name in existing:
        if name == SUB_TOPIC_FALLBACK:
            continue
        sig = {stem_token(t) for t in _sub_topic_signature(name)}
        if sig and sig <= words and len(sig) > best_len:
            best, best_len = name, len(sig)
    return best


def _propose_with_llm(db: DBManager, batch: List[Dict[str, Any]]) -> Dict[str, BackfillItem]:
    items_block = "\n".join(
        f"- [{i}] ({item['semantic_topic']}) {(item.get('text') or '')[:400]}" for i, item in enumerate(batch)
    )
    res = llm_client.generate_structured(
        prompt=PROMPT_TAXONOMY_BACKFILL_USER.format(
            sub_topic_rule=build_sub_topic_rule(db.format_sub_topics_for_prompt()),
            items_block=items_block,
        ),
        response_model=BackfillBatch,
        system=PROMPT_TAXONOMY_BACKFILL_SYSTEM,
        model=settings.MODEL_FAST_VISION,
        keep_alive="5m",
        enable_thinking=False,
        num_predict=4096,
    )
    return {str(it.item_id).strip("[] "): it for it in res.items}


def backfill_taxonomy(db: DBManager, max_items: Optional[int] = None, use_llm: bool = True) -> Dict[str, int]:
    """
    Reclasse aux niveaux 2 et 3 l'historique déjà rangé dans un pilier, par lots de
    BACKFILL_BATCH_SIZE éléments et au plus `max_items` éléments (TAXONOMY_BACKFILL_MAX_PER_RUN).
    Un élément sans proposition exploitable (oublié par le modèle, intitulé générique, lot en échec)
    reste à classer pour le prochain passage. Sans LLM (ou GPU occupé) : seuls les éléments dont le
    texte contient un sous-domaine existant sont rattachés. Chaque élément est enregistré dès qu'il est
    classé : une interruption (Ctrl+C) ne perd rien et le bilan est tout de même affiché.
    """
    from tqdm import tqdm

    budget = max_items if max_items is not None else settings.TAXONOMY_BACKFILL_MAX_PER_RUN
    stats = {"items": 0, "rows": 0, "llm_batches": 0, "cpu_matched": 0, "pending": 0, "interrupted": 0}
    labels = {"activity": "signatures d'activité", "session": "sessions de chat", "cluster": "rafales Search/YouTube"}
    llm_ready = use_llm and llm_client.is_alive()
    session = llm_client.vram_session() if llm_ready else nullcontext()
    try:
        session.__enter__()
    except VRAMBusyError as exc:
        logger.warning("%s Rétro-classification sans LLM.", exc)
        llm_ready, session = False, nullcontext()

    try:
        for kind in BACKFILL_KINDS:
            if budget <= 0:
                break
            candidates = db.get_taxonomy_backfill_candidates(kind, limit=budget)
            budget -= len(candidates)
            if not candidates:
                continue
            logger.info("Rétro-classification : %d %s à traiter (%s).", len(candidates), labels[kind],
                        "modèle local" if llm_ready else "correspondance CPU seulement")
            progress = tqdm(total=len(candidates), desc=f"Rétro-classification ({labels[kind]})", unit="élément")
            for start in range(0, len(candidates), BACKFILL_BATCH_SIZE):
                batch = candidates[start:start + BACKFILL_BATCH_SIZE]
                proposals: Dict[str, BackfillItem] = {}
                llm_answered = False
                if llm_ready:
                    try:
                        proposals = _propose_with_llm(db, batch)
                        llm_answered = True
                        stats["llm_batches"] += 1
                    except VRAMInsufficientError as exc:
                        logger.warning("VRAM insuffisante pour la rétro-classification (%s) : suite sans LLM.", exc)
                        llm_ready = False
                    except Exception as exc:
                        logger.warning("Lot de rétro-classification en échec (%s) : repris au prochain passage.", exc)
                for i, item in enumerate(batch):
                    macro = item["semantic_topic"]
                    prop = proposals.get(str(i))
                    if prop:
                        raw_sub, raw_entities = prop.sub_topic, prop.entities
                    elif llm_answered:
                        raw_sub, raw_entities = None, []
                    else:
                        existing = [r["sub_topic"] for r in db.get_sub_topics(macro)]
                        raw_sub, raw_entities = cpu_match_sub_topic(item.get("text") or "", existing), []
                        if raw_sub:
                            stats["cpu_matched"] += 1
                    sub, entities = db.resolve_taxonomy(macro, raw_sub, raw_entities) if raw_sub else (None, [])
                    if not sub:
                        stats["pending"] += 1
                        # Vu par le modèle sans résultat : compté, pour que la file avance (v0.9.5, I7)
                        if llm_answered:
                            db.record_backfill_attempt(kind, item["item_key"])
                        continue
                    stats["rows"] += db.apply_taxonomy_backfill(kind, item, sub, entities)
                    stats["items"] += 1
                progress.update(len(batch))
            progress.close()
    except KeyboardInterrupt:
        stats["interrupted"] = 1
        logger.warning("Rétro-classification interrompue : les éléments déjà classés sont enregistrés, la suite reprendra au prochain lancement.")
    finally:
        session.__exit__(None, None, None)
        if llm_ready:
            llm_client.unload_model(settings.MODEL_FAST_VISION)

    logger.info(
        "Rétro-classification : %d élément(s) (%d ligne(s)), %d lot(s) LLM, %d rattachement(s) CPU, %d en attente.",
        stats["items"], stats["rows"], stats["llm_batches"], stats["cpu_matched"], stats["pending"],
    )
    return stats


# ==============================================================================
# CONSOLIDATION HEBDOMADAIRE
# ==============================================================================

def _stemmed_signature(name: str) -> set:
    return {stem_token(t) for t in _sub_topic_signature(name)}


def _cosine(a: List[float], b: List[float]) -> float:
    num = sum(x * y for x, y in zip(a, b))
    den = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return num / den if den else 0.0


def consolidate_sub_topics(db: DBManager, use_embeddings: bool = True, now: Optional[datetime] = None) -> Dict[str, int]:
    """
    Fusionne les quasi-doublons de chaque pilier (le moins utilisé rejoint le plus utilisé) :
    mots racinisés identiques ou Jaccard >= 0.5, sinon similarité cosinus bge-m3 >=
    SUB_TOPIC_MERGE_SIMILARITY. Archive ensuite les sous-domaines sans aucun élément rattaché
    depuis SUB_TOPIC_ARCHIVE_DAYS jours.
    """
    now = now or datetime.now()
    stats = {"merged": 0, "archived": 0}
    usage = db.get_sub_topic_usage()
    embeddings_ok = use_embeddings and llm_client.is_alive()
    vectors: Dict[str, List[float]] = {}

    def vector(name: str) -> Optional[List[float]]:
        nonlocal embeddings_ok
        if not embeddings_ok:
            return None
        if name not in vectors:
            try:
                vectors[name] = llm_client.generate_embeddings(name.replace("_", " "), keep_alive="5m")
            except Exception as exc:
                logger.warning("Embeddings indisponibles pour la consolidation des sous-domaines (%s).", exc)
                embeddings_ok = False
                return None
        return vectors[name]

    by_macro: Dict[str, List[str]] = {}
    for row in db.get_sub_topics():
        if row["sub_topic"] != SUB_TOPIC_FALLBACK:
            by_macro.setdefault(row["macro_topic"], []).append(row["sub_topic"])

    for macro, names in by_macro.items():
        ordered = sorted(names, key=lambda n: (-usage.get((macro, n), 0), n))
        absorbed: set = set()
        for i, keeper in enumerate(ordered):
            if keeper in absorbed:
                continue
            for other in ordered[i + 1:]:
                if other in absorbed:
                    continue
                a, b = _stemmed_signature(keeper), _stemmed_signature(other)
                similar = bool(a and b) and (a == b or len(a & b) / len(a | b) >= 0.5)
                if not similar:
                    va, vb = vector(keeper), vector(other)
                    similar = va is not None and vb is not None and _cosine(va, vb) >= settings.SUB_TOPIC_MERGE_SIMILARITY
                if similar:
                    db.merge_sub_topic(macro, other, keeper, merged_at=now)
                    absorbed.add(other)
                    stats["merged"] += 1
                    logger.info("Sous-domaine fusionné : %s / %s -> %s", macro, other, keeper)

    if vectors:
        llm_client.unload_model(settings.MODEL_EMBEDDING)

    usage = db.get_sub_topic_usage()
    cutoff = (now - timedelta(days=settings.SUB_TOPIC_ARCHIVE_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    for row in db.get_sub_topics():
        if usage.get((row["macro_topic"], row["sub_topic"]), 0) == 0 and str(row["last_seen"]) < cutoff:
            if db.archive_sub_topic(row["macro_topic"], row["sub_topic"]):
                stats["archived"] += 1
    return stats


def consolidate_entities(db: DBManager) -> int:
    """Unifie les entités dont les clés ne diffèrent que par un pluriel (« agent » / « agents »)."""
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for ent in db.get_entities():
        groups.setdefault(stem_token(ent["entity_key"]), []).append(ent)
    merged = 0
    for members in groups.values():
        if len(members) < 2:
            continue
        keeper = max(members, key=lambda e: (e["mention_count"], -len(e["entity_key"])))
        for other in members:
            if other["entity_key"] != keeper["entity_key"] and db.merge_entities(keeper["entity_key"], other["entity_key"]):
                merged += 1
    return merged


def _state_path():
    return settings.SYSTEM_BUFFER_DIR / "taxonomy_state.json"


def _last_consolidation() -> Optional[date]:
    try:
        raw = json.loads(_state_path().read_text(encoding="utf-8")).get("last_consolidation")
        return datetime.strptime(raw, "%Y-%m-%d").date() if raw else None
    except (FileNotFoundError, ValueError, TypeError, AttributeError):
        return None


def maintain_taxonomy(
    db: DBManager,
    use_embeddings: bool = True,
    today: Optional[date] = None,
    force: bool = False,
    capture_snapshot: bool = True,
) -> Dict[str, Any]:
    """
    Passe nocturne : consolidation tous les TAXONOMY_CONSOLIDATION_INTERVAL_DAYS jours (ou si
    `force`), puis réécriture du document de taxonomie à deux niveaux (chaque nuit, CPU).
    """
    today = today or date.today()
    last = _last_consolidation()
    result: Dict[str, Any] = {"consolidated": False}
    if force or last is None or (today - last).days >= settings.TAXONOMY_CONSOLIDATION_INTERVAL_DAYS:
        result.update(consolidate_sub_topics(db, use_embeddings=use_embeddings, now=datetime.combine(today, datetime.min.time())))
        result["entities_merged"] = consolidate_entities(db)
        result["consolidated"] = True
        _state_path().write_text(json.dumps({"last_consolidation": today.isoformat()}), encoding="utf-8")
        if capture_snapshot:
            try:
                from apps.exocortex.storage import LanceDBAdapter, SnapshotManager

                snap_dt = datetime.combine(today, datetime.min.time())
                adapter = LanceDBAdapter(store_dir=settings.LANCEDB_DIR)
                snap = SnapshotManager(db=db, vector_adapter=adapter).create_snapshot(
                    trigger_type="consolidation",
                    now=snap_dt,
                    notes="Auto-snapshot post-consolidation taxonomique",
                )
                result["snapshot_id"] = snap.snapshot_id
            except Exception as snap_exc:
                logger.warning("Capture snapshot post-consolidation ignorée (non bloquant) : %s", snap_exc)
    write_taxonomy_document(db)
    return result


# ==============================================================================
# DOCUMENT 00_Meta/Taxonomie_Tags.md
# ==============================================================================

def render_taxonomy_markdown(
    db: Optional[DBManager] = None,
    exclude_topics: Iterable[str] = (),
    include_log: bool = True,
) -> str:
    """
    Taxonomie à deux niveaux : les 16 piliers fermés et, sous chacun, ses sous-domaines actifs
    (du plus au moins utilisé). Les piliers exclus (export Drive) n'affichent pas leur niveau 2.
    """
    excluded = set(exclude_topics)
    subs: Dict[str, List[Tuple[str, int]]] = {}
    merges: List[Dict[str, Any]] = []
    if db is not None:
        usage = db.get_sub_topic_usage()
        for row in db.get_sub_topics():
            subs.setdefault(row["macro_topic"], []).append((row["sub_topic"], usage.get((row["macro_topic"], row["sub_topic"]), 0)))
        if include_log:
            merges = [r for r in db.get_sub_topics(active_only=False) if r["status"] == "merged"]

    lines = [
        TAXONOMY_TITLE,
        "",
        f"Liste stricte des {len(AUTHORIZED_SEMANTIC_TOPICS)} `semantic_topic` autorisés pour le coffre Exocortex :",
        "",
    ]
    if subs:
        lines[-1:] = ["", "> Niveau 2 : sous-domaines de chaque pilier (nombre d'éléments rattachés), consolidés chaque semaine.", ""]
    for topic, desc in AUTHORIZED_SEMANTIC_TOPICS.items():
        lines.append(f"- **`{topic}`** : {desc}")
        if topic in excluded:
            continue
        for name, count in sorted(subs.get(topic, []), key=lambda x: (-x[1], x[0])):
            lines.append(f"  - `{name}` ({count})")
    if merges:
        lines += ["", "## Journal des fusions de sous-domaines", ""]
        for r in sorted(merges, key=lambda r: str(r.get("merged_at") or ""), reverse=True):
            if r["macro_topic"] in excluded:
                continue
            when = str(r.get("merged_at") or "")[:10] or "—"
            lines.append(f"- {when} : `{r['macro_topic']}` / `{r['sub_topic']}` → `{r['merged_into']}`")
    lines.append("")
    return "\n".join(lines)


def write_taxonomy_document(db: Optional[DBManager] = None) -> None:
    settings.TAXONOMIE_TAGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(settings.TAXONOMIE_TAGS_PATH, render_taxonomy_markdown(db))
