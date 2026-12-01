"""
Moteur dialectique et métacognition (v0.8.3).

- **Avocat du diable historique** (`challenge_idea`) : une idée d'aujourd'hui est confrontée à votre
  propre passé — fiches (GraphRAG), croyances actives et révisées (0.8.2), messages écrits il y a au
  moins SOCRATIC_MIN_AGE_MONTHS mois — et le 26B en tire des contre-arguments, chacun sourcé par une
  étiquette d'extrait ([C1] fiche, [A1] croyance, [M1] message). API, outil MCP et Command Center.
- **Rapport mensuel de biais** (`generate_bias_report`) : faits CPU du mois (matrice Consommation vs
  Cristallisation, cycles d'obsession, commits, rythmes sociaux, croyances révisées) puis lecture des
  biais probables par le modèle ; `00_Meta/Rapports/Biais_AAAA-MM.md`.
- **Question socratique du matin** : repli déterministe (`socratic_fallback_question`) quand le
  bootloader n'a pas de modèle.
"""

from __future__ import annotations

import logging
import math
from datetime import date, datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from pydantic import BaseModel, Field

from apps.exocortex.compiler import ExocortexContextCompiler
from apps.exocortex.storage.snapshot_manager import SnapshotManager
from packages.schemas import CompiledCognitiveFrame
from src.config import normalize_to_macro_topic, settings, stem_token
from src.consolidators.social_semantics import STOPWORDS, words_of
from src.database.db_manager import DBManager
from src.llm.ollama_client import llm_client
from src.llm.prompts import (
    PROMPT_BIAS_REPORT_SYSTEM,
    PROMPT_BIAS_REPORT_USER,
    PROMPT_CHALLENGE_SYSTEM,
    PROMPT_CHALLENGE_USER,
)
from src.utils.atomic_io import atomic_write_text
from src.utils.cognitive_metrics import (
    build_crystallization_matrix,
    daily_social_series,
    detect_obsession_cycles,
    detect_social_phases,
    intensity_rows_by_level,
    social_production_correlation,
)
from src.utils.markdown_io import concept_note_activity

logger = logging.getLogger("Exocortex.SocraticEngine")

LLM_PENDING_MARKER = "<!-- exo:bias llm=false -->"


# ==============================================================================
# AVOCAT DU DIABLE HISTORIQUE
# ==============================================================================

class CounterArgument(BaseModel):
    argument: str = Field(description="Contre-argument formulé comme le ferait l'utilisateur d'il y a un an")
    sources: List[str] = Field(default_factory=list, description="Étiquettes des extraits mobilisés, ex. [M2], [A1]")
    strength: str = Field(default="moyenne", description="forte, moyenne ou faible")


class ChallengeSchema(BaseModel):
    past_self_verdict: str = Field(description="En une phrase, ce que l'utilisateur d'il y a un an penserait de l'idée")
    counter_arguments: List[CounterArgument] = Field(default_factory=list, description="3 à 5 contre-arguments sourcés")
    blind_spots: List[str] = Field(default_factory=list, description="Angles morts de l'idée que le passé suggère")
    question: str = Field(description="La question à laquelle répondre avant d'aller plus loin")


def _tokens(text: str) -> set:
    return {stem_token(w) for w in words_of(text) if w not in STOPWORDS and len(w) > 2}


def _overlap(query: set, text: str) -> float:
    other = _tokens(text)
    if not query or not other:
        return 0.0
    return len(query & other) / math.sqrt(len(query) * len(other))


