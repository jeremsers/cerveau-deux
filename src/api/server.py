"""
Serveur API REST FastAPI & Command Center Web Exocortex (v0.5.0 - EXO-014).
Fournit les points de terminaison pour la télémétrie cognitive, le GraphRAG hybride,
le studio Kanban SOTA et l'orchestration système.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.base import BaseHTTPMiddleware

from src import __version__
from src.config import (
    AUTHORIZED_SEMANTIC_TOPICS,
    COGNITIVE_MODES,
    DISTILLATION_STATUSES,
    normalize_cognitive_mode,
    settings,
)
from src.consolidators.drive_compiler import DriveCompiler
from src.consolidators.kanban_engine import _slugify, build_project_record, kanban_engine
from src.consolidators.night_consolidator import ConsolidationRunningError, NightConsolidator, is_consolidation_running
from src.database.db_manager import DBManager, ProjectRecord
from src.database.graph_rag import HybridGraphRAG, extract_wikilinks
from src.llm.ollama_client import HardwareProbe, VRAMBusyError, llm_client
from src.utils.markdown_io import concept_note_activity, parse_concept_file
from src.utils.cognitive_metrics import (
    CHARS_PER_OUTPUT_MIN,
    CHAT_TURN_INPUT_MIN,
    COMMIT_OUTPUT_MIN,
    FOOTPRINT_INPUT_MIN,
    HYPERFOCUS_TUNNEL_MIN_SEC,
    NOTE_CREATED_MAX_MIN,
    NOTE_ENRICHED_MIN,
    QUADRANTS,
    build_crystallization_matrix,
    build_daily_kpis,
    build_topic_hierarchy,
    compute_drift_status,
    compute_focus_tunnels,
    detect_obsession_cycles,
    diagnose_circadian,
    intensity_rows_by_level,
    build_weekly_heatmaps,
    daily_social_series,
    detect_social_phases,
    social_production_correlation,
)
from src.utils.local_auth import TOKEN_HEADER, get_local_token, token_matches
from src.utils.path_safety import UnsafePathError, resolve_within
from src.utils.scheduler import consolidation_status

logger = logging.getLogger("Exocortex.API")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")


# ==============================================================================
# MODÈLES PYDANTIC POUR LES REQUÊTES
# ==============================================================================

class ProjectCreateRequest(BaseModel):
    project_id: str = Field(..., description="Slug unique du projet (ex: homelab-media)")
    name: str = Field(..., description="Nom complet d'affichage")
    prefix: str = Field(..., description="Préfixe des identifiants de tickets (ex: HLAB)")
    repo_path: Optional[str] = Field(None, description="Chemin absolu vers le dépôt local")
    description: Optional[str] = Field("", description="Description architecturale du projet")


class TaskCreateRequest(BaseModel):
    project_id: str = Field("exocortex", description="Identifiant du projet parent")
    title: str = Field(..., description="Titre concis de la tâche ou de l'idée")
    component_tag: Optional[str] = Field("general", description="Sous-module ou composant")
    summary_pitch: Optional[str] = Field("", description="Expression du besoin ou pitch")
    priority: Optional[int] = Field(2, ge=1, le=4, description="Priorité (1=urgent, 4=optionnel)")
    complexity: Optional[str] = Field("M", description="Complexité estimée (S, M, L, XL)")
    initial_status: Optional[str] = Field("radar", pattern="^(radar|needs_spec|ready_for_agent|in_progress|done|icebox)$", description="Statut initial")


class TaskStatusUpdateRequest(BaseModel):
    # Vocabulaire fermé (v0.9.5, S2) : un statut inconnu ferait disparaître la tâche de toutes les colonnes
    status: str = Field(..., pattern="^(radar|needs_spec|ready_for_agent|in_progress|done|icebox)$", description="Nouveau statut Kanban")


class SocraticChallengeRequest(BaseModel):
    idea: str = Field(..., min_length=10, max_length=4000, description="Idée à confronter à votre passé")
    min_age_months: Optional[int] = Field(None, ge=0, le=120, description="Ancienneté minimale des messages opposés")


class IdeaStatusRequest(BaseModel):
    status: str = Field(..., pattern="^(inbox|incubation|archived)$", description="Nouveau statut de l'idée")


class IdeaPromoteRequest(BaseModel):
    project_id: str = Field("exocortex", description="Projet Kanban de destination")


class SpecIngestRequest(BaseModel):
    raw_markdown: str = Field(..., description="Contenu Markdown de la spécification")
    target_task_id: Optional[str] = Field(None, description="Task ID ciblé (optionnel)")


# ==============================================================================
# APPLICATION FASTAPI
# ==============================================================================

app = FastAPI(
    title="Exocortex Cognitive Command Center API",
    version=__version__,
    description="API REST unifiée pour l'Exocortex, la télémétrie cognitive, le GraphRAG et le Kanban SOTA.",
)

# ==============================================================================
# SÉCURITÉ HTTP (v0.5.2 — D1, D2, D5)
# ==============================================================================
# Modèle de menace : une page web ouverte dans le navigateur de l'utilisateur ne doit ni lire
# les données (CORS restreint, Host vérifié contre le DNS rebinding) ni déclencher d'écriture
# (jeton local exigé dans un en-tête personnalisé, donc soumis à un pré-vol CORS refusé).

CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "script-src 'self' https://cdn.plot.ly https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "font-src 'self' data:; "
    "connect-src 'self'; "
    "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
)

_TOKEN_EXEMPT_PATHS = {"/api/auth/token"}
# Routes GET à effet de bord (bascule de statut, chargement du modèle d'embedding, arborescence disque)
_PROTECTED_GET_PATTERN = re.compile(r"^/api/kanban/tasks/[^/]+/(context-pack|coder-prompt)$")


def _requires_token(method: str, path: str) -> bool:
    if not path.startswith("/api/") or path in _TOKEN_EXEMPT_PATHS:
        return False
    if method in ("GET", "HEAD"):
        return bool(_PROTECTED_GET_PATTERN.match(path))
    return method != "OPTIONS"


def _is_foreign_browser_request(request: Request) -> bool:
    """
    Requête émise par une page d'un autre site (v0.9.4, S1) : le navigateur pose `Sec-Fetch-Site` sur toute
    requête, y compris une image ou un script « no-cors » dont la réponse est illisible mais l'effet exécuté
    (chargement de bge-m3, verrou VRAM). Seules la page servie par l'API et les origines de dev passent.
    """
    site = request.headers.get("sec-fetch-site")
    return site in ("cross-site", "same-site") and request.headers.get("origin") not in settings.WEB_GUI_CORS_ORIGINS


async def security_middleware(request: Request, call_next):
    """Vérifie le jeton local des routes sensibles et pose les en-têtes de sécurité."""
    if request.url.path.startswith("/api/") and request.method != "OPTIONS" and _is_foreign_browser_request(request):
        response = JSONResponse(status_code=403, content={"detail": "Requête d'un site tiers refusée."})
    elif _requires_token(request.method, request.url.path) and not token_matches(
        "api", request.headers.get(TOKEN_HEADER)
    ):
        response = JSONResponse(status_code=401, content={"detail": "Jeton local manquant ou invalide."})
    else:
        response = await call_next(request)
    response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


# Ordre Starlette : le dernier middleware ajouté est le plus externe (CORS répond aux pré-vols).
app.add_middleware(BaseHTTPMiddleware, dispatch=security_middleware)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.WEB_GUI_ALLOWED_HOSTS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.WEB_GUI_CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type", TOKEN_HEADER],
)


@app.get("/api/auth/token")
def get_api_token(request: Request) -> Dict[str, str]:
    """
    Remet le jeton local à l'interface web servie par ce serveur (même origine) ou à une
    origine de développement autorisée. Une page tierce reçoit 403 et, faute d'en-tête CORS,
    ne pourrait de toute façon pas lire la réponse.
    """
    fetch_site = request.headers.get("sec-fetch-site")
    origin = request.headers.get("origin")
    same_origin = fetch_site in (None, "same-origin", "none")
    if not same_origin and origin not in settings.WEB_GUI_CORS_ORIGINS:
        raise HTTPException(status_code=403, detail="Origine non autorisée.")
    return {"token": get_local_token("api"), "header": TOKEN_HEADER}


def _get_read_db() -> DBManager:
    return DBManager(read_only=True)


_graph_rag_instance: Optional[HybridGraphRAG] = None


def _get_graph_rag() -> HybridGraphRAG:
    """
    Instance GraphRAG partagée entre requêtes (v0.5.7, C12) : l'index des fiches n'est plus
    relu et reparsé à chaque recherche, seulement quand 02_Concepts/ change.
    """
    global _graph_rag_instance
    if _graph_rag_instance is None or _graph_rag_instance.concepts_dir != settings.CONCEPTS_DIR:
        _graph_rag_instance = HybridGraphRAG()
    return _graph_rag_instance


# ==============================================================================
# 1. SYSTÈME, VRAM & PROACTIVITÉ
# ==============================================================================

@app.get("/api/system/status")
def get_system_status() -> Dict[str, Any]:
    """Retourne la VRAM live, le statut d'Ollama, le bootloader et l'état du DriftGuard."""
    free_gb, total_gb = HardwareProbe.get_vram_info()
    used_gb = round(max(0.0, total_gb - free_gb), 2)
    alive = llm_client.is_alive()

    # Chargement Bootloader
    bootloader_content = ""
    if settings.BOOTLOADER_PATH.exists():
        try:
            bootloader_content = settings.BOOTLOADER_PATH.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            logger.warning("Échec lecture bootloader : %s", exc)

    # État du DriftGuard : objet stable, `active` calculé côté serveur (alerte de moins d'une heure, B3)
    raw_drift: Optional[Dict[str, Any]] = None
    if settings.DRIFT_STATE_PATH.exists():
        try:
            raw_drift = json.loads(settings.DRIFT_STATE_PATH.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning("Échec lecture drift_state : %s", exc)

    return {
        "vram": {
            "free_gb": free_gb,
            "total_gb": total_gb,
            "used_gb": used_gb,
        },
        "ollama_alive": alive,
        "bootloader_content": bootloader_content,
        "drift_state": compute_drift_status(raw_drift).model_dump(),
        # Dernière consolidation, nuit manquée, consolidation en cours (v0.9.6, F1)
        "consolidation": consolidation_status(),
    }


@app.get("/api/meta/vocabulary")
def get_vocabulary() -> Dict[str, Any]:
    """Vocabulaires partagés (modes cognitifs, statuts de distillation, topics) servis aux interfaces (B2, B5)."""
    return {
        "cognitive_modes": [{"key": k, **v} for k, v in COGNITIVE_MODES.items()],
        "distillation_statuses": [{"key": k, "label": v} for k, v in DISTILLATION_STATUSES.items()],
        "semantic_topics": list(AUTHORIZED_SEMANTIC_TOPICS.keys()),
    }


@app.post("/api/system/trigger-consolidate")
def trigger_consolidate(background_tasks: BackgroundTasks) -> Dict[str, str]:
    """Déclenche la consolidation nocturne en arrière-plan (409 si une consolidation tourne déjà, v0.9.3)."""
    if is_consolidation_running():
        raise HTTPException(status_code=409, detail="Une consolidation est déjà en cours.")

    def _run() -> None:
        try:
            NightConsolidator().consolidate()
        except ConsolidationRunningError as exc:
            logger.info("%s", exc)
        except Exception as exc:
            logger.error("Erreur lors de la consolidation en arrière-plan : %s", exc)

    background_tasks.add_task(_run)
    return {
        "status": "triggered",
        "message": "Consolidation nocturne démarrée en tâche de fond.",
    }


@app.post("/api/system/trigger-drive-compile")
def trigger_drive_compile() -> Dict[str, Any]:
    """Déclenche la compilation des méga-documents Google Drive."""
    try:
        compiler = DriveCompiler()
        files = compiler.compile_all()
        return {
            "status": "success",
            "files": files,
        }
    except Exception as exc:
        logger.error("Échec compilation Google Drive : %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


# ==============================================================================
# 2. TÉLÉMÉTRIE & ANALYTIQUE (READ-ONLY)
# ==============================================================================

@app.get("/api/telemetry/kpis")
def get_telemetry_kpis() -> Dict[str, Any]:
    """Retourne les métriques macro consolidées de l'activité cognitive."""
    return _get_read_db().fetch_macro_kpis()


