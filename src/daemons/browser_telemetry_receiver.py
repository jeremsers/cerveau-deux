"""
Récepteur Télémétrique Local HTTP (Module 2 - v0.3.5 / EXO-011).
Serveur HTTP léger (ThreadingHTTPServer) écoutant exclusivement sur 127.0.0.1:8502 (ou port dynamique).
Reçoit la télémétrie des onglets actifs et les échanges avec les LLMs (Gemini, Claude, ChatGPT)
depuis l'extension navigateur sans aucun surcoût VRAM (0 Mo VRAM).

v0.7.0 : configuration servie à l'extension (liste noire), engagement réel par page et surlignages,
reçus seulement quand l'utilisateur a activé la capture étendue dans l'extension.
"""

from __future__ import annotations

import json
import logging
import re
import threading
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional, Tuple
from urllib.parse import urlparse

from src.config import settings
from src.daemons.git_ide_probe import sanitize_url
from src.database.db_manager import DBManager
from src.utils.local_auth import TOKEN_HEADER, get_local_token, token_matches
from src.utils.privacy import (
    contains_secret_disclosure,
    contains_sensitive_term,
    is_browser_executable,
    is_sensitive_url,
)

logger = logging.getLogger("Exocortex.BrowserReceiver")


EXTENSION_ORIGIN_PREFIXES = ("chrome-extension://", "moz-extension://", "extension://")


def is_payload_blacklisted(*texts: Optional[str], urls: Tuple[Optional[str], ...] = ()) -> bool:
    """
    Vrai si l'une des URL appartient à un domaine sensible, ou si l'un des textes contient un terme
    de la liste noire en mot entier (navigation privée, gestionnaires de secrets, banques) — v0.5.2, D7.
    """
    return any(is_sensitive_url(u) for u in urls) or contains_sensitive_term(*texts)


def _is_extension_origin(origin: Optional[str]) -> bool:
    return bool(origin) and origin.startswith(EXTENSION_ORIGIN_PREFIXES)


PAGE_SESSION_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
HIGHLIGHT_TRIGGERS = {"hold", "copy"}
YOUTUBE_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
TRANSCRIPT_SOURCES = {"timedtext", "dom_captions"}
YOUTUBE_HOSTS = ("youtube.com", "www.youtube.com", "m.youtube.com")


def _http_url(value: Any) -> Optional[str]:
    """URL http(s) nettoyée (paramètres de pistage retirés), ou None."""
    url = str(value or "").strip()
    return sanitize_url(url) if url.lower().startswith(("http://", "https://")) else None


def _bounded_number(value: Any, low: float, high: float) -> Optional[float]:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value) if low <= value <= high else None


def extension_config() -> Dict[str, Any]:
    """Configuration servie à l'extension : liste noire appliquée AVANT toute capture, et réglages."""
    return {
        "sensitive_domains": list(settings.SENSITIVE_DOMAINS),
        "title_blacklist": list(settings.TITLE_BLACKLIST),
        "highlight_max_chars": settings.WEB_HIGHLIGHT_MAX_CHARS,
        "highlight_hold_ms": settings.WEB_HIGHLIGHT_HOLD_MS,
        "engagement_flush_sec": settings.WEB_ENGAGEMENT_FLUSH_SEC,
        "engagement_idle_sec": settings.WEB_ENGAGEMENT_IDLE_SEC,
        "page_content_min_active_sec": settings.WEB_CONTENT_MIN_ACTIVE_SEC,
        "page_content_min_chars": settings.WEB_CONTENT_MIN_CHARS,
        "page_content_max_chars": settings.WEB_CONTENT_MAX_CHARS,
        "youtube_deep_watch_pct": settings.YOUTUBE_DEEP_WATCH_PCT,
        "youtube_deep_watch_min_sec": settings.YOUTUBE_DEEP_WATCH_MIN_SEC,
        "youtube_transcript_max_chars": settings.YOUTUBE_TRANSCRIPT_MAX_CHARS,
        "youtube_transcript_languages": list(settings.YOUTUBE_TRANSCRIPT_LANGUAGES),
    }