def gather_past_context(db: DBManager, idea: str, min_age_months: Optional[int] = None, now: Optional[datetime] = None,
                        graph_rag: Any = None, max_items: Optional[int] = None, exclude_topics: Iterable[str] = ()) -> Dict[str, Any]:
    """
    Extraits du passé pertinents pour une idée : fiches (recherche GraphRAG), croyances (actives et
    révisées, par recouvrement lexical) et messages antérieurs à la date limite. Chaque extrait reçoit
    une étiquette que le modèle doit citer. `exclude_topics` (serveur MCP, v0.9.4) écarte les extraits
    des catégories exclues.
    """
    excluded = set(exclude_topics)
    now = now or datetime.now()
    months = settings.SOCRATIC_MIN_AGE_MONTHS if min_age_months is None else min_age_months
    cutoff = (now - timedelta(days=30 * months)).strftime("%Y-%m-%d %H:%M:%S")
    limit = max_items or settings.SOCRATIC_MAX_CONTEXT_ITEMS
    query = _tokens(idea)
    items: List[Dict[str, Any]] = []

    if graph_rag is not None:
        try:
            found = graph_rag.search_hybrid(idea, top_k=min(4, limit), neighbor_k=0, include_sources=False)
            nodes = [n for n in found.get("primary_nodes", []) if n.get("semantic_topic") not in excluded]
            for i, node in enumerate(nodes, 1):
                items.append({"label": f"C{i}", "kind": "fiche", "date": "", "title": node.get("title") or node.get("slug"),
                              "slug": node.get("slug"), "text": (node.get("excerpt") or "")[:700]})
        except Exception as exc:
            logger.warning("Recherche des fiches impossible pour l'avocat du diable : %s", exc)

    beliefs = sorted(
        ((b, _overlap(query, b["statement"])) for b in db.get_beliefs(status=None) if b.get("semantic_topic") not in excluded),
        key=lambda pair: -pair[1],
    )
    for i, (b, score) in enumerate([pair for pair in beliefs if pair[1] >= 0.15][:limit], 1):
        state = "révisée depuis" if b["status"] == "revised" else "toujours affirmée"
        items.append({"label": f"A{i}", "kind": "croyance", "date": str(b["first_seen"])[:10],
                      "text": f"« {b['statement']} » ({b['stance']}, {state} ; dernière fois le {str(b['last_seen'])[:10]})"})

    units = sorted(
        ((u, _overlap(query, u["content"])) for u in db.get_social_units()
         if str(u["start_ts"]) <= cutoff and u.get("semantic_topic") not in excluded),
        key=lambda pair: -pair[1],
    )
    for i, (u, score) in enumerate([pair for pair in units if pair[1] >= 0.1][:limit], 1):
        items.append({"label": f"M{i}", "kind": "message", "date": str(u["start_ts"])[:10], "text": u["content"][:700]})
    return {"cutoff": cutoff[:10], "items": items}


