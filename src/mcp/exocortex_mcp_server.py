"""
Serveur MCP (Model Context Protocol) local stdio pour l'Exocortex et la Télémétrie Cognitive.
Expose les 5 outils d'interrogation de contexte pour les agents codeurs et clients LLM :
1. search_exocortex_concepts (ou mcp_search_concepts)
2. get_concept_note (ou mcp_get_concept_note)
3. get_recent_episodic_telemetry (ou mcp_get_recent_telemetry)
4. get_session_history (ou mcp_get_session_history)
5. get_active_kanban_queue (ou mcp_get_kanban_queue)

Garantit :
- 0 Mo VRAM permanente (déchargement bge-m3 immédiat).
- Pureté totale du flux stdio : AUCUN log ni print sur sys.stdout (réservé au transport JSON-RPC 2.0).
- Fallback autonome JSON-RPC 2.0 stdio complet si la bibliothèque externe 'mcp' n'est pas installée.
"""

from __future__ import annotations

import inspect
import json
import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

# Configuration impérative de logging UNIQUEMENT sur stderr
logger = logging.getLogger("Exocortex.MCPServer")
if not logger.handlers:
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

from src import __version__
from src.config import normalize_to_macro_topic, settings
from src.database.db_manager import DBManager
from src.database.graph_rag import HybridGraphRAG
from src.llm.ollama_client import VRAMBusyError, llm_client
from src.utils.markdown_io import parse_concept_file


# ==============================================================================
# CONFIDENTIALITÉ : CATÉGORIES JAMAIS RENVOYÉES À L'AGENT (v0.9.4, P6)
# ==============================================================================
# L'agent qui lit ce serveur est souvent un modèle cloud : ce qu'il reçoit quitte la machine. Les
# catégories de MCP_EXCLUDED_TOPICS (par défaut celles de Drive) ne lui sont jamais renvoyées.

PRIVATE_TOPIC_LABEL = "Catégorie privée"


def excluded_topics() -> set:
    return {normalize_to_macro_topic(t) for t in settings.MCP_EXCLUDED_TOPICS if t}


def _is_excluded(topic: Optional[str]) -> bool:
    return bool(topic) and normalize_to_macro_topic(str(topic)) in excluded_topics()


def _session_topic(session_meta: Dict[str, Any]) -> Optional[str]:
    try:
        topics = json.loads(session_meta.get("extracted_topics_json") or "[]")
    except (TypeError, ValueError):
        topics = []
    return topics[0] if topics else None


def filter_search_result(result: Dict[str, Any]) -> Dict[str, Any]:
    """Retire d'un résultat GraphRAG les nœuds des catégories exclues et les traces de leurs sessions."""
    if not excluded_topics() or result.get("error"):
        return result
    out = dict(result)
    for key in ("primary_nodes", "linked_neighbors", "source_nodes"):
        out[key] = [n for n in result.get(key, []) if not _is_excluded(n.get("semantic_topic"))]
    kept_sessions = {n.get("session_id") for n in out["primary_nodes"] + out["linked_neighbors"] if n.get("session_id")}
    out["episodic_traces"] = [t for t in result.get("episodic_traces", []) if t.get("session_id") in kept_sessions]
    return out


# ==============================================================================
# 5 FONCTIONS D'OUTILS MÉTIER PURES
# ==============================================================================

def mcp_search_concepts(
    query: str,
    topic: Optional[str] = None,
    top_k: int = 5,
    include_graph_neighbors: bool = True,
    db_manager: Optional[DBManager] = None,
) -> Dict[str, Any]:
    """
    Recherche des notes conceptuelles via HybridGraphRAG :
    - Hop 0 : Recherche vectorielle LanceDB k-NN.
    - Hop 1 : Traversée des liens [[wikilinks]] d'Obsidian (si include_graph_neighbors=True).
    - Traces épisodiques rattachées issues de SQLite.
    """
    rag = _shared_graph_rag(db_manager)
    neighbor_limit = top_k if include_graph_neighbors else 0
    try:
        with llm_client.vram_session(timeout=10.0):
            return filter_search_result(rag.search_hybrid(
                query=query,
                top_k=top_k,
                neighbor_k=neighbor_limit,
                topic_filter=topic,
            ))
    except VRAMBusyError as exc:
        return {"error": f"GPU occupé par un autre processus Exocortex : {exc}", "primary_nodes": [], "linked_neighbors": []}


