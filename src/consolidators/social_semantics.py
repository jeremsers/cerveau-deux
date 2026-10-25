"""
Passe 2 des logs sociaux (v0.8.2) : sémantique, style, lexique et croyances.

1. **Unités de pensée** (CPU) : vos messages seulement (`is_me`), salves consécutives de moins de
   SOCIAL_BURST_MERGE_MIN minutes fusionnées, au moins SOCIAL_MIN_CHARS caractères ; liens seuls et
   messages logistiques écartés. Identifiant stable (premier message de la salve).
2. **Tagging à trois niveaux** (12B, par lots, SOCIAL_TAG_MAX_PER_NIGHT unités par nuit).
3. **Croyances** (12B, SOCIAL_BELIEF_MAX_PER_NIGHT unités par nuit) : prises de position explicites,
   datées, avec leurs sources ; une position contraire à une croyance existante la « révise ».
   Table `beliefs` et `00_Meta/Axiomes.md`.
4. **Profil de style** (`00_Meta/Profil_Style.md`) : mesures CPU, synthèse du 12B et « Gold Examples » ;
   **lexique personnel** (`00_Meta/Lexique_Personnel.md`) : expressions récurrentes de vos messages et
   de vos prompts, définies par le 12B. Régénérés tous les SOCIAL_STYLE_REFRESH_DAYS jours.

Sans LLM (mode CPU), les unités sont construites et les mesures calculées ; le reste attend la nuit suivante.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import re
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from statistics import median
from typing import Any, Dict, Iterable, List, Optional, Tuple

from pydantic import BaseModel, Field

from src.config import AUTHORIZED_SEMANTIC_TOPICS, normalize_to_macro_topic, settings
from src.database.db_manager import DBManager
from src.llm.ollama_client import VRAMInsufficientError, llm_client
from src.llm.prompts import (
    PROMPT_BELIEF_SYSTEM,
    PROMPT_BELIEF_USER,
    PROMPT_LEXICON_SYSTEM,
    PROMPT_LEXICON_USER,
    PROMPT_SOCIAL_TAG_SYSTEM,
    PROMPT_SOCIAL_TAG_USER,
    PROMPT_STYLE_SYSTEM,
    PROMPT_STYLE_USER,
    build_sub_topic_rule,
)
from src.utils.atomic_io import atomic_write_text

logger = logging.getLogger("Exocortex.SocialSemantics")

TAG_BATCH_SIZE = 15
BELIEF_BATCH_SIZE = 10
LEXICON_BATCH_SIZE = 20
LEXICON_MAX_ENTRIES = 60
LEXICON_MIN_COUNT = 5
LEXICON_MIN_DAYS = 3
BELIEF_SIMILARITY = 0.6

_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_WORD_RE = re.compile(r"[a-zàâäçéèêëîïôöùûüÿœæ0-9]+(?:['’][a-zàâäçéèêëîïôöùûüÿœæ]+)?", re.IGNORECASE)
_EMOJI_RE = re.compile("[\U0001F300-\U0001FAFF☀-➿]")

LOGISTICS_WORDS = {
    "rdv", "rendez", "arrive", "j'arrive", "arrivé", "arrivée", "dispo", "dispos", "heure", "heures", "bouchon", "bouchons",
    "train", "métro", "metro", "gare", "attends", "retard", "parking", "adresse", "appelle", "rappelle", "porte", "clé",
    "clés", "courses", "garé", "route", "minutes", "min", "bus", "tram", "bisous", "merci", "ok", "okay",
}
CONNECTORS = [
    "donc", "mais", "car", "parce que", "en fait", "du coup", "cependant", "néanmoins", "pourtant", "en effet", "ainsi",
    "d'ailleurs", "par contre", "alors", "sauf que", "au final", "justement", "autrement dit", "c'est-à-dire",
]
SLANG = {
    "genre", "trop", "grave", "ouf", "chelou", "wesh", "mdr", "ptdr", "lol", "jsp", "tkt", "frr", "ouais", "nan", "chaud",
    "osef", "perso", "cimer", "relou", "kiffe", "kiff", "zarbi", "bref", "vla", "jpp", "bg", "stylé", "frérot",
}
TECH_JARGON = {
    "api", "docker", "rust", "python", "llm", "vram", "gpu", "cpu", "backend", "frontend", "deploy", "commit", "merge", "git",
    "regex", "json", "sql", "script", "framework", "bug", "debug", "refacto", "prompt", "token", "tokens", "embedding",
    "embeddings", "cache", "latence", "thread", "async", "serveur", "kernel", "compiler", "compilateur", "pipeline", "rag",
    "modèle", "inference", "inférence", "dataset", "benchmark", "build", "runtime", "container", "kubernetes", "linux",
}
STOPWORDS = {
    "le", "la", "les", "un", "une", "des", "de", "du", "d'", "et", "ou", "à", "a", "au", "aux", "en", "dans", "sur", "pour",
    "par", "avec", "sans", "que", "qui", "quoi", "dont", "ce", "cet", "cette", "ces", "se", "sa", "son", "ses", "mon", "ma",
    "mes", "ton", "ta", "tes", "notre", "nos", "votre", "vos", "leur", "leurs", "je", "tu", "il", "elle", "on", "nous",
    "vous", "ils", "elles", "me", "te", "lui", "y", "ne", "pas", "plus", "est", "sont", "suis", "es", "être", "avoir", "ai",
    "as", "avons", "avez", "ont", "c'est", "j'ai", "qu'il", "qu'on", "il y", "ça", "ca", "si", "comme", "mais", "donc", "car",
    "the", "a", "of", "to", "and", "is", "in", "it", "that", "this", "i", "you", "on", "for", "with", "be", "are", "was",
}


# ==============================================================================
# 1. UNITÉS DE PENSÉE (CPU)
# ==============================================================================

def _ts(value: Any) -> datetime:
    return value if isinstance(value, datetime) else datetime.strptime(str(value)[:19], "%Y-%m-%d %H:%M:%S")


def words_of(text: str) -> List[str]:
    return [w.lower().replace("’", "'") for w in _WORD_RE.findall(text or "")]


def is_logistics(text: str) -> bool:
    """Message d'organisation (horaires, trajets, rendez-vous) : au moins 25 % de mots logistiques."""
    words = words_of(text)
    return bool(words) and sum(w in LOGISTICS_WORDS for w in words) / len(words) >= 0.25