def build_socratic_differential_context(
    idea_text: str,
    compiler: Optional[ExocortexContextCompiler] = None,
    snapshot_manager: Optional[SnapshotManager] = None,
    exclude_topics: Optional[Sequence[str]] = None,
    db: Optional[DBManager] = None,
    now: Optional[datetime] = None,
    previous_frame: Optional[CompiledCognitiveFrame] = None,
) -> Tuple[CompiledCognitiveFrame, str]:
    """
    Construit en pur CPU (`0 Mo VRAM`) le contexte différentiel pour `challenge_idea` v2 :
    - Compile la requête via `ExocortexContextCompiler` (`K <= 3`, intégrale duale, micro/macro
      parallaxe, transfert par isomorphisme).
    - Repli propre si aucun `tree_snapshots` n'existe encore (premier démarrage).
    - Applique strictement `exclude_topics` sur toutes les branches, preuves et isomorphismes.
    - Expose explicitement dans l'en-tête l'axe en tension, `|Delta theta|`, le `belief_id`
      historique à t1 et les éventuels isomorphismes détectés.
    """
    excluded_norm = sorted(
        {normalize_to_macro_topic(t) for t in (exclude_topics or ()) if t and str(t).strip()}
        | {str(t).strip() for t in (exclude_topics or ()) if t and str(t).strip()}
    )
    active_compiler = compiler or ExocortexContextCompiler(db=db)
    active_sm = snapshot_manager
    if active_sm is None and (db is not None or active_compiler.db is not None):
        active_sm = SnapshotManager(db=db or active_compiler.db, embedder=active_compiler.embedder)

    frame, rendered_header, meta = active_compiler.compile_text(
        query_text=idea_text or "",
        snapshot_manager=active_sm,
        previous_frame=previous_frame,
        exclude_topics=excluded_norm,
        now=now,
    )

    # Synthèse chirurgicale pour l'avocat du diable v2 (axe en tension, |Δθ|, belief_id t1, isomorphismes)
    socratic_lines: List[str] = [rendered_header] if rendered_header else []
    surgical_lines: List[str] = []

    if frame.active_axes:
        primary_ax = max(frame.active_axes, key=lambda a: (abs(a.delta_theta), abs(a.mu)))
        surgical_lines.append(
            f"- Axe en tension prioritaire : {primary_ax.axis_id} "
            f"(|Delta theta|={abs(primary_ax.delta_theta):.2f}, mu={primary_ax.mu:+.2f})."
        )

    beliefs_used = list(meta.get("beliefs_used") or [])
    if frame.evidence_belief_ids:
        first_bid = frame.evidence_belief_ids[0]
        match_b = next((b for b in beliefs_used if b.get("belief_id") == first_bid), None)
        if match_b is not None:
            t1_date = match_b.get("first_seen") or "t1"
            surgical_lines.append(
                f"- Croyance historique t1 : belief_id={first_bid} ({t1_date}, stance={match_b.get('stance', 'pour')})."
            )
        else:
            surgical_lines.append(f"- Croyance historique t1 : belief_id={first_bid}.")

    isos = list(frame.differential.get("isomorphisms") or [])[:3]
    for iso in isos:
        surgical_lines.append(
            f"- Isomorphisme actif : {iso.get('source_branch')} -> {iso.get('target_branch')} "
            f"(cos={float(iso.get('cosine_similarity', 0.0)):.2f}, confiance={iso.get('confidence', 'medium')})."
        )

    if surgical_lines:
        socratic_lines.append("[ANCRAGES SOCRATIQUES V2]")
        socratic_lines.extend(surgical_lines)

    return frame, "\n".join(socratic_lines).strip()


def challenge_idea(
    db: DBManager,
    idea: str,
    min_age_months: Optional[int] = None,
    graph_rag: Any = None,
    now: Optional[datetime] = None,
    exclude_topics: Iterable[str] = (),
    compiler: Optional[ExocortexContextCompiler] = None,
    snapshot_manager: Optional[SnapshotManager] = None,
    include_differential: bool = True,
) -> Dict[str, Any]:
    """
    Contre-arguments de « vous d'il y a un an » face à une idée (v2 différentielle CPU + LLM aval).
    L'appelant tient la session VRAM (verrou interactif) ; sans modèle, le contexte passé et
    l'en-tête différentiel pur CPU (`0 Mo VRAM`) sont renvoyés avec un message d'erreur explicite.
    """
    idea = (idea or "").strip()
    excluded_list = list(exclude_topics or ())
    context = gather_past_context(db, idea, min_age_months, now=now, graph_rag=graph_rag, exclude_topics=excluded_list)
    result: Dict[str, Any] = {
        "idea": idea,
        "cutoff": context["cutoff"],
        "context": context["items"],
        "challenge": None,
        "differential_frame": None,
        "differential_header": "",
        "model": settings.MODEL_HEAVY_SYNTHESIS,
        "error": None,
    }

    if include_differential:
        try:
            diff_frame, diff_header = build_socratic_differential_context(
                idea_text=idea,
                compiler=compiler,
                snapshot_manager=snapshot_manager,
                exclude_topics=excluded_list,
                db=db,
                now=now,
            )
            result["differential_frame"] = diff_frame.model_dump(mode="json")
            result["differential_header"] = diff_header
        except Exception as exc:
            logger.warning("Contexte différentiel CPU indisponible pour challenge_idea : %s", exc)

    if not context["items"]:
        result["error"] = "Aucun extrait de votre passé ne se rapporte à cette idée."
        return result
    if not llm_client.is_alive():
        result["error"] = "Modèle local indisponible : seuls les extraits du passé sont renvoyés."
        return result

    block = "\n\n".join(
        f"[{it['label']}] ({it['kind']}{', ' + it['date'] if it['date'] else ''}){' ' + it['title'] + ' :' if it.get('title') else ''}\n{it['text']}"
        for it in context["items"]
    )
    if result["differential_header"]:
        block = f"{result['differential_header']}\n\n{block}"

    try:
        challenge = llm_client.generate_structured(
            prompt=PROMPT_CHALLENGE_USER.format(idea=idea[:4000], context_block=block),
            response_model=ChallengeSchema,
            system=PROMPT_CHALLENGE_SYSTEM,
            model=settings.MODEL_HEAVY_SYNTHESIS,
            keep_alive="5m",
        )
    except Exception as exc:
        result["error"] = f"Génération impossible : {exc}"
        return result
    finally:
        llm_client.unload_model(settings.MODEL_HEAVY_SYNTHESIS)
    known = {it["label"] for it in context["items"]}
    data = challenge.model_dump()
    for arg in data["counter_arguments"]:
        # Seules les étiquettes réellement fournies sont gardées (aucune source inventée)
        arg["sources"] = [s.strip("[] ") for s in arg["sources"] if s.strip("[] ") in known]
    result["challenge"] = data
    return result


