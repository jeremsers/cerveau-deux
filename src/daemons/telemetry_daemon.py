"""
Module 2 : Démon de Télémétrie Cognitive Temps Réel (0-VRAM).
Surveille en tâche de fond l'activité du bureau Windows 11 sans keylogging,
filtre la confidentialité, calcule le Dwell Time et déclenche des captures d'écran différées
sauvegardées en .webp pour traitement nocturne. Empreinte VRAM = 0 Mo, charge CPU < 2 %.
"""

from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import json
import logging
import signal
import sys
import time
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from PIL import Image, ImageGrab
import psutil
import win32gui
import win32process

# Activation du DPI Awareness sous Windows 11 pour coordonnées d'écran exactes
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PROCESS_PER_MONITOR_DPI_AWARE
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

from src.config import settings
from src.daemons.git_ide_probe import GitIDEProbe
from src.daemons.browser_telemetry_receiver import BrowserTelemetryServer
from src.database.db_manager import DBManager, RawActivityRecord
from src.utils.lifecycle import clear_stop_flag, stop_requested
from src.utils.privacy import is_browser_executable, is_sensitive_window
from src.utils.scheduler import NightlyScheduler

# Fréquence de revérification de la capacité vision du modèle de la Passe 1 (SCREEN_CAPTURE_MODE=auto)
VISION_RECHECK_SEC = 1800

logger = logging.getLogger("Exocortex.TelemetryDaemon")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")


# ==============================================================================
# STRUCTURES WIN32 BAS NIVEAU
# ==============================================================================

class LASTINPUTINFO(ctypes.Structure):
    """Structure Win32 pour GetLastInputInfo (mesure d'inactivité physique)."""
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("dwTime", wintypes.DWORD),
    ]


# ==============================================================================
# CALCUL PERCEPTUEL DHASH & MESURES D'INPUT SANS KEYLOGGING
# ==============================================================================

def compute_dhash_64(image: Image.Image, hash_size: int = 8) -> int:
    """
    Calcule le Difference Hash (dHash) 64-bit d'une image PIL.
    Redimensionne en (hash_size + 1, hash_size) en niveaux de gris et compare les pixels adjacents.
    """
    resized = image.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
    pixels = list(resized.getdata())
    width = hash_size + 1
    difference = 0
    for row in range(hash_size):
        row_offset = row * width
        for col in range(hash_size):
            left_pixel = pixels[row_offset + col]
            right_pixel = pixels[row_offset + col + 1]
            if left_pixel > right_pixel:
                difference |= (1 << (row * hash_size + col))
    return difference


def hamming_distance(h1: int, h2: int) -> int:
    """Calcule la distance de Hamming (nombre de bits différents) entre deux dHash."""
    return bin(h1 ^ h2).count("1")


def get_user_idle_seconds() -> float:
    """
    Interroge l'API Win32 GetLastInputInfo pour connaître le temps écoulé depuis la dernière
    action physique (souris ou clavier). ZÉRO keylogging du contenu des frappes.
    """
    lii = LASTINPUTINFO()
    lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
    if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
        current_tick = ctypes.windll.kernel32.GetTickCount()
        elapsed_ms = (current_tick - lii.dwTime) & 0xFFFFFFFF
        return elapsed_ms / 1000.0
    return 0.0


# ==============================================================================
# ÉTAT EN RAM D'UNE SESSION DE FENÊTRE
# ==============================================================================