@app.get("/api/telemetry/dates")
def get_telemetry_dates() -> List[str]:
    """Retourne la liste des dates (YYYY-MM-DD) disposant de données de télémétrie."""
    return _get_read_db().fetch_all_activity_dates()


@app.get("/api/telemetry/timeline")
def get_telemetry_timeline(date_str: Optional[str] = Query(None, alias="date")) -> Dict[str, Any]:
    """Retourne les événements de télémétrie, tunnels d'hyperfocus et métriques journalières pour une date donnée."""
    db = _get_read_db()
    if not date_str:
        all_dates = db.fetch_all_activity_dates()
        target_str = all_dates[0] if all_dates else date.today().isoformat()
    else:
        try:
            # Valide le format de date
            _ = date.fromisoformat(date_str)
            target_str = date_str
        except ValueError:
            raise HTTPException(status_code=400, detail="Format de date invalide (attendu: YYYY-MM-DD)")

    events = db.fetch_timeline_for_date(target_str)
    for ev in events:
        ev["cognitive_mode"] = normalize_cognitive_mode(ev.get("cognitive_mode"))

    with db.get_ro_connection() as conn:
        row = conn.execute("SELECT * FROM daily_metrics WHERE date = ?;", (target_str,)).fetchone()
        turns_row = conn.execute(
            "SELECT SUM(turn_count) FROM chat_sessions WHERE DATE(timestamp_start) = ?;", (target_str,)
        ).fetchone()
    chat_turns = int(turns_row[0] or 0) if turns_row else 0

    # Tunnels : même définition que la consolidation nocturne et Streamlit (B7)
    tunnels = compute_focus_tunnels(events)
    focus_tunnels = [
        t.model_dump() for t in sorted(tunnels, key=lambda t: t.start_time)
        if t.duration_sec >= HYPERFOCUS_TUNNEL_MIN_SEC
    ]

    # KPIs : un seul modèle construit dans les deux cas, journée consolidée ou non (B1)
    kpis = build_daily_kpis(target_str, events, tunnels, chat_turns, dict(row) if row else None)

    return {
        "date": target_str,
        "events": events,
        "daily_metric": kpis.model_dump(),
        "focus_tunnels": focus_tunnels,
    }


