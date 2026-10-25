"""
Historique Git des projets suivis (v0.6.1) : source des « outputs » de la matrice
Consommation vs Cristallisation (v0.6.2).

Chaque nuit, `git log` est lu (lecture seule, sans fenêtre console) sur le `repo_path` validé de
chaque projet connu, depuis le dernier commit enregistré (ou GIT_HISTORY_INITIAL_DAYS jours la
première fois). Les commits d'autres auteurs sont conservés mais marqués is_me = 0.
"""

from __future__ import annotations

import logging
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from src.config import settings
from src.consolidators.kanban_engine import validate_repo_path
from src.database.db_manager import DBManager
from src.ingestors.takeout_parsers import to_local_naive

logger = logging.getLogger("Exocortex.GitHistory")

# `--since` filtre sur la date de commit, le repère stocké est la date d'auteur : marge de relecture pour ne pas
# manquer un commit récupéré ou rebasé (le dédoublonnage par hash absorbe le recouvrement, v0.9.5, I9)
SINCE_MARGIN_DAYS = 14
# Commits rangés A_Trier faute d'activité : réexaminés tant qu'ils ont moins de N jours (activité classée plus tard)
REATTRIBUTION_DAYS = 30

_RECORD_SEP = "\x1e"
_FIELD_SEP = "\x1f"
GIT_LOG_FORMAT = f"{_RECORD_SEP}%H{_FIELD_SEP}%aI{_FIELD_SEP}%an{_FIELD_SEP}%ae{_FIELD_SEP}%s"


def _run_git(repo: Path, args: List[str], timeout: float = 30.0) -> str:
    creationflags = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        creationflags=creationflags,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"git {' '.join(args)} a échoué")
    return proc.stdout


def _to_local_naive(iso_ts: str) -> str:
    """Horodatage ISO 8601 avec fuseau (git %aI) -> heure LOCAL_TIMEZONE « YYYY-MM-DD HH:MM:SS » (v0.9.5, I9)."""
    return to_local_naive(datetime.fromisoformat(iso_ts.strip())).strftime("%Y-%m-%d %H:%M:%S")


def parse_git_log(output: str) -> List[Dict[str, Any]]:
    """Analyse la sortie de `git log --numstat --format=GIT_LOG_FORMAT`."""
    commits: List[Dict[str, Any]] = []
    for record in output.split(_RECORD_SEP):
        if not record.strip():
            continue
        header, _, numstat = record.partition("\n")
        fields = header.split(_FIELD_SEP)
        if len(fields) < 5:
            continue
        files = insertions = deletions = 0
        for line in numstat.splitlines():
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            files += 1
            # Fichiers binaires : « - - chemin »
            insertions += int(parts[0]) if parts[0].isdigit() else 0
            deletions += int(parts[1]) if parts[1].isdigit() else 0
        try:
            ts = _to_local_naive(fields[1])
        except ValueError:
            continue
        commits.append({
            "commit_hash": fields[0].strip(),
            "timestamp": ts,
            "author_name": fields[2],
            "author_email": fields[3],
            "subject": fields[4][:300],
            "files_changed": files,
            "insertions": insertions,
            "deletions": deletions,
        })
    return commits


def _my_identities(repo: Path) -> Set[str]:
    ids = {e.strip().lower() for e in settings.GIT_MY_EMAILS if e.strip()}
    for key in ("user.email", "user.name"):
        try:
            value = _run_git(repo, ["config", "--get", key], timeout=5).strip().lower()
        except Exception:
            value = ""
        if value:
            ids.add(value)
    return ids


def collect_git_commits(db: DBManager, now: Optional[datetime] = None) -> Dict[str, int]:
    """Collecte incrémentale des commits de tous les projets ayant un dépôt valide."""
    now = now or datetime.now()
    stats = {"repos": 0, "new_commits": 0, "skipped_repos": 0}
    seen: Set[str] = set()
    for project in db.get_projects():
        raw_path = project.get("repo_path")
        if not raw_path:
            continue
        try:
            repo = validate_repo_path(raw_path)
        except ValueError as exc:
            logger.debug("Dépôt ignoré pour %s : %s", project.get("project_id"), exc)
            stats["skipped_repos"] += 1
            continue
        if str(repo) in seen:
            continue
        seen.add(str(repo))
        last = db.get_last_commit_timestamp(str(repo))
        if last:
            since = (datetime.strptime(str(last)[:19], "%Y-%m-%d %H:%M:%S") - timedelta(days=SINCE_MARGIN_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
        else:
            since = (now - timedelta(days=settings.GIT_HISTORY_INITIAL_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
        try:
            output = _run_git(repo, ["log", "--all", "--no-merges", "--numstat", f"--since={since}", f"--format={GIT_LOG_FORMAT}"])
        except Exception as exc:
            logger.warning("Lecture de l'historique Git impossible pour %s : %s", repo, exc)
            stats["skipped_repos"] += 1
            continue
        identities = _my_identities(repo)
        commits = parse_git_log(output)
        for c in commits:
            c["repo_path"] = str(repo)
            c["project_id"] = project.get("project_id")
            c["is_me"] = not identities or (c["author_email"] or "").lower() in identities or (c["author_name"] or "").lower() in identities
        stats["new_commits"] += db.insert_git_commits_batch(commits)
        stats["repos"] += 1
    if stats["new_commits"]:
        logger.info("Historique Git : %d nouveau(x) commit(s) sur %d dépôt(s).", stats["new_commits"], stats["repos"])
    stats["attributed"] = attribute_commits_to_topics(db, now=now)
    return stats


def attribute_commits_to_topics(db: DBManager, window_min: int = 60, now: Optional[datetime] = None) -> int:
    """
    Rattache chaque commit au pilier et au sous-domaine dominants de la production active dans
    l'heure qui le précède (v0.6.2). Sans activité correspondante (historique antérieur au démon),
    le commit est rangé « A_Trier » ; depuis v0.9.5 (I9), un commit A_Trier récent (REATTRIBUTION_DAYS)
    est réexaminé, son activité pouvant avoir été classée depuis.
    """
    attributed = 0
    retry_since = ((now or datetime.now()) - timedelta(days=REATTRIBUTION_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    for c in db.get_unattributed_commits(retry_since=retry_since):
        macro, sub = db.dominant_production_topic(c["timestamp"], window_min=window_min)
        db.set_commit_topic(c["repo_path"], c["commit_hash"], macro or "A_Trier", sub if macro else None)
        attributed += 1 if macro else 0
    return attributed