class WindowSessionState:
    """Représente l'état accumulé en mémoire sur la fenêtre active en cours."""

    def __init__(self, executable: str, window_title: str, hwnd: int) -> None:
        self.executable = executable
        self.window_title = window_title
        self.hwnd = hwnd
        self.timestamp_start: datetime = datetime.now()
        self.timestamp_last_seen: datetime = self.timestamp_start
        self.active_input_ticks: int = 0
        self.total_ticks: int = 0
        self.screenshot_path: Optional[str] = None
        self.last_dhash: Optional[int] = None
        self.last_screenshot_ts: Optional[datetime] = None
        self.url_or_path: Optional[str] = None
        self.ocr_snippet: Optional[str] = None
        # Onglet signalé sensible par le récepteur (domaine sensible au titre neutre, v0.9.4) : ni base ni capture
        self.sensitive: bool = False

    @property
    def duration_sec(self) -> int:
        return max(1, int((self.timestamp_last_seen - self.timestamp_start).total_seconds()))

    @property
    def is_active_input(self) -> bool:
        if self.total_ticks == 0:
            return True
        return (self.active_input_ticks / self.total_ticks) >= 0.25

    @property
    def input_intensity(self) -> float:
        if self.total_ticks == 0:
            return 0.0
        return round(min(1.0, self.active_input_ticks / max(1, self.total_ticks)), 2)

    def record_tick(self, is_active: bool) -> None:
        self.total_ticks += 1
        if is_active:
            self.active_input_ticks += 1
        self.timestamp_last_seen = datetime.now()


# ==============================================================================
# GARDE-FOU TEMPS RÉEL ANTI-DÉRIVE ATTENTIONNELLE (DRIFTGUARD)
# ==============================================================================

MEDIA_KEYWORDS = [
    "youtube", "netflix", "twitch", "vlc", "mpv", "spotify", "reddit",
    "twitter", "x.com", "instagram", "tiktok", "discord", "steam",
    "webtoon", "crunchyroll", "prime video", "disney", "primevideo",
]


def is_media_window(executable: Optional[str], window_title: Optional[str]) -> bool:
    """Fenêtre de consommation média (lecture passive sans saisie attendue)."""
    exe_low = (executable or "").lower()
    title_low = (window_title or "").lower()
    return any(k in exe_low or k in title_low for k in MEDIA_KEYWORDS)


