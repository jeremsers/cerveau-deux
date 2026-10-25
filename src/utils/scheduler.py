"""
Planification de la consolidation nocturne (v0.9.6, F1).

La spec v0.0 prévoyait un déclenchement à 03h00 ; il n'existait pas, et la plupart des passes 0.6 → 0.9
(taxonomie, Git, social, croyances, incubateur, lectures, rapport mensuel) ne tournaient donc jamais seules.
Le démon de télémétrie, lancé au démarrage par `start_exocortex.bat`, vérifie chaque minute si la
consolidation est due et la lance dans un processus séparé (`run_exocortex.py --consolidate`), le verrou
`consolidation.lock` (v0.9.3) empêchant tout doublon :
- une fois par jour, à partir de NIGHTLY_CONSOLIDATION_HOUR (3 h) ;
- seulement si l'utilisateur est inactif depuis NIGHTLY_CONSOLIDATION_IDLE_MIN minutes (PC éteint ou en
  veille à 3 h : la consolidation part à la première pause suffisante, sans gêner une session de travail).
Chaque consolidation terminée écrit `_System_Buffer/last_consolidation.json`, lu par le bandeau du
Command Center pour signaler une nuit manquée.
"""

from __future__ import annotations

import json
import logging
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Optional

from src.config import settings
from src.utils.atomic_io import atomic_write_text

logger = logging.getLogger("Exocortex.Scheduler")

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
# Une consolidation lancée n'est pas relancée avant ce délai (elle peut durer plus d'une heure)
RELAUNCH_COOLDOWN = timedelta(hours=2)


def _state_path() -> Path:
    return settings.SYSTEM_BUFFER_DIR / "last_consolidation.json"


def record_consolidation(result: Dict[str, Any], finished_at: Optional[datetime] = None) -> None:
    """Note la fin d'une consolidation (heure, mode CPU, dates traitées)."""
    state = {
        "finished_at": (finished_at or datetime.now()).strftime("%Y-%m-%d %H:%M:%S"),
        "cpu_only": bool(result.get("cpu_only")),
        "processed_dates": list(result.get("processed_dates") or []),
    }
    atomic_write_text(_state_path(), json.dumps(state, ensure_ascii=False))


def last_consolidation() -> Optional[datetime]:
    try:
        raw = json.loads(_state_path().read_text(encoding="utf-8")).get("finished_at")
        return datetime.strptime(raw, "%Y-%m-%d %H:%M:%S") if raw else None
    except (FileNotFoundError, ValueError, TypeError, AttributeError):
        return None


def consolidation_status(now: Optional[datetime] = None) -> Dict[str, Any]:
    """État servi au Command Center : dernière consolidation, ancienneté, nuit manquée, en cours."""
    from src.consolidators.night_consolidator import is_consolidation_running

    now = now or datetime.now()
    last = last_consolidation()
    try:
        cpu_only = bool(json.loads(_state_path().read_text(encoding="utf-8")).get("cpu_only"))
    except (FileNotFoundError, ValueError, AttributeError):
        cpu_only = False
    hours = round((now - last).total_seconds() / 3600, 1) if last else None
    return {
        "last_finished_at": last.strftime("%Y-%m-%d %H:%M:%S") if last else None,
        "hours_ago": hours,
        "stale": hours is None or hours > settings.NIGHTLY_CONSOLIDATION_STALE_HOURS,
        "cpu_only": cpu_only,
        "running": is_consolidation_running(),
        "scheduler_enabled": settings.NIGHTLY_CONSOLIDATION_ENABLED,
    }


def consolidation_due(now: datetime, idle_seconds: float, last: Optional[datetime] = None) -> bool:
    """
    Vrai si la consolidation du jour est due : planification active, heure atteinte, aucune consolidation
    terminée depuis l'heure planifiée du jour, et utilisateur inactif depuis assez longtemps.
    """
    if not settings.NIGHTLY_CONSOLIDATION_ENABLED:
        return False
    slot = now.replace(hour=settings.NIGHTLY_CONSOLIDATION_HOUR, minute=0, second=0, microsecond=0)
    if now < slot:
        return False
    if last is not None and last >= slot:
        return False
    return idle_seconds >= settings.NIGHTLY_CONSOLIDATION_IDLE_MIN * 60


class NightlyScheduler:
    """Vérification périodique appelée par la boucle du démon ; lance la consolidation hors du démon."""

    def __init__(self, check_every_sec: float = 60.0) -> None:
        self.check_every_sec = check_every_sec
        self._last_check: Optional[datetime] = None
        self._launched_at: Optional[datetime] = None
        self.process: Optional[subprocess.Popen] = None

    def tick(self, now: datetime, idle_seconds: float) -> bool:
        """Retourne vrai si une consolidation vient d'être lancée."""
        if self._last_check and (now - self._last_check).total_seconds() < self.check_every_sec:
            return False
        self._last_check = now
        if self._launched_at and now - self._launched_at < RELAUNCH_COOLDOWN:
            return False
        if not consolidation_due(now, idle_seconds, last_consolidation()):
            return False
        from src.consolidators.night_consolidator import is_consolidation_running

        if is_consolidation_running():
            return False
        self._launched_at = now
        self.process = self.launch()
        return True

    def launch(self) -> Optional[subprocess.Popen]:
        creationflags = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
        try:
            logger.info("Consolidation nocturne planifiée : lancement en arrière-plan.")
            return subprocess.Popen(
                [sys.executable, str(_PROJECT_ROOT / "run_exocortex.py"), "--consolidate"],
                cwd=str(_PROJECT_ROOT), creationflags=creationflags,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except Exception as exc:
            logger.warning("Lancement de la consolidation planifiée impossible : %s", exc)
            return None