# ==============================================================================
# RAPPORT MENSUEL DE BIAIS
# ==============================================================================

class BiasItem(BaseModel):
    name: str = Field(description="Nom du biais ou du schéma")
    evidence: str = Field(description="Faits du mois qui le soutiennent")
    suggestion: str = Field(description="Action concrète pour le mois suivant")


class BiasReportSchema(BaseModel):
    summary: str = Field(description="Bilan du mois en deux phrases")
    biases: List[BiasItem] = Field(default_factory=list)


def _month_bounds(month: date) -> tuple:
    start = month.replace(day=1)
    end = (start + timedelta(days=32)).replace(day=1)
    return start, end


def compute_month_facts(db: DBManager, month: date) -> Dict[str, Any]:
    """Faits CPU d'un mois : matrice, cycles, commits, social, croyances révisées."""
    start, end = _month_bounds(month)
    s, e = start.strftime("%Y-%m-%d 00:00:00"), end.strftime("%Y-%m-%d 00:00:00")
    prev_start, _ = _month_bounds(start - timedelta(days=1))

    def matrix(a: str, b: str):
        src = db.fetch_crystallization_sources(a, b)
        return build_crystallization_matrix(src["activity"], src["footprints"], src["chats"], src["commits"], concept_note_activity(a, b))

    rows = matrix(s, e)
    prev_rows = matrix(prev_start.strftime("%Y-%m-%d 00:00:00"), s)

    def ratio(rs):
        cons = sum(r.consumption_min for r in rs)
        cryst = sum(r.crystallization_min for r in rs)
        return round(cryst / (cons + cryst), 3) if cons + cryst else None, round(cons), round(cryst)

    report = detect_obsession_cycles(
        intensity_rows_by_level(db.fetch_daily_intensity_rows(), "sub_topic", db.entity_alias_map()),
        today=datetime.combine(end - timedelta(days=1), datetime.min.time()),
    )
    month_key = start.strftime("%Y-%m")
    all_cycles = report.current + report.history
    typical = report.typical_duration_days
    commits = db.get_git_commits(s, e)
    series = daily_social_series(db.get_social_hourly_stats(s), db.get_daily_production_minutes(s), db.get_measured_days(s))
    series = [d for d in series if d["day"] < end.isoformat()]
    revisions_this_month = {b["id"] for b in db.get_beliefs(status=None) if str(b["first_seen"])[:7] == month_key}
    revised = [b for b in db.get_beliefs(status="revised") if b.get("revised_by") in revisions_this_month]
    cons_no_output = [r for r in rows if r.consumption_min >= 120 and r.crystallization_min == 0]
    return {
        "month": month_key,
        "ratio": ratio(rows),
        "previous_ratio": ratio(prev_rows)[0],
        "boulimie": [r for r in sorted(rows, key=lambda r: -r.consumption_min) if r.quadrant == "boulimie"][:3],
        "forge": [r for r in sorted(rows, key=lambda r: -r.crystallization_min) if r.quadrant == "forge"][:3],
        "consumption_without_output": cons_no_output[:5],
        "cycles_started": [c for c in all_cycles if c.start[:7] == month_key],
        "cycles_overdue": [c for c in report.current if c.position and c.position > 1.0],
        "cycles_dropped_early": [c for c in report.history if c.end[:7] == month_key and typical and c.duration_days < 0.5 * typical],
        "typical_duration_days": typical,
        "commits": len(commits),
        "social": social_production_correlation(series) if series else None,
        "social_phases": detect_social_phases(series) if series else [],
        "revised_beliefs": revised,
    }