_graph_rag_cache: Dict[int, HybridGraphRAG] = {}


def _shared_graph_rag(db_manager: Optional[DBManager]) -> HybridGraphRAG:
    """Instance GraphRAG réutilisée entre appels d'outil (v0.5.7, C12)."""
    key = id(db_manager)
    if key not in _graph_rag_cache or _graph_rag_cache[key].concepts_dir != settings.CONCEPTS_DIR:
        _graph_rag_cache[key] = HybridGraphRAG(db_manager=db_manager or DBManager(read_only=True))
    return _graph_rag_cache[key]


def mcp_get_concept_note(
    slug_or_title: str,
    concepts_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Lit et retourne l'intégralité du contenu, du frontmatter et de la télémétrie
    d'une note conceptuelle du coffre Obsidian.
    """
    target_dir = concepts_dir or settings.CONCEPTS_DIR
    rag = HybridGraphRAG(concepts_dir=target_dir)
    resolved_path = rag.resolve_wikilink_to_path(slug_or_title)

    if not resolved_path or not resolved_path.exists():
        return {
            "found": False,
            "error": f"Fiche conceptuelle '{slug_or_title}' introuvable dans {target_dir}.",
        }

    try:
        note = parse_concept_file(resolved_path)
        if _is_excluded(note.frontmatter.semantic_topic):
            return {"found": False, "error": "Fiche d'une catégorie privée (MCP_EXCLUDED_TOPICS) : non communiquée."}
        return {
            "found": True,
            "slug": resolved_path.stem,
            "file_path": str(resolved_path.resolve()),
            "frontmatter": note.frontmatter.model_dump(),
            "title_h1": note.title_h1,
            "body": note.body,
            "telemetry_lines": note.telemetry_lines,
        }
    except Exception as exc:
        logger.error("Erreur lecture note %s : %s", resolved_path.name, exc)
        return {
            "found": False,
            "error": f"Erreur lors du parsing de la note '{resolved_path.name}' : {exc}",
        }


def mcp_get_recent_telemetry(
    days: int = 7,
    db_manager: Optional[DBManager] = None,
) -> Dict[str, Any]:
    """
    Retourne la télémétrie cognitive des N derniers jours :
    - Métriques d'écran quotidiennes (temps actif, hyperfocus, switches).
    - Distribution temporelle par topic sémantique.
    """
    db = db_manager or DBManager(read_only=True)
    cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

    daily_metrics_list: List[Dict[str, Any]] = []
    with db.get_ro_connection() as conn:
        cursor = conn.execute(
            """
            SELECT date, total_screen_sec, active_production_sec, passive_exploration_sec,
                   max_hyperfocus_sec, max_hyperfocus_topic, context_switches_per_hour,
                   read_vs_write_ratio, top_topics_json
            FROM daily_metrics
            WHERE date >= ?
            ORDER BY date DESC;
            """,
            (cutoff_date,),
        )
        for row in cursor.fetchall():
            try:
                raw_topics = json.loads(row["top_topics_json"])
            except Exception:
                raw_topics = {}
            top_topics: Dict[str, Any] = {}
            for name, sec in raw_topics.items():
                label = PRIVATE_TOPIC_LABEL if _is_excluded(name) else name
                top_topics[label] = top_topics.get(label, 0) + sec

            daily_metrics_list.append({
                "date": str(row["date"]),
                "total_screen_hours": round(row["total_screen_sec"] / 3600.0, 2),
                "active_prod_hours": round(row["active_production_sec"] / 3600.0, 2),
                "passive_expl_hours": round(row["passive_exploration_sec"] / 3600.0, 2),
                "max_hyperfocus_hours": round(row["max_hyperfocus_sec"] / 3600.0, 2),
                "max_hyperfocus_topic": PRIVATE_TOPIC_LABEL if _is_excluded(row["max_hyperfocus_topic"]) else row["max_hyperfocus_topic"],
                "context_switches_per_hour": round(row["context_switches_per_hour"], 2),
                "read_vs_write_ratio": round(row["read_vs_write_ratio"], 2),
                "top_topics": top_topics,
            })

    total_screen_h = sum(m["total_screen_hours"] for m in daily_metrics_list)
    total_active_h = sum(m["active_prod_hours"] for m in daily_metrics_list)

    return {
        "days": days,
        "from_date": cutoff_date,
        "days_recorded": len(daily_metrics_list),
        "total_screen_hours": round(total_screen_h, 2),
        "total_active_hours": round(total_active_h, 2),
        "metrics": daily_metrics_list,
    }


def mcp_get_session_history(
    session_id: str,
    db_manager: Optional[DBManager] = None,
) -> Dict[str, Any]:
    """
    Retourne les métadonnées et la transcription complète des échanges (chat_messages)
    pour une session Gemini donnée.
    """
    db = db_manager or DBManager(read_only=True)
    session_meta = db.get_chat_session_by_id(session_id)
    if not session_meta:
        return {
            "found": False,
            "error": f"Session Gemini '{session_id}' introuvable dans la base SQLite.",
        }

    if _is_excluded(_session_topic(session_meta)):
        return {"found": False, "error": "Session d'une catégorie privée (MCP_EXCLUDED_TOPICS) : non communiquée."}
    messages = db.fetch_messages_for_session(session_id)
    return {
        "found": True,
        "session_id": session_id,
        "metadata": {
            "timestamp_start": str(session_meta.get("timestamp_start", "")),
            "timestamp_end": str(session_meta.get("timestamp_end", "")),
            "turn_count": session_meta.get("turn_count", 0),
            "user_char_count": session_meta.get("user_char_count", 0),
            "summary": session_meta.get("summary", ""),
            "distillation_status": session_meta.get("distillation_status", "success"),
            "extracted_topics": session_meta.get("extracted_topics_json", "[]"),
        },
        "turns": messages,
    }


def mcp_get_kanban_queue(
    project_id: str = "exocortex",
    db_manager: Optional[DBManager] = None,
) -> Dict[str, Any]:
    """
    Retourne la file d'attente d'exécution Kanban :
    - Tâches prêtes pour l'agent (ready_for_agent)
    - Tâches en cours (in_progress)
    - Tâches en attente de spécification (needs_spec)
    """
    db = db_manager or DBManager(read_only=True)
    tasks = db.get_kanban_tasks(
        project_id=project_id,
        statuses=["ready_for_agent", "in_progress", "needs_spec", "radar"],
    )

    ready = [t for t in tasks if t.get("status") == "ready_for_agent"]
    in_prog = [t for t in tasks if t.get("status") == "in_progress"]
    needs_sp = [t for t in tasks if t.get("status") == "needs_spec"]
    radar = [t for t in tasks if t.get("status") == "radar"]

    return {
        "project_id": project_id,
        "total_active_count": len(tasks),
        "ready_for_agent_count": len(ready),
        "in_progress_count": len(in_prog),
        "ready_for_agent": ready,
        "in_progress": in_prog,
        "needs_spec": needs_sp,
        "radar": radar,
    }


def mcp_challenge_idea(
    idea: str,
    min_age_months: Optional[int] = None,
    db_manager: Optional[DBManager] = None,
) -> Dict[str, Any]:
    """Avocat du diable historique (v0.8.3) : contre-arguments sourcés par votre propre passé."""
    from src.consolidators.socratic_engine import challenge_idea

    db = db_manager or DBManager(read_only=True)
    try:
        with llm_client.vram_session(timeout=10.0):
            return challenge_idea(db, idea, min_age_months, graph_rag=_shared_graph_rag(db_manager), exclude_topics=excluded_topics())
    except VRAMBusyError as exc:
        return {"error": f"GPU occupé par un autre processus Exocortex : {exc}", "idea": idea, "context": [], "challenge": None}


def mcp_start_socratic_session(
    idea_id: Optional[int] = None,
    query: Optional[str] = None,
    db_manager: Optional[DBManager] = None,
) -> Dict[str, Any]:
    """
    Prompt de session socratique (v0.9.1) pour une idée de l'incubateur, désignée par son identifiant
    ou retrouvée par un texte ; à défaut d'idée connue, le texte est traité comme une idée nouvelle.
    """
    from src.consolidators.idea_incubator import build_socratic_session_prompt, find_ideas_by_text

    db = db_manager or DBManager(read_only=True)
    idea = db.get_idea(int(idea_id)) if idea_id is not None else None
    if idea is None and query:
        matches = find_ideas_by_text(db, query, limit=1)
        idea = matches[0] if matches else {"id": None, "title": query.strip()[:160], "pitch": "", "sources": [], "mentions": 0}
    if idea is None:
        return {"error": "Indiquez idea_id ou query.", "prompt": ""}
    if _is_excluded(idea.get("semantic_topic")):
        return {"error": "Idée d'une catégorie privée (MCP_EXCLUDED_TOPICS) : non communiquée.", "prompt": ""}
    private = excluded_topics()
    try:
        with llm_client.vram_session(timeout=10.0):
            prompt = build_socratic_session_prompt(db, idea, graph_rag=_shared_graph_rag(db_manager), exclude_topics=private)
    except VRAMBusyError:
        prompt = build_socratic_session_prompt(db, idea, graph_rag=None, exclude_topics=private)

    differential_header = ""
    try:
        from src.consolidators.socratic_engine import build_socratic_differential_context

        _, differential_header = build_socratic_differential_context(
            idea_text=f"{idea.get('title', '')} {idea.get('pitch', '')}".strip(),
            exclude_topics=sorted(private),
            db=db,
        )
    except Exception:
        differential_header = ""

    return {
        "idea_id": idea.get("id"),
        "title": idea["title"],
        "prompt": prompt,
        "differential_header": differential_header,
    }


# Alias pour conformité aux spécifications fonctionnelles
search_exocortex_concepts = mcp_search_concepts
get_concept_note = mcp_get_concept_note
get_recent_episodic_telemetry = mcp_get_recent_telemetry
get_session_history = mcp_get_session_history
get_active_kanban_queue = mcp_get_kanban_queue


# ==============================================================================
# SCHÉMAS DES OUTILS MCP POUR JSON-RPC tools/list
# ==============================================================================

MCP_TOOLS_SPEC = [
    {
        "name": "search_exocortex_concepts",
        "description": "Recherche sémantique vectorielle k-NN et traversée de graphe 1-hop Obsidian dans la base de connaissances Exocortex.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Expression de recherche, question technique ou concept à explorer",
                },
                "topic": {
                    "type": "string",
                    "description": "Filtre optionnel sur une macro-catégorie sémantique (ex: Dev_et_Architecture_Tech, IA_et_LLM_Local)",
                },
                "top_k": {
                    "type": "integer",
                    "description": "Nombre de nœuds primaires k-NN à retourner (défaut: 5)",
                    "default": 5,
                },
                "include_graph_neighbors": {
                    "type": "boolean",
                    "description": "Si vrai, traverse et retourne les notes voisines liées par [[wikilinks]] (Hop 1)",
                    "default": True,
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_concept_note",
        "description": "Lit et retourne le contenu complet (frontmatter, Markdown, télémétrie) d'une fiche conceptuelle par son titre ou slug.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "slug_or_title": {
                    "type": "string",
                    "description": "Slug de fichier ou titre exact de la fiche conceptuelle",
                },
            },
            "required": ["slug_or_title"],
        },
    },
    {
        "name": "get_recent_episodic_telemetry",
        "description": "Extrait le journal d'activité cognitive et les métriques de travail sur les N derniers jours (temps actif, hyperfocus, switches).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "days": {
                    "type": "integer",
                    "description": "Nombre de jours d'historique à analyser (défaut: 7)",
                    "default": 7,
                },
            },
        },
    },
    {
        "name": "get_session_history",
        "description": "Récupère les métadonnées et la liste exhaustive de tous les échanges (prompts et réponses) d'une session Gemini archivée.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "session_id": {
                    "type": "string",
                    "description": "Identifiant unique de la session Gemini",
                },
            },
            "required": ["session_id"],
        },
    },
    {
        "name": "get_active_kanban_queue",
        "description": "Consulte la file d'attente d'orchestration Kanban de l'Exocortex pour identifier les prochaines tâches prêtes pour l'agent.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_id": {
                    "type": "string",
                    "description": "Identifiant du projet (défaut: exocortex)",
                    "default": "exocortex",
                },
            },
        },
    },
    {
        "name": "challenge_idea",
        "description": "Avocat du diable historique : oppose à une idée les contre-arguments de l'utilisateur d'il y a un an, sourcés par ses fiches, ses croyances datées et ses anciens messages.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "idea": {
                    "type": "string",
                    "description": "Idée, décision ou conviction à mettre à l'épreuve",
                },
                "min_age_months": {
                    "type": "integer",
                    "description": "Ancienneté minimale (en mois) des messages opposés (défaut : SOCRATIC_MIN_AGE_MONTHS)",
                },
            },
            "required": ["idea"],
        },
    },
    {
        "name": "start_socratic_session",
        "description": "Construit le prompt d'une session socratique sur une idée de l'incubateur (identifiant ou texte) : l'idée et ses mentions, les fiches et sources liées, les positions passées, le style et le lexique de l'utilisateur.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "idea_id": {
                    "type": "integer",
                    "description": "Identifiant de l'idée dans l'incubateur",
                },
                "query": {
                    "type": "string",
                    "description": "Texte pour retrouver l'idée (ou décrire une idée nouvelle)",
                },
            },
        },
    },
]


# Anciens noms acceptés en entrée (compatibilité), jamais exposés par tools/list
MCP_TOOL_ALIASES = {
    "mcp_search_concepts": "search_exocortex_concepts",
    "mcp_get_concept_note": "get_concept_note",
    "mcp_get_recent_telemetry": "get_recent_episodic_telemetry",
    "mcp_get_session_history": "get_session_history",
    "mcp_get_kanban_queue": "get_active_kanban_queue",
}


def build_tool_functions(
    db_manager: Optional[DBManager] = None,
    concepts_dir: Optional[Path] = None,
) -> Dict[str, Callable[..., Dict[str, Any]]]:
    """
    Table UNIQUE nom -> fonction typée des outils (v0.5.4, B10 ; `challenge_idea` en v0.8.3). Les deux chemins (FastMCP du SDK
    officiel et boucle JSON-RPC autonome) l'utilisent : mêmes noms, mêmes paramètres, mêmes résultats.
    """
    def search_exocortex_concepts(
        query: str, topic: Optional[str] = None, top_k: int = 5, include_graph_neighbors: bool = True
    ) -> Dict[str, Any]:
        return mcp_search_concepts(query, topic, int(top_k), bool(include_graph_neighbors), db_manager)

    def get_concept_note(slug_or_title: str) -> Dict[str, Any]:
        return mcp_get_concept_note(slug_or_title, concepts_dir)

    def get_recent_episodic_telemetry(days: int = 7) -> Dict[str, Any]:
        return mcp_get_recent_telemetry(int(days), db_manager)

    def get_session_history(session_id: str) -> Dict[str, Any]:
        return mcp_get_session_history(session_id, db_manager)

    def get_active_kanban_queue(project_id: str = "exocortex") -> Dict[str, Any]:
        return mcp_get_kanban_queue(project_id, db_manager)

    def challenge_idea(idea: str, min_age_months: Optional[int] = None) -> Dict[str, Any]:
        return mcp_challenge_idea(idea, min_age_months, db_manager)

    def start_socratic_session(idea_id: Optional[int] = None, query: Optional[str] = None) -> Dict[str, Any]:
        return mcp_start_socratic_session(idea_id, query, db_manager)

    functions = {
        "search_exocortex_concepts": search_exocortex_concepts,
        "get_concept_note": get_concept_note,
        "get_recent_episodic_telemetry": get_recent_episodic_telemetry,
        "get_session_history": get_session_history,
        "get_active_kanban_queue": get_active_kanban_queue,
        "challenge_idea": challenge_idea,
        "start_socratic_session": start_socratic_session,
    }
    assert set(functions) == {spec["name"] for spec in MCP_TOOLS_SPEC}
    return functions


# ==============================================================================
# GESTIONNAIRE JSON-RPC 2.0 AUTONOME (FALLBACK SANS DÉPENDANCE MCP)
# ==============================================================================

def handle_jsonrpc_request(
    request: Dict[str, Any],
    db_manager: Optional[DBManager] = None,
    concepts_dir: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    """
    Traite une requête JSON-RPC 2.0 unitaire conforme au standard Model Context Protocol.
    Prend en charge : initialize, ping, notifications/initialized, tools/list, tools/call.
    Retourne un dictionnaire de réponse JSON-RPC 2.0 ou None pour les notifications.
    """
    req_id = request.get("id")
    method = request.get("method")
    params = request.get("params") or {}

    # 1. Traitement des notifications (aucune réponse requise si req_id est None)
    if method == "notifications/initialized":
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": {
                        "listChanged": False,
                    },
                },
                "serverInfo": {
                    "name": "Exocortex",
                    "version": __version__,
                },
            },
        }

    if method == "ping":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {},
        }

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "tools": MCP_TOOLS_SPEC,
            },
        }

    if method == "tools/call":
        tool_name = params.get("name", "")
        arguments = params.get("arguments") or {}

        try:
            tool_fn = build_tool_functions(db_manager, concepts_dir).get(MCP_TOOL_ALIASES.get(tool_name, tool_name))
            if tool_fn is None:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {
                        "code": -32601,
                        "message": f"Outil MCP inconnu : '{tool_name}'",
                    },
                }
            accepted = set(inspect.signature(tool_fn).parameters)
            tool_result = tool_fn(**{k: v for k, v in arguments.items() if k in accepted})

            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(tool_result, ensure_ascii=False, indent=2),
                        }
                    ],
                },
            }
        except Exception as exc:
            logger.error("Erreur lors de l'appel de l'outil %s : %s", tool_name, exc, exc_info=True)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {
                    "code": -32603,
                    "message": f"Erreur interne lors de l'exécution de '{tool_name}' : {exc}",
                },
            }

    # Méthode non gérée
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {
            "code": -32601,
            "message": f"Méthode JSON-RPC non supportée : '{method}'",
        },
    }


def run_mcp_stdio_server(
    db_manager: Optional[DBManager] = None,
    concepts_dir: Optional[Path] = None,
) -> None:
    """
    Boucle principale du serveur MCP sur stdio.
    Lit les requêtes JSON-RPC 2.0 ligne par ligne sur sys.stdin et écrit
    exclusivement les réponses sur sys.stdout, tout en garantissant 0 print/log parasite.
    """
    logger.info("Démarrage du Serveur MCP Exocortex v%s sur stdio...", __version__)

    # Vérification et initialisation de FastMCP si disponible
    try:
        from mcp.server.fastmcp import FastMCP  # type: ignore

        mcp_app = FastMCP("Exocortex")
        functions = build_tool_functions(db_manager, concepts_dir)
        for spec in MCP_TOOLS_SPEC:
            # Mêmes noms et descriptions que tools/list du moteur autonome
            mcp_app.add_tool(functions[spec["name"]], name=spec["name"], description=spec["description"])

        logger.info("Bibliothèque officielle 'mcp' détectée : exécution via FastMCP.")
        mcp_app.run(transport="stdio")
        return
    except ImportError:
        logger.info("Bibliothèque 'mcp' non installée : activation du moteur autonome JSON-RPC 2.0 stdio.")

    # Boucle de transport JSON-RPC native autonome
    while True:
        try:
            line = sys.stdin.readline()
            if not line:
                break  # Fin de flux (client fermé)

            clean_line = line.strip()
            if not clean_line:
                continue

            # Support basique du cadrage Content-Length si envoyé
            if clean_line.lower().startswith("content-length:"):
                # Lecture de la ligne vide séparatrice
                sys.stdin.readline()
                length = int(clean_line.split(":", 1)[1].strip())
                body_raw = sys.stdin.read(length)
                request_data = json.loads(body_raw)
            else:
                request_data = json.loads(clean_line)

            response = handle_jsonrpc_request(request_data, db_manager=db_manager, concepts_dir=concepts_dir)
            if response is not None:
                encoded = json.dumps(response, ensure_ascii=False)
                sys.stdout.write(encoded + "\n")
                sys.stdout.flush()
        except (KeyboardInterrupt, SystemExit):
            break
        except Exception as exc:
            logger.error("Erreur de boucle stdio MCP : %s", exc, exc_info=True)


if __name__ == "__main__":
    run_mcp_stdio_server()

