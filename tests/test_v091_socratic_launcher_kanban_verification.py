"""
Suite de vérification v0.9.1 — Lanceur de session socratique (prompt, API, MCP, bouton) et Kanban
allégé (glisser-déposer entre colonnes, ajout rapide par le seul titre).
"""

from __future__ import annotations

import json
import re
import unittest.mock as mock
from pathlib import Path

from fastapi.testclient import TestClient

from src.config import settings
from src.consolidators import idea_incubator as inc
from src.consolidators.social_semantics import record_belief
from src.utils.local_auth import TOKEN_HEADER, get_local_token

_ROOT = Path(__file__).resolve().parent.parent
APP_JS = (_ROOT / "src" / "web_gui" / "app.js").read_text(encoding="utf-8")
INDEX_HTML = (_ROOT / "src" / "web_gui" / "index.html").read_text(encoding="utf-8")
STYLES = (_ROOT / "src" / "web_gui" / "styles.css").read_text(encoding="utf-8")
IA = "IA_et_LLM_Local"


def _seed(db):
    idea_id, _ = inc.add_idea(db, inc.IdeaCandidate(title="Agent de tri des mails", pitch="Trier les mails entrants par priorité.",
                                                    semantic_topic=IA, sub_topic="Agents LLM"),
                              {"kind": "voice", "ref": "v1", "date": "2026-10-20", "excerpt": "Et si un agent triait mes mails ?"},
                              "2026-10-20 10:00:00", use_embeddings=False)
    db.upsert_social_units([{"unit_id": "u1", "source": "messenger", "conversation_id": "a", "conversation_name": "Alice",
                             "start_ts": "2025-06-01 10:00:00", "end_ts": "2025-06-01 10:00:00", "message_count": 1,
                             "content": "Les agents qui trient les mails font plus d'erreurs que de bien."}])
    db.set_social_unit_tags("u1", IA, "Agents_LLM", [])
    record_belief(db, "Les agents de tri des mails font plus d'erreurs que de bien", "pour", db.get_social_units()[0])
    (settings.SYSTEM_BUFFER_DIR / "social_style_cache.json").write_text(json.dumps({
        "metrics": {"avg_sentence_words": 14.2, "connectors_per_1000": {"du coup": 9.1, "en fait": 6.0}},
        "synthesis": "### Registre\nDirect et technique.",
        "lexicon": [{"expression": "au final", "definition": "Marqueur de conclusion."}, {"expression": "sans sens", "definition": ""}],
        "gold": [], "generated": "2026-10-20",
    }, ensure_ascii=False), encoding="utf-8")
    return idea_id


# ==============================================================================
# Prompt de session
# ==============================================================================

def test_session_prompt_assembles_all_layers(exo_env):
    db = exo_env.db
    idea_id = _seed(db)
    rag = mock.MagicMock()
    rag.search_hybrid.return_value = {
        "primary_nodes": [{"title": "Pipeline de classification", "excerpt": "Ma fiche sur le tri."}],
        "linked_neighbors": [],
        "source_nodes": [{"title": "Article sur les agents mail", "excerpt": "Ce que j'ai lu."}],
    }
    prompt = inc.build_socratic_session_prompt(db, db.get_idea(idea_id), graph_rag=rag)
    assert prompt.startswith("# Session socratique — Agent de tri des mails")
    assert "Une seule question à la fois" in prompt and "« bilan »" in prompt
    assert "Trier les mails entrants par priorité." in prompt and "- Domaine : IA_et_LLM_Local / Agents_LLM" in prompt
    assert "mémo vocal du 2026-10-20 : « Et si un agent triait mes mails ? »" in prompt
    assert "### Pipeline de classification\nMa fiche sur le tri." in prompt
    assert "- Article sur les agents mail : Ce que j'ai lu." in prompt
    assert "« Les agents de tri des mails font plus d'erreurs que de bien » — pour, depuis le 2025-06-01" in prompt
    assert "Direct et technique." in prompt and "« au final » = Marqueur de conclusion." in prompt and "sans sens" not in prompt
    assert prompt.rstrip().endswith("Pose-moi ta première question.")
    rag.search_hybrid.assert_called_once()


def test_session_prompt_without_rag_or_profile(exo_env):
    db = exo_env.db
    idea_id, _ = inc.add_idea(db, inc.IdeaCandidate(title="Jardin partagé"), {"kind": "chat", "ref": "c"}, "2026-10-01 10:00:00", use_embeddings=False)
    prompt = inc.build_socratic_session_prompt(db, db.get_idea(idea_id))
    assert "## L'idée" in prompt and "Comment je pense" not in prompt and "Mes positions" not in prompt


