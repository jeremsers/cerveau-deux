"""
Suite de vérification v0.7.0 — Extension « omnisciente » : interrupteur et pause, liste noire servie
et appliquée avant envoi, engagement réel et surlignages (récepteur, base, rattachement aux fenêtres
de navigateur). La logique JavaScript de l'extension est exécutée sous Node avec une API chrome simulée.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import subprocess
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from src.config import settings
from src.daemons.browser_telemetry_receiver import BrowserTelemetryServer
from src.database.db_manager import RawActivityRecord
from src.utils.local_auth import TOKEN_HEADER

_ROOT = Path(__file__).resolve().parent.parent
EXT = _ROOT / "browser_extension"
EXT_ORIGIN = "chrome-extension://abcdef"
NODE = shutil.which("node")


def _request(url, body=None, headers=None, method="GET"):
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as err:
        return err.code, err.read()


@pytest.fixture
def receiver(exo_env):
    with BrowserTelemetryServer(db_manager=exo_env.db, host="127.0.0.1", port=0) as srv:
        token = json.loads(_request(f"{srv.base_url}/auth/token", headers={"Origin": EXT_ORIGIN})[1])["token"]
        auth = {"Content-Type": "application/json", TOKEN_HEADER: token, "Origin": EXT_ORIGIN}

        def post(path, payload):
            return _request(f"{srv.base_url}{path}", json.dumps(payload).encode(), auth, "POST")

        yield srv, auth, post


# ==============================================================================
# Base
# ==============================================================================

def test_migration_v6_tables(exo_env):
    with sqlite3.connect(settings.DB_PATH) as conn:
        assert conn.execute("PRAGMA user_version;").fetchone()[0] >= 6
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';")}
        assert {"web_engagement", "web_highlights"} <= tables


# ==============================================================================
# Récepteur
# ==============================================================================

def test_config_requires_token_and_serves_blacklist(receiver):
    srv, auth, _ = receiver
    assert _request(f"{srv.base_url}/config")[0] == 401
    status, body = _request(f"{srv.base_url}/config", headers=auth)
    config = json.loads(body)
    assert status == 200
    assert config["sensitive_domains"] == list(settings.SENSITIVE_DOMAINS)
    assert config["title_blacklist"] == list(settings.TITLE_BLACKLIST)
    assert config["highlight_max_chars"] == 2000 and config["highlight_hold_ms"] == 2000


def test_engagement_upsert_keeps_maxima(receiver, exo_env):
    _, _, post = receiver
    base = {"page_session_id": "abcdef1234567890", "url": "https://blog.example.org/rag?utm_source=x", "title": "RAG local"}
    assert post("/telemetry/engagement", {**base, "active_sec": 120, "max_scroll_pct": 60, "scroll_speed_px_s": 300})[0] == 200
    assert post("/telemetry/engagement", {**base, "active_sec": 90, "max_scroll_pct": 85.5, "scroll_speed_px_s": 250})[0] == 200
    rows = exo_env.db.get_web_engagement()
    assert len(rows) == 1
    row = rows[0]
    assert row["active_sec"] == 120 and row["max_scroll_pct"] == 85.5 and row["scroll_speed_px_s"] == 250
    assert row["url"] == "https://blog.example.org/rag" and row["domain"] == "blog.example.org"


@pytest.mark.parametrize("bad", [
    {"page_session_id": "x", "url": "https://a.org", "active_sec": 1, "max_scroll_pct": 1},
    {"page_session_id": "abcdef1234567890", "url": "javascript:alert(1)", "active_sec": 1, "max_scroll_pct": 1},
    {"page_session_id": "abcdef1234567890", "url": "https://a.org", "active_sec": -5, "max_scroll_pct": 1},
    {"page_session_id": "abcdef1234567890", "url": "https://a.org", "active_sec": 5, "max_scroll_pct": 150},
    {"page_session_id": "abcdef1234567890", "url": "https://a.org", "active_sec": "5", "max_scroll_pct": 1},
])
def test_engagement_validation(receiver, exo_env, bad):
    _, _, post = receiver
    assert post("/telemetry/engagement", bad)[0] == 400
    assert exo_env.db.get_web_engagement() == []


def test_blacklisted_pages_are_dropped_silently(receiver, exo_env):
    _, _, post = receiver
    bank = {"page_session_id": "abcdef1234567890", "url": "https://clients.boursobank.com/compte", "title": "Compte",
            "active_sec": 60, "max_scroll_pct": 10}
    assert post("/telemetry/engagement", bank)[0] == 204
    assert post("/telemetry/highlight", {"url": "https://clients.boursobank.com/", "text": "Solde du compte courant"})[0] == 204
    titled = {"url": "https://example.org/x", "title": "Mon compte — Boursorama", "text": "un passage quelconque"}
    assert post("/telemetry/highlight", titled)[0] == 204
    secret = {"url": "https://example.org/x", "title": "Doc", "text": "mon mot de passe : hunter2"}
    assert post("/telemetry/highlight", secret)[0] == 204
    assert exo_env.db.get_web_engagement() == [] and exo_env.db.get_web_highlights() == []


def test_highlight_insert_dedupe_and_bounds(receiver, exo_env):
    _, _, post = receiver
    payload = {"url": "https://lancedb.github.io/docs#idx", "title": "LanceDB", "text": "IVF-PQ  partitionne\nles vecteurs",
               "context": "Paragraphe " * 400, "trigger": "copy", "page_session_id": "abcdef1234567890"}
    status, body = post("/telemetry/highlight", payload)
    assert status == 200 and json.loads(body)["created"] is True
    assert json.loads(post("/telemetry/highlight", {**payload, "text": "ivf-pq partitionne les vecteurs"})[1])["created"] is False
    h = exo_env.db.get_web_highlights()
    assert len(h) == 1
    assert h[0]["text"] == "IVF-PQ partitionne les vecteurs" and len(h[0]["context"]) == 2000
    assert h[0]["url"] == "https://lancedb.github.io/docs" and h[0]["trigger"] == "copy"
    assert post("/telemetry/highlight", {**payload, "trigger": "keylogger"})[0] == 400
    assert post("/telemetry/highlight", {**payload, "text": "ab"})[0] == 400


def test_new_routes_require_token(receiver):
    srv, _, _ = receiver
    body = json.dumps({"url": "https://a.org", "text": "passage"}).encode()
    for path in ("/telemetry/highlight", "/telemetry/engagement"):
        assert _request(f"{srv.base_url}{path}", body, {"Content-Type": "application/json"}, "POST")[0] == 401


def test_link_web_rows_to_browser_activity(exo_env):
    db = exo_env.db
    t0 = (datetime.now() - timedelta(days=1)).replace(hour=14, minute=0, second=0, microsecond=0)
    db.insert_raw_activities_batch([
        RawActivityRecord(timestamp_start=t0, timestamp_end=t0 + timedelta(minutes=10), duration_sec=600,
                          executable="Code.exe", window_title="main.py"),
        RawActivityRecord(timestamp_start=t0, timestamp_end=t0 + timedelta(minutes=10), duration_sec=600,
                          executable="chrome.exe", window_title="RAG", url_or_path="https://blog.example.org/rag"),
    ])
    db.upsert_web_engagement("abcdef1234567890", "https://blog.example.org/rag", "blog.example.org", "RAG", 60, 50, 0,
                             seen_at=t0 + timedelta(minutes=2))
    db.insert_web_highlight("https://blog.example.org/rag", "blog.example.org", "RAG", "passage", "", "hold",
                            seen_at=t0 + timedelta(minutes=3))
    db.insert_web_highlight("https://x.org", "x.org", "X", "hors fenêtre", "", "hold", seen_at=t0 + timedelta(hours=3))
    assert db.link_web_rows_to_activities() == 2
    chrome_id = next(a["id"] for a in db.get_activities_for_date(t0.date()) if a["executable"] == "chrome.exe")
    assert db.get_web_engagement()[0]["raw_activity_id"] == chrome_id
    assert [h["raw_activity_id"] for h in db.get_web_highlights()] == [chrome_id, None]


# ==============================================================================
# Manifeste et fenêtre de l'extension
# ==============================================================================

def test_manifest_v070():
    manifest = json.loads((EXT / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["version"].startswith("0.7.")
    assert manifest["incognito"] == "not_allowed"
    assert {"storage", "alarms"} <= set(manifest["permissions"])
    assert manifest["action"]["default_popup"] == "popup.html"
    capture = next(cs for cs in manifest["content_scripts"] if cs["js"][-1] == "capture_script.js")
    assert capture["matches"] == ["http://*/*", "https://*/*"]
    assert "http://127.0.0.1/*" in capture["exclude_matches"]


def test_popup_has_no_inline_script():
    html = (EXT / "popup.html").read_text(encoding="utf-8")
    assert '<script src="popup.js"></script>' in html
    assert "onclick" not in html and html.count("<script") == 1
    for element_id in ("capture-toggle", "pause-btn", "resume-btn", "status"):
        assert f'id="{element_id}"' in html


# ==============================================================================
# Logique JavaScript sous Node (API chrome simulée)
# ==============================================================================

NODE_HARNESS = r"""
const fs = require("fs");
const vm = require("vm");
const script = process.argv[1];
const scenario = JSON.parse(process.argv[2]);
const log = { posts: [], listeners: [], messages: [], badge: null };
const store = Object.assign({ captureEnabled: false, pausedUntil: 0 }, scenario.store || {});
const config = { sensitive_domains: ["boursobank.com"], title_blacklist: ["mot de passe", "Boursorama"], highlight_hold_ms: 10 };
const chrome = {
  storage: { local: { get: async (d) => Object.assign({}, d, store), set: async (v) => Object.assign(store, v) },
             onChanged: { addListener: () => {} } },
  action: { setBadgeText: async (b) => (log.badge = b.text), setBadgeBackgroundColor: async () => {} },
  alarms: { create: () => {}, onAlarm: { addListener: () => {} } },
  runtime: {
    onStartup: { addListener: () => {} }, onInstalled: { addListener: () => {} },
    onMessage: { addListener: (fn) => (log.onMessage = fn) },
    sendMessage: (msg, cb) => { log.messages.push(msg); if (cb) cb(scenario.verdict); },
    lastError: null,
  },
  tabs: { onActivated: { addListener: () => {} }, onUpdated: { addListener: () => {} }, get: async () => ({}) },
};
const fetch = async (url, opts) => {
  if (url.endsWith("/auth/token")) return { ok: true, status: 200, json: async () => ({ token: "t" }) };
  if (url.endsWith("/config")) return { ok: true, status: 200, json: async () => config };
  log.posts.push({ url, body: JSON.parse(opts.body) });
  return { ok: true, status: 200 };
};
const target = () => ({ addEventListener: (evt) => log.listeners.push(evt) });
const sandbox = { chrome, fetch, console, setTimeout, clearTimeout, setInterval: () => 0, URL, Date, Math, JSON, Promise,
  crypto: { randomUUID: () => "11111111-2222-3333-4444-555555555555" } };