class BrowserTelemetryRequestHandler(BaseHTTPRequestHandler):
    """Gestionnaire de requêtes HTTP pour le pont d'extension navigateur."""

    server: "BrowserTelemetryServer"  # Type hint pour l'instance parente

    def log_message(self, format: str, *args: Any) -> None:
        """Délègue les logs HTTP au logger standard sans polluer stdout."""
        logger.debug("%s - " + format, self.address_string(), *args)

    def _send_cors_headers(self) -> None:
        """
        En-têtes CORS réservés à l'extension (v0.5.2, D4) : l'origine n'est renvoyée que si elle
        est une origine d'extension. Une page web ne peut donc ni lire les réponses ni passer le
        pré-vol qu'impose l'en-tête X-Exocortex-Token.
        """
        origin = self.headers.get("Origin")
        if _is_extension_origin(origin):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS, GET")
            self.send_header("Access-Control-Allow-Headers", f"Content-Type, {TOKEN_HEADER}")
            self.send_header("Access-Control-Max-Age", "86400")

    def do_OPTIONS(self) -> None:
        """Gère les requêtes préliminaires CORS (preflight)."""
        self.send_response(HTTPStatus.NO_CONTENT if _is_extension_origin(self.headers.get("Origin")) else HTTPStatus.FORBIDDEN)
        self._send_cors_headers()
        self.end_headers()

    def do_GET(self) -> None:
        """
        GET /auth/token : remet le jeton partagé à l'extension (origine d'extension uniquement).
        GET /config : liste noire et réglages de capture (jeton requis, v0.7.0).
        """
        if self.path == "/config":
            if not token_matches("browser_receiver", self.headers.get(TOKEN_HEADER)):
                self._send_json_error(HTTPStatus.UNAUTHORIZED, "Jeton local manquant ou invalide")
                return
            self._send_json_response(HTTPStatus.OK, extension_config())
            return
        if self.path != "/auth/token":
            self._send_json_error(HTTPStatus.NOT_FOUND, f"Route inconnue : {self.path}")
            return
        origin = self.headers.get("Origin")
        # Une page web envoie toujours son Origin sur un fetch cross-origin : seule l'extension
        # (origine chrome-extension://) ou un client local sans navigateur obtient le jeton.
        if origin and not _is_extension_origin(origin):
            self._send_json_error(HTTPStatus.FORBIDDEN, "Origine non autorisée")
            return
        self._send_json_response(HTTPStatus.OK, {"token": get_local_token("browser_receiver"), "header": TOKEN_HEADER})

    def do_POST(self) -> None:
        """Traite les flux /telemetry/tab et /telemetry/chat_turn."""
        if not token_matches("browser_receiver", self.headers.get(TOKEN_HEADER)):
            self._send_json_error(HTTPStatus.UNAUTHORIZED, "Jeton local manquant ou invalide")
            return

        if "application/json" not in (self.headers.get("Content-Type") or "").lower():
            self._send_json_error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Content-Type application/json requis")
            return

        try:
            content_length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            content_length = 0
        if content_length <= 0:
            self._send_json_error(HTTPStatus.BAD_REQUEST, "Payload vide")
            return
        if content_length > settings.BROWSER_RECEIVER_MAX_BODY_BYTES:
            self._send_json_error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Payload trop volumineux")
            return

        try:
            raw_body = self.rfile.read(content_length).decode("utf-8")
            data = json.loads(raw_body)
        except Exception as exc:
            logger.debug("Erreur décodage JSON payload : %s", exc)
            self._send_json_error(HTTPStatus.BAD_REQUEST, f"JSON invalide : {exc}")
            return

        if not isinstance(data, dict):
            self._send_json_error(HTTPStatus.BAD_REQUEST, "Objet JSON attendu")
            return

        routes = {
            "/telemetry/tab": self._handle_tab_telemetry,
            "/telemetry/chat_turn": self._handle_chat_turn,
            "/telemetry/engagement": self._handle_engagement,
            "/telemetry/highlight": self._handle_highlight,
            "/telemetry/page_content": self._handle_page_content,
            "/telemetry/video_watch": self._handle_video_watch,
            "/telemetry/transcript": self._handle_transcript,
        }
        handler = routes.get(self.path)
        if handler:
            handler(data)
        else:
            self._send_json_error(HTTPStatus.NOT_FOUND, f"Route inconnue : {self.path}")

    def _reject_silently(self, reason: str) -> None:
        """Rejet de confidentialité : 204 No Content, rien n'est écrit ni gardé en mémoire."""
        logger.info("Capture rejetée par la liste noire de confidentialité (%s).", reason)
        self.send_response(HTTPStatus.NO_CONTENT)
        self._send_cors_headers()
        self.end_headers()

    def _handle_engagement(self, data: Dict[str, Any]) -> None:
        """
        Gère POST /telemetry/engagement (v0.7.0) : totaux d'une visite de page.
        Payload : {"page_session_id", "url", "title", "active_sec", "max_scroll_pct", "scroll_speed_px_s"}
        """
        page_session_id = str(data.get("page_session_id") or "")
        url = _http_url(data.get("url"))
        title = str(data.get("title") or "").strip()[:300]
        active_sec = _bounded_number(data.get("active_sec"), 0, 86400)
        scroll = _bounded_number(data.get("max_scroll_pct"), 0, 100)
        speed = _bounded_number(data.get("scroll_speed_px_s", 0), 0, 1_000_000)
        if not PAGE_SESSION_ID_RE.match(page_session_id) or not url or None in (active_sec, scroll, speed):
            self._send_json_error(HTTPStatus.BAD_REQUEST, "Engagement invalide")
            return
        domain = urlparse(url).hostname or ""
        if is_payload_blacklisted(title, urls=(url, domain)):
            self._reject_silently(domain)
            return
        self.server.db.upsert_web_engagement(page_session_id, url, domain, title, int(active_sec), scroll, speed)
        self._send_json_response(HTTPStatus.OK, {"status": "ok"})

    def _handle_highlight(self, data: Dict[str, Any]) -> None:
        """
        Gère POST /telemetry/highlight (v0.7.0) : passage sélectionné plus de 2 s ou copié.
        Payload : {"url", "title", "text", "context", "trigger": "hold"|"copy", "page_session_id"}
        """
        url = _http_url(data.get("url"))
        title = str(data.get("title") or "").strip()[:300]
        limit = settings.WEB_HIGHLIGHT_MAX_CHARS
        text = re.sub(r"\s+", " ", str(data.get("text") or "")).strip()[:limit]
        context = re.sub(r"\s+", " ", str(data.get("context") or "")).strip()[:limit]
        trigger = str(data.get("trigger") or "hold")
        page_session_id = str(data.get("page_session_id") or "") or None
        if not url or len(text) < 3 or trigger not in HIGHLIGHT_TRIGGERS:
            self._send_json_error(HTTPStatus.BAD_REQUEST, "Surlignage invalide")
            return
        if page_session_id and not PAGE_SESSION_ID_RE.match(page_session_id):
            page_session_id = None
        domain = urlparse(url).hostname or ""
        if is_payload_blacklisted(title, text, context, urls=(url, domain)) or contains_secret_disclosure(text, context):
            self._reject_silently(domain)
            return
        created = self.server.db.insert_web_highlight(url, domain, title, text, context, trigger, page_session_id)
        self._send_json_response(HTTPStatus.OK, {"status": "ok", "created": created})

    def _handle_page_content(self, data: Dict[str, Any]) -> None:
        """
        Gère POST /telemetry/page_content (v0.7.1) : contenu principal extrait localement par
        Readability après WEB_CONTENT_MIN_ACTIVE_SEC secondes de lecture active.
        Payload : {"url", "title", "text", "byline", "site_name", "excerpt"}
        """
        url = _http_url(data.get("url"))
        title = str(data.get("title") or "").strip()[:300]
        text = re.sub(r"[ \t]+", " ", str(data.get("text") or "")).strip()
        text = re.sub(r"\n\s*\n+", "\n\n", text)[: settings.WEB_CONTENT_MAX_CHARS]
        if not url or len(text) < settings.WEB_CONTENT_MIN_CHARS:
            self._send_json_error(HTTPStatus.BAD_REQUEST, "Contenu de page invalide ou trop court")
            return
        domain = urlparse(url).hostname or ""
        if is_payload_blacklisted(title, urls=(url, domain)) or contains_secret_disclosure(text):
            self._reject_silently(domain)
            return
        status = self.server.db.upsert_web_page(
            url, domain, title, text,
            byline=str(data.get("byline") or "")[:200],
            site_name=str(data.get("site_name") or "")[:200],
            excerpt=str(data.get("excerpt") or "")[:500],
        )
        self._send_json_response(HTTPStatus.OK, {"status": "ok", "page_status": status})

    @staticmethod
    def _youtube_url(value: Any) -> Optional[str]:
        url = _http_url(value)
        return url if url and (urlparse(url).hostname or "") in YOUTUBE_HOSTS else None

    def _handle_video_watch(self, data: Dict[str, Any]) -> None:
        """
        Gère POST /telemetry/video_watch (v0.7.2) : visionnage réel d'une vidéo YouTube pendant une visite.
        Payload : {"watch_session_id", "video_id", "url", "title", "channel", "duration_sec", "watched_sec",
                   "watched_pct", "max_continuous_sec", "playback_rate", "pauses", "seeks"}
        """
        session_id = str(data.get("watch_session_id") or "")
        video_id = str(data.get("video_id") or "")
        url = self._youtube_url(data.get("url"))
        numbers = {
            "duration_sec": _bounded_number(data.get("duration_sec"), 0, 86400),
            "watched_sec": _bounded_number(data.get("watched_sec"), 0, 86400),
            "watched_pct": _bounded_number(data.get("watched_pct"), 0, 100),
            "max_continuous_sec": _bounded_number(data.get("max_continuous_sec"), 0, 86400),
            "playback_rate": _bounded_number(data.get("playback_rate", 1), 0.0625, 16),
            "pauses": _bounded_number(data.get("pauses", 0), 0, 100000),
            "seeks": _bounded_number(data.get("seeks", 0), 0, 100000),
        }
        if not PAGE_SESSION_ID_RE.match(session_id) or not YOUTUBE_VIDEO_ID_RE.match(video_id) or not url or None in numbers.values():
            self._send_json_error(HTTPStatus.BAD_REQUEST, "Visionnage invalide")
            return
        title = str(data.get("title") or "").strip()[:300]
        channel = str(data.get("channel") or "").strip()[:200]
        if is_payload_blacklisted(title, channel, urls=(url,)):
            self._reject_silently("youtube")
            return
        numbers["pauses"], numbers["seeks"] = int(numbers["pauses"]), int(numbers["seeks"])
        self.server.db.upsert_video_watch(
            {"watch_session_id": session_id, "video_id": video_id, "url": url, "title": title, "channel": channel, **numbers}
        )
        self._send_json_response(HTTPStatus.OK, {"status": "ok"})

    def _handle_transcript(self, data: Dict[str, Any]) -> None:
        """
        Gère POST /telemetry/transcript (v0.7.2) : transcription lue depuis la piste de sous-titres
        du lecteur (ou les sous-titres affichés), envoyée une fois la vidéo vraiment regardée.
        Payload : {"video_id", "url", "title", "channel", "language", "source": "timedtext"|"dom_captions", "text"}
        """
        video_id = str(data.get("video_id") or "")
        url = self._youtube_url(data.get("url"))
        source = str(data.get("source") or "")
        text = re.sub(r"\s+", " ", str(data.get("text") or "")).strip()[: settings.YOUTUBE_TRANSCRIPT_MAX_CHARS]
        if not YOUTUBE_VIDEO_ID_RE.match(video_id) or not url or source not in TRANSCRIPT_SOURCES or len(text) < 200:
            self._send_json_error(HTTPStatus.BAD_REQUEST, "Transcription invalide")
            return
        title = str(data.get("title") or "").strip()[:300]
        channel = str(data.get("channel") or "").strip()[:200]
        if is_payload_blacklisted(title, channel, urls=(url,)) or contains_secret_disclosure(text):
            self._reject_silently("youtube")
            return
        language = re.sub(r"[^A-Za-z-]", "", str(data.get("language") or ""))[:12]
        status = self.server.db.upsert_youtube_transcript(video_id, url, title, channel, text, language, source)
        self._send_json_response(HTTPStatus.OK, {"status": "ok", "video_status": status})

    def _handle_tab_telemetry(self, data: Dict[str, Any]) -> None:
        """
        Gère POST /telemetry/tab :
        Payload : {"url": str, "title": str, "h1": Optional[str], "domain": Optional[str]}
        """
        url = str(data.get("url") or "").strip()
        title = str(data.get("title") or "").strip()
        h1 = str(data.get("h1") or "").strip()
        domain = str(data.get("domain") or "").strip()

        server = self.server
        # Invariant 1 : Filtrage strict de confidentialité (204 No Content, rien en base)
        if is_payload_blacklisted(title, h1, urls=(url, domain)):
            logger.info("Onglet rejeté par la blacklist de confidentialité : %s", domain or url[:30])
            # Le démon ne voit que le titre de la fenêtre (v0.9.4, P4) : il apprend que cet onglet est sensible
            # pour ne ni l'enregistrer ni le capturer, et l'URL de l'onglet précédent n'est plus rattachable.
            server.last_tab_telemetry = None
            server.sensitive_tab = {"title": title, "timestamp": datetime.now()}
            daemon = server.daemon
            state = getattr(daemon, "current_state", None) if daemon else None
            if state and is_browser_executable(state.executable) and title and title in (state.window_title or ""):
                state.sensitive = True
            self.send_response(HTTPStatus.NO_CONTENT)
            self._send_cors_headers()
            self.end_headers()
            return

        clean_url = sanitize_url(url)
        server.sensitive_tab = None

        # Mise à jour en RAM de l'état du démon de télémétrie s'il est rattaché
        tab_info = {
            "url": clean_url,
            "title": title,
            "h1": h1,
            "domain": domain,
            "timestamp": datetime.now(),
        }
        server.last_tab_telemetry = tab_info

        # L'URL n'est rattachée qu'à une fenêtre de navigateur (jamais à VS Code ou autre, D4)
        daemon = server.daemon
        if daemon and daemon.current_state and is_browser_executable(daemon.current_state.executable):
            daemon.current_state.url_or_path = clean_url
            if h1:
                daemon.current_state.ocr_snippet = h1[:200]

        logger.debug("Onglet reçu et épuré : %s (%s)", clean_url, title[:40])
        self._send_json_response(HTTPStatus.OK, {"status": "ok", "url": clean_url})

    def _handle_chat_turn(self, data: Dict[str, Any]) -> None:
        """
        Gère POST /telemetry/chat_turn :
        Payload : {"platform": str, "session_id": str, "user_prompt": str, "ai_response": str, "url": Optional[str]}
        """
        platform = str(data.get("platform") or "web").strip().lower()
        session_id = str(data.get("session_id") or "").strip()
        user_prompt = str(data.get("user_prompt") or "").strip()
        ai_response = str(data.get("ai_response") or "").strip()
        url = str(data.get("url") or "").strip()

        if not session_id or not user_prompt:
            self._send_json_error(HTTPStatus.BAD_REQUEST, "session_id et user_prompt obligatoires")
            return

        # Invariant 1 : Filtrage strict de confidentialité (204 No Content)
        if is_payload_blacklisted(user_prompt, ai_response, urls=(url,)) or contains_secret_disclosure(user_prompt):
            logger.info("Tour de chat IA rejeté par la blacklist de confidentialité (session: %s)", session_id)
            self.send_response(HTTPStatus.NO_CONTENT)
            self._send_cors_headers()
            self.end_headers()
            return

        # Rang du tour dans la conversation (extension 0.5.5+) : clé de déduplication (A14)
        raw_index = data.get("turn_index")
        turn_index = raw_index if isinstance(raw_index, int) and not isinstance(raw_index, bool) and raw_index >= 0 else None

        # Persistance idempotente dans SQLite
        db = self.server.db
        try:
            result = db.upsert_live_chat_turn(
                platform=platform,
                session_id=session_id,
                user_prompt=user_prompt,
                ai_response=ai_response,
                turn_index=turn_index,
            )
            logger.info(
                "Tour de chat capturé en direct [%s] session '%s' (turn=%s, status=%s)",
                platform,
                session_id,
                result.get("turn_index"),
                result.get("status"),
            )
            self._send_json_response(HTTPStatus.OK, {"status": "ok", "result": result})
        except Exception as exc:
            logger.error("Erreur ingestion tour de chat : %s", exc)
            self._send_json_error(HTTPStatus.INTERNAL_SERVER_ERROR, f"Erreur base de données : {exc}")

    def _send_json_response(self, status: HTTPStatus, body_dict: Dict[str, Any]) -> None:
        """Envoie une réponse JSON avec entêtes CORS."""
        resp_bytes = json.dumps(body_dict, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(resp_bytes)))
        self.end_headers()
        self.wfile.write(resp_bytes)

    def _send_json_error(self, status: HTTPStatus, message: str) -> None:
        """Envoie un message d'erreur JSON avec entêtes CORS."""
        self._send_json_response(status, {"error": message, "status": status.value})