@app.get("/api/telemetry/treemap")
def get_telemetry_treemap() -> List[Dict[str, Any]]:
    """Retourne les données d'agrégation hiérarchique pour le Treemap cognitif."""
    rows = _get_read_db().fetch_treemap_data()
    for r in rows:
        r["cognitive_mode"] = normalize_cognitive_mode(r.get("cognitive_mode"))
        r["semantic_topic"] = r.get("semantic_topic") or "Non_Classe"
    return rows


def _period_start(days: Optional[int]) -> Optional[str]:
    """Début de période « il y a N jours » (minuit), ou None pour tout l'historique."""
    if not days:
        return None
    return (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d 00:00:00")


@app.get("/api/telemetry/hierarchy")
def get_telemetry_hierarchy(days: Optional[int] = Query(None, ge=1, le=3650)) -> Dict[str, Any]:
    """Hiérarchie Pilier → Sous-domaine → Entité → Mode (minutes), pour le sunburst multi-échelle."""
    db = _get_read_db()
    nodes = build_topic_hierarchy(db.fetch_hierarchy_rows(_period_start(days)), db.entity_alias_map())
    return {"days": days, "nodes": [n.model_dump() for n in nodes]}


@app.get("/api/telemetry/crystallization")
def get_telemetry_crystallization(days: Optional[int] = Query(30, ge=1, le=3650)) -> Dict[str, Any]:
    """Matrice Consommation vs Cristallisation par sous-domaine sur la période."""
    db = _get_read_db()
    start = _period_start(days)
    sources = db.fetch_crystallization_sources(start)
    rows = build_crystallization_matrix(
        sources["activity"], sources["footprints"], sources["chats"], sources["commits"], concept_note_activity(start)
    )
    return {
        "days": days,
        "rows": [r.model_dump() for r in rows],
        "quadrants": QUADRANTS,
        "weights": {
            "footprint_input_min": FOOTPRINT_INPUT_MIN,
            "chat_turn_input_min": CHAT_TURN_INPUT_MIN,
            "commit_output_min": COMMIT_OUTPUT_MIN,
            "note_created_max_min": NOTE_CREATED_MAX_MIN,
            "note_enriched_min": NOTE_ENRICHED_MIN,
            "chars_per_output_min": CHARS_PER_OUTPUT_MIN,
        },
    }


@app.get("/api/telemetry/obsessions")
def get_telemetry_obsessions(level: str = Query("sub_topic", pattern="^(sub_topic|entity)$")) -> Dict[str, Any]:
    """Cycles d'obsession par sous-domaine ou entité, courbe-type personnelle et position des cycles en cours."""
    db = _get_read_db()
    rows = intensity_rows_by_level(db.fetch_daily_intensity_rows(), level, db.entity_alias_map())
    return detect_obsession_cycles(rows, level=level).model_dump()


@app.get("/api/social/overview")
def get_social_overview(days: Optional[int] = Query(90, ge=1, le=3650)) -> Dict[str, Any]:
    """
    Rythmes sociaux (v0.8.1) : cartes horaires social vs production, série quotidienne et phases
    (burst social / ermite), corrélation avec la production, statistiques par conversation.
    """
    db = _get_read_db()
    start = _period_start(days)
    hourly = db.get_social_hourly_stats(start)
    series = daily_social_series(hourly, db.get_daily_production_minutes(start), db.get_measured_days(start))
    phases = detect_social_phases(series)
    conversations = db.get_social_conversation_stats()
    if start:
        conversations = [c for c in conversations if (c.get("last_ts") or "") >= start]
    # Sous-domaines de vos messages par interlocuteur (v0.8.2)
    subs = db.get_sub_topics_by_conversation()
    for c in conversations:
        c["top_sub_topics"] = subs.get(f"{c['source']}:{c['conversation_id']}", [])
    return {
        "days": days,
        "heatmaps": build_weekly_heatmaps(hourly, db.get_production_by_hour(start)),
        "daily": series,
        "phases": phases,
        "correlation": social_production_correlation(series),
        "conversations": conversations[:50],
        "totals": {
            "sent": sum(s["sent"] for s in series),
            "received": sum(s["received"] for s in series),
            "conversations": len(conversations),
        },
        # Le paquet Discord ne contient que vos messages : pas de « reçus » ni de ratio côté Discord
        "outbound_only_sources": ["discord"],
    }


@app.get("/api/telemetry/archaeology")
def get_telemetry_archaeology() -> Dict[str, Any]:
    """Retourne les sessions archéologiques et calcule les archétypes cognitifs."""
    db = _get_read_db()
    sessions = db.fetch_archaeology_sessions()
    if not sessions:
        return {
            "total_sessions": 0,
            "archetypes": [],
            "monthly_series": [],
            "topics": [],
        }

    now_dt = datetime.now()
    topic_sessions: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    monthly_agg: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for s in sessions:
        top = s["topic"]
        topic_sessions[top].append(s)
        ts = s["timestamp"]
        dt = now_dt
        if isinstance(ts, str):
            try:
                dt = datetime.fromisoformat(ts)
            except Exception:
                pass
        elif isinstance(ts, datetime):
            dt = ts
        ym = dt.strftime("%Y-%m")
        monthly_agg[ym][top] += 1

    archetypes_list: List[Dict[str, Any]] = []
    for top, s_list in topic_sessions.items():
        dt_list = []
        for s in s_list:
            ts = s["timestamp"]
            cur_dt = now_dt
            if isinstance(ts, str):
                try:
                    cur_dt = datetime.fromisoformat(ts)
                except Exception:
                    pass
            elif isinstance(ts, datetime):
                cur_dt = ts
            dt_list.append(cur_dt)

        min_d = min(dt_list)
        max_d = max(dt_list)
        span_days = max(1, (max_d - min_d).days)
        count = len(s_list)
        total_chars = sum(s.get("chars", 0) for s in s_list)
        recency_days = (now_dt - max_d).days

        if span_days > 180 and count >= 15:
            archetype = "🏛️ Pilier Fondamental"
        elif span_days < 45 and count >= 5:
            archetype = "⚡ Passion Éphémère (Burst)"
        elif recency_days < 30 and span_days < 60:
            archetype = "🌱 Sujet Émergent"
        else:
            archetype = "🔄 Intérêt Intermittent"

        archetypes_list.append({
            "topic": top,
            "archetype": archetype,
            "session_count": count,
            "first_focus": min_d.strftime("%Y-%m-%d"),
            "last_focus": max_d.strftime("%Y-%m-%d"),
            "span_days": span_days,
            "total_chars": int(total_chars),
        })

    archetypes_list.sort(key=lambda x: x["session_count"], reverse=True)

    all_months = sorted(monthly_agg.keys())
    all_topics = sorted(topic_sessions.keys())
    monthly_series: List[Dict[str, Any]] = []
    for m in all_months:
        row: Dict[str, Any] = {"month": m}
        for t in all_topics:
            row[t] = monthly_agg[m].get(t, 0)
        monthly_series.append(row)

    return {
        "total_sessions": len(sessions),
        "archetypes": archetypes_list,
        "monthly_series": monthly_series,
        "topics": all_topics,
    }


@app.get("/api/telemetry/circadian")
def get_telemetry_circadian() -> Dict[str, Any]:
    """Retourne la matrice 7j x 24h et les quadrants horaires pour l'analyse circadienne."""
    db = _get_read_db()
    timestamps = db.fetch_circadian_timestamps()
    days = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]

    # Matrice 7 x 24
    matrix: List[List[int]] = [[0 for _ in range(24)] for _ in range(7)]
    quadrants = {
        "Nuit Profonde (00h - 06h)": 0,
        "Matinée (06h - 12h)": 0,
        "Après-Midi (12h - 18h)": 0,
        "Soirée & Crépuscule (18h - 00h)": 0,
    }

    for ts_str in timestamps:
        try:
            # Traite format ISO classique ou avec espace
            clean_ts = ts_str.replace("Z", "+00:00")
            dt = datetime.fromisoformat(clean_ts)
        except Exception:
            continue

        weekday = dt.weekday()  # Lundi = 0, Dimanche = 6
        hour = dt.hour
        matrix[weekday][hour] += 1

        if 0 <= hour < 6:
            quadrants["Nuit Profonde (00h - 06h)"] += 1
        elif 6 <= hour < 12:
            quadrants["Matinée (06h - 12h)"] += 1
        elif 12 <= hour < 18:
            quadrants["Après-Midi (12h - 18h)"] += 1
        else:
            quadrants["Soirée & Crépuscule (18h - 00h)"] += 1

    return {
        "days": days,
        "hours": list(range(24)),
        "matrix": matrix,
        "quadrants": quadrants,
        "total_events": len(timestamps),
        "diagnosis": diagnose_circadian(quadrants),
    }