def build_units(messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Unités de pensée d'une conversation à partir de ses messages triés (vos messages seulement)."""
    merge = timedelta(minutes=settings.SOCIAL_BURST_MERGE_MIN)
    units: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None

    def close(unit: Optional[Dict[str, Any]]) -> None:
        if not unit:
            return
        content = "\n".join(unit["parts"]).strip()
        meaningful = _URL_RE.sub("", content).strip()
        if len(meaningful) < 20 or len(content) < settings.SOCIAL_MIN_CHARS or is_logistics(meaningful):
            return
        key = f"{unit['source']}\x1f{unit['conversation_id']}\x1f{unit['first_id']}"
        units.append({
            "unit_id": hashlib.sha1(key.encode("utf-8")).hexdigest()[:24],
            "source": unit["source"], "conversation_id": unit["conversation_id"], "conversation_name": unit["conversation_name"],
            "start_ts": unit["start"].strftime("%Y-%m-%d %H:%M:%S"), "end_ts": unit["end"].strftime("%Y-%m-%d %H:%M:%S"),
            "message_count": len(unit["parts"]), "content": content,
        })

    for m in sorted(messages, key=lambda m: (_ts(m["timestamp"]), m.get("id") or 0)):
        if not m["is_me"]:
            close(current)
            current = None
            continue
        ts = _ts(m["timestamp"])
        if current and ts - current["end"] <= merge:
            current["parts"].append(m["content"])
            current["end"] = ts
        else:
            close(current)
            current = {"source": m["source"], "conversation_id": m["conversation_id"], "conversation_name": m.get("conversation_name"),
                       "first_id": m["message_id"], "start": ts, "end": ts, "parts": [m["content"]]}
    close(current)
    return units


def _state_path():
    return settings.SYSTEM_BUFFER_DIR / "social_semantics_state.json"


def _load_state() -> Dict[str, Any]:
    try:
        data = json.loads(_state_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, ValueError):
        return {}


def _save_state(state: Dict[str, Any]) -> None:
    _state_path().parent.mkdir(parents=True, exist_ok=True)
    _state_path().write_text(json.dumps(state), encoding="utf-8")


def refresh_units(db: DBManager) -> int:
    """(Re)construit les unités des conversations touchées par les messages insérés depuis le dernier passage."""
    state = _load_state()
    _, conversations = db.get_social_changes_since(state.get("last_message_id"))
    changed = 0
    for source, conv_id in conversations:
        changed += db.upsert_social_units(build_units(db.get_social_messages(source=source, conversation_id=conv_id)))
    latest = db.get_social_max_id()
    if latest:
        state["last_message_id"] = latest
        _save_state(state)
    return changed


# ==============================================================================
# 2. TAGGING À TROIS NIVEAUX
# ==============================================================================

class SocialTagItem(BaseModel):
    item_id: str
    semantic_topic: str = Field(description="L'une des macro-catégories autorisées")
    sub_topic: Optional[str] = Field(default=None, description="Sous-domaine précis dans le pilier")
    entities: List[str] = Field(default_factory=list, description="0 à 5 entités nommées précises")


class SocialTagBatch(BaseModel):
    items: List[SocialTagItem] = Field(default_factory=list)


def _allowed_taxonomy_block() -> str:
    return "\n".join(f"- `{k}` : {v}" for k, v in AUTHORIZED_SEMANTIC_TOPICS.items() if k != "A_Trier")


def tag_units(db: DBManager, limit: Optional[int] = None) -> int:
    """Classe au plus `limit` unités non classées (LLM requis). Un lot en échec reste à classer."""
    units = db.get_social_units(tagged=False, limit=limit or settings.SOCIAL_TAG_MAX_PER_NIGHT)
    tagged = 0
    for start in range(0, len(units), TAG_BATCH_SIZE):
        batch = units[start:start + TAG_BATCH_SIZE]
        block = "\n".join(f"- [{i}] {u['content'][:700]}" for i, u in enumerate(batch))
        try:
            res = llm_client.generate_structured(
                prompt=PROMPT_SOCIAL_TAG_USER.format(
                    allowed_taxonomy=_allowed_taxonomy_block(),
                    sub_topic_rule=build_sub_topic_rule(db.format_sub_topics_for_prompt()),
                    items_block=block,
                ),
                response_model=SocialTagBatch,
                system=PROMPT_SOCIAL_TAG_SYSTEM,
                model=settings.MODEL_FAST_VISION,
                keep_alive="5m",
                enable_thinking=False,
                num_predict=4096,
            )
        except VRAMInsufficientError:
            raise
        except Exception as exc:
            logger.warning("Lot de messages sociaux non classé (%s) : repris la nuit suivante.", exc)
            for unit in batch:
                _give_up_after_attempts(db, unit)
            continue
        by_id = {str(it.item_id).strip("[] "): it for it in res.items}
        for i, unit in enumerate(batch):
            item = by_id.get(str(i))
            if item is None:
                # Unité oubliée par le modèle : reste à classer (v0.9.5, I4), A_Trier après TAG_MAX_ATTEMPTS essais
                tagged += _give_up_after_attempts(db, unit)
                continue
            macro = normalize_to_macro_topic(item.semantic_topic)
            sub, ents = db.resolve_taxonomy(macro, item.sub_topic, item.entities, _ts(unit["start_ts"]))
            db.set_social_unit_tags(unit["unit_id"], macro, sub, ents)
            tagged += 1
    return tagged


TAG_MAX_ATTEMPTS = 3


def _give_up_after_attempts(db: DBManager, unit: Dict[str, Any]) -> int:
    """Compte un essai sans classement ; au-delà de TAG_MAX_ATTEMPTS, l'unité est rangée A_Trier (1 si rangée)."""
    if db.record_social_tag_attempt(unit["unit_id"]) >= TAG_MAX_ATTEMPTS:
        db.set_social_unit_tags(unit["unit_id"], "A_Trier", None, [])
        return 1
    return 0


# ==============================================================================
# 3. CROYANCES ET AXIOMES
# ==============================================================================

class BeliefItem(BaseModel):
    item_id: str
    statement: str = Field(description="Thèse courte et autonome")
    stance: str = Field(default="pour", description="pour, contre ou nuancé")


class BeliefBatch(BaseModel):
    items: List[BeliefItem] = Field(default_factory=list)


def _statement_tokens(text: str) -> set:
    return {w for w in words_of(text) if w not in STOPWORDS and len(w) > 2}


def _similar(a: str, b: str) -> bool:
    ta, tb = _statement_tokens(a), _statement_tokens(b)
    return bool(ta and tb) and len(ta & tb) / len(ta | tb) >= BELIEF_SIMILARITY


def record_belief(db: DBManager, statement: str, stance: str, unit: Dict[str, Any],
                  beliefs: Optional[List[Dict[str, Any]]] = None) -> str:
    """
    Rattache une position à une croyance existante du même pilier (thèse proche) ou en crée une.
    Une position contraire révise l'ancienne croyance. Retourne « new », « evidence » ou « revised ».
    `beliefs` : croyances actives déjà chargées par l'appelant (v0.9.6, O1 : plus de relecture par position).
    """
    stance = stance.strip().lower() if stance.strip().lower() in ("pour", "contre", "nuancé", "nuance") else "pour"
    stance = "nuancé" if stance == "nuance" else stance
    seen = str(unit["start_ts"])[:19]
    evidence = {"unit_id": unit["unit_id"], "date": seen[:10], "source": unit["source"], "excerpt": unit["content"][:200]}
    for belief in (beliefs if beliefs is not None else db.get_beliefs()):
        if belief["semantic_topic"] == unit.get("semantic_topic") and _similar(belief["statement"], statement):
            # Seul pour ↔ contre est une position contraire ; « nuancé » ajoute une source (v0.9.5, M2)
            if belief["stance"] == stance or "nuancé" in (stance, belief["stance"]):
                db.add_belief_evidence(belief["id"], seen, evidence)
                belief["last_seen"] = max(str(belief["last_seen"])[:19], seen)  # cache de l'appelant à jour
                return "evidence"
            if seen >= str(belief["last_seen"])[:19]:
                new_id = db.insert_belief(statement, stance, unit.get("semantic_topic"), unit.get("sub_topic"), seen, evidence)
                db.revise_belief(belief["id"], new_id)
                return "revised"
            db.add_belief_evidence(belief["id"], seen, {**evidence, "contradicts": True})
            return "evidence"
    db.insert_belief(statement, stance, unit.get("semantic_topic"), unit.get("sub_topic"), seen, evidence)
    return "new"


def extract_beliefs(db: DBManager, limit: Optional[int] = None) -> Dict[str, int]:
    """Cherche des prises de position dans les unités classées non encore examinées (LLM requis)."""
    stats = {"new": 0, "evidence": 0, "revised": 0}
    units = db.get_social_units(tagged=True, beliefs_scanned=False, limit=limit or settings.SOCIAL_BELIEF_MAX_PER_NIGHT)
    for start in range(0, len(units), BELIEF_BATCH_SIZE):
        batch = units[start:start + BELIEF_BATCH_SIZE]
        block = "\n".join(f"- [{i}] ({str(u['start_ts'])[:10]}, {u.get('semantic_topic')}) {u['content'][:900]}" for i, u in enumerate(batch))
        try:
            res = llm_client.generate_structured(
                prompt=PROMPT_BELIEF_USER.format(items_block=block),
                response_model=BeliefBatch,
                system=PROMPT_BELIEF_SYSTEM,
                model=settings.MODEL_FAST_VISION,
                keep_alive="5m",
                enable_thinking=False,
                num_predict=4096,
            )
        except VRAMInsufficientError:
            raise
        except Exception as exc:
            logger.warning("Lot de croyances non analysé (%s) : repris la nuit suivante.", exc)
            continue
        valid = []
        for item in res.items:
            idx = str(item.item_id).strip("[] ")
            if idx.isdigit() and int(idx) < len(batch) and len(item.statement.strip()) >= 10:
                valid.append((batch[int(idx)], item))
        # Ordre chronologique : une révision ne peut venir qu'après la position qu'elle remplace
        active = db.get_beliefs()
        for unit, item in sorted(valid, key=lambda pair: str(pair[0]["start_ts"])):
            outcome = record_belief(db, item.statement.strip(), item.stance, unit, beliefs=active)
            stats[outcome] += 1
            if outcome != "evidence":
                active = db.get_beliefs()
        db.mark_social_units_beliefs_scanned([u["unit_id"] for u in batch])
    return stats


def render_axioms(beliefs: List[Dict[str, Any]], all_beliefs: List[Dict[str, Any]], exclude_topics: Iterable[str] = (),
                  with_excerpts: bool = True) -> str:
    excluded = set(exclude_topics)
    revised_from: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    for b in all_beliefs:
        if b.get("revised_by"):
            revised_from[b["revised_by"]].append(b)
    grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for b in beliefs:
        if (b.get("semantic_topic") or "A_Trier") not in excluded:
            grouped[b.get("semantic_topic") or "A_Trier"].append(b)
    lines = ["# Axiomes", "", "> Prises de position explicites relevées dans vos messages, datées et sourcées (Exocortex).", ""]
    for topic in sorted(grouped):
        lines += [f"## {topic}", ""]
        for b in sorted(grouped[topic], key=lambda x: str(x["first_seen"])):
            sub = f" · {b['sub_topic']}" if b.get("sub_topic") else ""
            lines.append(f"- **{b['statement']}** — {b['stance']}{sub} · depuis le {str(b['first_seen'])[:10]}, "
                         f"dernière fois le {str(b['last_seen'])[:10]} · {len(b['evidence'])} source(s)")
            chain = list(revised_from.get(b["id"], []))
            while chain:
                old = chain.pop()
                lines.append(f"  - Révise : « {old['statement']} » ({old['stance']}, du {str(old['first_seen'])[:10]} au {str(old['last_seen'])[:10]})")
                chain.extend(revised_from.get(old["id"], []))
            if with_excerpts and b["evidence"]:
                lines.append(f"  > {b['evidence'][-1]['excerpt']}")
        lines.append("")
    if not grouped:
        lines.append("_Aucune prise de position relevée pour l'instant._")
    return "\n".join(lines).rstrip() + "\n"


def write_axioms(db: DBManager) -> None:
    all_beliefs = db.get_beliefs(status=None)
    # Réécrit aussi quand il n'en reste aucune (croyances retirées avec une conversation, v0.9.4)
    if all_beliefs or settings.AXIOMS_PATH.exists():
        atomic_write_text(settings.AXIOMS_PATH, render_axioms(db.get_beliefs(), all_beliefs))


# ==============================================================================
# 4. STYLE ET LEXIQUE
# ==============================================================================

def _sentences(text: str) -> List[str]:
    return [s for s in re.split(r"[.!?…]+|\n+", text) if words_of(s)]


def compute_style_metrics(texts: List[str]) -> Dict[str, Any]:
    """Mesures de style (CPU) sur vos textes : phrases, connecteurs, registre, ponctuation, émojis."""
    all_words = [w for t in texts for w in words_of(t)]
    n_words = max(1, len(all_words))
    sentence_lengths = [len(words_of(s)) for t in texts for s in _sentences(t)]
    joined = "\n".join(t.lower() for t in texts)
    connectors = {}
    for c in CONNECTORS:
        count = len(re.findall(rf"(?<![\w']){re.escape(c)}(?![\w'])", joined))
        if count:
            connectors[c] = round(count * 1000 / n_words, 2)
    jargon = sum(w in TECH_JARGON for w in all_words)
    slang = sum(w in SLANG for w in all_words)
    chars = max(1, sum(len(t) for t in texts))
    return {
        "texts": len(texts),
        "words": len(all_words),
        "avg_sentence_words": round(sum(sentence_lengths) / len(sentence_lengths), 1) if sentence_lengths else 0.0,
        "median_sentence_words": float(median(sentence_lengths)) if sentence_lengths else 0.0,
        "median_message_chars": float(median([len(t) for t in texts])) if texts else 0.0,
        "connectors_per_1000": dict(sorted(connectors.items(), key=lambda kv: -kv[1])[:8]),
        "jargon_per_1000": round(jargon * 1000 / n_words, 2),
        "slang_per_1000": round(slang * 1000 / n_words, 2),
        "jargon_slang_ratio": round(jargon / slang, 2) if slang else None,
        "question_pct": round(100 * sum("?" in t for t in texts) / max(1, len(texts)), 1),
        "exclamation_pct": round(100 * sum("!" in t for t in texts) / max(1, len(texts)), 1),
        "ellipsis_per_text": round(sum(t.count("...") + t.count("…") for t in texts) / max(1, len(texts)), 2),
        "emoji_per_1000_chars": round(len(_EMOJI_RE.findall("".join(texts))) * 1000 / chars, 2),
    }


def _quarter(ts: str) -> str:
    d = str(ts)[:10]
    return f"{d[:4]}-T{(int(d[5:7]) - 1) // 3 + 1}"


def select_gold_examples(units: List[Dict[str, Any]], n: int = 50) -> List[Dict[str, Any]]:
    """
    « Gold Examples » : unités denses (variété du vocabulaire × longueur), réparties entre sous-domaines
    (5 au plus chacun) et trimestres (part équitable), pour que l'échantillon couvre toute votre période.
    """
    def density(u):
        w = words_of(u["content"])
        return (len(set(w)) / len(w)) * math.log(len(w)) if len(w) > 1 else 0.0

    candidates = sorted((u for u in units if 200 <= len(u["content"]) <= 1500), key=density, reverse=True)
    quarters = {_quarter(u["start_ts"]) for u in candidates}
    per_quarter = math.ceil(n / max(1, len(quarters))) + 2
    by_sub: Counter = Counter()
    by_quarter: Counter = Counter()
    chosen = []
    for u in candidates:
        sub, q = u.get("sub_topic") or "—", _quarter(u["start_ts"])
        if by_sub[sub] >= 5 or by_quarter[q] >= per_quarter:
            continue
        chosen.append({**u, "density": round(density(u), 3)})
        by_sub[sub] += 1
        by_quarter[q] += 1
        if len(chosen) >= n:
            break
    return sorted(chosen, key=lambda u: str(u["start_ts"]))


def extract_lexicon_candidates(texts: List[Tuple[str, str]], max_entries: int = LEXICON_MAX_ENTRIES) -> List[Dict[str, Any]]:
    """
    Expressions de 2 à 3 mots qui reviennent dans vos textes (au moins 5 fois, sur au moins 3 jours).
    Une expression peut commencer par un mot vide (« du coup », « au final ») mais pas finir par un, ni
    n'en contenir que ; une expression incluse dans une plus longue presque aussi fréquente est retirée.
    `texts` : couples (date ISO, texte).
    """
    counts: Counter = Counter()
    days: Dict[str, set] = defaultdict(set)
    examples: Dict[str, List[str]] = defaultdict(list)
    for day, text in texts:
        for sentence in _sentences(text):
            toks = words_of(sentence)
            seen_here = set()
            for n in (2, 3):
                for i in range(len(toks) - n + 1):
                    gram = toks[i:i + n]
                    if gram[-1] in STOPWORDS or all(t in STOPWORDS for t in gram):
                        continue
                    if any(t.isdigit() for t in gram):
                        continue
                    key = " ".join(gram)
                    if key in seen_here:
                        continue
                    seen_here.add(key)
                    counts[key] += 1
                    days[key].add(str(day)[:10])
                    example = sentence.strip()[:160]
                    if len(examples[key]) < 3 and example not in examples[key]:
                        examples[key].append(example)
    kept = {k: c for k, c in counts.items() if c >= LEXICON_MIN_COUNT and len(days[k]) >= LEXICON_MIN_DAYS}

    def contains(longer: str, shorter: str) -> bool:
        return longer != shorter and f" {shorter} " in f" {longer} "

    # 1. « la dette technique » n'est que « dette technique » précédée d'un mot vide : la forme courte reste
    for key in list(kept):
        toks = key.split()
        if toks[0] in STOPWORDS and " ".join(toks[1:]) in kept:
            kept.pop(key)
    # 2. Variante longue nettement moins fréquente que son noyau (« bon au final » / « au final ») : retirée
    for key in list(kept):
        if any(contains(key, shorter) and kept[shorter] >= 1.5 * kept[key] for shorter in kept):
            kept.pop(key)
    # 3. Forme courte presque toujours employée dans la même forme longue : seule la longue reste
    for key in list(kept):
        if any(contains(longer, key) and kept[longer] >= 0.8 * kept[key] for longer in kept):
            kept.pop(key)
    ranked = sorted(kept, key=lambda k: -kept[k] * math.log(len(days[k]) + 1))[:max_entries]
    return [{"expression": k, "count": kept[k], "days": len(days[k]), "examples": examples[k]} for k in ranked]


class StyleSynthesis(BaseModel):
    markdown: str


class LexiconItem(BaseModel):
    item_id: str
    keep: bool = True
    definition: str = ""


class LexiconBatch(BaseModel):
    items: List[LexiconItem] = Field(default_factory=list)


def _metrics_block(m: Dict[str, Any]) -> List[str]:
    connectors = ", ".join(f"« {c} » ({v} ‰)" for c, v in m["connectors_per_1000"].items()) or "—"
    ratio = m["jargon_slang_ratio"] if m["jargon_slang_ratio"] is not None else "—"
    return [
        f"- Longueur des phrases : {m['avg_sentence_words']} mots en moyenne (médiane {m['median_sentence_words']})",
        f"- Longueur médiane d'un message : {int(m['median_message_chars'])} caractères",
        f"- Connecteurs les plus fréquents : {connectors}",
        f"- Registre : jargon technique {m['jargon_per_1000']} ‰, argot {m['slang_per_1000']} ‰ (ratio jargon/argot {ratio})",
        f"- Ponctuation : {m['question_pct']} % de messages avec une question, {m['exclamation_pct']} % avec une exclamation, "
        f"{m['ellipsis_per_text']} points de suspension par message",
        f"- Émojis : {m['emoji_per_1000_chars']} pour 1 000 caractères",
    ]


def render_style_profile(metrics: Dict[str, Any], synthesis: Optional[str], gold: List[Dict[str, Any]], generated: str,
                         exclude_topics: Iterable[str] = (), max_examples: Optional[int] = None) -> str:
    excluded = set(exclude_topics)
    examples = [g for g in gold if (g.get("semantic_topic") or "A_Trier") not in excluded][:max_examples]
    lines = ["# Profil de style", "",
             f"> Généré par l'Exocortex le {generated} à partir de {metrics['texts']} messages ({metrics['words']} mots) "
             "que vous avez écrits dans vos messageries.", "",
             "## Mesures", "", *_metrics_block(metrics), "",
             "## Synthèse", "", (synthesis or "_Synthèse non générée (modèle local indisponible) : elle le sera au prochain passage._").strip(), "",
             f"## Gold Examples ({len(examples)})", ""]
    for i, g in enumerate(examples, 1):
        label = g.get("sub_topic") or g.get("semantic_topic") or "—"
        lines += [f"### {i}. {label} — {_quarter(g['start_ts'])}", ""] + [f"> {line}" if line else ">" for line in g["content"].split("\n")] + [""]
    return "\n".join(lines).rstrip() + "\n"


def render_lexicon(entries: List[Dict[str, Any]], generated: str, with_examples: bool = True) -> str:
    lines = ["# Lexique personnel", "",
             f"> {len(entries)} expressions récurrentes de vos messages et de vos prompts, définies selon votre usage "
             f"(Exocortex, {generated}).", ""]
    for e in entries:
        definition = e.get("definition") or "_sens à préciser_"
        lines.append(f"- **« {e['expression']} »** ({e['count']} fois, {e['days']} jours) : {definition}")
        if with_examples and e.get("examples"):
            lines.append(f"  > {e['examples'][0]}")
    return "\n".join(lines).rstrip() + "\n"


def write_style_and_lexicon(db: DBManager, use_llm: bool) -> Dict[str, int]:
    units = db.get_social_units()
    if not units:
        return {"style": 0, "lexicon": 0}
    generated = datetime.now().strftime("%Y-%m-%d")
    texts = [u["content"] for u in units]
    metrics = compute_style_metrics(texts)
    gold = select_gold_examples(units, n=settings.SOCIAL_GOLD_EXAMPLES)

    synthesis = None
    lexicon = extract_lexicon_candidates(
        [(str(u["start_ts"]), u["content"]) for u in units] + [(str(p["timestamp"]), p["user_prompt"]) for p in db.get_user_prompt_texts()]
    )
    if use_llm:
        try:
            synthesis = llm_client.generate_structured(
                prompt=PROMPT_STYLE_USER.format(metrics_block="\n".join(_metrics_block(metrics)),
                                                examples_block="\n\n".join(f"« {g['content'][:600]} »" for g in gold[:30])),
                response_model=StyleSynthesis, system=PROMPT_STYLE_SYSTEM, model=settings.MODEL_FAST_VISION,
                keep_alive="5m", enable_thinking=False, num_predict=2048,
            ).markdown
        except Exception as exc:
            logger.warning("Synthèse de style non générée : %s", exc)
        for start in range(0, len(lexicon), LEXICON_BATCH_SIZE):
            batch = lexicon[start:start + LEXICON_BATCH_SIZE]
            block = "\n".join(f"- [{i}] « {e['expression']} » : " + " | ".join(e["examples"]) for i, e in enumerate(batch))
            try:
                res = llm_client.generate_structured(
                    prompt=PROMPT_LEXICON_USER.format(items_block=block), response_model=LexiconBatch,
                    system=PROMPT_LEXICON_SYSTEM, model=settings.MODEL_FAST_VISION, keep_alive="5m",
                    enable_thinking=False, num_predict=4096,
                )
            except Exception as exc:
                logger.warning("Définitions du lexique non générées : %s", exc)
                break
            for item in res.items:
                idx = str(item.item_id).strip("[] ")
                if idx.isdigit() and int(idx) < len(batch):
                    batch[int(idx)]["definition"] = item.definition.strip()
                    batch[int(idx)]["keep"] = item.keep
        lexicon = [e for e in lexicon if e.get("keep", True)]

    atomic_write_text(settings.STYLE_PROFILE_PATH, render_style_profile(metrics, synthesis, gold, generated))
    atomic_write_text(settings.PERSONAL_LEXICON_PATH, render_lexicon(lexicon, generated))
    cache = {"metrics": metrics, "synthesis": synthesis, "gold": gold, "lexicon": lexicon, "generated": generated}
    (settings.SYSTEM_BUFFER_DIR / "social_style_cache.json").write_text(json.dumps(cache, ensure_ascii=False, default=str), encoding="utf-8")
    return {"style": 1, "lexicon": len(lexicon)}


# ==============================================================================
# 5. EXPORT VERS 00_CORE ET ORCHESTRATION
# ==============================================================================

def refresh_style_after_purge(db: DBManager) -> bool:
    """
    Après le retrait de conversations (v0.9.4, P5) : Gold Examples dont l'unité n'existe plus retirés, lexique
    recalculé sur les textes restants (définitions conservées), axiomes réécrits. Aucun appel au modèle.
    """
    write_axioms(db)
    path = settings.SYSTEM_BUFFER_DIR / "social_style_cache.json"
    try:
        cache = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return False
    units = db.get_social_units()
    existing = {u["unit_id"] for u in units}
    cache["gold"] = [g for g in cache.get("gold") or [] if g.get("unit_id") in existing]
    definitions = {e["expression"]: e for e in cache.get("lexicon") or []}
    lexicon = extract_lexicon_candidates(
        [(str(u["start_ts"]), u["content"]) for u in units] + [(str(p["timestamp"]), p["user_prompt"]) for p in db.get_user_prompt_texts()]
    )
    cache["lexicon"] = [{**e, "definition": definitions[e["expression"]].get("definition", "")}
                        for e in lexicon if e["expression"] in definitions and definitions[e["expression"]].get("keep", True)]
    cache["metrics"] = compute_style_metrics([u["content"] for u in units]) if units else cache.get("metrics")
    atomic_write_text(settings.STYLE_PROFILE_PATH, render_style_profile(cache["metrics"], cache.get("synthesis"), cache["gold"], cache["generated"]))
    atomic_write_text(settings.PERSONAL_LEXICON_PATH, render_lexicon(cache["lexicon"], cache["generated"]))
    path.write_text(json.dumps(cache, ensure_ascii=False, default=str), encoding="utf-8")
    return True


UNCLASSIFIED_TOPICS = {None, "", "A_Trier"}


def render_core_personal_sections(db: DBManager, exclude_topics: Iterable[str]) -> str:
    """
    Sections de 00_CORE issues de vos propres textes (v0.8.2) : style (15 Gold Examples au plus),
    lexique et axiomes, sans les catégories exclues ni les noms de vos interlocuteurs.

    Filtrage strict (v0.9.4, P2) : un élément part vers Drive seulement s'il est classé, et hors des
    catégories exclues. Un message non encore classé (ou oublié par le modèle, donc `A_Trier`) n'a pas de
    catégorie connue : il reste sur la machine. Les tags sont relus en base au moment de l'export (le
    cache de style peut dater d'avant le classement), et les exemples du lexique ne sont jamais exportés.
    """
    if not settings.DRIVE_INCLUDE_STYLE_PROFILE:
        return ""
    excluded = set(exclude_topics)
    current = {u["unit_id"]: u for u in db.get_social_units()}

    def exportable(topic: Optional[str]) -> bool:
        return topic not in UNCLASSIFIED_TOPICS and topic not in excluded

    parts: List[str] = []
    try:
        cache = json.loads((settings.SYSTEM_BUFFER_DIR / "social_style_cache.json").read_text(encoding="utf-8"))
        gold = []
        for g in cache.get("gold") or []:
            unit = current.get(g.get("unit_id"))
            if unit and unit.get("tagged") and exportable(unit.get("semantic_topic")):
                gold.append({**g, "semantic_topic": unit["semantic_topic"], "sub_topic": unit.get("sub_topic")})
        parts.append(render_style_profile(cache["metrics"], cache.get("synthesis"), gold, cache["generated"],
                                          exclude_topics=excluded, max_examples=15))
        if cache.get("lexicon"):
            parts.append(render_lexicon(cache["lexicon"], cache["generated"], with_examples=False))
    except (FileNotFoundError, ValueError, KeyError):
        pass
    beliefs = [b for b in db.get_beliefs() if exportable(b.get("semantic_topic"))]
    if beliefs:
        parts.append(render_axioms(beliefs, db.get_beliefs(status=None), exclude_topics=excluded, with_excerpts=False))
    # Titres décalés d'un niveau : ces sections s'insèrent sous les titres de 00_CORE
    return "\n\n".join(re.sub(r"^(#+) ", r"#\1 ", p, flags=re.MULTILINE) for p in parts)


def run_social_semantic_pass(db: DBManager, use_llm: bool = True, today: Optional[date] = None) -> Dict[str, Any]:
    """Passe nocturne : unités (CPU), tagging et croyances (LLM), style et lexique toutes les semaines."""
    today = today or date.today()
    stats: Dict[str, Any] = {"units_changed": refresh_units(db), "tagged": 0, "beliefs": {}, "style": None}
    llm_ready = use_llm and llm_client.is_alive()
    try:
        if llm_ready:
            stats["tagged"] = tag_units(db)
            stats["beliefs"] = extract_beliefs(db)
        write_axioms(db)
        state = _load_state()
        last = state.get("style_generated")
        due = not last or (today - date.fromisoformat(last)).days >= settings.SOCIAL_STYLE_REFRESH_DAYS
        if due and db.get_social_units(limit=1):
            stats["style"] = write_style_and_lexicon(db, use_llm=llm_ready)
            # Sans modèle, la synthèse et les définitions seront complétées au prochain passage avec LLM
            if llm_ready:
                state = _load_state()
                state["style_generated"] = today.isoformat()
                _save_state(state)
    except VRAMInsufficientError as exc:
        logger.warning("VRAM insuffisante pour la passe sémantique sociale (%s) : reprise la nuit suivante.", exc)
    finally:
        if llm_ready:
            llm_client.unload_model(settings.MODEL_FAST_VISION)
    return stats