sandbox.window = Object.assign(target(), { top: null, scrollY: 0, innerHeight: 800, getSelection: () => null });
sandbox.window.top = sandbox.window;
sandbox.document = Object.assign(target(), { title: "Doc", visibilityState: "visible", hasFocus: () => true,
  documentElement: { scrollHeight: 1600 }, body: { scrollHeight: 1600 }, querySelectorAll: () => [] });
sandbox.location = { href: "https://example.org/page" };
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(script, "utf8"), sandbox);
(async () => {
  if (scenario.call) {
    const res = await vm.runInContext(scenario.call, sandbox);
    log.result = res === undefined ? null : res;
  }
  if (scenario.message) {
    await new Promise((resolve) => {
      const keep = log.onMessage(scenario.message, { tab: scenario.tab }, (r) => { log.response = r; resolve(); });
      if (!keep) setTimeout(resolve, 50);
    });
    await new Promise((r) => setTimeout(r, 50));
  }
  delete log.onMessage;
  console.log(JSON.stringify(log));
})();
"""


def _node(script: str, scenario: dict) -> dict:
    out = subprocess.run([NODE, "-e", NODE_HARNESS, str(EXT / script), json.dumps(scenario)],
                         capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip().splitlines()[-1])


needs_node = pytest.mark.skipif(NODE is None, reason="Node.js requis pour exécuter la logique de l'extension")
TAB = {"url": "https://example.org/page", "title": "Doc", "incognito": False, "active": True}


@needs_node
@pytest.mark.parametrize("store,tab,expected", [
    ({"captureEnabled": False}, TAB, False),
    ({"captureEnabled": True}, TAB, True),
    ({"captureEnabled": True, "pausedUntil": 9e15}, TAB, False),
    ({"captureEnabled": True}, {**TAB, "incognito": True}, False),
    ({"captureEnabled": True}, {**TAB, "url": "https://clients.boursobank.com/x"}, False),
    ({"captureEnabled": True}, {**TAB, "title": "Changer le mot de passe"}, False),
])
def test_background_capture_verdict(store, tab, expected):
    log = _node("background.js", {"store": store, "tab": tab,
                                   "message": {"action": "GET_CAPTURE_STATE", "url": tab["url"], "title": tab["title"]}})
    assert log["response"]["active"] is expected


@needs_node
def test_background_gates_extended_capture_and_pause():
    highlight = {"action": "HIGHLIGHT", "payload": {"url": TAB["url"], "title": "Doc", "text": "un passage", "trigger": "copy"}}
    assert _node("background.js", {"store": {"captureEnabled": False}, "tab": TAB, "message": highlight})["posts"] == []
    posts = _node("background.js", {"store": {"captureEnabled": True}, "tab": TAB, "message": highlight})["posts"]
    assert [p["url"] for p in posts] == ["http://127.0.0.1:8502/telemetry/highlight"]
    # La pause coupe aussi la télémétrie de base (tours de chat IA)
    chat = {"action": "NEW_CHAT_TURN", "payload": {"session_id": "s", "user_prompt": "p", "ai_response": "r"}}
    assert _node("background.js", {"store": {"pausedUntil": 9e15}, "tab": TAB, "message": chat})["posts"] == []
    assert len(_node("background.js", {"store": {}, "tab": TAB, "message": chat})["posts"]) == 1


@needs_node
def test_background_badge_reflects_state():
    assert _node("background.js", {"store": {"captureEnabled": True}, "call": "refreshBadge()"})["badge"] == "ON"
    assert _node("background.js", {"store": {"pausedUntil": 9e15}, "call": "refreshBadge()"})["badge"] == "II"
    assert _node("background.js", {"store": {}, "call": "refreshBadge()"})["badge"] == ""


@needs_node
def test_capture_script_is_inert_without_green_light():
    log = _node("capture_script.js", {"verdict": {"active": False}})
    assert [m["action"] for m in log["messages"]] == ["GET_CAPTURE_STATE"]
    assert log["listeners"] == []
    log = _node("capture_script.js", {"verdict": None})
    assert log["listeners"] == []


@needs_node
def test_capture_script_arms_listeners_when_active():
    log = _node("capture_script.js", {"verdict": {"active": True, "config": {"highlight_hold_ms": 10}}})
    assert {"selectionchange", "copy", "scroll", "visibilitychange", "pagehide"} <= set(log["listeners"])