# ==============================================================================
# 3. EXPLORATEUR ÉPISTÉMIQUE & EMPREINTES
# ==============================================================================

@app.get("/api/epistemic/chats")
def search_chats(
    q: str = Query("", description="Terme de recherche full-text"),
    topic: Optional[str] = Query(None, description="Filtre par sujet sémantique"),
    status: Optional[str] = Query(None, description="Filtre par statut de distillation"),
    limit: int = Query(50, ge=1, le=200, description="Nombre maximum de sessions"),
) -> List[Dict[str, Any]]:
    """Recherche full-text dans les sessions et messages Gemini."""
    db = _get_read_db()
    return db.search_chat_sessions(
        query=q,
        topic_filter=topic,
        status_filter=status,
        limit=limit,
    )


@app.get("/api/epistemic/chats/{session_id}/messages")
def get_chat_messages(session_id: str) -> List[Dict[str, Any]]:
    """Retourne la liste ordonnée des messages d'une session de chat."""
    db = _get_read_db()
    return db.fetch_messages_for_session(session_id)


@app.get("/api/epistemic/footprints/summary")
def get_footprints_summary() -> Dict[str, Any]:
    """Retourne les métriques globales, top chaînes/domaines et burst clusters."""
    db = _get_read_db()
    kpis = db.fetch_footprints_summary()
    top15 = db.fetch_top_channels_and_domains(limit=15)
    bursts = db.fetch_burst_clusters_summary(limit=25)
    return {
        "kpis": kpis,
        "top_channels_and_domains": top15,
        "burst_clusters": bursts,
    }