class BrowserTelemetryServer(ThreadingHTTPServer):
    """
    Serveur HTTP multithread dédié à la réception de la télémétrie navigateur.
    Écoute exclusivement sur le loopback 127.0.0.1.
    """

    def __init__(
        self,
        db_manager: Optional[DBManager] = None,
        daemon: Optional[Any] = None,
        host: Optional[str] = None,
        port: Optional[int] = None,
    ) -> None:
        bind_host = host or settings.BROWSER_RECEIVER_HOST or "127.0.0.1"
        bind_port = port if port is not None else settings.BROWSER_RECEIVER_PORT

        super().__init__((bind_host, bind_port), BrowserTelemetryRequestHandler)

        self.db = db_manager or DBManager()
        self.daemon = daemon
        self.last_tab_telemetry: Optional[Dict[str, Any]] = None
        # Dernier onglet rejeté pour confidentialité (titre), tant qu'aucun onglet accepté ne l'a remplacé (v0.9.4)
        self.sensitive_tab: Optional[Dict[str, Any]] = None
        self._thread: Optional[threading.Thread] = None

    @property
    def port(self) -> int:
        """Retourne le port réel assigné au socket (utile pour les ports éphémères)."""
        return self.server_address[1]

    @property
    def base_url(self) -> str:
        """Retourne l'URL de base du serveur."""
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> None:
        """Démarre le serveur dans un thread d'arrière-plan autonome."""
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(
            target=self.serve_forever,
            name="Exocortex-BrowserReceiver",
            daemon=True,
        )
        self._thread.start()
        logger.info("Serveur récepteur navigateur démarré sur %s", self.base_url)

    def stop(self) -> None:
        """Arrête proprement le serveur HTTP et libère le socket."""
        try:
            self.shutdown()
            self.server_close()
        except Exception as exc:
            logger.debug("Erreur lors de l'arrêt du serveur récepteur : %s", exc)
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        logger.info("Serveur récepteur navigateur arrêté.")

    def __enter__(self) -> "BrowserTelemetryServer":
        self.start()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.stop()