def test_find_ideas_by_text(exo_env):
    db = exo_env.db
    _seed(db)
    assert [i["title"] for i in inc.find_ideas_by_text(db, "tri automatique des mails")] == ["Agent de tri des mails"]
    assert inc.find_ideas_by_text(db, "recette de cuisine") == []


def test_api_socratic_prompt(exo_env, monkeypatch):
    from src.api import server
    from src.llm.ollama_client import VRAMBusyError, llm_client

    idea_id = _seed(exo_env.db)
    rag = mock.MagicMock()
    rag.search_hybrid.return_value = {"primary_nodes": [], "linked_neighbors": [], "source_nodes": []}
    monkeypatch.setattr(server, "_get_graph_rag", lambda: rag)
    api = TestClient(server.app, base_url="http://127.0.0.1")
    data = api.get(f"/api/ideas/{idea_id}/socratic-prompt").json()
    assert data["with_graphrag"] is True and "Agent de tri des mails" in data["prompt"]
    assert api.get("/api/ideas/999/socratic-prompt").status_code == 404

    class Busy:
        def __enter__(self):
            raise VRAMBusyError("occupé")

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(llm_client, "vram_session", lambda timeout=None: Busy())
    data = api.get(f"/api/ideas/{idea_id}/socratic-prompt").json()
    assert data["with_graphrag"] is False and "Agent de tri des mails" in data["prompt"]


def test_mcp_start_socratic_session(exo_env):
    from src.mcp.exocortex_mcp_server import MCP_TOOLS_SPEC, build_tool_functions, handle_jsonrpc_request

    idea_id = _seed(exo_env.db)
    assert "start_socratic_session" in [s["name"] for s in MCP_TOOLS_SPEC] and "start_socratic_session" in build_tool_functions()

    def call(args):
        res = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                      "params": {"name": "start_socratic_session", "arguments": args}}, db_manager=exo_env.db)
        return json.loads(res["result"]["content"][0]["text"])

    assert call({"idea_id": idea_id})["idea_id"] == idea_id
    by_text = call({"query": "tri des mails"})
    assert by_text["idea_id"] == idea_id and "Agent de tri des mails" in by_text["prompt"]
    adhoc = call({"query": "Ouvrir une boulangerie"})
    assert adhoc["idea_id"] is None and adhoc["prompt"].startswith("# Session socratique — Ouvrir une boulangerie")
    assert call({})["error"]


def test_front_session_button():
    assert 'data-action="idea-socratic"' in APP_JS and 'case "idea-socratic":' in APP_JS
    block = APP_JS[APP_JS.index("async function copyIdeaSocraticPrompt"):APP_JS.index("async function promoteIdea")]
    assert "/socratic-prompt" in block and "copyToClipboard(data.prompt)" in block


# ==============================================================================
# Kanban allégé
# ==============================================================================

def test_kanban_drag_and_drop_wiring():
    card = APP_JS[APP_JS.index("function createKanbanCardElement"):APP_JS.index("// Actions Métier SOTA")]
    assert "card.draggable = true" in card and "card.dataset.taskId = task.task_id" in card
    dnd = APP_JS[APP_JS.index("function bindKanbanDragAndDrop"):APP_JS.index("async function quickAddKanbanTask")]
    for evt in ("dragstart", "dragover", "drop", "dragend"):
        assert f'addEventListener("{evt}"' in dnd
    assert 'ready_or_progress: "ready_for_agent"' in APP_JS and "changeTaskStatus(taskId, target)" in dnd
    assert "bindKanbanDragAndDrop();" in APP_JS
    for status in ("radar", "needs_spec", "ready_or_progress", "done"):
        assert f'class="kanban-col" data-col-status="{status}"' in INDEX_HTML
    assert ".kanban-col.drop-target" in STYLES and "ondrop" not in INDEX_HTML


def test_quick_add_by_title_only(exo_env):
    from src.api.server import app

    assert 'id="kanban-quick-add"' in INDEX_HTML
    block = APP_JS[APP_JS.index("async function quickAddKanbanTask"):APP_JS.index("function bindDelegatedActions")]
    assert 'apiPost("/api/kanban/tasks", { project_id: state.activeProjectId, title })' in block
    api = TestClient(app, base_url="http://127.0.0.1")
    task = api.post("/api/kanban/tasks", json={"project_id": "exocortex", "title": "Idée rapide"},
                    headers={TOKEN_HEADER: get_local_token("api")}).json()
    assert task["title"] == "Idée rapide" and task["status"] == "radar" and task["component_tag"] == "general"