@app.get("/api/epistemic/footprints/search")
def search_footprints(
    q: str = Query("", description="Recherche textuelle dans le titre ou domaine"),
    source: Optional[str] = Query("Toutes", description="Filtre par source ('youtube', 'google_search', 'Toutes')"),
    clustered: bool = Query(False, description="Filtrer uniquement les empreintes en burst clusters"),
    linked: bool = Query(False, description="Filtrer uniquement les empreintes liées à Gemini"),
    limit: int = Query(100, ge=1, le=500, description="Nombre de résultats maximum"),
) -> List[Dict[str, Any]]:
    """Recherche dynamique dans les empreintes numériques."""
    db = _get_read_db()
    return db.search_footprints(
        query=q,
        source_filter=source or "Toutes",
        only_clustered=clustered,
        only_linked=linked,
        limit=limit,
    )


# ==============================================================================
# 4. GRAPHRAG HYBRIDE & CONCEPTS OBSIDIAN
# ==============================================================================

@app.get("/api/graphrag/search")
def search_graphrag(
    q: str = Query(..., description="Requête sémantique ou conceptuelle"),
    top_k: int = Query(5, ge=1, le=20, description="Nombre de nœuds Hop 0"),
    neighbor_k: int = Query(3, ge=1, le=10, description="Nombre de voisins Hop 1"),
    topic: Optional[str] = Query(None, description="Filtre par topic sémantique"),
) -> Dict[str, Any]:
    """
    Exécute la recherche GraphRAG hybride multi-sauts et formate les nœuds et arêtes
    pour la visualisation de graphe interactive.
    """
    try:
        with llm_client.vram_session(timeout=5.0):
            results = _get_graph_rag().search_hybrid(
                query=q,
                top_k=top_k,
                neighbor_k=neighbor_k,
                topic_filter=topic,
            )
    except VRAMBusyError as exc:
        raise HTTPException(status_code=503, detail=f"GPU occupé, réessayez plus tard : {exc}")

    primary_nodes = results.get("primary_nodes", [])
    linked_neighbors = results.get("linked_neighbors", [])
    episodic_traces = results.get("episodic_traces", [])
    source_nodes = results.get("source_nodes", [])

    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []
    seen_node_ids = set()

    for p in primary_nodes:
        nid = p["slug"]
        if nid not in seen_node_ids:
            seen_node_ids.add(nid)
            nodes.append({
                "id": nid,
                "label": p["title"],
                "type": "primary",
                "hop": 0,
                "topic": p["semantic_topic"],
                "similarity_pct": p.get("similarity_pct", 100),
                "file_path": p.get("file_path", ""),
                "excerpt": p.get("excerpt", ""),
            })

    for nb in linked_neighbors:
        nid = nb["slug"]
        if nid not in seen_node_ids:
            seen_node_ids.add(nid)
            nodes.append({
                "id": nid,
                "label": nb["title"],
                "type": "neighbor",
                "hop": 1,
                "topic": nb["semantic_topic"],
                "score": round(float(nb.get("score", 0.0)), 2),
                "file_path": nb.get("file_path", ""),
                "excerpt": nb.get("excerpt", ""),
            })

    # Construction des arêtes à partir des wikilinks réels
    for p in primary_nodes:
        p_slug = p["slug"]
        p_fpath = Path(p.get("file_path", ""))
        if p_fpath.exists():
            try:
                parsed = parse_concept_file(p_fpath)
                wikilinks = extract_wikilinks(parsed.body + "\n" + "\n".join(parsed.telemetry_lines))
                for target in wikilinks:
                    target_slug = _slugify(target)
                    for n in nodes:
                        if n["id"] == target_slug or n["label"].strip().lower() == target.strip().lower():
                            if p_slug != n["id"]:
                                edges.append({
                                    "source": p_slug,
                                    "target": n["id"],
                                    "relation": "wikilink",
                                })
            except Exception:
                pass

    # Si aucune arête trouvée, lier les voisins au premier nœud primaire
    if not edges and primary_nodes and linked_neighbors:
        hub = primary_nodes[0]["slug"]
        for nb in linked_neighbors:
            if hub != nb["slug"]:
                edges.append({
                    "source": hub,
                    "target": nb["slug"],
                    "relation": "wikilink",
                })

    # Sources lues ou regardées (v0.7.2) : nœuds distincts, similarité déjà pondérée
    for s in source_nodes:
        nid = f"source:{s['slug']}"
        if nid not in seen_node_ids:
            seen_node_ids.add(nid)
            nodes.append({
                "id": nid,
                "label": s["title"],
                "type": "source",
                "hop": 0,
                "topic": s["semantic_topic"],
                "similarity_pct": s.get("similarity_pct", 0),
                "source_kind": s.get("source_kind", "web"),
                "url": s.get("url", ""),
                "excerpt": s.get("excerpt", ""),
            })

    return {
        "query": q,
        "primary_nodes": primary_nodes,
        "linked_neighbors": linked_neighbors,
        "episodic_traces": episodic_traces,
        "source_nodes": source_nodes,
        "nodes": nodes,
        "edges": edges,
    }