def render_month_facts(f: Dict[str, Any]) -> List[str]:
    ratio, cons, cryst = f["ratio"]
    prev = f["previous_ratio"]
    lines = [f"- Temps consommé : {cons} min ; temps cristallisé : {cryst} min ; part cristallisée : "
             f"{round(ratio * 100) if ratio is not None else '—'} %" + (f" (mois précédent : {round(prev * 100)} %)" if prev is not None else "")]
    if f["boulimie"]:
        lines.append("- Boulimie (beaucoup consommé, peu produit) : " + ", ".join(f"{r.sub_topic} ({round(r.consumption_min)} min)" for r in f["boulimie"]))
    if f["forge"]:
        lines.append("- Forge (temps surtout cristallisé) : " + ", ".join(f"{r.sub_topic} ({round(r.crystallization_min)} min)" for r in f["forge"]))
    if f["consumption_without_output"]:
        lines.append("- Consommation sans aucune production : " + ", ".join(f"{r.sub_topic} ({round(r.consumption_min)} min)" for r in f["consumption_without_output"]))
    lines.append(f"- Commits : {f['commits']}")
    if f["typical_duration_days"]:
        lines.append(f"- Durée-type de vos cycles d'obsession : {round(f['typical_duration_days'])} jours")
    if f["cycles_started"]:
        lines.append("- Cycles démarrés ce mois : " + ", ".join(f"{c.key} ({c.launch_intensity_min} min/j au démarrage)" for c in f["cycles_started"]))
    if f["cycles_overdue"]:
        lines.append("- Cycles en cours au-delà de la durée-type : " + ", ".join(f"{c.key} ({round(c.position * 100)} %)" for c in f["cycles_overdue"]))
    if f["cycles_dropped_early"]:
        lines.append("- Cycles abandonnés avant la moitié de la durée-type : " + ", ".join(f"{c.key} ({c.duration_days} j)" for c in f["cycles_dropped_early"]))
    if f["social"] and f["social"].get("same_day_r") is not None:
        lines.append(f"- Social ↔ production : {f['social']['verdict']} (r = {f['social']['same_day_r']})")
    for p in f["social_phases"]:
        lines.append(f"- Phase {'burst social' if p['phase'] == 'burst' else 'ermite'} du {p['start']} au {p['end']}")
    for b in f["revised_beliefs"]:
        lines.append(f"- Croyance révisée : « {b['statement']} » ({b['stance']})")
    return lines


def bias_report_path(month_key: str):
    return settings.REPORTS_DIR / f"Biais_{month_key}.md"