class DriftGuard:
    """
    Analyseur statistique temps réel en mémoire (0 Mo VRAM, 0 requête LLM).
    Surveille la fragmentation attentionnelle (zapping) et la dérive vers des médias non planifiés.
    """

    def __init__(
        self,
        state_path: Optional[Path] = None,
        max_switches_30min: Optional[int] = None,
        max_passive_min: Optional[int] = None,
        cooldown_min: int = 60,
    ) -> None:
        self.state_path = state_path or settings.DRIFT_STATE_PATH
        self.max_switches = max_switches_30min if max_switches_30min is not None else settings.DRIFT_MAX_SWITCHES_30MIN
        self.max_passive_min = max_passive_min if max_passive_min is not None else settings.DRIFT_MAX_PASSIVE_MIN
        self.cooldown_min = cooldown_min
        self.min_production_tunnel_min = settings.DRIFT_MIN_PRODUCTION_TUNNEL_MIN
        # Historique assez long pour voir le tunnel de production qui PRÉCÈDE la dérive média (E3)
        self.retention_min = max(90, self.max_passive_min + settings.DRIFT_PRODUCTION_LOOKBACK_MIN)
        self.history: deque = deque(maxlen=1200)
        self.last_alert_time: Optional[datetime] = None

    def record_switch(
        self,
        timestamp: datetime,
        executable: str,
        window_title: str,
        duration_sec: int,
        input_intensity: float,
    ) -> Optional[Dict[str, Any]]:
        """
        Enregistre une transition de fenêtre et évalue les conditions de dérive.
        Retourne le dictionnaire d'alerte si une nouvelle alerte est déclenchée, sinon None.
        """
        is_media = is_media_window(executable, window_title)

        event = {
            "timestamp": timestamp,
            "executable": executable,
            "window_title": window_title,
            "duration_sec": max(1, duration_sec),
            "input_intensity": input_intensity,
            "is_media": is_media,
        }
        self.history.append(event)

        # Nettoyage de l'historique au-delà de la fenêtre de rétention
        cutoff = timestamp - timedelta(minutes=self.retention_min)
        while self.history and self.history[0]["timestamp"] < cutoff:
            self.history.popleft()

        # 1. Détection hyper_fragmentation (Zapping sur 30 min)
        cutoff_30m = timestamp - timedelta(minutes=30)
        recent_30m = [e for e in self.history if e["timestamp"] >= cutoff_30m]
        switch_count_30m = len(recent_30m)
        avg_dur_30m = (sum(e["duration_sec"] for e in recent_30m) / max(1, switch_count_30m)) if switch_count_30m > 0 else 0.0

        is_hyper_fragmented = (switch_count_30m >= self.max_switches and avg_dur_30m < 45.0)

        # 2. Détection unplanned_media_hole : temps passif/média cumulé au-delà du seuil, mais
        #    seulement s'il fait suite à un tunnel de production (E3). Une soirée film sans
        #    travail préalable n'est pas une « dérive ».
        passive_events = [e for e in self.history if e["is_media"] and e["input_intensity"] < 0.15]
        passive_media_sec = sum(e["duration_sec"] for e in passive_events)
        passive_media_min = passive_media_sec / 60.0
        first_passive_ts = min((e["timestamp"] for e in passive_events), default=timestamp)
        production_before_sec = sum(
            e["duration_sec"] for e in self.history
            if not e["is_media"] and e["input_intensity"] >= 0.25 and e["timestamp"] <= first_passive_ts
        )
        has_prior_tunnel = production_before_sec >= self.min_production_tunnel_min * 60
        is_media_hole = passive_media_min >= self.max_passive_min and has_prior_tunnel

        drift_type = None
        diagnostic = ""

        if is_hyper_fragmented:
            drift_type = "hyper_fragmentation"
            diagnostic = f"{switch_count_30m} changements de contexte en 30 min (durée moyenne : {int(avg_dur_30m)}s). Dispersion attentionnelle détectée."
        elif is_media_hole:
            drift_type = "unplanned_media_hole"
            diagnostic = f"{int(passive_media_min)} min d'exploration passive/média cumulée sans saisie active après un tunnel de travail."

        if not drift_type:
            return None

        # Vérification du cooldown (60 minutes entre alertes)
        if self.last_alert_time is not None:
            elapsed_sec = (timestamp - self.last_alert_time).total_seconds()
            if elapsed_sec < (self.cooldown_min * 60):
                logger.debug("Alerte %s détectée mais ignorée (cooldown actif, reste %d min).", drift_type, int((self.cooldown_min * 60 - elapsed_sec) / 60))
                return None

        # Déclenchement de l'alerte
        self.last_alert_time = timestamp
        cooldown_until = timestamp + timedelta(minutes=self.cooldown_min)

        alert_data = {
            "active_alert": True,
            "drift_type": drift_type,
            "severity": "warning",
            "detected_at": timestamp.isoformat(),
            "cooldown_until": cooldown_until.isoformat(),
            "diagnostic": diagnostic,
            "metrics": {
                "switches_30min": switch_count_30m,
                "avg_duration_sec": round(avg_dur_30m, 1),
                "passive_media_min": round(passive_media_min, 1),
            },
        }

        # Écriture dans settings.DRIFT_STATE_PATH
        try:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            self.state_path.write_text(json.dumps(alert_data, ensure_ascii=False, indent=2), encoding="utf-8")
            logger.info("Alerte DriftGuard enregistrée : %s", diagnostic)
        except Exception as exc:
            logger.warning("Erreur écriture drift_state.json : %s", exc)

        # Signal sonore discret (double bip 600 Hz, 120 ms)
        try:
            import winsound
            winsound.Beep(600, 120)
            time.sleep(0.08)
            winsound.Beep(600, 120)
        except Exception:
            pass

        return alert_data


# ==============================================================================
# DÉMON PRINCIPAL DE TÉLÉMÉTRIE
# ==============================================================================