@app.get("/api/concepts/{slug}")
def get_concept_by_slug(slug: str) -> Dict[str, Any]:
    """Lit et parse une fiche conceptuelle du coffre Obsidian 02_Concepts/."""
    clean_slug = slug[:-3] if slug.endswith(".md") else slug
    try:
        # Confinement strict sous 02_Concepts/ : '..', '/', '\\' refusés (D3)
        target_path = resolve_within(settings.CONCEPTS_DIR, f"{clean_slug}.md")
    except UnsafePathError:
        raise HTTPException(status_code=400, detail="Slug de fiche invalide.")

    if not target_path.exists():
        # Recherche insensible à la casse
        found: Optional[Path] = None
        target_lower = f"{clean_slug.lower()}.md"
        for p in settings.CONCEPTS_DIR.glob("*.md"):
            if p.name.lower() == target_lower:
                found = p
                break
        if not found:
            raise HTTPException(status_code=404, detail=f"Fiche conceptuelle '{slug}' introuvable.")
        target_path = found

    try:
        parsed = parse_concept_file(target_path)
        raw_md = target_path.read_text(encoding="utf-8", errors="replace")
        return {
            "slug": target_path.stem,
            "title": parsed.title_h1 or parsed.frontmatter.title,
            "frontmatter": parsed.frontmatter.model_dump(),
            "body": parsed.body,
            "telemetry_lines": parsed.telemetry_lines,
            "raw_markdown": raw_md,
        }
    except Exception as exc:
        logger.error("Erreur lors de la lecture du concept %s : %s", target_path, exc)
        raise HTTPException(status_code=500, detail=f"Erreur de lecture : {exc}")


@app.post("/api/socratic/challenge")
def socratic_challenge(req: SocraticChallengeRequest) -> Dict[str, Any]:
    """
    Avocat du diable historique (v0.8.3) : contre-arguments de « vous d'il y a un an », sourcés par
    vos fiches, vos croyances et vos anciens messages. Verrou VRAM interactif : 503 si le GPU est pris.
    """
    from src.consolidators.socratic_engine import challenge_idea

    try:
        with llm_client.vram_session(timeout=5.0):
            return challenge_idea(_get_read_db(), req.idea, req.min_age_months, graph_rag=_get_graph_rag())
    except VRAMBusyError as exc:
        raise HTTPException(status_code=503, detail=f"GPU occupé, réessayez plus tard : {exc}")