def generate_bias_report(db: DBManager, month: date, use_llm: bool = True):
    """Écrit le rapport de biais du mois ; sans modèle, les faits seuls (complétés plus tard)."""
    facts = compute_month_facts(db, month)
    fact_lines = render_month_facts(facts)
    analysis: Optional[BiasReportSchema] = None
    if use_llm and llm_client.is_alive():
        try:
            analysis = llm_client.generate_structured(
                prompt=PROMPT_BIAS_REPORT_USER.format(month=facts["month"], facts_block="\n".join(fact_lines)),
                response_model=BiasReportSchema,
                system=PROMPT_BIAS_REPORT_SYSTEM,
                model=settings.MODEL_HEAVY_SYNTHESIS,
                keep_alive="5m",
            )
        except Exception as exc:
            logger.warning("Lecture des biais du mois %s impossible : %s", facts["month"], exc)
        finally:
            llm_client.unload_model(settings.MODEL_HEAVY_SYNTHESIS)
    lines = [f"# Rapport de biais — {facts['month']}", "",
             f"> Généré par l'Exocortex le {datetime.now().strftime('%Y-%m-%d')} à partir de vos données du mois.", "",
             "## Faits mesurés", "", *fact_lines, ""]
    if analysis:
        lines += ["## Lecture", "", analysis.summary.strip(), ""]
        for b in analysis.biases:
            lines += [f"### {b.name}", "", f"- **Indices :** {b.evidence}", f"- **Pour le mois prochain :** {b.suggestion}", ""]
    else:
        lines += ["## Lecture", "", "_Analyse des biais en attente du modèle local : elle sera ajoutée au prochain passage._", "", LLM_PENDING_MARKER]
    path = bias_report_path(facts["month"])
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, "\n".join(lines).rstrip() + "\n")
    return path


def maybe_generate_monthly_report(db: DBManager, today: Optional[date] = None, use_llm: bool = True):
    """Rapport du mois écoulé, dès le 1er du mois ; régénéré si l'analyse attendait le modèle."""
    today = today or date.today()
    previous = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
    path = bias_report_path(previous.strftime("%Y-%m"))
    if path.exists() and (LLM_PENDING_MARKER not in path.read_text(encoding="utf-8") or not (use_llm and llm_client.is_alive())):
        return None
    return generate_bias_report(db, previous, use_llm=use_llm)


# ==============================================================================
# QUESTION SOCRATIQUE DU MATIN (REPLI)
# ==============================================================================

def socratic_context_lines(db: DBManager, today: Optional[date] = None, limit: int = 3) -> List[str]:
    """Croyances anciennes et cycles en cours, proposés au bootloader pour inspirer la question du matin."""
    today = today or date.today()
    old = sorted(db.get_beliefs(), key=lambda b: str(b["last_seen"]))[:limit]
    lines = [f"- Croyance du {str(b['first_seen'])[:10]} : « {b['statement']} » ({b['stance']})" for b in old]
    try:
        report = detect_obsession_cycles(intensity_rows_by_level(db.fetch_daily_intensity_rows(), "sub_topic"),
                                         today=datetime.combine(today, datetime.min.time()))
        lines += [f"- Obsession en cours : {c.key} ({c.phase or 'phase inconnue'})" for c in report.current[:limit]]
    except Exception:
        pass
    return lines


def socratic_fallback_question(db: DBManager, today: Optional[date] = None) -> str:
    """Question déterministe : la plus ancienne croyance non revue, sinon un cycle au-delà de sa durée-type."""
    today = today or date.today()
    beliefs = sorted(db.get_beliefs(), key=lambda b: str(b["last_seen"]))
    if beliefs and str(beliefs[0]["last_seen"])[:10] <= (today - timedelta(days=180)).isoformat():
        b = beliefs[0]
        return f"Depuis le {str(b['last_seen'])[:10]}, pensez-vous toujours que « {b['statement']} » ? Qu'est-ce qui vous ferait changer d'avis ?"
    try:
        report = detect_obsession_cycles(intensity_rows_by_level(db.fetch_daily_intensity_rows(), "sub_topic"),
                                         today=datetime.combine(today, datetime.min.time()))
        overdue = [c for c in report.current if c.position and c.position > 1.0]
        if overdue:
            return f"« {overdue[0].key} » dure plus que vos obsessions habituelles : qu'en attendez-vous encore, concrètement ?"
    except Exception:
        pass
    return "Qu'est-ce qui, dans le travail d'hier, mériterait d'être défendu devant quelqu'un qui pense le contraire ?"