class TelemetryDaemon:
    """
    Démon de surveillance bas niveau Win32.
    Exécuté en tâche de fond avec une consommation nulle de VRAM.
    """

    def __init__(self, db_manager: Optional[DBManager] = None) -> None:
        self.db = db_manager or DBManager()
        settings.ensure_directories()
        self.current_state: Optional[WindowSessionState] = None
        self.context_switches_count: int = 0
        self.drift_guard = DriftGuard()
        self.git_ide_probe = GitIDEProbe()
        self.browser_server: Optional[BrowserTelemetryServer] = None
        self._known_projects_cache: List[Dict[str, Any]] = []
        self._last_projects_refresh_ts: float = 0.0
        self.running: bool = False
        # Consolidation nocturne planifiée (v0.9.6, F1) et captures conditionnées à la vision (F2)
        self.scheduler = NightlyScheduler()
        self._vision_available: Optional[bool] = None
        self._vision_checked_at: float = 0.0
        self._setup_signals()

    def get_known_projects(self) -> List[Dict[str, Any]]:
        """Retourne la liste des projets suivis en base (avec cache court en RAM)."""
        now = time.time()
        if (now - self._last_projects_refresh_ts) > 30.0 or not self._known_projects_cache:
            try:
                self._known_projects_cache = self.db.get_projects()
                self._last_projects_refresh_ts = now
            except Exception:
                pass
        return self._known_projects_cache

    def start_browser_receiver(self, port: Optional[int] = None) -> BrowserTelemetryServer:
        """Démarre le serveur récepteur de télémétrie navigateur en arrière-plan."""
        if self.browser_server is None:
            self.browser_server = BrowserTelemetryServer(db_manager=self.db, daemon=self, port=port)
            self.browser_server.start()
        return self.browser_server

    def stop_browser_receiver(self) -> None:
        """Arrête le serveur récepteur de télémétrie navigateur."""
        if self.browser_server:
            try:
                self.browser_server.stop()
            except Exception:
                pass
            self.browser_server = None

    def _setup_signals(self) -> None:
        """Enregistre les gestionnaires d'arrêt gracieux SIGINT / SIGTERM."""
        signal.signal(signal.SIGINT, self._handle_exit)
        signal.signal(signal.SIGTERM, self._handle_exit)

    def _handle_exit(self, signum: int, frame: Any) -> None:
        """Arrêt gracieux : sauvegarde de la session en cours avant de quitter."""
        logger.info("Signal d'interruption reçu (%s). Sauvegarde de la session active...", signum)
        self.running = False
        self.flush_current_window()
        logger.info("Démon arrêté proprement.")
        sys.exit(0)

    def screen_capture_enabled(self) -> bool:
        """
        Captures d'écran (v0.9.6, F2) : `SCREEN_CAPTURE_MODE` = true / false, ou auto (défaut) : seulement si le
        modèle de la Passe 1 déclare la capacité vision, revérifié toutes les 30 min. Un modèle sans vision ne
        lirait jamais les images : elles ne seraient que du contenu d'écran privé en attente de suppression.
        """
        mode = settings.SCREEN_CAPTURE_MODE
        if mode in ("1", "true", "yes", "oui"):
            return True
        if mode in ("0", "false", "no", "non"):
            return False
        now = time.time()
        if now - self._vision_checked_at >= VISION_RECHECK_SEC:
            self._vision_checked_at = now
            try:
                from src.llm.ollama_client import llm_client

                llm_client._capabilities.pop(settings.MODEL_FAST_VISION, None)
                self._vision_available = llm_client.supports(settings.MODEL_FAST_VISION, "vision")
            except Exception:
                self._vision_available = None
        return self._vision_available is True

    def is_blacklisted(self, executable: str, window_title: str) -> bool:
        """
        Vérifie si la fenêtre courante est exclue (gestionnaire de mots de passe, banque, navigation
        privée). Correspondance en mots entiers et sur l'exécutable exact (v0.5.2, D7).
        """
        return is_sensitive_window(executable, window_title) or self._is_sensitive_browser_tab(executable, window_title)

    def _is_sensitive_browser_tab(self, executable: str, window_title: str) -> bool:
        """
        Fenêtre de navigateur affichant l'onglet que le récepteur vient de rejeter (domaine sensible, v0.9.4, P4) :
        le démon ne connaît pas l'URL, mais le titre de la fenêtre contient celui de l'onglet.
        """
        tab = getattr(self.browser_server, "sensitive_tab", None) if self.browser_server else None
        return bool(tab and tab.get("title") and is_browser_executable(executable) and tab["title"] in (window_title or ""))

    def get_foreground_window_info(self) -> Tuple[int, str, str]:
        """
        Récupère de manière sécurisée le handle, le nom de l'exécutable et le titre
        de la fenêtre actuellement au premier plan sous Windows 11.
        """
        try:
            hwnd = win32gui.GetForegroundWindow()
            if not hwnd:
                return 0, "Idle", ""

            title = win32gui.GetWindowText(hwnd).strip()
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            executable = "unknown"
            if pid > 0 and psutil.pid_exists(pid):
                try:
                    proc = psutil.Process(pid)
                    executable = proc.name()
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

            return hwnd, executable, title
        except Exception as exc:
            logger.debug("Erreur récupération fenêtre active : %s", exc)
            return 0, "unknown", ""

    def capture_window_webp(self, hwnd: int) -> Optional[Path]:
        """
        Capture uniquement le rectangle de la fenêtre active et compresse en .webp (qualité 75).
        Sauvegarde dans _System_Buffer/screen_staging/.
        """
        try:
            rect = win32gui.GetWindowRect(hwnd)
            left, top, right, bottom = rect
            width = right - left
            height = bottom - top

            if width < 100 or height < 100:
                return None

            # Capture via mss en priorité, avec fallback sur Pillow ImageGrab
            img: Optional[Image.Image] = None
            try:
                import mss
                with mss.mss() as sct:
                    monitor = {"left": left, "top": top, "width": width, "height": height}
                    sct_img = sct.grab(monitor)
                    img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
            except Exception as mss_exc:
                logger.debug("Échec capture mss, fallback ImageGrab : %s", mss_exc)
                img = ImageGrab.grab(bbox=(left, top, right, bottom), all_screens=True)

            if not img:
                return None

            # Calcul du dHash pour éviter les doublons perceptuels
            dhash = compute_dhash_64(img)
            if self.current_state and self.current_state.last_dhash is not None:
                dist = hamming_distance(dhash, self.current_state.last_dhash)
                if dist <= settings.DHASH_MAX_HAMMING_DISTANCE:
                    logger.debug("Capture identique (distance Hamming = %d <= %d). Ignorée.", dist, settings.DHASH_MAX_HAMMING_DISTANCE)
                    return None

            # Sauvegarde en .webp
            timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"screen_{timestamp_str}.webp"
            save_path = settings.SCREEN_STAGING_DIR / filename
            img.save(save_path, "WEBP", quality=75)

            if self.current_state:
                # Une seule capture est référencée par fenêtre : l'ancienne est supprimée (A4)
                previous = self.current_state.screenshot_path
                if previous and Path(previous).resolve() != save_path.resolve():
                    try:
                        Path(previous).unlink(missing_ok=True)
                    except Exception as exc:
                        logger.debug("Impossible de supprimer l'ancienne capture %s : %s", previous, exc)
                self.current_state.last_dhash = dhash
                self.current_state.screenshot_path = str(save_path.resolve())
                self.current_state.last_screenshot_ts = datetime.now()

            logger.info("Capture visuelle différée enregistrée : %s (%dx%d)", filename, width, height)
            return save_path
        except Exception as exc:
            logger.warning("Échec de la capture d'écran pour hwnd=%s : %s", hwnd, exc)
            return None

    def flush_current_window(self) -> None:
        """Enregistre la fenêtre en mémoire dans SQLite si le Dwell Time (>= 20s) est respecté."""
        if not self.current_state:
            return

        state = self.current_state
        self.current_state = None

        duration = state.duration_sec

        if state.sensitive:
            # Onglet d'un domaine sensible : rien n'est enregistré, la capture éventuelle est détruite (P4)
            if state.screenshot_path:
                Path(state.screenshot_path).unlink(missing_ok=True)
            return

        # Surveillance attentionnelle via DriftGuard (0 Mo VRAM)
        try:
            self.drift_guard.record_switch(
                timestamp=state.timestamp_last_seen,
                executable=state.executable,
                window_title=state.window_title,
                duration_sec=duration,
                input_intensity=state.input_intensity,
            )
        except Exception as d_exc:
            logger.debug("Erreur DriftGuard : %s", d_exc)

        # Filtre de Dwell Time : ignorer si durée < 20 secondes (bruit de zapping)
        if duration < settings.DWELL_TIME_THRESHOLD_SEC:
            self.context_switches_count += 1
            if state.screenshot_path:
                Path(state.screenshot_path).unlink(missing_ok=True)
            logger.debug(
                "Fenêtre quittée en %d s (< %d s). Considérée comme zapping.",
                duration,
                settings.DWELL_TIME_THRESHOLD_SEC,
            )
            return

        # Construction de l'enregistrement SQLite
        record = RawActivityRecord(
            timestamp_start=state.timestamp_start,
            timestamp_end=state.timestamp_last_seen,
            duration_sec=duration,
            executable=state.executable,
            window_title=state.window_title,
            url_or_path=state.url_or_path,
            ocr_snippet=state.ocr_snippet,
            screenshot_path=state.screenshot_path,
            active_input=state.is_active_input,
            input_intensity=state.input_intensity,
            semantic_topic=None,
            cognitive_mode=None,
            processed=False,
        )
        self.db.insert_raw_activities_batch([record])
        logger.info(
            "Activité enregistrée : [%s] '%s' (%d s, input_intensity=%.2f, capture=%s, url_or_path=%s)",
            state.executable,
            state.window_title[:40],
            duration,
            state.input_intensity,
            bool(state.screenshot_path),
            state.url_or_path,
        )

    def step(self) -> None:
        """Exécute un cycle de surveillance élémentaire (polling 2s)."""
        hwnd, executable, title = self.get_foreground_window_info()

        # Écran verrouillé ou aucune fenêtre au premier plan : aucune activité « Idle » fictive (A5)
        if not hwnd:
            if self.current_state:
                self.flush_current_window()
            return

        # Filtrage de confidentialité
        if self.is_blacklisted(executable, title):
            logger.debug("Fenêtre blacklistée détectée : [%s] '%s'. Cycle ignoré.", executable, title)
            if self.current_state:
                self.flush_current_window()
            return

        # Mesure d'activité physique (souris/clavier) sans keylogging
        idle_seconds = get_user_idle_seconds()
        is_physically_active = (idle_seconds < 10.0)

        # Inactivité prolongée (A5) : la fenêtre est close à l'instant de la dernière saisie ; le
        # temps sans saisie n'est plus compté comme de l'activité ni comme un tunnel d'hyperfocus.
        idle_limit = (
            settings.IDLE_SPLIT_MEDIA_THRESHOLD_SEC if is_media_window(executable, title)
            else settings.IDLE_SPLIT_THRESHOLD_SEC
        )
        if idle_seconds >= idle_limit:
            if self.current_state:
                last_input = datetime.now() - timedelta(seconds=idle_seconds)
                state = self.current_state
                state.timestamp_last_seen = max(state.timestamp_start, min(state.timestamp_last_seen, last_input))
                self.flush_current_window()
            return

        # Vérification si la fenêtre active a changé
        window_key_changed = (
            self.current_state is None
            or self.current_state.executable != executable
            or self.current_state.window_title != title
        )

        if window_key_changed:
            # Clôture de la fenêtre précédente
            if self.current_state is not None:
                self.flush_current_window()
            # Initialisation de la nouvelle fenêtre
            self.current_state = WindowSessionState(executable, title, hwnd)

        # Mise à jour de l'état courant
        if self.current_state:
            self.current_state.record_tick(is_physically_active)

            # 1. Sonde Git/IDE pour les éditeurs de code et terminaux
            if self.git_ide_probe.is_ide_or_terminal(executable):
                _, pid = win32process.GetWindowThreadProcessId(hwnd) if hwnd else (0, 0)
                git_info = self.git_ide_probe.probe_active_ide(
                    pid=pid,
                    executable=executable,
                    window_title=title,
                    known_projects=self.get_known_projects(),
                )
                if git_info:
                    self.current_state.url_or_path = git_info

            # 2. Rattachement automatique du dernier onglet navigateur si applicable
            elif is_browser_executable(executable):
                if self.browser_server and self.browser_server.last_tab_telemetry:
                    last_tab = self.browser_server.last_tab_telemetry
                    if (datetime.now() - last_tab["timestamp"]).total_seconds() < 45.0:
                        if not self.current_state.url_or_path:
                            self.current_state.url_or_path = last_tab["url"]
                        if last_tab.get("h1") and not self.current_state.ocr_snippet:
                            self.current_state.ocr_snippet = last_tab["h1"][:200]

            # Déclenchement de la capture visuelle différée si session prolongée (>= 180s)
            duration = self.current_state.duration_sec
            if duration >= settings.PROLONGED_SESSION_THRESHOLD_SEC:
                should_capture = (
                    self.current_state.screenshot_path is None
                    or (
                        self.current_state.last_screenshot_ts
                        and (datetime.now() - self.current_state.last_screenshot_ts).total_seconds() >= 180
                    )
                )
                if should_capture and hwnd > 0 and not self.current_state.sensitive and self.screen_capture_enabled():
                    self.capture_window_webp(hwnd)

    def run_loop(
        self,
        max_cycles: Optional[int] = None,
        interval_sec: Optional[float] = None,
        enable_browser_receiver: bool = True,
        enable_scheduler: bool = True,
    ) -> None:
        """Boucle de polling principale du démon."""
        polling_interval = interval_sec or settings.POLLING_INTERVAL_SEC
        self.running = True
        clear_stop_flag()  # un signal d'arrêt resté d'une session précédente ne doit pas couper celle-ci

        if enable_browser_receiver:
            try:
                self.start_browser_receiver()
            except Exception as exc:
                logger.warning("Échec démarrage récepteur navigateur HTTP : %s", exc)

        logger.info("=== DÉMON DE TÉLÉMÉTRIE DÉMARRÉ (0 VRAM, polling=%.1f s) ===", polling_interval)

        cycles = 0
        try:
            while self.running:
                if stop_requested():
                    # Arrêt propre demandé par stop_exocortex.bat (E4) : la fenêtre en cours est
                    # sauvegardée par le bloc finally, ce que TerminateProcess ne permettrait pas
                    logger.info("Signal d'arrêt propre reçu : sauvegarde de la fenêtre en cours.")
                    break
                self.step()
                if enable_scheduler:
                    try:
                        self.scheduler.tick(datetime.now(), get_user_idle_seconds())
                    except Exception as sched_exc:
                        logger.debug("Planificateur nocturne : %s", sched_exc)
                cycles += 1
                if max_cycles and cycles >= max_cycles:
                    break
                time.sleep(polling_interval)
        except KeyboardInterrupt:
            self._handle_exit(signal.SIGINT, None)
        finally:
            self.flush_current_window()
            self.stop_browser_receiver()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Exocortex Real-Time Telemetry Daemon")
    parser.add_argument("--cycles", type=int, default=None, help="Nombre de cycles à exécuter avant arrêt (pour tests).")
    parser.add_argument("--interval", type=float, default=2.0, help="Intervalle de polling en secondes (défaut: 2.0).")
    args = parser.parse_args()

    daemon = TelemetryDaemon()
    daemon.run_loop(max_cycles=args.cycles, interval_sec=args.interval)