@app.get("/api/ideas")
def list_ideas(status: Optional[str] = Query(None, pattern="^(inbox|incubation|promoted|archived)$")) -> Dict[str, Any]:
    """Idées de l'incubateur (v0.9.0), les plus récemment mentionnées d'abord, avec les compteurs par statut."""
    db = _get_read_db()
    ideas = db.get_ideas()
    counts = {s: sum(1 for i in ideas if i["status"] == s) for s in DBManager.IDEA_STATUSES}
    return {"ideas": [i for i in ideas if not status or i["status"] == status], "counts": counts}


@app.get("/api/ideas/{idea_id}/socratic-prompt")
def get_idea_socratic_prompt(idea_id: int) -> Dict[str, Any]:
    """
    Prompt de session socratique pour une idée (v0.9.1), à coller dans une IA de conversation. La recherche
    GraphRAG prend le verrou VRAM interactif ; si le GPU est pris, le prompt est construit sans elle.
    """
    from src.consolidators.idea_incubator import build_socratic_session_prompt

    db = _get_read_db()
    idea = db.get_idea(idea_id)
    if not idea:
        raise HTTPException(status_code=404, detail="Idée introuvable.")
    try:
        with llm_client.vram_session(timeout=5.0):
            prompt = build_socratic_session_prompt(db, idea, graph_rag=_get_graph_rag())
        with_rag = True
    except VRAMBusyError:
        prompt = build_socratic_session_prompt(db, idea, graph_rag=None)
        with_rag = False
    return {"id": idea_id, "prompt": prompt, "with_graphrag": with_rag}


@app.post("/api/ideas/{idea_id}/status")
def update_idea_status(idea_id: int, req: IdeaStatusRequest) -> Dict[str, Any]:
    if not kanban_engine.db.set_idea_status(idea_id, req.status):
        raise HTTPException(status_code=404, detail="Idée introuvable.")
    return {"id": idea_id, "status": req.status}


@app.post("/api/ideas/{idea_id}/promote")
def promote_idea_to_kanban(idea_id: int, req: IdeaPromoteRequest) -> Dict[str, Any]:
    """Promotion d'une idée en tâche Kanban (statut « radar ») d'un clic."""
    from src.consolidators.idea_incubator import promote_idea

    try:
        task_id = promote_idea(kanban_engine.db, idea_id, project_id=req.project_id, kanban=kanban_engine)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {"id": idea_id, "status": "promoted", "task_id": task_id}


@app.get("/api/sources/{slug}")
def get_source_by_slug(slug: str) -> Dict[str, Any]:
    """Lit une fiche source de 04_Sources/Web ou 04_Sources/YouTube (v0.7.2)."""
    clean_slug = slug[:-3] if slug.endswith(".md") else slug
    for folder in (settings.WEB_SOURCES_DIR, settings.YOUTUBE_SOURCES_DIR):
        try:
            target_path = resolve_within(folder, f"{clean_slug}.md")
        except UnsafePathError:
            raise HTTPException(status_code=400, detail="Slug de source invalide.")
        if target_path.exists():
            parsed = parse_concept_file(target_path)
            return {
                "slug": target_path.stem,
                "title": parsed.title_h1 or parsed.frontmatter.title,
                "frontmatter": parsed.frontmatter.model_dump(),
                "body": parsed.body,
                "telemetry_lines": parsed.telemetry_lines,
                "raw_markdown": target_path.read_text(encoding="utf-8", errors="replace"),
            }
    raise HTTPException(status_code=404, detail=f"Source '{slug}' introuvable.")


# ==============================================================================
# 5. KANBAN EXÉCUTIF & STUDIO SOTA (KanbanEngine)
# ==============================================================================

@app.get("/api/kanban/projects")
def get_kanban_projects() -> List[Dict[str, Any]]:
    """Retourne la liste des projets configurés dans le Kanban."""
    projects = kanban_engine.db.get_projects()
    if not projects:
        return [{"project_id": "exocortex", "name": "Exocortex & Télémétrie Cognitive", "prefix": "EXO"}]
    return projects


def _build_project_or_400(project_id: str, req: ProjectCreateRequest) -> ProjectRecord:
    try:
        return build_project_record(
            project_id=project_id,
            name=req.name,
            prefix=req.prefix,
            repo_path=req.repo_path,
            description=req.description or "",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/kanban/projects")
def create_kanban_project(req: ProjectCreateRequest) -> Dict[str, Any]:
    """Crée un projet Kanban. Refuse un slug existant (409) : la mise à jour passe par PUT."""
    record = _build_project_or_400(req.project_id, req)
    try:
        kanban_engine.db.create_project(record)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    saved = kanban_engine.db.get_project_by_id(record.project_id)
    return saved or {}


@app.put("/api/kanban/projects/{project_id}")
def update_kanban_project(project_id: str, req: ProjectCreateRequest) -> Dict[str, Any]:
    """Met à jour un projet existant sans toucher à ses tâches (ON CONFLICT DO UPDATE, A2)."""
    if not kanban_engine.db.get_project_by_id(project_id):
        raise HTTPException(status_code=404, detail=f"Projet '{project_id}' introuvable.")
    record = _build_project_or_400(project_id, req)
    if record.project_id != project_id:
        raise HTTPException(status_code=400, detail="Le slug d'un projet ne peut pas être modifié.")
    kanban_engine.db.upsert_project(record)
    return kanban_engine.db.get_project_by_id(project_id) or {}


@app.get("/api/kanban/tasks")
def get_kanban_tasks(
    project_id: Optional[str] = Query("exocortex", description="ID du projet filtré"),
    tag: Optional[str] = Query(None, description="Sous-module / composant"),
    q: Optional[str] = Query(None, description="Recherche textuelle dans les tickets"),
) -> List[Dict[str, Any]]:
    """Retourne la liste filtrée des tâches Kanban."""
    tasks = kanban_engine.db.get_kanban_tasks(project_id=project_id)
    if tag and tag != "Tous":
        tasks = [t for t in tasks if t.get("component_tag") == tag]
    if q and q.strip():
        q_low = q.strip().lower()
        tasks = [
            t for t in tasks
            if q_low in t["title"].lower()
            or q_low in t.get("summary_pitch", "").lower()
            or q_low in t["task_id"].lower()
        ]
    return tasks


@app.post("/api/kanban/tasks")
def create_kanban_task(req: TaskCreateRequest) -> Dict[str, Any]:
    """Crée une nouvelle tâche Kanban et met à jour AGENT_QUEUE.md."""
    try:
        task_id = kanban_engine.create_task(
            project_id=req.project_id,
            title=req.title,
            component_tag=req.component_tag or "general",
            summary_pitch=req.summary_pitch or "",
            priority=req.priority or 2,
            complexity=req.complexity or "M",
            initial_status=req.initial_status or "radar",
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    task = kanban_engine.db.get_kanban_task_by_id(task_id)
    return task or {}


@app.patch("/api/kanban/tasks/{task_id}/status")
def update_kanban_task_status(task_id: str, req: TaskStatusUpdateRequest) -> Dict[str, Any]:
    """Met à jour le statut d'une tâche Kanban et recompile le manifeste."""
    task = kanban_engine.db.get_kanban_task_by_id(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"Tâche '{task_id}' introuvable.")

    kanban_engine.db.update_kanban_task_status(task_id=task_id, new_status=req.status)
    kanban_engine.compile_agent_queue_manifest()
    updated = kanban_engine.db.get_kanban_task_by_id(task_id)
    return updated or {}


@app.delete("/api/kanban/tasks/{task_id}")
def delete_kanban_task(task_id: str) -> Dict[str, Any]:
    """Supprime une tâche Kanban et actualise le manifeste."""
    task = kanban_engine.db.get_kanban_task_by_id(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"Tâche '{task_id}' introuvable.")

    kanban_engine.db.delete_kanban_task(task_id)
    kanban_engine.compile_agent_queue_manifest()
    return {"status": "deleted", "task_id": task_id}


@app.get("/api/kanban/tasks/{task_id}/context-pack")
def get_task_context_pack(task_id: str) -> Dict[str, Any]:
    """Génère le prompt Context-Pack haute-fidélité pour Gemini Web App."""
    try:
        prompt = kanban_engine.build_sota_context_pack_prompt(task_id)
        return {
            "task_id": task_id,
            "prompt": prompt,
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.get("/api/kanban/tasks/{task_id}/coder-prompt")
def get_task_coder_prompt(
    task_id: str,
    mark_in_progress: bool = Query(False, description="Bascule automatiquement le ticket en 'in_progress'"),
) -> Dict[str, Any]:
    """Extrait chirurgicalement le prompt codeur et bascule optionnellement le statut."""
    task = kanban_engine.db.get_kanban_task_by_id(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"Tâche '{task_id}' introuvable.")

    prompt = kanban_engine.extract_coder_prompt_from_spec(task_id)
    if mark_in_progress and task.get("status") != "in_progress":
        kanban_engine.db.update_kanban_task_status(task_id=task_id, new_status="in_progress")
        kanban_engine.compile_agent_queue_manifest()
        task = kanban_engine.db.get_kanban_task_by_id(task_id) or task

    return {
        "task_id": task_id,
        "prompt": prompt,
        "status": task.get("status"),
    }


@app.post("/api/kanban/specs/ingest")
def ingest_kanban_spec(req: SpecIngestRequest) -> Dict[str, Any]:
    """Ingère une spécification Markdown brute et l'attache à une tâche Kanban."""
    try:
        updated_task = kanban_engine.attach_spec_to_task(
            raw_markdown=req.raw_markdown,
            target_task_id=req.target_task_id,
        )
        return updated_task
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        logger.error("Erreur ingestion spec : %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


# ==============================================================================
# 5b. COMPILATEUR DE CONTEXTE TOPOLOGIQUE v2 (ÉTAPE 2 — 0 MO VRAM)
# ==============================================================================

from src.api.compiler_routes import router as compiler_v2_router

app.include_router(compiler_v2_router)


# ==============================================================================
# 6. SERVEUR DE FICHIERS STATIQUES WEB COMMAND CENTER
# ==============================================================================

web_gui_dir = _PROJECT_ROOT / "src" / "web_gui"
if not web_gui_dir.exists():
    web_gui_dir.mkdir(parents=True, exist_ok=True)

# Monter l'interface Web moderne sur GET / (après toutes les routes /api)
app.mount("/", StaticFiles(directory=str(web_gui_dir), html=True), name="web_gui")
