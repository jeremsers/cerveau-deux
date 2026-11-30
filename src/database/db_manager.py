"""
Couche de persistance SQLite pour le système 'Exocortex & Télémétrie Cognitive'.
Configure le moteur SQLite en mode WAL, initialise les 4 tables relationnelles
et fournit des méthodes optimisées d'insertion et d'analyse par lots.
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Set, Tuple, Union

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from pydantic import BaseModel, Field

from src.config import (
    GENERIC_SUB_TOPICS,
    SUB_TOPIC_FALLBACK,
    canonical_sub_topic,
    entity_key,
    match_sub_topic,
    normalize_entity,
    normalize_to_macro_topic,
    settings,
)


# ==============================================================================
# MODÈLES PYDANTIC V2 POUR LES ENREGISTREMENTS SQLITE
# ==============================================================================

class RawActivityRecord(BaseModel):
    """Représente une tranche d'activité brute capturée sur l'OS Win32."""
    id: Optional[int] = None
    timestamp_start: datetime
    timestamp_end: datetime
    duration_sec: int
    executable: str
    window_title: str
    url_or_path: Optional[str] = None
    ocr_snippet: Optional[str] = None
    screenshot_path: Optional[str] = None
    active_input: bool = True
    input_intensity: float = 0.0
    semantic_topic: Optional[str] = None
    cognitive_mode: Optional[str] = None
    processed: bool = False


class DailyMetricRecord(BaseModel):
    """Représente le bilan cognitif et d'attention agrégé d'une journée."""
    date: date
    total_screen_sec: int
    active_production_sec: int
    passive_exploration_sec: int
    max_hyperfocus_sec: int
    max_hyperfocus_topic: Optional[str] = None
    context_switches_per_hour: float
    read_vs_write_ratio: float
    top_topics_json: str  # Dict serialisé en JSON : {"topic": secondes}
    # Vrai si les valeurs sont des estimations (cold start Takeout : ratios fixes), et non des
    # mesures de télémétrie (v0.5.5, A9)
    is_estimated: bool = False


class ChatSessionRecord(BaseModel):
    """Représente une session de conversation IA (Gemini Takeout ou future)."""
    session_id: str
    timestamp_start: datetime
    timestamp_end: datetime
    turn_count: int
    user_char_count: int
    extracted_topics_json: str = "[]"
    generated_notes_json: str = "[]"
    summary: str = ""
    distillation_status: str = "pending"


class ChatMessageRecord(BaseModel):
    """Représente un message/tour individuel dans une session de chat."""
    id: Optional[int] = None
    session_id: str
    turn_index: int
    timestamp: datetime
    user_prompt: str
    ai_response: str
    user_char_count: int


class HistoricalFootprintRecord(BaseModel):
    """Représente une empreinte de recherche Google ou de visionnage YouTube."""
    id: Optional[int] = None
    source: str  # 'youtube' | 'google_search'
    timestamp: datetime
    title_or_query: str
    url: Optional[str] = None
    channel_or_domain: Optional[str] = None
    cluster_id: Optional[str] = None
    semantic_topic: Optional[str] = None
    linked_gemini_session_id: Optional[str] = None
    # Horodatage tel qu'il était stocké avant la conversion UTC -> heure locale (v0.5.5, A12) :
    # la ligne correspondante est migrée au lieu d'être dupliquée lors d'une réingestion.
    legacy_timestamp: Optional[datetime] = None


class ProjectRecord(BaseModel):
    """Projet suivi dans le Kanban Exocortex (1 Projet = 1 Vue)."""
    project_id: str
    name: str
    prefix: str
    repo_path: Optional[str] = None
    description: str = ""
    created_at: datetime = Field(default_factory=datetime.now)


class KanbanTaskRecord(BaseModel):
    """Tâche ou idée du Kanban exécutif."""
    task_id: str
    project_id: str
    component_tag: str = "general"
    title: str
    summary_pitch: str = ""
    status: str = "radar"  # 'radar', 'needs_spec', 'ready_for_agent', 'in_progress', 'done', 'icebox'
    priority: int = 2      # 1 (Urgent), 2 (Normal), 3 (Secondaire), 4 (Optionnel)
    complexity: str = "M"  # 'S', 'M', 'L', 'XL'
    spec_file_path: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


# ==============================================================================
# GESTIONNAIRE DE BASE DE DONNÉES SQLITE
# ==============================================================================

def social_dedup_key(source: str, message_id: str, timestamp: Any, author: str, content: str, conversation_id: str) -> str:
    """
    Clé de dédoublonnage d'un message social (v0.9.5, I8). Messenger n'a pas d'identifiant : l'export HTML date à la
    minute, l'export JSON à la milliseconde ; la clé retient donc fil, auteur, minute et texte normalisé, pour qu'un
    même fil importé dans les deux formats ne soit pas dédoublé. Discord garde son identifiant natif.
    """
    import hashlib

    if source != "messenger":
        return f"{source}:{message_id}"
    minute = str(timestamp).replace("T", " ")[:16]
    text = re.sub(r"\s+", " ", content or "").strip().lower()
    digest = hashlib.sha1(f"{conversation_id}\x1f{author}\x1f{minute}\x1f{text}".encode("utf-8")).hexdigest()[:24]
    return f"messenger:{digest}"


# Durée forfaitaire d'une session de chat quand aucune mesure n'existe (estimation, A9)
ESTIMATED_MIN_PER_CHAT_SESSION = 10

class DBManager:
    """Gestionnaire de persistance SQLite thread-safe configuré en mode WAL haute performance."""

    def __init__(self, db_path: Optional[Path] = None, read_only: bool = False) -> None:
        self.db_path = db_path or settings.DB_PATH
        self.read_only = read_only
        if not self.read_only:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self.init_db()

    @contextmanager
    def get_ro_connection(self) -> Generator[sqlite3.Connection, None, None]:
        """Fournit une connexion SQLite sécurisée en lecture seule stricte (mode=ro)."""
        uri = f"{self.db_path.resolve().as_uri()}?mode=ro"
        conn = sqlite3.connect(
            uri,
            uri=True,
            timeout=15.0,
            detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES,
        )
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA busy_timeout=5000;")
            yield conn
        finally:
            conn.close()

    @contextmanager
    def get_connection(self) -> Generator[sqlite3.Connection, None, None]:
        """Fournit une connexion SQLite configurée avec WAL, timeouts et row_factory."""
        if self.read_only:
            with self.get_ro_connection() as conn:
                yield conn
            return

        conn = sqlite3.connect(
            str(self.db_path),
            timeout=10.0,
            detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES,
        )
        conn.row_factory = sqlite3.Row
        try:
            # Optimisations PRAGMA
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA busy_timeout=5000;")
            conn.execute("PRAGMA foreign_keys=ON;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self) -> None:
        """Crée l'intégralité des 4 tables et des index si non existants."""
        with self.get_connection() as conn:
            # 1. Table raw_activity
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS raw_activity (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp_start DATETIME NOT NULL,
                    timestamp_end DATETIME NOT NULL,
                    duration_sec INTEGER NOT NULL,
                    executable TEXT NOT NULL,
                    window_title TEXT NOT NULL,
                    url_or_path TEXT,
                    ocr_snippet TEXT,
                    screenshot_path TEXT,
                    active_input BOOLEAN DEFAULT 1,
                    input_intensity REAL DEFAULT 0.0,
                    semantic_topic TEXT,
                    cognitive_mode TEXT,
                    processed BOOLEAN DEFAULT 0
                );
                """
            )
            # Migration automatique si la table existait sans la colonne screenshot_path
            cursor = conn.execute("PRAGMA table_info(raw_activity);")
            columns = [row[1] for row in cursor.fetchall()]
            if "screenshot_path" not in columns:
                conn.execute("ALTER TABLE raw_activity ADD COLUMN screenshot_path TEXT;")

            conn.execute("CREATE INDEX IF NOT EXISTS idx_raw_ts ON raw_activity(timestamp_start);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_raw_topic ON raw_activity(semantic_topic);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_raw_processed ON raw_activity(processed);")

            # 2. Table daily_metrics
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS daily_metrics (
                    date DATE PRIMARY KEY,
                    total_screen_sec INTEGER NOT NULL,
                    active_production_sec INTEGER NOT NULL,
                    passive_exploration_sec INTEGER NOT NULL,
                    max_hyperfocus_sec INTEGER NOT NULL,
                    max_hyperfocus_topic TEXT,
                    context_switches_per_hour REAL NOT NULL,
                    read_vs_write_ratio REAL NOT NULL,
                    top_topics_json TEXT NOT NULL
                );
                """
            )

            # 3. Table chat_sessions
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_sessions (
                    session_id TEXT PRIMARY KEY,
                    timestamp_start DATETIME NOT NULL,
                    timestamp_end DATETIME NOT NULL,
                    turn_count INTEGER NOT NULL,
                    user_char_count INTEGER NOT NULL,
                    extracted_topics_json TEXT NOT NULL,
                    generated_notes_json TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    distillation_status TEXT DEFAULT 'pending'
                );
                """
            )
            # Migration automatique si la table existait sans la colonne distillation_status
            cursor_cs = conn.execute("PRAGMA table_info(chat_sessions);")
            cs_columns = [row[1] for row in cursor_cs.fetchall()]
            if "distillation_status" not in cs_columns:
                conn.execute("ALTER TABLE chat_sessions ADD COLUMN distillation_status TEXT DEFAULT 'pending';")

            conn.execute("CREATE INDEX IF NOT EXISTS idx_chat_date ON chat_sessions(timestamp_start);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_chat_status ON chat_sessions(distillation_status);")

            # 3b. Table chat_messages (Granularité fine des échanges Takeout / LLM)
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    turn_index INTEGER NOT NULL,
                    timestamp DATETIME NOT NULL,
                    user_prompt TEXT NOT NULL,
                    ai_response TEXT NOT NULL,
                    user_char_count INTEGER NOT NULL,
                    UNIQUE(session_id, turn_index)
                );
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_msg_session ON chat_messages(session_id);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_msg_ts ON chat_messages(timestamp);")

            # 4. Table historical_footprints
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS historical_footprints (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    timestamp DATETIME NOT NULL,
                    title_or_query TEXT NOT NULL,
                    url TEXT,
                    channel_or_domain TEXT,
                    cluster_id TEXT,
                    semantic_topic TEXT,
                    linked_gemini_session_id TEXT
                );
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_hist_ts ON historical_footprints(timestamp);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_hist_session ON historical_footprints(linked_gemini_session_id);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_hist_cluster ON historical_footprints(cluster_id);")

            # 5. Tables Kanban & Multi-Projets (v0.2.0 - Module 7)
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS projects (
                    project_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    prefix TEXT NOT NULL,
                    repo_path TEXT,
                    description TEXT NOT NULL,
                    created_at DATETIME NOT NULL
                );
                """
            )

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS kanban_tasks (
                    task_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    component_tag TEXT NOT NULL DEFAULT 'general',
                    title TEXT NOT NULL,
                    summary_pitch TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'radar',
                    priority INTEGER NOT NULL DEFAULT 2,
                    complexity TEXT NOT NULL DEFAULT 'M',
                    spec_file_path TEXT,
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL,
                    FOREIGN KEY(project_id) REFERENCES projects(project_id) ON DELETE CASCADE
                );
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_kanban_proj_status ON kanban_tasks(project_id, status);")

            # Amorçage idempotent du projet exocortex
            conn.execute(
                """
                INSERT OR IGNORE INTO projects (project_id, name, prefix, repo_path, description, created_at)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                (
                    "exocortex",
                    "Exocortex & Télémétrie Cognitive",
                    "EXO",
                    str(_PROJECT_ROOT),
                    "Second cerveau automatisé Obsidian, démon Win32, consolidation nocturne bi-modèle, LanceDB et Dashboard Streamlit.",
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )

            self._apply_migrations(conn)

    def _apply_migrations(self, conn: sqlite3.Connection) -> None:
        """
        Migrations destructives versionnées par PRAGMA user_version (v0.5.1) :
        chacune s'exécute une seule fois par base, jamais à chaque démarrage.
        Le filtrage des micro-sessions n'est plus une migration : il est fait à l'ingestion
        Takeout (seules les sessions qualifiées y sont insérées), ce qui préserve les sessions
        vocales et live qui démarrent à un seul tour.
        """
        version = conn.execute("PRAGMA user_version;").fetchone()[0]

        if version < 1:
            # Déduplication one-shot des empreintes puis contrainte d'unicité (v0.1.3)
            conn.execute(
                """
                DELETE FROM historical_footprints
                WHERE id NOT IN (
                    SELECT MIN(id) FROM historical_footprints
                    GROUP BY source, timestamp, title_or_query
                );
                """
            )
            conn.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_footprint
                ON historical_footprints(source, timestamp, title_or_query);
                """
            )
            conn.execute("PRAGMA user_version = 1;")

        if version < 2:
            # Réparation one-shot des sessions vocales effacées par l'ancien nettoyage au démarrage (A1) :
            # leurs messages sont restés orphelins dans chat_messages.
            conn.execute(
                """
                INSERT INTO chat_sessions (
                    session_id, timestamp_start, timestamp_end, turn_count, user_char_count,
                    extracted_topics_json, generated_notes_json, summary, distillation_status
                )
                SELECT m.session_id, MIN(m.timestamp), MAX(m.timestamp), COUNT(*), SUM(m.user_char_count),
                       '[]', '[]', SUBSTR(MIN(m.user_prompt), 1, 200), 'success'
                FROM chat_messages m
                WHERE m.session_id LIKE 'voice\\_%' ESCAPE '\\'
                  AND m.session_id NOT IN (SELECT session_id FROM chat_sessions)
                GROUP BY m.session_id;
                """
            )
            conn.execute("PRAGMA user_version = 2;")

        if version < 3:
            # Distinction mesures / estimations dans daily_metrics (A9). Les lignes du cold start
            # Takeout (ratio lecture/écriture figé à 0,4, aucun signal OS) sont marquées estimées.
            columns = [row[1] for row in conn.execute("PRAGMA table_info(daily_metrics);").fetchall()]
            if "is_estimated" not in columns:
                conn.execute("ALTER TABLE daily_metrics ADD COLUMN is_estimated INTEGER NOT NULL DEFAULT 0;")
            conn.execute(
                """
                UPDATE daily_metrics SET is_estimated = 1
                WHERE read_vs_write_ratio = 0.4
                  AND date NOT IN (SELECT DISTINCT DATE(timestamp_start) FROM raw_activity);
                """
            )
            conn.execute("PRAGMA user_version = 3;")

        if version < 4:
            # Taxonomie fractale à 3 niveaux (v0.6.0) : pilier (semantic_topic), sous-domaine, entités
            for table in ("raw_activity", "chat_sessions", "historical_footprints"):
                columns = [row[1] for row in conn.execute(f"PRAGMA table_info({table});").fetchall()]
                if "sub_topic" not in columns:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN sub_topic TEXT;")
                if "entities_json" not in columns:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN entities_json TEXT;")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_raw_sub_topic ON raw_activity(semantic_topic, sub_topic);")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sub_topics (
                    macro_topic TEXT NOT NULL,
                    sub_topic TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'active',
                    merged_into TEXT,
                    created_at DATETIME NOT NULL,
                    last_seen DATETIME NOT NULL,
                    PRIMARY KEY (macro_topic, sub_topic)
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS entities (
                    entity_key TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    aliases_json TEXT NOT NULL DEFAULT '[]',
                    macro_topic TEXT,
                    sub_topic TEXT,
                    mention_count INTEGER NOT NULL DEFAULT 0,
                    first_seen DATETIME NOT NULL,
                    last_seen DATETIME NOT NULL
                );
                """
            )
            conn.execute("PRAGMA user_version = 4;")

        if version < 5:
            # Consolidation de la taxonomie et sources de production (v0.6.1)
            columns = [row[1] for row in conn.execute("PRAGMA table_info(sub_topics);").fetchall()]
            if "merged_at" not in columns:
                conn.execute("ALTER TABLE sub_topics ADD COLUMN merged_at DATETIME;")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS entity_aliases (alias_key TEXT PRIMARY KEY, entity_key TEXT NOT NULL);"
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS git_commits (
                    repo_path TEXT NOT NULL,
                    commit_hash TEXT NOT NULL,
                    project_id TEXT,
                    timestamp DATETIME NOT NULL,
                    author_name TEXT,
                    author_email TEXT,
                    is_me INTEGER NOT NULL DEFAULT 1,
                    subject TEXT,
                    files_changed INTEGER NOT NULL DEFAULT 0,
                    insertions INTEGER NOT NULL DEFAULT 0,
                    deletions INTEGER NOT NULL DEFAULT 0,
                    semantic_topic TEXT,
                    sub_topic TEXT,
                    PRIMARY KEY (repo_path, commit_hash)
                );
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_git_commits_ts ON git_commits(timestamp);")
            conn.execute("PRAGMA user_version = 5;")

        if version < 6:
            # Extension « omnisciente » (v0.7.0) : engagement réel par page et surlignages
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS web_engagement (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    page_session_id TEXT NOT NULL UNIQUE,
                    url TEXT NOT NULL,
                    domain TEXT,
                    title TEXT,
                    started_at DATETIME NOT NULL,
                    last_seen DATETIME NOT NULL,
                    active_sec INTEGER NOT NULL DEFAULT 0,
                    max_scroll_pct REAL NOT NULL DEFAULT 0,
                    scroll_speed_px_s REAL NOT NULL DEFAULT 0,
                    raw_activity_id INTEGER
                );
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_web_engagement_started ON web_engagement(started_at);")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS web_highlights (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME NOT NULL,
                    url TEXT NOT NULL,
                    domain TEXT,
                    title TEXT,
                    text TEXT NOT NULL,
                    context TEXT,
                    trigger TEXT NOT NULL DEFAULT 'hold',
                    text_hash TEXT NOT NULL,
                    page_session_id TEXT,
                    raw_activity_id INTEGER,
                    UNIQUE (url, text_hash)
                );
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_web_highlights_ts ON web_highlights(timestamp);")
            conn.execute("PRAGMA user_version = 6;")

        if version < 7:
            # Lecteur DOM local (v0.7.1) : contenu principal des pages réellement lues, à digérer la nuit
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS web_pages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url_hash TEXT NOT NULL UNIQUE,
                    url TEXT NOT NULL,
                    domain TEXT,
                    title TEXT,
                    byline TEXT,
                    site_name TEXT,
                    excerpt TEXT,
                    text TEXT,
                    char_count INTEGER NOT NULL DEFAULT 0,
                    first_seen DATETIME NOT NULL,
                    last_seen DATETIME NOT NULL,
                    visits INTEGER NOT NULL DEFAULT 1,
                    status TEXT NOT NULL DEFAULT 'pending',
                    semantic_topic TEXT,
                    sub_topic TEXT,
                    entities_json TEXT,
                    summary TEXT,
                    note_slug TEXT,
                    digested_at DATETIME,
                    text_purged_at DATETIME
                );
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_web_pages_status ON web_pages(status, first_seen);")
            conn.execute("PRAGMA user_version = 7;")

        if version < 8:
            # YouTube « Deep Watch » (v0.7.2) : visionnages réels et transcriptions des vidéos regardées
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS video_watch_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    watch_session_id TEXT NOT NULL UNIQUE,
                    video_id TEXT NOT NULL,
                    url TEXT NOT NULL,
                    title TEXT,
                    channel TEXT,
                    started_at DATETIME NOT NULL,
                    last_seen DATETIME NOT NULL,
                    duration_sec REAL NOT NULL DEFAULT 0,
                    watched_sec REAL NOT NULL DEFAULT 0,
                    watched_pct REAL NOT NULL DEFAULT 0,
                    max_continuous_sec REAL NOT NULL DEFAULT 0,
                    playback_rate REAL NOT NULL DEFAULT 1,
                    pauses INTEGER NOT NULL DEFAULT 0,
                    seeks INTEGER NOT NULL DEFAULT 0,
                    footprint_id INTEGER
                );
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_video_watch_video ON video_watch_sessions(video_id, started_at);")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS youtube_videos (
                    video_id TEXT PRIMARY KEY,
                    url TEXT NOT NULL,
                    title TEXT,
                    channel TEXT,
                    transcript TEXT,
                    transcript_language TEXT,
                    transcript_source TEXT,
                    transcript_received_at DATETIME,
                    status TEXT NOT NULL DEFAULT 'pending',
                    semantic_topic TEXT,
                    sub_topic TEXT,
                    entities_json TEXT,
                    summary TEXT,
                    note_slug TEXT,
                    digested_at DATETIME,
                    text_purged_at DATETIME
                );
                """
            )
            conn.execute("PRAGMA user_version = 8;")

        if version < 9:
            # Logs sociaux bruts (v0.8.0) : Discord (paquet officiel) et Messenger (export Facebook)
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS social_raw_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    message_id TEXT NOT NULL UNIQUE,
                    timestamp DATETIME NOT NULL,
                    author TEXT NOT NULL,
                    is_me INTEGER NOT NULL DEFAULT 0,
                    content TEXT NOT NULL,
                    char_count INTEGER NOT NULL DEFAULT 0,
                    conversation_id TEXT NOT NULL,
                    conversation_name TEXT,
                    conversation_type TEXT NOT NULL,
                    imported_at DATETIME NOT NULL
                );
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_social_ts ON social_raw_messages(timestamp);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_social_conv ON social_raw_messages(source, conversation_id, timestamp);")
            conn.execute("PRAGMA user_version = 9;")

        if version < 10:
            # Statistiques sociales agrégées (v0.8.1), recalculées par incrément
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS social_hourly_stats (
                    day TEXT NOT NULL,
                    hour INTEGER NOT NULL,
                    source TEXT NOT NULL,
                    sent INTEGER NOT NULL DEFAULT 0,
                    received INTEGER NOT NULL DEFAULT 0,
                    chars_sent INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (day, hour, source)
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS social_conversation_stats (
                    source TEXT NOT NULL,
                    conversation_id TEXT NOT NULL,
                    conversation_name TEXT,
                    conversation_type TEXT,
                    messages_mine INTEGER NOT NULL DEFAULT 0,
                    messages_theirs INTEGER NOT NULL DEFAULT 0,
                    chars_mine INTEGER NOT NULL DEFAULT 0,
                    chars_theirs INTEGER NOT NULL DEFAULT 0,
                    initiations_mine INTEGER NOT NULL DEFAULT 0,
                    initiations_theirs INTEGER NOT NULL DEFAULT 0,
                    avg_reply_min_mine REAL,
                    avg_reply_min_theirs REAL,
                    first_ts DATETIME,
                    last_ts DATETIME,
                    active_days INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (source, conversation_id)
                );
                """
            )
            conn.execute("PRAGMA user_version = 10;")

        if version < 11:
            # Passe 2 des logs sociaux (v0.8.2) : unités de pensée filtrées et croyances datées
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS social_units (
                    unit_id TEXT PRIMARY KEY,
                    source TEXT NOT NULL,
                    conversation_id TEXT NOT NULL,
                    conversation_name TEXT,
                    start_ts DATETIME NOT NULL,
                    end_ts DATETIME NOT NULL,
                    message_count INTEGER NOT NULL DEFAULT 1,
                    content TEXT NOT NULL,
                    char_count INTEGER NOT NULL DEFAULT 0,
                    semantic_topic TEXT,
                    sub_topic TEXT,
                    entities_json TEXT,
                    tagged INTEGER NOT NULL DEFAULT 0,
                    beliefs_scanned INTEGER NOT NULL DEFAULT 0
                );
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_social_units_conv ON social_units(source, conversation_id);")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS beliefs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    statement TEXT NOT NULL,
                    stance TEXT NOT NULL DEFAULT 'pour',
                    semantic_topic TEXT,
                    sub_topic TEXT,
                    first_seen DATETIME NOT NULL,
                    last_seen DATETIME NOT NULL,
                    evidence_json TEXT NOT NULL DEFAULT '[]',
                    status TEXT NOT NULL DEFAULT 'active',
                    revised_by INTEGER
                );
                """
            )
            conn.execute("PRAGMA user_version = 11;")

        if version < 12:
            # Incubateur d'idées (v0.9.0)
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS ideas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    pitch TEXT NOT NULL DEFAULT '',
                    semantic_topic TEXT,
                    sub_topic TEXT,
                    entities_json TEXT,
                    status TEXT NOT NULL DEFAULT 'inbox',
                    mentions INTEGER NOT NULL DEFAULT 1,
                    first_seen DATETIME NOT NULL,
                    last_seen DATETIME NOT NULL,
                    sources_json TEXT NOT NULL DEFAULT '[]',
                    embedding_json TEXT,
                    promoted_task_id TEXT,
                    updated_at DATETIME NOT NULL
                );
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_ideas_status ON ideas(status, last_seen);")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS idea_scan_cursor (
                    kind TEXT NOT NULL,
                    ref TEXT NOT NULL,
                    cursor TEXT,
                    scanned_at DATETIME NOT NULL,
                    PRIMARY KEY (kind, ref)
                );
                """
            )
            conn.execute("PRAGMA user_version = 12;")

        if version < 13:
            # Résumés visuels factices « [Capture screen_….webp] » écrits quand Ollama était injoignable (v0.9.3, I5)
            placeholder = re.compile(r"\s*(?:\|\s*\[Visuel\]\s*)?\[Capture [^\]]*\]")
            for row_id, snippet in conn.execute(
                "SELECT id, ocr_snippet FROM raw_activity WHERE ocr_snippet LIKE '%[Capture %';"
            ).fetchall():
                cleaned = placeholder.sub("", snippet or "").strip()
                conn.execute("UPDATE raw_activity SET ocr_snippet = ? WHERE id = ?;", (cleaned or None, row_id))
            conn.execute("PRAGMA user_version = 13;")

        if version < 14:
            # v0.9.5 : tentatives de classement (une unité ou un élément oublié par le modèle n'occupe plus la tête de
            # file indéfiniment, I4/I7) et clé de dédoublonnage Messenger indépendante du format d'export (I8)
            columns = [row[1] for row in conn.execute("PRAGMA table_info(social_units);").fetchall()]
            if "tag_attempts" not in columns:
                conn.execute("ALTER TABLE social_units ADD COLUMN tag_attempts INTEGER NOT NULL DEFAULT 0;")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS taxonomy_backfill_attempts (
                    kind TEXT NOT NULL, item_key TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (kind, item_key)
                );
                """
            )
            columns = [row[1] for row in conn.execute("PRAGMA table_info(social_raw_messages);").fetchall()]
            if "dedup_key" not in columns:
                conn.execute("ALTER TABLE social_raw_messages ADD COLUMN dedup_key TEXT;")
            rows = conn.execute(
                "SELECT id, source, message_id, timestamp, author, content, conversation_id FROM social_raw_messages ORDER BY id;"
            ).fetchall()
            seen: Set[str] = set()
            for r in rows:
                key = social_dedup_key(r["source"], r["message_id"], r["timestamp"], r["author"], r["content"], r["conversation_id"])
                if key in seen:
                    conn.execute("DELETE FROM social_raw_messages WHERE id = ?;", (r["id"],))
                else:
                    seen.add(key)
                    conn.execute("UPDATE social_raw_messages SET dedup_key = ? WHERE id = ?;", (key, r["id"]))
            conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_social_dedup ON social_raw_messages(dedup_key);")
            conn.execute("PRAGMA user_version = 14;")

        if version < 15:
            # Étape 2 (S1_T02) : tables topologiques et snapshots (source de vérité unique dans packages/memory_topology)
            from packages.memory_topology.sqlite_graph import apply_migration_v15

            apply_migration_v15(conn)

    # ==========================================================================
    # INSERTIONS PAR LOTS (BATCH OPERATIONS)
    # ==========================================================================

    def insert_chat_sessions_batch(self, sessions: List[ChatSessionRecord]) -> int:
        """
        Insère un lot de sessions dans chat_sessions. Une session déjà connue (réingestion Takeout)
        ne voit mettre à jour que ses colonnes temporelles et volumétriques : statut de distillation,
        résumé LLM, topics et notes générées sont préservés (v0.5.1, A3).
        """
        if not sessions:
            return 0
        sql = """
            INSERT INTO chat_sessions (
                session_id, timestamp_start, timestamp_end, turn_count,
                user_char_count, extracted_topics_json, generated_notes_json, summary,
                distillation_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                timestamp_start = excluded.timestamp_start,
                timestamp_end = excluded.timestamp_end,
                turn_count = excluded.turn_count,
                user_char_count = excluded.user_char_count;
        """
        payload = [
            (
                s.session_id,
                s.timestamp_start.strftime("%Y-%m-%d %H:%M:%S"),
                s.timestamp_end.strftime("%Y-%m-%d %H:%M:%S"),
                s.turn_count,
                s.user_char_count,
                s.extracted_topics_json,
                s.generated_notes_json,
                s.summary,
                s.distillation_status,
            )
            for s in sessions
        ]
        with self.get_connection() as conn:
            conn.executemany(sql, payload)
        return len(sessions)

    def update_session_distillation_metadata(
        self,
        session_id: str,
        topics_list: List[str],
        notes_list: List[str],
        summary: Optional[str] = None,
        distillation_status: str = "success",
        sub_topic: Optional[str] = None,
        entities: Optional[List[str]] = None,
    ) -> bool:
        """
        Met à jour les métadonnées de distillation post-LLM d'une session Gemini :
        topics extraits, fiches conceptuelles générées, résumé et statut de distillation,
        et depuis v0.6.0 le sous-domaine et les entités dominants.
        """
        topics_json = json.dumps(topics_list, ensure_ascii=False)
        notes_json = json.dumps(notes_list, ensure_ascii=False)

        with self.get_connection() as conn:
            if sub_topic or entities:
                conn.execute(
                    "UPDATE chat_sessions SET sub_topic = COALESCE(?, sub_topic), entities_json = COALESCE(?, entities_json) WHERE session_id = ?;",
                    (sub_topic, json.dumps(entities, ensure_ascii=False) if entities else None, session_id),
                )
            if summary:
                conn.execute(
                    """
                    UPDATE chat_sessions
                    SET extracted_topics_json = ?, generated_notes_json = ?, summary = ?, distillation_status = ?
                    WHERE session_id = ?;
                    """,
                    (topics_json, notes_json, summary, distillation_status, session_id),
                )
            else:
                conn.execute(
                    """
                    UPDATE chat_sessions
                    SET extracted_topics_json = ?, generated_notes_json = ?, distillation_status = ?
                    WHERE session_id = ?;
                    """,
                    (topics_json, notes_json, distillation_status, session_id),
                )
        return True

    def insert_chat_messages_batch(
        self,
        messages: List[Union[ChatMessageRecord, Tuple[str, int, Union[datetime, str], str, str, int], Dict[str, Any]]],
    ) -> int:
        """Insère ou remplace un lot de messages/tours de conversation dans chat_messages."""
        if not messages:
            return 0
        sql = """
            INSERT OR REPLACE INTO chat_messages (
                session_id, turn_index, timestamp, user_prompt, ai_response, user_char_count
            ) VALUES (?, ?, ?, ?, ?, ?);
        """
        payload = []
        for m in messages:
            if isinstance(m, ChatMessageRecord):
                ts = m.timestamp.strftime("%Y-%m-%d %H:%M:%S") if isinstance(m.timestamp, datetime) else str(m.timestamp)
                payload.append((m.session_id, m.turn_index, ts, m.user_prompt, m.ai_response, m.user_char_count))
            elif isinstance(m, tuple):
                ts = m[2].strftime("%Y-%m-%d %H:%M:%S") if isinstance(m[2], datetime) else str(m[2])
                payload.append((m[0], m[1], ts, m[3], m[4], m[5]))
            elif isinstance(m, dict):
                ts_val = m["timestamp"]
                ts = ts_val.strftime("%Y-%m-%d %H:%M:%S") if isinstance(ts_val, datetime) else str(ts_val)
                payload.append((m["session_id"], m["turn_index"], ts, m["user_prompt"], m["ai_response"], m["user_char_count"]))
        with self.get_connection() as conn:
            conn.executemany(sql, payload)
        return len(payload)

    def upsert_live_chat_turn(
        self,
        platform: str,
        session_id: str,
        user_prompt: str,
        ai_response: str,
        timestamp: Optional[datetime] = None,
        turn_index: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Insère ou met à jour de façon idempotente un tour de conversation capturé en direct
        par le récepteur d'extension navigateur (v0.3.5 / EXO-011).

        Déduplication (v0.5.5, A14) :
        - turn_index fourni (rang du tour dans la conversation, envoyé par l'extension 0.5.5+) :
          le tour est identifié par (session_id, turn_index). Deux prompts identiques à des rangs
          différents (deux « continue ») sont deux tours distincts.
        - turn_index absent (extension antérieure) : repli sur la déduplication par texte de prompt.
        Le nombre de tours et de caractères de la session est recalculé depuis chat_messages.
        """
        now_dt = timestamp or datetime.now()
        ts_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")

        clean_prompt = user_prompt.strip()
        clean_response = ai_response.strip()
        u_chars = len(clean_prompt)

        with self.get_connection() as conn:
            sess_row = conn.execute(
                "SELECT session_id FROM chat_sessions WHERE session_id = ?;", (session_id,)
            ).fetchone()
            existing_msgs = conn.execute(
                """
                SELECT turn_index, user_prompt, ai_response, timestamp, user_char_count
                FROM chat_messages WHERE session_id = ? ORDER BY turn_index ASC;
                """,
                (session_id,),
            ).fetchall()

            # 1. Recherche du tour déjà connu : par rang si fourni, sinon par texte de prompt
            if turn_index is not None:
                match = next((r for r in existing_msgs if r[0] == turn_index), None)
            else:
                match = next((r for r in existing_msgs if r[1].strip() == clean_prompt), None)

            if match is not None:
                t_idx, existing_prompt, existing_ai = match[0], match[1], match[2]
                changed_prompt = existing_prompt.strip() != clean_prompt
                changed_ai = bool(clean_response) and existing_ai.strip() != clean_response
                if not (changed_prompt or changed_ai):
                    return {"session_id": session_id, "turn_index": t_idx, "status": "duplicate", "is_new": False}
                conn.execute(
                    """
                    UPDATE chat_messages SET user_prompt = ?, ai_response = ?, user_char_count = ?
                    WHERE session_id = ? AND turn_index = ?;
                    """,
                    (clean_prompt, clean_response or existing_ai, u_chars, session_id, t_idx),
                )
                status, is_new, result_index = "updated", False, t_idx
            else:
                # 2. Nouveau tour : rang fourni, sinon à la suite des tours existants
                result_index = turn_index if turn_index is not None else (
                    max((r[0] for r in existing_msgs), default=-1) + 1
                )
                conn.execute(
                    """
                    INSERT INTO chat_messages (
                        session_id, turn_index, timestamp, user_prompt, ai_response, user_char_count
                    ) VALUES (?, ?, ?, ?, ?, ?);
                    """,
                    (session_id, result_index, ts_str, clean_prompt, clean_response, u_chars),
                )
                status, is_new = "created", True

            # 3. Session parente : créée si absente (y compris messages orphelins d'avant v0.5.1),
            #    compteurs toujours recalculés depuis chat_messages
            if not sess_row:
                first = existing_msgs[0] if existing_msgs else None
                conn.execute(
                    """
                    INSERT INTO chat_sessions (
                        session_id, timestamp_start, timestamp_end, turn_count,
                        user_char_count, extracted_topics_json, generated_notes_json,
                        summary, distillation_status
                    ) VALUES (?, ?, ?, 0, 0, '[]', '[]', ?, 'pending');
                    """,
                    (
                        session_id,
                        str(first[3]) if first else ts_str,
                        ts_str,
                        (first[1].strip() if first else clean_prompt)[:140],
                    ),
                )
            conn.execute(
                """
                UPDATE chat_sessions
                SET timestamp_end = ?,
                    turn_count = (SELECT COUNT(*) FROM chat_messages WHERE session_id = ?),
                    user_char_count = (SELECT COALESCE(SUM(user_char_count), 0) FROM chat_messages WHERE session_id = ?)
                WHERE session_id = ?;
                """,
                (ts_str, session_id, session_id, session_id),
            )

        return {"session_id": session_id, "turn_index": result_index, "status": status, "is_new": is_new}

    def get_completed_session_ids_from_db(self) -> Set[str]:
        """Retourne l'ensemble des session_id déjà traitées avec succès ou bruit consolidé."""
        with self.get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT session_id FROM chat_sessions
                WHERE distillation_status IN ('success', 'misc_noise');
                """
            )
            return {row[0] for row in cursor.fetchall()}

    def insert_historical_footprints_batch(self, footprints: List[HistoricalFootprintRecord]) -> int:
        """Insère un lot d'empreintes Search/YouTube dans historical_footprints avec déduplication native."""
        if not footprints:
            return 0
        sql = """
            INSERT OR IGNORE INTO historical_footprints (
                source, timestamp, title_or_query, url, channel_or_domain,
                cluster_id, semantic_topic, linked_gemini_session_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """
        payload = [
            (
                f.source,
                f.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                f.title_or_query,
                f.url,
                f.channel_or_domain,
                f.cluster_id,
                f.semantic_topic,
                f.linked_gemini_session_id,
            )
            for f in footprints
        ]
        # Lignes stockées avant v0.5.5 avec l'heure UTC brute : migrées vers l'heure locale en
        # conservant id, cluster, topic et rattachement ; un doublon éventuel est supprimé (A12)
        legacy = [
            (
                f.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                f.source,
                f.legacy_timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                f.title_or_query,
            )
            for f in footprints
            if f.legacy_timestamp and f.legacy_timestamp != f.timestamp
        ]
        with self.get_connection() as conn:
            if legacy:
                conn.executemany(
                    "UPDATE OR IGNORE historical_footprints SET timestamp = ? "
                    "WHERE source = ? AND timestamp = ? AND title_or_query = ?;",
                    legacy,
                )
                conn.executemany(
                    "DELETE FROM historical_footprints WHERE source = ? AND timestamp = ? AND title_or_query = ?;",
                    [(src, old_ts, title) for _, src, old_ts, title in legacy],
                )
            conn.executemany(sql, payload)
        return len(footprints)

    def insert_raw_activities_batch(self, activities: List[RawActivityRecord]) -> int:
        """Insère un lot d'activités OS brutes dans raw_activity."""
        if not activities:
            return 0
        sql = """
            INSERT INTO raw_activity (
                timestamp_start, timestamp_end, duration_sec, executable,
                window_title, url_or_path, ocr_snippet, screenshot_path, active_input,
                input_intensity, semantic_topic, cognitive_mode, processed
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        payload = [
            (
                a.timestamp_start.strftime("%Y-%m-%d %H:%M:%S"),
                a.timestamp_end.strftime("%Y-%m-%d %H:%M:%S"),
                a.duration_sec,
                a.executable,
                a.window_title,
                a.url_or_path,
                a.ocr_snippet,
                a.screenshot_path,
                1 if a.active_input else 0,
                a.input_intensity,
                a.semantic_topic,
                a.cognitive_mode,
                1 if a.processed else 0,
            )
            for a in activities
        ]
        with self.get_connection() as conn:
            conn.executemany(sql, payload)
        return len(activities)

    def upsert_daily_metrics(self, metric: DailyMetricRecord) -> None:
        """Insère ou met à jour le bilan quotidien dans daily_metrics."""
        sql = """
            INSERT OR REPLACE INTO daily_metrics (
                date, total_screen_sec, active_production_sec, passive_exploration_sec,
                max_hyperfocus_sec, max_hyperfocus_topic, context_switches_per_hour,
                read_vs_write_ratio, top_topics_json, is_estimated
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        with self.get_connection() as conn:
            conn.execute(
                sql,
                (
                    metric.date.isoformat(),
                    metric.total_screen_sec,
                    metric.active_production_sec,
                    metric.passive_exploration_sec,
                    metric.max_hyperfocus_sec,
                    metric.max_hyperfocus_topic,
                    metric.context_switches_per_hour,
                    metric.read_vs_write_ratio,
                    metric.top_topics_json,
                    1 if metric.is_estimated else 0,
                ),
            )

    # ==========================================================================
    # MÉTHODES DE REQUÊTAGE ET MISES À JOUR
    # ==========================================================================

    def get_chat_sessions(
        self, start_date: Optional[datetime] = None, end_date: Optional[datetime] = None
    ) -> List[Dict[str, Any]]:
        """Récupère les sessions de chat filtrées optionnellement par date."""
        query = "SELECT * FROM chat_sessions"
        params: List[Any] = []
        conditions: List[str] = []

        if start_date:
            conditions.append("timestamp_start >= ?")
            params.append(start_date.strftime("%Y-%m-%d %H:%M:%S"))
        if end_date:
            conditions.append("timestamp_end <= ?")
            params.append(end_date.strftime("%Y-%m-%d %H:%M:%S"))

        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY timestamp_start ASC;"

        with self.get_connection() as conn:
            cursor = conn.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]

    def get_chat_session_by_id(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Récupère une session par son ID unique."""
        with self.get_connection() as conn:
            cursor = conn.execute("SELECT * FROM chat_sessions WHERE session_id = ?;", (session_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_unlinked_footprints(self) -> List[Dict[str, Any]]:
        """Récupère toutes les empreintes non rattachées à une session Gemini."""
        with self.get_connection() as conn:
            cursor = conn.execute(
                "SELECT * FROM historical_footprints WHERE linked_gemini_session_id IS NULL ORDER BY timestamp ASC;"
            )
            return [dict(row) for row in cursor.fetchall()]

    def get_footprints_by_timerange(self, start_time: datetime, end_time: datetime) -> List[Dict[str, Any]]:
        """Récupère les empreintes Search/YouTube comprises dans un intervalle temporel donné."""
        with self.get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT * FROM historical_footprints
                WHERE timestamp >= ? AND timestamp <= ?
                ORDER BY timestamp ASC;
                """,
                (start_time.strftime("%Y-%m-%d %H:%M:%S"), end_time.strftime("%Y-%m-%d %H:%M:%S")),
            )
            return [dict(row) for row in cursor.fetchall()]

    def get_footprints_for_session(self, session_id: str) -> List[Dict[str, Any]]:
        """Récupère toutes les empreintes corrélées à une session Gemini spécifique."""
        with self.get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT * FROM historical_footprints
                WHERE linked_gemini_session_id = ?
                ORDER BY timestamp ASC;
                """,
                (session_id,),
            )
            return [dict(row) for row in cursor.fetchall()]

    def link_footprints_batch(self, links: List[Tuple[int, str]]) -> int:
        """Associe par lots des empreintes à un session_id Gemini (jointure temporelle)."""
        if not links:
            return 0
        sql = "UPDATE historical_footprints SET linked_gemini_session_id = ? WHERE id = ?;"
        payload = [(session_id, footprint_id) for footprint_id, session_id in links]
        with self.get_connection() as conn:
            conn.executemany(sql, payload)
        return len(links)

    def update_footprint_clusters_batch(
        self, clusters: List[Tuple[int, str, Optional[str]]]
    ) -> int:
        """
        Met à jour le cluster_id et le semantic_topic optionnel d'un lot d'empreintes.
        Un topic None ne remplace pas un topic déjà attribué (re-clustering idempotent, v0.5.3).
        """
        if not clusters:
            return 0
        sql = "UPDATE historical_footprints SET cluster_id = ?, semantic_topic = COALESCE(?, semantic_topic) WHERE id = ?;"
        payload = [(cid, topic, fid) for fid, cid, topic in clusters]
        with self.get_connection() as conn:
            conn.executemany(sql, payload)
        return len(clusters)

    def get_dense_clusters(self, min_events: int = 5) -> List[Dict[str, Any]]:
        """Agrège et retourne les clusters d'empreintes contenant au moins min_events éléments."""
        query = """
            SELECT cluster_id, COUNT(*) as event_count,
                   MIN(timestamp) as start_time, MAX(timestamp) as end_time,
                   GROUP_CONCAT(title_or_query, ' || ') as concatenated_queries,
                   semantic_topic
            FROM historical_footprints
            WHERE cluster_id IS NOT NULL
            GROUP BY cluster_id
            HAVING event_count >= ?
            ORDER BY start_time ASC;
        """
        with self.get_connection() as conn:
            cursor = conn.execute(query, (min_events,))
            return [dict(row) for row in cursor.fetchall()]

    def get_untopiced_burst_clusters(self, min_events: int = 5) -> List[Dict[str, Any]]:
        """Rafales (cluster_id) d'au moins min_events empreintes dont aucune n'a encore de topic (B11)."""
        with self.get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT cluster_id, COUNT(*) AS event_count,
                       GROUP_CONCAT(title_or_query, ' || ') AS queries
                FROM historical_footprints
                WHERE cluster_id IS NOT NULL AND cluster_id != ''
                GROUP BY cluster_id
                HAVING COUNT(*) >= ? AND COUNT(semantic_topic) = 0
                ORDER BY cluster_id ASC;
                """,
                (min_events,),
            )
            return [dict(row) for row in cursor.fetchall()]

    def set_cluster_topic(
        self,
        cluster_id: str,
        topic: str,
        sub_topic: Optional[str] = None,
        entities: Optional[List[str]] = None,
    ) -> int:
        """Attribue un semantic_topic (et depuis v0.6.0 sous-domaine/entités) à toutes les empreintes d'une rafale."""
        with self.get_connection() as conn:
            cur = conn.execute(
                "UPDATE historical_footprints SET semantic_topic = ?, sub_topic = ?, entities_json = ? WHERE cluster_id = ?;",
                (topic, sub_topic, json.dumps(entities, ensure_ascii=False) if entities else None, cluster_id),
            )
            return cur.rowcount

    def get_unprocessed_raw_activities(
        self, limit: int = 1000, exclude_pending_screenshots: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Récupère les entrées brutes de télémétrie non encore traitées par le LLM.
        exclude_pending_screenshots=True écarte celles dont la capture n'a pas encore été
        analysée, pour ne jamais les marquer traitées avant la vision (v0.5.1, A4).
        """
        screenshot_clause = (
            "AND (screenshot_path IS NULL OR screenshot_path = '')" if exclude_pending_screenshots else ""
        )
        with self.get_connection() as conn:
            cursor = conn.execute(
                f"""
                SELECT * FROM raw_activity
                WHERE processed = 0 {screenshot_clause}
                ORDER BY timestamp_start ASC
                LIMIT ?;
                """,
                (limit,),
            )
            return [dict(row) for row in cursor.fetchall()]

    def get_referenced_screenshot_paths(self) -> Set[str]:
        """Chemins de captures encore référencés par raw_activity (en attente d'analyse)."""
        with self.get_connection() as conn:
            cursor = conn.execute(
                "SELECT screenshot_path FROM raw_activity WHERE screenshot_path IS NOT NULL AND screenshot_path != '';"
            )
            return {str(row[0]) for row in cursor.fetchall()}

    def mark_raw_activities_processed(self, updates: List[Tuple[Any, ...]]) -> int:
        """
        Met à jour semantic_topic, cognitive_mode et processed=1 pour un lot d'activités.
        Tuples (id, topic, mode) ou, depuis v0.6.0, (id, topic, mode, sub_topic, entities).
        """
        if not updates:
            return 0
        sql = """
            UPDATE raw_activity
            SET semantic_topic = ?, cognitive_mode = ?, sub_topic = ?, entities_json = ?, processed = 1
            WHERE id = ?;
        """
        payload = []
        for upd in updates:
            row_id, topic, mode = upd[0], upd[1], upd[2]
            sub = upd[3] if len(upd) > 3 else None
            ents = upd[4] if len(upd) > 4 else None
            payload.append((topic, mode, sub, json.dumps(ents, ensure_ascii=False) if ents else None, row_id))
        with self.get_connection() as conn:
            conn.executemany(sql, payload)
        return len(updates)

    # ==========================================================================
    # TAXONOMIE FRACTALE : SOUS-DOMAINES & ENTITÉS (v0.6.0)
    # ==========================================================================

    def get_sub_topics(self, macro_topic: Optional[str] = None, active_only: bool = True) -> List[Dict[str, Any]]:
        """Sous-domaines enregistrés, par pilier (macro_topic) si précisé."""
        clauses, params = [], []
        if macro_topic:
            clauses.append("macro_topic = ?")
            params.append(macro_topic)
        if active_only:
            clauses.append("status = 'active'")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.get_connection() as conn:
            rows = conn.execute(f"SELECT * FROM sub_topics {where} ORDER BY macro_topic, sub_topic;", params).fetchall()
            return [dict(r) for r in rows]

    def resolve_sub_topic(self, macro_topic: str, raw_sub_topic: Optional[str], seen_at: Optional[datetime] = None) -> Optional[str]:
        """
        Sous-domaine retenu pour un pilier : rattachement à un existant (mots entiers, Jaccard),
        sinon création tant que le pilier compte moins de SUB_TOPIC_MAX_PER_MACRO sous-domaines,
        sinon le plus proche, à défaut « Divers ». Un sous-domaine fusionné renvoie sa cible.
        """
        if not raw_sub_topic or not macro_topic or macro_topic == "A_Trier":
            return None
        # Proposition générique (« Divers », « Autre »…) : pas de niveau 2 plutôt qu'un fourre-tout
        if (canonical_sub_topic(raw_sub_topic) or "").lower() in GENERIC_SUB_TOPICS:
            return None
        ts = (seen_at or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
        with self.get_connection() as conn:
            merged = conn.execute(
                "SELECT merged_into FROM sub_topics WHERE macro_topic = ? AND sub_topic = ? AND status = 'merged';",
                (macro_topic, canonical_sub_topic(raw_sub_topic)),
            ).fetchone()
            if merged and merged[0]:
                raw_sub_topic = merged[0]
            existing = [r[0] for r in conn.execute(
                "SELECT sub_topic FROM sub_topics WHERE macro_topic = ? AND status = 'active';", (macro_topic,)
            ).fetchall()]
            chosen = match_sub_topic(raw_sub_topic, existing)
            if chosen is None:
                real = [e for e in existing if e != SUB_TOPIC_FALLBACK]
                if len(real) < settings.SUB_TOPIC_MAX_PER_MACRO:
                    chosen = canonical_sub_topic(raw_sub_topic)
                else:
                    chosen = match_sub_topic(raw_sub_topic, existing, min_similarity=0.01) or SUB_TOPIC_FALLBACK
            if not chosen:
                return None
            conn.execute(
                """
                INSERT INTO sub_topics (macro_topic, sub_topic, created_at, last_seen) VALUES (?, ?, ?, ?)
                ON CONFLICT(macro_topic, sub_topic) DO UPDATE SET last_seen = MAX(last_seen, excluded.last_seen),
                    status = CASE WHEN status = 'archived' THEN 'active' ELSE status END;
                """,
                (macro_topic, chosen, ts, ts),
            )
            return chosen

    def register_entities(
        self,
        raw_entities: Optional[List[str]],
        macro_topic: Optional[str] = None,
        sub_topic: Optional[str] = None,
        seen_at: Optional[datetime] = None,
        max_entities: int = 8,
    ) -> List[str]:
        """
        Enregistre les entités (outils, projets, concepts précis) et retourne leurs noms canoniques :
        deux graphies d'une même entité (« LanceDB », « lance-db ») partagent une clé et un nom.
        """
        if not raw_entities:
            return []
        ts = (seen_at or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
        result: List[str] = []
        seen_keys: Set[str] = set()
        with self.get_connection() as conn:
            for raw in raw_entities:
                name = normalize_entity(raw)
                if not name:
                    continue
                key = entity_key(name)
                alias = conn.execute("SELECT entity_key FROM entity_aliases WHERE alias_key = ?;", (key,)).fetchone()
                if alias:
                    key = alias[0]
                # Une seule mention par élément, même si l'entité y figure sous deux graphies
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                row = conn.execute("SELECT name, aliases_json FROM entities WHERE entity_key = ?;", (key,)).fetchone()
                if row:
                    canonical = row[0]
                    aliases = set(json.loads(row[1] or "[]"))
                    if name != canonical:
                        aliases.add(name)
                    conn.execute(
                        """
                        UPDATE entities SET mention_count = mention_count + 1, last_seen = MAX(last_seen, ?),
                            aliases_json = ?, macro_topic = COALESCE(?, macro_topic), sub_topic = COALESCE(?, sub_topic)
                        WHERE entity_key = ?;
                        """,
                        (ts, json.dumps(sorted(aliases), ensure_ascii=False), macro_topic, sub_topic, key),
                    )
                else:
                    canonical = name
                    conn.execute(
                        """
                        INSERT INTO entities (entity_key, name, macro_topic, sub_topic, mention_count, first_seen, last_seen)
                        VALUES (?, ?, ?, ?, 1, ?, ?);
                        """,
                        (key, canonical, macro_topic, sub_topic, ts, ts),
                    )
                if canonical not in result:
                    result.append(canonical)
                if len(result) >= max_entities:
                    break
        return result

    def resolve_taxonomy(
        self,
        macro_topic: str,
        raw_sub_topic: Optional[str],
        raw_entities: Optional[List[str]],
        seen_at: Optional[datetime] = None,
    ) -> Tuple[Optional[str], List[str]]:
        """Niveaux 2 et 3 d'un élément classé : (sous-domaine retenu, entités canoniques)."""
        sub = self.resolve_sub_topic(macro_topic, raw_sub_topic, seen_at)
        return sub, self.register_entities(raw_entities, macro_topic, sub, seen_at)

    def format_sub_topics_for_prompt(self) -> str:
        """Liste compacte des sous-domaines actifs par pilier, injectée dans les prompts de classification."""
        grouped: Dict[str, List[str]] = {}
        for row in self.get_sub_topics():
            # « Divers » n'est jamais proposé au modèle : il le recopierait au lieu de nommer le sujet
            if row["sub_topic"] != SUB_TOPIC_FALLBACK:
                grouped.setdefault(row["macro_topic"], []).append(row["sub_topic"])
        if not grouped:
            return "(aucun sous-domaine encore défini : propose-en un court et réutilisable)"
        return "\n".join(f"- {macro} : {', '.join(subs)}" for macro, subs in sorted(grouped.items()))

    # Tables portant pilier et sous-domaine dans la même ligne (v0.6.1), étendues aux tables 0.7 → 0.9
    # (v0.9.5, I3) : usage, fusion, archivage et remise à zéro de « Divers » les traitent toutes
    _TAXONOMY_TABLES = (
        "raw_activity", "historical_footprints", "git_commits", "social_units", "web_pages", "youtube_videos",
        "ideas", "beliefs",
    )

    def get_sub_topic_usage(self) -> Dict[Tuple[str, str], int]:
        """Nombre d'éléments (toutes tables taxonomisées et sessions) rattachés à chaque (pilier, sous-domaine)."""
        usage: Dict[Tuple[str, str], int] = {}
        with self.get_connection() as conn:
            for table in self._TAXONOMY_TABLES:
                rows = conn.execute(
                    f"SELECT semantic_topic, sub_topic, COUNT(*) FROM {table} "
                    "WHERE sub_topic IS NOT NULL AND semantic_topic IS NOT NULL GROUP BY semantic_topic, sub_topic;"
                ).fetchall()
                for macro, sub, n in rows:
                    usage[(macro, sub)] = usage.get((macro, sub), 0) + n
            # Sessions : le pilier est le premier topic extrait
            rows = conn.execute(
                "SELECT extracted_topics_json, sub_topic, COUNT(*) FROM chat_sessions "
                "WHERE sub_topic IS NOT NULL GROUP BY extracted_topics_json, sub_topic;"
            ).fetchall()
            for topics_json, sub, n in rows:
                try:
                    macro = (json.loads(topics_json or "[]") or [None])[0]
                except ValueError:
                    macro = None
                if macro:
                    usage[(macro, sub)] = usage.get((macro, sub), 0) + n
        return usage

    def merge_sub_topic(self, macro_topic: str, source: str, target: str, merged_at: Optional[datetime] = None) -> int:
        """
        Fusionne (ou renomme, si la cible n'existe pas encore) un sous-domaine dans un autre du même
        pilier : éléments, entités et commits rattachés basculent sur la cible, la source passe au
        statut « merged » et les anciennes fusions vers la source sont redirigées. Retourne le nombre
        d'éléments déplacés.
        """
        if not source or not target or source == target:
            return 0
        ts = (merged_at or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
        moved = 0
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO sub_topics (macro_topic, sub_topic, created_at, last_seen) VALUES (?, ?, ?, ?)
                ON CONFLICT(macro_topic, sub_topic) DO UPDATE SET status = 'active', merged_into = NULL;
                """,
                (macro_topic, target, ts, ts),
            )
            conn.execute(
                "UPDATE sub_topics SET status = 'merged', merged_into = ?, merged_at = ? WHERE macro_topic = ? AND sub_topic = ?;",
                (target, ts, macro_topic, source),
            )
            conn.execute(
                "UPDATE sub_topics SET merged_into = ? WHERE macro_topic = ? AND merged_into = ?;",
                (target, macro_topic, source),
            )
            for table in self._TAXONOMY_TABLES:
                moved += conn.execute(
                    f"UPDATE {table} SET sub_topic = ? WHERE semantic_topic = ? AND sub_topic = ?;",
                    (target, macro_topic, source),
                ).rowcount
            # Sessions : pilier porté par extracted_topics_json
            for sid, topics_json in conn.execute(
                "SELECT session_id, extracted_topics_json FROM chat_sessions WHERE sub_topic = ?;", (source,)
            ).fetchall():
                try:
                    macro = (json.loads(topics_json or "[]") or [None])[0]
                except ValueError:
                    macro = None
                if macro == macro_topic:
                    conn.execute("UPDATE chat_sessions SET sub_topic = ? WHERE session_id = ?;", (target, sid))
                    moved += 1
            conn.execute(
                "UPDATE entities SET sub_topic = ? WHERE macro_topic = ? AND sub_topic = ?;",
                (target, macro_topic, source),
            )
        return moved

    def archive_sub_topic(self, macro_topic: str, sub_topic: str) -> bool:
        """Archive un sous-domaine vide ; il redevient actif s'il est de nouveau proposé."""
        with self.get_connection() as conn:
            return conn.execute(
                "UPDATE sub_topics SET status = 'archived' WHERE macro_topic = ? AND sub_topic = ? AND status = 'active';",
                (macro_topic, sub_topic),
            ).rowcount > 0

    def get_entities(self, min_mentions: int = 1) -> List[Dict[str, Any]]:
        """Registre des entités, les plus citées en premier."""
        with self.get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM entities WHERE mention_count >= ? ORDER BY mention_count DESC, name ASC;", (min_mentions,)
            ).fetchall()
            return [dict(r) for r in rows]

    def merge_entities(self, target_key: str, source_key: str) -> bool:
        """
        Fusionne une entité dans une autre : alias et mentions cumulés, clé source redirigée
        (les mentions futures de la source alimentent la cible).
        """
        if target_key == source_key:
            return False
        with self.get_connection() as conn:
            target = conn.execute("SELECT name, aliases_json, first_seen FROM entities WHERE entity_key = ?;", (target_key,)).fetchone()
            source = conn.execute(
                "SELECT name, aliases_json, mention_count, first_seen, last_seen FROM entities WHERE entity_key = ?;", (source_key,)
            ).fetchone()
            if not target or not source:
                return False
            aliases = set(json.loads(target[1] or "[]")) | set(json.loads(source[1] or "[]")) | {source[0]}
            aliases.discard(target[0])
            conn.execute(
                """
                UPDATE entities SET aliases_json = ?, mention_count = mention_count + ?,
                    first_seen = MIN(first_seen, ?), last_seen = MAX(last_seen, ?)
                WHERE entity_key = ?;
                """,
                (json.dumps(sorted(aliases), ensure_ascii=False), source[2], source[3], source[4], target_key),
            )
            conn.execute("DELETE FROM entities WHERE entity_key = ?;", (source_key,))
            conn.execute("UPDATE entity_aliases SET entity_key = ? WHERE entity_key = ?;", (target_key, source_key))
            conn.execute(
                "INSERT OR REPLACE INTO entity_aliases (alias_key, entity_key) VALUES (?, ?);", (source_key, target_key)
            )
        return True

    def entity_alias_map(self) -> Dict[str, str]:
        """Nom ou alias (clé normalisée) -> nom canonique, pour agréger les mentions écrites avant une fusion."""
        mapping: Dict[str, str] = {}
        with self.get_connection() as conn:
            for key, name, aliases_json in conn.execute("SELECT entity_key, name, aliases_json FROM entities;").fetchall():
                mapping[key] = name
                for alias in json.loads(aliases_json or "[]"):
                    mapping[entity_key(alias)] = name
            for alias_key, target_key in conn.execute(
                "SELECT a.alias_key, e.name FROM entity_aliases a JOIN entities e ON e.entity_key = a.entity_key;"
            ).fetchall():
                mapping[alias_key] = target_key
        return mapping

    # --- Rétro-classification (v0.6.1) ---

    def get_taxonomy_backfill_candidates(self, kind: str, limit: int = 200) -> List[Dict[str, Any]]:
        """
        Éléments déjà classés au niveau 1 mais sans sous-domaine, regroupés pour limiter les appels :
        signatures d'activité (exécutable + titre), sessions distillées, rafales Search/YouTube.
        La reprise est naturelle : un élément traité a un sous-domaine et ne revient plus.
        File équitable (v0.9.5, I7) : les éléments les moins tentés passent d'abord, un élément resté sans
        proposition après BACKFILL_MAX_ATTEMPTS passages n'est plus proposé, et les sessions `A_Trier` sont
        écartées en SQL (elles n'occupent plus la limite).
        """
        attempts = "LEFT JOIN taxonomy_backfill_attempts a ON a.kind = ? AND a.item_key = {key}"
        with self.get_connection() as conn:
            if kind == "activity":
                key = "(r.executable || ' — ' || r.window_title)"
                rows = conn.execute(
                    f"""
                    SELECT {key} AS item_key, r.semantic_topic, r.executable, r.window_title, COUNT(*) AS n
                    FROM raw_activity r {attempts.format(key=key)}
                    WHERE r.processed = 1 AND r.sub_topic IS NULL AND r.semantic_topic IS NOT NULL AND r.semantic_topic != 'A_Trier'
                      AND COALESCE(a.attempts, 0) < ?
                    GROUP BY r.executable, r.window_title, r.semantic_topic
                    ORDER BY COALESCE(MAX(a.attempts), 0), SUM(r.duration_sec) DESC LIMIT ?;
                    """,
                    (kind, self.BACKFILL_MAX_ATTEMPTS, limit),
                ).fetchall()
                return [{**dict(r), "text": f"{r['executable']} : {r['window_title']}"} for r in rows]
            if kind == "session":
                rows = conn.execute(
                    f"""
                    SELECT s.session_id AS item_key, s.extracted_topics_json, s.summary, s.generated_notes_json
                    FROM chat_sessions s {attempts.format(key="s.session_id")}
                    WHERE s.sub_topic IS NULL AND s.distillation_status = 'success'
                      AND s.extracted_topics_json IS NOT NULL AND s.extracted_topics_json NOT IN ('[]', '')
                      AND json_valid(s.extracted_topics_json) AND COALESCE(json_extract(s.extracted_topics_json, '$[0]'), '') != 'A_Trier'
                      AND COALESCE(a.attempts, 0) < ?
                    ORDER BY COALESCE(a.attempts, 0), s.timestamp_start DESC LIMIT ?;
                    """,
                    (kind, self.BACKFILL_MAX_ATTEMPTS, limit),
                ).fetchall()
                result = []
                for r in rows:
                    try:
                        macro = (json.loads(r["extracted_topics_json"]) or [None])[0]
                    except ValueError:
                        macro = None
                    if macro and macro != "A_Trier":
                        # Le résumé n'est que le début du premier prompt : les titres des fiches distillées
                        # disent bien mieux de quoi la session traite
                        try:
                            notes = [n.replace("-", " ") for n in json.loads(r["generated_notes_json"] or "[]")]
                        except ValueError:
                            notes = []
                        text = (r["summary"] or "") + (f" — Fiche : {'; '.join(notes)}" if notes else "")
                        result.append({"item_key": r["item_key"], "semantic_topic": macro, "text": text})
                return result
            if kind == "cluster":
                rows = conn.execute(
                    f"""
                    SELECT f.cluster_id AS item_key, f.semantic_topic, GROUP_CONCAT(f.title_or_query, ' | ') AS text
                    FROM historical_footprints f {attempts.format(key="f.cluster_id")}
                    WHERE f.cluster_id IS NOT NULL AND f.cluster_id != '' AND f.sub_topic IS NULL
                      AND f.semantic_topic IS NOT NULL AND f.semantic_topic != 'A_Trier'
                      AND COALESCE(a.attempts, 0) < ?
                    GROUP BY f.cluster_id, f.semantic_topic
                    ORDER BY COALESCE(MAX(a.attempts), 0), f.cluster_id DESC LIMIT ?;
                    """,
                    (kind, self.BACKFILL_MAX_ATTEMPTS, limit),
                ).fetchall()
                return [{**dict(r), "text": (r["text"] or "")[:600]} for r in rows]
        raise ValueError(f"Type d'élément inconnu : {kind}")

    # Passages sans proposition exploitable au-delà desquels un élément n'est plus soumis au modèle (I7)
    BACKFILL_MAX_ATTEMPTS = 3

    def record_backfill_attempt(self, kind: str, item_key: str) -> None:
        """Compte un passage sans sous-domaine retenu pour un élément de rétro-classification."""
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO taxonomy_backfill_attempts (kind, item_key, attempts) VALUES (?, ?, 1)
                ON CONFLICT(kind, item_key) DO UPDATE SET attempts = attempts + 1;
                """,
                (kind, item_key),
            )

    def reset_fallback_sub_topics(self) -> Dict[str, int]:
        """
        Remet « à classer » (sous-domaine vide) les éléments rangés dans « Divers » et retire ces sous-domaines
        du registre ; la rétro-classification les reprend ensuite. Les entités déjà relevées sont conservées.
        """
        counts: Dict[str, int] = {}
        with self.get_connection() as conn:
            for table in ("chat_sessions", *self._TAXONOMY_TABLES):
                counts[table] = conn.execute(f"UPDATE {table} SET sub_topic = NULL WHERE sub_topic = ?;", (SUB_TOPIC_FALLBACK,)).rowcount
            counts["sub_topics"] = conn.execute("DELETE FROM sub_topics WHERE sub_topic = ?;", (SUB_TOPIC_FALLBACK,)).rowcount
            conn.execute("UPDATE entities SET sub_topic = NULL WHERE sub_topic = ?;", (SUB_TOPIC_FALLBACK,))
        return counts

    def apply_taxonomy_backfill(self, kind: str, item: Dict[str, Any], sub_topic: str, entities: List[str]) -> int:
        """Écrit le sous-domaine et les entités d'un élément de rétro-classification."""
        ents = json.dumps(entities, ensure_ascii=False) if entities else None
        with self.get_connection() as conn:
            if kind == "activity":
                return conn.execute(
                    """
                    UPDATE raw_activity SET sub_topic = ?, entities_json = COALESCE(?, entities_json)
                    WHERE executable = ? AND window_title = ? AND semantic_topic = ? AND sub_topic IS NULL;
                    """,
                    (sub_topic, ents, item["executable"], item["window_title"], item["semantic_topic"]),
                ).rowcount
            if kind == "session":
                return conn.execute(
                    "UPDATE chat_sessions SET sub_topic = ?, entities_json = COALESCE(?, entities_json) WHERE session_id = ?;",
                    (sub_topic, ents, item["item_key"]),
                ).rowcount
            if kind == "cluster":
                return conn.execute(
                    "UPDATE historical_footprints SET sub_topic = ?, entities_json = COALESCE(?, entities_json) WHERE cluster_id = ?;",
                    (sub_topic, ents, item["item_key"]),
                ).rowcount
        raise ValueError(f"Type d'élément inconnu : {kind}")

    # --- Commits Git : sources de production (v0.6.1) ---

    def insert_git_commits_batch(self, commits: List[Dict[str, Any]]) -> int:
        """Insère des commits (dédoublonnés par dépôt + hash) ; retourne le nombre de nouveaux commits."""
        if not commits:
            return 0
        sql = """
            INSERT OR IGNORE INTO git_commits (
                repo_path, commit_hash, project_id, timestamp, author_name, author_email, is_me,
                subject, files_changed, insertions, deletions
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        payload = [
            (
                c["repo_path"], c["commit_hash"], c.get("project_id"), c["timestamp"], c.get("author_name"),
                c.get("author_email"), 1 if c.get("is_me", True) else 0, c.get("subject"),
                c.get("files_changed", 0), c.get("insertions", 0), c.get("deletions", 0),
            )
            for c in commits
        ]
        with self.get_connection() as conn:
            before = conn.total_changes
            conn.executemany(sql, payload)
            return conn.total_changes - before

    def get_last_commit_timestamp(self, repo_path: str) -> Optional[str]:
        with self.get_connection() as conn:
            row = conn.execute("SELECT MAX(timestamp) FROM git_commits WHERE repo_path = ?;", (repo_path,)).fetchone()
            return row[0] if row else None

    def get_git_commits(self, start: Optional[str] = None, end: Optional[str] = None, only_mine: bool = True) -> List[Dict[str, Any]]:
        clauses, params = [], []
        if start:
            clauses.append("timestamp >= ?")
            params.append(start)
        if end:
            clauses.append("timestamp < ?")
            params.append(end)
        if only_mine:
            clauses.append("is_me = 1")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.get_connection() as conn:
            return [dict(r) for r in conn.execute(f"SELECT * FROM git_commits {where} ORDER BY timestamp ASC;", params).fetchall()]

    def get_unprocessed_activities_with_screenshots(self, limit: int = 100) -> List[Dict[str, Any]]:
        """Récupère les activités non traitées possédant une capture d'écran sauvegardée."""
        with self.get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT * FROM raw_activity
                WHERE processed = 0 AND screenshot_path IS NOT NULL AND screenshot_path != ''
                ORDER BY timestamp_start ASC
                LIMIT ?;
                """,
                (limit,),
            )
            return [dict(row) for row in cursor.fetchall()]

    def update_activity_visual_summary(self, activity_id: int, visual_summary: str) -> None:
        """Met à jour l'ocr_snippet avec le résumé visuel et efface le screenshot_path."""
        if not visual_summary:
            with self.get_connection() as conn:
                conn.execute("UPDATE raw_activity SET screenshot_path = NULL WHERE id = ?;", (activity_id,))
            return
        sql = """
            UPDATE raw_activity
            SET ocr_snippet = CASE 
                WHEN ocr_snippet IS NULL OR ocr_snippet = '' THEN ?
                ELSE ocr_snippet || ' | [Visuel] ' || ?
            END,
            screenshot_path = NULL
            WHERE id = ?;
        """
        with self.get_connection() as conn:
            conn.execute(sql, (visual_summary, visual_summary, activity_id))

    def get_distinct_activity_dates(self, processed_only: bool = True) -> List[date]:
        """Retourne la liste des dates uniques présentes dans raw_activity."""
        where_clause = "WHERE processed = 1" if processed_only else ""
        query = f"""
            SELECT DISTINCT DATE(timestamp_start) as act_date
            FROM raw_activity
            {where_clause}
            ORDER BY act_date ASC;
        """
        with self.get_connection() as conn:
            cursor = conn.execute(query)
            dates = []
            for row in cursor.fetchall():
                val = row["act_date"]
                if val:
                    dates.append(datetime.strptime(val, "%Y-%m-%d").date())
            return dates

    def get_activities_for_date(self, target_date: date) -> List[Dict[str, Any]]:
        """Récupère toutes les activités ordonnées pour une journée donnée."""
        start_str = target_date.strftime("%Y-%m-%d 00:00:00")
        end_str = target_date.strftime("%Y-%m-%d 23:59:59")
        query = """
            SELECT * FROM raw_activity
            WHERE timestamp_start >= ? AND timestamp_start <= ?
            ORDER BY timestamp_start ASC;
        """
        with self.get_connection() as conn:
            cursor = conn.execute(query, (start_str, end_str))
            return [dict(row) for row in cursor.fetchall()]

    def get_database_stats(self) -> Dict[str, int]:
        """Retourne un dictionnaire récapitulatif du nombre d'enregistrements par table."""
        with self.get_connection() as conn:
            stats = {}
            for table in [
                "raw_activity",
                "daily_metrics",
                "chat_sessions",
                "historical_footprints",
                "chat_messages",
                "projects",
                "kanban_tasks",
            ]:
                cursor = conn.execute(f"SELECT COUNT(*) FROM {table};")
                stats[table] = cursor.fetchone()[0]
            return stats

    def get_topic_telemetry_stats(self, topic: str) -> Dict[str, Any]:
        """
        Calcule les statistiques cumulées d'investissement et d'antériorité pour un semantic_topic :
        - Temps total d'activité OS traqué (minutes / heures)
        - Nombre de sessions de réflexion Gemini associées
        - Nombre d'empreintes de recherche et vidéo associées
        - Date et heure de dernière activité observée
        - Exécutable dominant
        """
        stats: Dict[str, Any] = {
            "topic": topic,
            "total_os_seconds": 0,
            "total_os_hours": 0.0,
            "chat_sessions_count": 0,
            "footprints_count": 0,
            "last_active": None,
            "dominant_app": None,
        }
        with self.get_connection() as conn:
            # 1. raw_activity
            cur = conn.execute(
                """
                SELECT 
                    COALESCE(SUM(duration_sec), 0) AS total_sec,
                    MAX(timestamp_start) AS max_ts
                FROM raw_activity
                WHERE semantic_topic = ?;
                """,
                (topic,),
            )
            row = cur.fetchone()
            if row:
                stats["total_os_seconds"] = int(row["total_sec"])
                stats["total_os_hours"] = round(row["total_sec"] / 3600.0, 1)
                stats["last_active"] = row["max_ts"]

            # Exécutable dominant
            cur = conn.execute(
                """
                SELECT executable, SUM(duration_sec) AS dur
                FROM raw_activity
                WHERE semantic_topic = ?
                GROUP BY executable
                ORDER BY dur DESC
                LIMIT 1;
                """,
                (topic,),
            )
            top_app = cur.fetchone()
            if top_app:
                stats["dominant_app"] = top_app["executable"]

            # 2. chat_sessions
            cur = conn.execute(
                """
                SELECT 
                    COUNT(*) AS count,
                    MAX(timestamp_end) AS max_ts
                FROM chat_sessions
                WHERE extracted_topics_json LIKE ?;
                """,
                (f"%{topic}%",),
            )
            chat_row = cur.fetchone()
            if chat_row:
                stats["chat_sessions_count"] = int(chat_row["count"])
                chat_max = chat_row["max_ts"]
                if chat_max and (not stats["last_active"] or chat_max > stats["last_active"]):
                    stats["last_active"] = chat_max

            # 3. historical_footprints
            cur = conn.execute(
                """
                SELECT 
                    COUNT(*) AS count,
                    MAX(timestamp) AS max_ts
                FROM historical_footprints
                WHERE semantic_topic = ?;
                """,
                (topic,),
            )
            fp_row = cur.fetchone()
            if fp_row:
                stats["footprints_count"] = int(fp_row["count"])
                fp_max = fp_row["max_ts"]
                if fp_max and (not stats["last_active"] or fp_max > stats["last_active"]):
                    stats["last_active"] = fp_max

        return stats

    # ==========================================================================
    # MÉTHODES DU MODULE 7 : KANBAN EXÉCUTIF & MULTI-PROJETS (v0.2.0)
    # ==========================================================================

    def get_projects(self) -> List[Dict[str, Any]]:
        """Retourne tous les projets suivis, ordonnés par date de création croissante."""
        with self.get_connection() as conn:
            cur = conn.execute("SELECT * FROM projects ORDER BY created_at ASC;")
            return [dict(row) for row in cur.fetchall()]

    def get_project_by_id(self, project_id: str) -> Optional[Dict[str, Any]]:
        """Récupère un projet spécifique par son project_id."""
        with self.get_connection() as conn:
            cur = conn.execute("SELECT * FROM projects WHERE project_id = ?;", (project_id,))
            row = cur.fetchone()
            return dict(row) if row else None

    def upsert_project(self, project: ProjectRecord) -> None:
        """
        Insère ou met à jour un projet. ON CONFLICT DO UPDATE (et non INSERT OR REPLACE, qui
        supprime puis réinsère la ligne et déclenche ON DELETE CASCADE sur kanban_tasks) :
        les tâches du projet et sa date de création sont préservées (v0.5.1, A2).
        """
        created_str = (
            project.created_at.strftime("%Y-%m-%d %H:%M:%S")
            if isinstance(project.created_at, datetime)
            else str(project.created_at)
        )
        sql = """
            INSERT INTO projects (project_id, name, prefix, repo_path, description, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(project_id) DO UPDATE SET
                name = excluded.name,
                prefix = excluded.prefix,
                repo_path = excluded.repo_path,
                description = excluded.description;
        """
        with self.get_connection() as conn:
            conn.execute(
                sql,
                (
                    project.project_id,
                    project.name,
                    project.prefix,
                    project.repo_path,
                    project.description,
                    created_str,
                ),
            )

    def create_project(self, project: ProjectRecord) -> None:
        """Crée un projet ; lève ValueError si le slug existe déjà (aucune mise à jour implicite)."""
        if self.get_project_by_id(project.project_id):
            raise ValueError(f"Le projet '{project.project_id}' existe déjà.")
        self.upsert_project(project)

    def generate_next_task_id(self, project_id: str) -> str:
        """
        Génère le prochain identifiant déterministe séquentiel pour un projet (ex: EXO-001, EXO-002).
        Analyse les IDs existants pour ce préfixe et incrémente le numéro maximal.
        """
        proj = self.get_project_by_id(project_id)
        prefix = proj["prefix"].strip().upper() if proj and proj.get("prefix") else project_id.upper()[:4]

        pattern = f"{prefix}-%"
        with self.get_connection() as conn:
            cur = conn.execute(
                "SELECT task_id FROM kanban_tasks WHERE project_id = ? OR task_id LIKE ?;",
                (project_id, pattern),
            )
            rows = cur.fetchall()

        max_num = 0
        for row in rows:
            tid = str(row["task_id"]).strip()
            match = re.match(rf"^{re.escape(prefix)}-(\d+)$", tid)
            if match:
                num = int(match.group(1))
                if num > max_num:
                    max_num = num

        return f"{prefix}-{max_num + 1:03d}"

    def upsert_kanban_task(self, task: KanbanTaskRecord) -> str:
        """Insère ou remplace une tâche Kanban et retourne son task_id."""
        created_str = (
            task.created_at.strftime("%Y-%m-%d %H:%M:%S")
            if isinstance(task.created_at, datetime)
            else str(task.created_at)
        )
        updated_str = (
            task.updated_at.strftime("%Y-%m-%d %H:%M:%S")
            if isinstance(task.updated_at, datetime)
            else str(task.updated_at)
        )
        sql = """
            INSERT OR REPLACE INTO kanban_tasks (
                task_id, project_id, component_tag, title, summary_pitch,
                status, priority, complexity, spec_file_path, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        with self.get_connection() as conn:
            conn.execute(
                sql,
                (
                    task.task_id,
                    task.project_id,
                    task.component_tag,
                    task.title,
                    task.summary_pitch,
                    task.status,
                    task.priority,
                    task.complexity,
                    task.spec_file_path,
                    created_str,
                    updated_str,
                ),
            )
        return task.task_id

    def update_kanban_task_status(
        self, task_id: str, new_status: str, spec_file_path: Optional[str] = None
    ) -> bool:
        """Met à jour le statut d'une tâche, sa date de mise à jour, et optionnellement son chemin de spec."""
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.get_connection() as conn:
            if spec_file_path is not None:
                cur = conn.execute(
                    """
                    UPDATE kanban_tasks
                    SET status = ?, spec_file_path = ?, updated_at = ?
                    WHERE task_id = ?;
                    """,
                    (new_status, spec_file_path, now_str, task_id),
                )
            else:
                cur = conn.execute(
                    """
                    UPDATE kanban_tasks
                    SET status = ?, updated_at = ?
                    WHERE task_id = ?;
                    """,
                    (new_status, now_str, task_id),
                )
            return cur.rowcount > 0

    def update_kanban_task_details(
        self,
        task_id: str,
        title: str,
        component_tag: str,
        summary_pitch: str,
        priority: int,
        complexity: str,
    ) -> bool:
        """Met à jour les métadonnées descriptives d'une tâche."""
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.get_connection() as conn:
            cur = conn.execute(
                """
                UPDATE kanban_tasks
                SET title = ?, component_tag = ?, summary_pitch = ?, priority = ?, complexity = ?, updated_at = ?
                WHERE task_id = ?;
                """,
                (title, component_tag, summary_pitch, priority, complexity, now_str, task_id),
            )
            return cur.rowcount > 0

    def delete_kanban_task(self, task_id: str) -> bool:
        """Supprime définitivement une tâche Kanban."""
        with self.get_connection() as conn:
            cur = conn.execute("DELETE FROM kanban_tasks WHERE task_id = ?;", (task_id,))
            return cur.rowcount > 0

    def get_kanban_tasks(
        self, project_id: Optional[str] = None, statuses: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Récupère les tâches Kanban filtrées par projet et/ou statuts,
        triées par priorité croissante (P1 en premier), puis par updated_at DESC.
        """
        clauses = []
        params: List[Any] = []
        if project_id:
            clauses.append("project_id = ?")
            params.append(project_id)
        if statuses:
            placeholders = ",".join("?" for _ in statuses)
            clauses.append(f"status IN ({placeholders})")
            params.extend(statuses)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT * FROM kanban_tasks
            {where_sql}
            ORDER BY priority ASC, updated_at DESC;
        """
        with self.get_connection() as conn:
            cur = conn.execute(sql, params)
            return [dict(row) for row in cur.fetchall()]

    def get_kanban_task_by_id(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Récupère une tâche Kanban par son task_id."""
        with self.get_connection() as conn:
            cur = conn.execute("SELECT * FROM kanban_tasks WHERE task_id = ?;", (task_id,))
            row = cur.fetchone()
            return dict(row) if row else None

    # ==========================================================================
    # MÉTHODES ANALYTIQUES CONSOLIDÉES POUR LE DASHBOARD (READ-ONLY)
    # ==========================================================================

    def fetch_macro_kpis(self) -> Dict[str, Any]:
        """Charge l'ensemble des KPIs macro consolidés."""
        with self.get_ro_connection() as conn:
            # 1. Total chat sessions & turns
            cur = conn.execute("SELECT COUNT(*), SUM(turn_count), SUM(user_char_count) FROM chat_sessions;")
            chat_count, total_turns, total_chars = cur.fetchone()
            chat_count = chat_count or 0
            total_turns = total_turns or 0
            total_chars = total_chars or 0

            # Heures Gemini : ESTIMATION forfaitaire (10 min par session), signalée comme telle (A9)
            chat_hours = round((chat_count * ESTIMATED_MIN_PER_CHAT_SESSION) / 60.0, 1)

            # 2. Total raw activity
            cur = conn.execute(
                """
                SELECT 
                    COUNT(*),
                    COALESCE(SUM(duration_sec), 0),
                    COALESCE(SUM(CASE WHEN active_input = 1 THEN duration_sec ELSE 0 END), 0),
                    COALESCE(SUM(CASE WHEN active_input = 0 THEN duration_sec ELSE 0 END), 0)
                FROM raw_activity;
                """
            )
            raw_count, total_os_sec, active_prod_sec, passive_exp_sec = cur.fetchone()
            total_os_sec = total_os_sec or 0
            active_prod_sec = active_prod_sec or 0
            passive_exp_sec = passive_exp_sec or 0
            os_hours = round(total_os_sec / 3600.0, 1)

            # 3. Daily metrics stats
            cur = conn.execute(
                """
                SELECT 
                    AVG(context_switches_per_hour),
                    AVG(read_vs_write_ratio)
                FROM daily_metrics;
                """
            )
            row_avg = cur.fetchone()
            avg_switch_rate = round(row_avg[0], 2) if row_avg and row_avg[0] is not None else 0.0
            avg_read_ratio = round(row_avg[1], 2) if row_avg and row_avg[1] is not None else None

            cur = conn.execute(
                """
                SELECT max_hyperfocus_sec, max_hyperfocus_topic
                FROM daily_metrics
                WHERE max_hyperfocus_sec IS NOT NULL
                ORDER BY max_hyperfocus_sec DESC
                LIMIT 1;
                """
            )
            row_hf = cur.fetchone()
            max_hyperfocus_sec = row_hf[0] if row_hf and row_hf[0] else 0
            max_hyperfocus_topic = row_hf[1] if row_hf and row_hf[1] else "N/A"

            # 4. Footprints count
            cur = conn.execute("SELECT COUNT(*) FROM historical_footprints;")
            fp_count = cur.fetchone()[0] or 0

        return {
            "chat_count": chat_count,
            "chat_hours": chat_hours,
            "chat_hours_is_estimated": True,
            "total_turns": total_turns,
            "total_chars": total_chars,
            "raw_count": raw_count,
            "os_hours": os_hours,
            "total_tracked_hours": round(chat_hours + os_hours, 1),
            "active_prod_hours": round(active_prod_sec / 3600.0, 1),
            "passive_exp_hours": round(passive_exp_sec / 3600.0, 1),
            "max_hyperfocus_hours": round(max_hyperfocus_sec / 3600.0, 2),
            "max_hyperfocus_topic": max_hyperfocus_topic,
            "avg_switch_rate": avg_switch_rate,
            "avg_read_ratio": avg_read_ratio,
            "fp_count": fp_count,
        }

    def fetch_all_activity_dates(self) -> List[str]:
        """Charge les dates distinctes disponibles dans raw_activity."""
        with self.get_ro_connection() as conn:
            cur = conn.execute("SELECT DISTINCT DATE(timestamp_start) as dt FROM raw_activity ORDER BY dt DESC;")
            dates = [r["dt"] for r in cur.fetchall() if r["dt"]]
            if not dates:
                dates = [datetime.now().strftime("%Y-%m-%d")]
            return dates

    def fetch_timeline_for_date(self, target_date_str: str) -> List[Dict[str, Any]]:
        """Charge la chronologie brute des fenêtres d'activité pour une date spécifique."""
        with self.get_ro_connection() as conn:
            cur = conn.execute(
                """
                SELECT
                    id, timestamp_start, timestamp_end, duration_sec, executable,
                    window_title, url_or_path, active_input, input_intensity, semantic_topic, cognitive_mode
                FROM raw_activity
                WHERE DATE(timestamp_start) = ?
                ORDER BY timestamp_start ASC;
                """,
                (target_date_str,),
            )
            return [dict(r) for r in cur.fetchall()]

    def fetch_treemap_data(self) -> List[Dict[str, Any]]:
        """Charge les données agrégées pour le Treemap hiérarchique."""
        with self.get_ro_connection() as conn:
            cur = conn.execute(
                """
                SELECT 
                    cognitive_mode, semantic_topic, executable,
                    SUM(duration_sec) as total_sec,
                    COUNT(*) as event_count
                FROM raw_activity
                GROUP BY cognitive_mode, semantic_topic, executable
                ORDER BY total_sec DESC;
                """
            )
            return [dict(r) for r in cur.fetchall()]

    # ==========================================================================
    # INCUBATEUR D'IDÉES (v0.9.0)
    # ==========================================================================

    IDEA_STATUSES = ("inbox", "incubation", "promoted", "archived")

    def get_idea_cursor(self, kind: str, ref: str) -> Optional[str]:
        with self.get_connection() as conn:
            row = conn.execute("SELECT cursor FROM idea_scan_cursor WHERE kind = ? AND ref = ?;", (kind, ref)).fetchone()
            return row[0] if row else None

    def set_idea_cursor(self, kind: str, ref: str, cursor: str) -> None:
        with self.get_connection() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO idea_scan_cursor (kind, ref, cursor, scanned_at) VALUES (?, ?, ?, ?);",
                (kind, ref, cursor, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            )

    def get_idea_chat_candidates(self, since: str, limit: int = 60) -> List[Dict[str, Any]]:
        """
        Sessions de chat IA et mémos vocaux récents ayant des tours non encore lus par l'incubateur :
        vos prompts (ou la transcription) des tours postérieurs au curseur de la session.
        """
        items: List[Dict[str, Any]] = []
        with self.get_connection() as conn:
            sessions = conn.execute(
                "SELECT session_id, timestamp_end FROM chat_sessions WHERE timestamp_end >= ? ORDER BY timestamp_end DESC;",
                (since,),
            ).fetchall()
            for s in sessions:
                kind = "voice" if str(s["session_id"]).startswith("voice_") else "chat"
                cur = conn.execute(
                    "SELECT cursor FROM idea_scan_cursor WHERE kind = ? AND ref = ?;", (kind, s["session_id"])
                ).fetchone()
                after = int(cur[0]) if cur and str(cur[0]).lstrip("-").isdigit() else -1
                turns = conn.execute(
                    "SELECT turn_index, user_prompt FROM chat_messages WHERE session_id = ? AND turn_index > ? ORDER BY turn_index;",
                    (s["session_id"], after),
                ).fetchall()
                text = "\n".join(t["user_prompt"].strip() for t in turns if t["user_prompt"] and t["user_prompt"].strip())
                if turns:
                    items.append({"kind": kind, "ref": s["session_id"], "cursor": str(turns[-1]["turn_index"]),
                                  "date": str(s["timestamp_end"])[:19], "text": text[-1500:]})
                if len(items) >= limit:
                    break
        return items

    def get_idea_social_candidates(self, limit: int = 60) -> List[Dict[str, Any]]:
        """Unités de pensée sociales jamais lues par l'incubateur, les plus récentes d'abord."""
        with self.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT u.unit_id, u.start_ts, u.content FROM social_units u
                LEFT JOIN idea_scan_cursor c ON c.kind = 'social' AND c.ref = u.unit_id
                WHERE c.ref IS NULL ORDER BY u.start_ts DESC LIMIT ?;
                """,
                (limit,),
            ).fetchall()
        return [{"kind": "social", "ref": r["unit_id"], "cursor": "1", "date": str(r["start_ts"])[:19], "text": r["content"][:1500]}
                for r in rows]

    def get_ideas(self, status: Optional[str] = None, with_embeddings: bool = False) -> List[Dict[str, Any]]:
        clause, params = ("WHERE status = ?", [status]) if status else ("", [])
        with self.get_connection() as conn:
            rows = [dict(r) for r in conn.execute(
                f"SELECT * FROM ideas {clause} ORDER BY last_seen DESC, id DESC;", params
            ).fetchall()]
        for r in rows:
            r["sources"] = json.loads(r.pop("sources_json") or "[]")
            r["entities"] = json.loads(r.pop("entities_json") or "[]")
            emb = r.pop("embedding_json")
            if with_embeddings:
                r["embedding"] = json.loads(emb) if emb else None
        return rows

    def get_idea(self, idea_id: int) -> Optional[Dict[str, Any]]:
        return next((i for i in self.get_ideas() if i["id"] == idea_id), None)

    def insert_idea(self, title: str, pitch: str, macro: Optional[str], sub_topic: Optional[str], entities: List[str],
                    source: Dict[str, Any], seen_at: str, embedding: Optional[List[float]] = None) -> int:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.get_connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO ideas (title, pitch, semantic_topic, sub_topic, entities_json, first_seen, last_seen, sources_json,
                    embedding_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (title, pitch, macro, sub_topic, json.dumps(entities, ensure_ascii=False) if entities else None, seen_at, seen_at,
                 json.dumps([source], ensure_ascii=False), json.dumps(embedding) if embedding else None, now),
            )
            return int(cur.lastrowid)

    def add_idea_mention(self, idea_id: int, source: Dict[str, Any], seen_at: str, pitch: Optional[str] = None,
                         incubation_threshold: int = 2) -> bool:
        """
        Nouvelle mention d'une idée existante (source distincte seulement) ; une idée mentionnée au moins
        `incubation_threshold` fois passe de « inbox » à « incubation ». Retourne vrai si la mention est nouvelle.
        """
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.get_connection() as conn:
            row = conn.execute("SELECT sources_json, pitch, mentions, status FROM ideas WHERE id = ?;", (idea_id,)).fetchone()
            if not row:
                return False
            sources = json.loads(row["sources_json"] or "[]")
            if any(s.get("kind") == source.get("kind") and s.get("ref") == source.get("ref") for s in sources):
                return False
            sources = (sources + [source])[-30:]
            mentions = row["mentions"] + 1
            status = "incubation" if row["status"] == "inbox" and mentions >= incubation_threshold else row["status"]
            new_pitch = pitch if pitch and len(pitch) > len(row["pitch"] or "") else row["pitch"]
            conn.execute(
                """
                UPDATE ideas SET sources_json = ?, mentions = ?, status = ?, pitch = ?, first_seen = MIN(first_seen, ?),
                    last_seen = MAX(last_seen, ?), updated_at = ? WHERE id = ?;
                """,
                (json.dumps(sources, ensure_ascii=False), mentions, status, new_pitch, seen_at, seen_at, now, idea_id),
            )
            return True

    def set_idea_status(self, idea_id: int, status: str, promoted_task_id: Optional[str] = None) -> bool:
        if status not in self.IDEA_STATUSES:
            raise ValueError(f"Statut d'idée inconnu : {status}")
        with self.get_connection() as conn:
            return conn.execute(
                "UPDATE ideas SET status = ?, promoted_task_id = COALESCE(?, promoted_task_id), updated_at = ? WHERE id = ?;",
                (status, promoted_task_id, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), idea_id),
            ).rowcount > 0

    # ==========================================================================
    # PASSE 2 SOCIALE : UNITÉS DE PENSÉE & CROYANCES (v0.8.2)
    # ==========================================================================

    def upsert_social_units(self, units: List[Dict[str, Any]]) -> int:
        """
        Enregistre les unités de pensée ; une unité dont le contenu change (salve complétée par un
        import ultérieur) perd ses tags pour être reclassée. Retourne le nombre d'unités nouvelles ou modifiées.
        """
        changed = 0
        with self.get_connection() as conn:
            for u in units:
                row = conn.execute("SELECT content FROM social_units WHERE unit_id = ?;", (u["unit_id"],)).fetchone()
                if row and row[0] == u["content"]:
                    continue
                conn.execute(
                    """
                    INSERT OR REPLACE INTO social_units (unit_id, source, conversation_id, conversation_name, start_ts, end_ts,
                        message_count, content, char_count)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (u["unit_id"], u["source"], u["conversation_id"], u.get("conversation_name"), u["start_ts"], u["end_ts"],
                     u["message_count"], u["content"], len(u["content"])),
                )
                changed += 1
        return changed

    def get_social_units(self, tagged: Optional[bool] = None, beliefs_scanned: Optional[bool] = None,
                         limit: Optional[int] = None) -> List[Dict[str, Any]]:
        clauses, params = [], []
        if tagged is not None:
            clauses.append("tagged = ?")
            params.append(1 if tagged else 0)
        if beliefs_scanned is not None:
            clauses.append("beliefs_scanned = ?")
            params.append(1 if beliefs_scanned else 0)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        lim = f" LIMIT {int(limit)}" if limit else ""
        # Unités à classer : les moins tentées d'abord (une unité toujours oubliée ne bloque pas la file, I4)
        order = "tag_attempts, start_ts" if tagged is False else "start_ts"
        with self.get_connection() as conn:
            return [dict(r) for r in conn.execute(f"SELECT * FROM social_units {where} ORDER BY {order}{lim};", params).fetchall()]

    def record_social_tag_attempt(self, unit_id: str) -> int:
        """Compte une tentative de classement sans réponse du modèle ; retourne le nombre de tentatives."""
        with self.get_connection() as conn:
            conn.execute("UPDATE social_units SET tag_attempts = tag_attempts + 1 WHERE unit_id = ?;", (unit_id,))
            row = conn.execute("SELECT tag_attempts FROM social_units WHERE unit_id = ?;", (unit_id,)).fetchone()
            return int(row[0]) if row else 0

    def set_social_unit_tags(self, unit_id: str, macro: str, sub_topic: Optional[str], entities: List[str]) -> None:
        with self.get_connection() as conn:
            conn.execute(
                "UPDATE social_units SET semantic_topic = ?, sub_topic = ?, entities_json = ?, tagged = 1 WHERE unit_id = ?;",
                (macro, sub_topic, json.dumps(entities, ensure_ascii=False) if entities else None, unit_id),
            )

    def mark_social_units_beliefs_scanned(self, unit_ids: List[str]) -> None:
        with self.get_connection() as conn:
            conn.executemany("UPDATE social_units SET beliefs_scanned = 1 WHERE unit_id = ?;", [(u,) for u in unit_ids])

    def delete_social_units_for_conversation(self, source: str, conversation_id: str) -> int:
        with self.get_connection() as conn:
            return conn.execute(
                "DELETE FROM social_units WHERE source = ? AND conversation_id = ?;", (source, conversation_id)
            ).rowcount

    def get_sub_topics_by_conversation(self, limit_per_conversation: int = 3) -> Dict[str, List[str]]:
        """Sous-domaines les plus fréquents de vos messages, par conversation (« source:identifiant »)."""
        out: Dict[str, List[str]] = {}
        with self.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT source, conversation_id, sub_topic, COUNT(*) AS n FROM social_units
                WHERE sub_topic IS NOT NULL GROUP BY source, conversation_id, sub_topic ORDER BY n DESC;
                """
            ).fetchall()
        for r in rows:
            key = f"{r['source']}:{r['conversation_id']}"
            if len(out.setdefault(key, [])) < limit_per_conversation:
                out[key].append(r["sub_topic"])
        return out

    def get_user_prompt_texts(self, limit: int = 20000) -> List[Dict[str, Any]]:
        """Vos prompts aux IA (chat_messages), les plus récents d'abord, pour le lexique personnel."""
        with self.get_connection() as conn:
            return [dict(r) for r in conn.execute(
                "SELECT timestamp, user_prompt FROM chat_messages WHERE user_prompt IS NOT NULL AND user_prompt != '' "
                "ORDER BY timestamp DESC LIMIT ?;",
                (limit,),
            ).fetchall()]

    def get_beliefs(self, status: Optional[str] = "active") -> List[Dict[str, Any]]:
        clause, params = ("WHERE status = ?", [status]) if status else ("", [])
        with self.get_connection() as conn:
            rows = [dict(r) for r in conn.execute(f"SELECT * FROM beliefs {clause} ORDER BY semantic_topic, first_seen;", params).fetchall()]
        for r in rows:
            r["evidence"] = json.loads(r.pop("evidence_json") or "[]")
        return rows

    def insert_belief(self, statement: str, stance: str, macro: Optional[str], sub_topic: Optional[str], seen_at: str,
                      evidence: Dict[str, Any]) -> int:
        with self.get_connection() as conn:
            cur = conn.execute(
                """
                INSERT INTO beliefs (statement, stance, semantic_topic, sub_topic, first_seen, last_seen, evidence_json)
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (statement, stance, macro, sub_topic, seen_at, seen_at, json.dumps([evidence], ensure_ascii=False)),
            )
            return int(cur.lastrowid)

    def add_belief_evidence(self, belief_id: int, seen_at: str, evidence: Dict[str, Any], max_evidence: int = 20) -> None:
        with self.get_connection() as conn:
            row = conn.execute("SELECT evidence_json FROM beliefs WHERE id = ?;", (belief_id,)).fetchone()
            items = json.loads(row[0] or "[]") if row else []
            if any(e.get("unit_id") == evidence.get("unit_id") for e in items):
                return
            items = (items + [evidence])[-max_evidence:]
            conn.execute(
                """
                UPDATE beliefs SET evidence_json = ?, first_seen = MIN(first_seen, ?), last_seen = MAX(last_seen, ?) WHERE id = ?;
                """,
                (json.dumps(items, ensure_ascii=False), seen_at, seen_at, belief_id),
            )

    def revise_belief(self, old_id: int, new_id: int) -> None:
        with self.get_connection() as conn:
            conn.execute("UPDATE beliefs SET status = 'revised', revised_by = ? WHERE id = ?;", (new_id, old_id))

    def remove_unit_derivatives(self, unit_ids: List[str]) -> Dict[str, int]:
        """
        Retire tout ce qui a été tiré d'unités de pensée supprimées (conversation exclue après coup, v0.9.4, P5) :
        sources des croyances (croyance supprimée si elle n'en a plus ; une croyance qu'elle révisait redevient
        active) et sources sociales des idées (idée supprimée si elle n'en a plus et n'a pas été promue).
        """
        ids = set(unit_ids)
        stats = {"beliefs_deleted": 0, "beliefs_updated": 0, "ideas_deleted": 0, "ideas_updated": 0}
        if not ids:
            return stats
        with self.get_connection() as conn:
            for row in conn.execute("SELECT id, evidence_json FROM beliefs;").fetchall():
                evidence = json.loads(row["evidence_json"] or "[]")
                kept = [e for e in evidence if e.get("unit_id") not in ids]
                if len(kept) == len(evidence):
                    continue
                if kept:
                    conn.execute("UPDATE beliefs SET evidence_json = ? WHERE id = ?;", (json.dumps(kept, ensure_ascii=False), row["id"]))
                    stats["beliefs_updated"] += 1
                else:
                    conn.execute("UPDATE beliefs SET status = 'active', revised_by = NULL WHERE revised_by = ?;", (row["id"],))
                    conn.execute("DELETE FROM beliefs WHERE id = ?;", (row["id"],))
                    stats["beliefs_deleted"] += 1
            for row in conn.execute("SELECT id, sources_json, mentions, status FROM ideas;").fetchall():
                sources = json.loads(row["sources_json"] or "[]")
                kept = [s for s in sources if not (s.get("kind") == "social" and s.get("ref") in ids)]
                if len(kept) == len(sources):
                    continue
                if kept or row["status"] == "promoted":
                    conn.execute(
                        "UPDATE ideas SET sources_json = ?, mentions = ? WHERE id = ?;",
                        (json.dumps(kept, ensure_ascii=False), max(1, row["mentions"] - (len(sources) - len(kept))), row["id"]),
                    )
                    stats["ideas_updated"] += 1
                else:
                    conn.execute("DELETE FROM ideas WHERE id = ?;", (row["id"],))
                    stats["ideas_deleted"] += 1
            conn.executemany("DELETE FROM idea_scan_cursor WHERE kind = 'social' AND ref = ?;", [(u,) for u in ids])
        return stats

    # ==========================================================================
    # STATISTIQUES SOCIALES (v0.8.1)
    # ==========================================================================

    def get_social_changes_since(self, after_id: Optional[int]) -> Tuple[List[str], List[Tuple[str, str]]]:
        """Jours et conversations touchés par les messages insérés après l'identifiant `after_id` (tout si None)."""
        clause, params = ("WHERE id > ?", [after_id]) if after_id else ("", [])
        with self.get_connection() as conn:
            days = [r[0] for r in conn.execute(f"SELECT DISTINCT DATE(timestamp) FROM social_raw_messages {clause};", params).fetchall()]
            convs = [(r[0], r[1]) for r in conn.execute(
                f"SELECT DISTINCT source, conversation_id FROM social_raw_messages {clause};", params
            ).fetchall()]
            return sorted(d for d in days if d), convs

    def get_social_max_id(self) -> Optional[int]:
        with self.get_connection() as conn:
            row = conn.execute("SELECT MAX(id) FROM social_raw_messages;").fetchone()
            return int(row[0]) if row and row[0] else None

    def replace_social_hourly_stats(self, days: List[str]) -> int:
        """Recalcule les agrégats horaires des jours donnés à partir des messages bruts."""
        if not days:
            return 0
        with self.get_connection() as conn:
            for chunk in range(0, len(days), 500):
                part = days[chunk:chunk + 500]
                marks = ",".join("?" * len(part))
                conn.execute(f"DELETE FROM social_hourly_stats WHERE day IN ({marks});", part)
                conn.execute(
                    f"""
                    INSERT INTO social_hourly_stats (day, hour, source, sent, received, chars_sent)
                    SELECT DATE(timestamp), CAST(STRFTIME('%H', timestamp) AS INTEGER), source,
                           SUM(is_me), SUM(1 - is_me), SUM(CASE WHEN is_me = 1 THEN char_count ELSE 0 END)
                    FROM social_raw_messages WHERE DATE(timestamp) IN ({marks})
                    GROUP BY DATE(timestamp), STRFTIME('%H', timestamp), source;
                    """,
                    part,
                )
        return len(days)

    def upsert_social_conversation_stats(self, row: Dict[str, Any]) -> None:
        cols = list(row)
        with self.get_connection() as conn:
            conn.execute(
                f"INSERT OR REPLACE INTO social_conversation_stats ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))});",
                [row[c] for c in cols],
            )

    def get_social_hourly_stats(self, start: Optional[str] = None) -> List[Dict[str, Any]]:
        clause, params = ("WHERE day >= ?", [start[:10]]) if start else ("", [])
        with self.get_connection() as conn:
            return [dict(r) for r in conn.execute(f"SELECT * FROM social_hourly_stats {clause} ORDER BY day, hour;", params).fetchall()]

    def get_social_conversation_stats(self) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            return [dict(r) for r in conn.execute(
                "SELECT * FROM social_conversation_stats ORDER BY messages_mine + messages_theirs DESC;"
            ).fetchall()]

    def get_production_by_hour(self, start: Optional[str] = None) -> List[Dict[str, Any]]:
        """Minutes de production active (raw_activity) par jour et par heure."""
        clause, params = (" AND timestamp_start >= ?", [start]) if start else ("", [])
        with self.get_connection() as conn:
            return [dict(r) for r in conn.execute(
                f"""
                SELECT DATE(timestamp_start) AS day, CAST(STRFTIME('%H', timestamp_start) AS INTEGER) AS hour,
                       SUM(duration_sec) / 60.0 AS minutes
                FROM raw_activity WHERE cognitive_mode = 'production' AND active_input = 1{clause}
                GROUP BY day, hour;
                """,
                params,
            ).fetchall()]

    def get_daily_production_minutes(self, start: Optional[str] = None) -> Dict[str, float]:
        """
        Production active MESURÉE par jour : daily_metrics consolidé par la nuit, sinon somme des activités du
        démon. Les journées estimées du cold start Takeout (forfait 0,7 × temps de chat) ne sont jamais
        comptées comme de la production (v0.9.5, M1).
        """
        out: Dict[str, float] = {}
        for row in self.get_production_by_hour(start):
            out[row["day"]] = out.get(row["day"], 0.0) + float(row["minutes"] or 0)
        clause, params = ("AND date >= ?", [start[:10]]) if start else ("", [])
        with self.get_connection() as conn:
            for d, sec in conn.execute(
                f"SELECT date, active_production_sec FROM daily_metrics WHERE is_estimated = 0 {clause};", params
            ).fetchall():
                out[str(d)[:10]] = float(sec or 0) / 60.0
        return out

    def get_measured_days(self, start: Optional[str] = None) -> Set[str]:
        """Jours où le démon a mesuré du temps d'écran (production nulle comprise), base de la corrélation sociale."""
        clause, params = ("WHERE timestamp_start >= ?", [start]) if start else ("", [])
        with self.get_connection() as conn:
            return {r[0] for r in conn.execute(f"SELECT DISTINCT DATE(timestamp_start) FROM raw_activity {clause};", params) if r[0]}

    # ==========================================================================
    # LOGS SOCIAUX BRUTS (v0.8.0)
    # ==========================================================================

    def insert_social_messages_batch(self, messages: List[Dict[str, Any]]) -> int:
        """
        Insère des messages sociaux, dédoublonnés par message_id et par clé de contenu (v0.9.5, I8 : un fil Messenger
        importé en HTML puis en JSON n'est plus dédoublé) ; retourne le nombre de nouveaux messages.
        """
        if not messages:
            return 0
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        payload = []
        for m in messages:
            ts = m["timestamp"].strftime("%Y-%m-%d %H:%M:%S") if isinstance(m["timestamp"], datetime) else str(m["timestamp"])
            payload.append((
                m["source"], m["message_id"], ts, m["author"], 1 if m["is_me"] else 0, m["content"], len(m["content"]),
                m["conversation_id"], m.get("conversation_name"), m["conversation_type"], now,
                social_dedup_key(m["source"], m["message_id"], ts, m["author"], m["content"], m["conversation_id"]),
            ))
        with self.get_connection() as conn:
            before = conn.total_changes
            conn.executemany(
                """
                INSERT OR IGNORE INTO social_raw_messages (source, message_id, timestamp, author, is_me, content, char_count,
                    conversation_id, conversation_name, conversation_type, imported_at, dedup_key)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                payload,
            )
            return conn.total_changes - before

    def get_social_messages(
        self, source: Optional[str] = None, conversation_id: Optional[str] = None, only_mine: bool = False
    ) -> List[Dict[str, Any]]:
        clauses, params = [], []
        if source:
            clauses.append("source = ?")
            params.append(source)
        if conversation_id:
            clauses.append("conversation_id = ?")
            params.append(conversation_id)
        if only_mine:
            clauses.append("is_me = 1")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.get_connection() as conn:
            return [dict(r) for r in conn.execute(
                f"SELECT * FROM social_raw_messages {where} ORDER BY timestamp, id;", params
            ).fetchall()]

    def delete_social_conversation(self, source: str, conversation_id: str) -> int:
        """
        Retire une conversation (ajoutée après coup à SOCIAL_EXCLUDED_CONVERSATIONS), ses statistiques, ses
        unités et, depuis v0.9.4 (P5), les sources de croyances et d'idées tirées de ces unités.
        """
        unit_ids = [r["unit_id"] for r in self.get_social_units() if r["source"] == source and r["conversation_id"] == conversation_id]
        self.remove_unit_derivatives(unit_ids)
        with self.get_connection() as conn:
            conn.execute(
                "DELETE FROM social_conversation_stats WHERE source = ? AND conversation_id = ?;", (source, conversation_id)
            )
            conn.execute("DELETE FROM social_units WHERE source = ? AND conversation_id = ?;", (source, conversation_id))
            return conn.execute(
                "DELETE FROM social_raw_messages WHERE source = ? AND conversation_id = ?;", (source, conversation_id)
            ).rowcount

    def get_social_conversations(self) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            return [dict(r) for r in conn.execute(
                """
                SELECT source, conversation_id, MAX(conversation_name) AS conversation_name, MAX(conversation_type) AS conversation_type,
                       COUNT(*) AS messages, SUM(is_me) AS mine, MIN(timestamp) AS first_ts, MAX(timestamp) AS last_ts
                FROM social_raw_messages GROUP BY source, conversation_id ORDER BY messages DESC;
                """
            ).fetchall()]

    # ==========================================================================
    # YOUTUBE « DEEP WATCH » (v0.7.2)
    # ==========================================================================

    def upsert_video_watch(self, session: Dict[str, Any], seen_at: Optional[datetime] = None) -> None:
        """Visionnage cumulé d'une vidéo pendant une visite (maxima conservés, comme l'engagement web)."""
        ts = (seen_at or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO video_watch_sessions (watch_session_id, video_id, url, title, channel, started_at, last_seen,
                    duration_sec, watched_sec, watched_pct, max_continuous_sec, playback_rate, pauses, seeks)
                VALUES (:watch_session_id, :video_id, :url, :title, :channel, :ts, :ts, :duration_sec, :watched_sec,
                    :watched_pct, :max_continuous_sec, :playback_rate, :pauses, :seeks)
                ON CONFLICT(watch_session_id) DO UPDATE SET
                    last_seen = excluded.last_seen,
                    title = COALESCE(NULLIF(excluded.title, ''), title),
                    channel = COALESCE(NULLIF(excluded.channel, ''), channel),
                    duration_sec = MAX(duration_sec, excluded.duration_sec),
                    watched_sec = MAX(watched_sec, excluded.watched_sec),
                    watched_pct = MAX(watched_pct, excluded.watched_pct),
                    max_continuous_sec = MAX(max_continuous_sec, excluded.max_continuous_sec),
                    playback_rate = excluded.playback_rate,
                    pauses = MAX(pauses, excluded.pauses),
                    seeks = MAX(seeks, excluded.seeks);
                """,
                {**session, "ts": ts},
            )

    def get_video_watch_stats(self, video_id: str) -> Dict[str, Any]:
        """Visionnage agrégé d'une vidéo, toutes visites confondues."""
        with self.get_connection() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS sessions, COALESCE(SUM(watched_sec), 0) AS watched_sec,
                       COALESCE(MAX(watched_pct), 0) AS watched_pct, COALESCE(MAX(max_continuous_sec), 0) AS max_continuous_sec,
                       MAX(duration_sec) AS duration_sec, MIN(started_at) AS first_watched, MAX(channel) AS channel
                FROM video_watch_sessions WHERE video_id = ?;
                """,
                (video_id,),
            ).fetchone()
        return dict(row)

    def is_deep_watch(self, video_id: str) -> bool:
        """Vidéo vraiment regardée : au moins YOUTUBE_DEEP_WATCH_PCT % ou YOUTUBE_DEEP_WATCH_MIN_SEC continues."""
        stats = self.get_video_watch_stats(video_id)
        return (stats["watched_pct"] or 0) >= settings.YOUTUBE_DEEP_WATCH_PCT or (
            stats["max_continuous_sec"] or 0
        ) >= settings.YOUTUBE_DEEP_WATCH_MIN_SEC

    def upsert_youtube_transcript(
        self, video_id: str, url: str, title: str, channel: str, transcript: str, language: str, source: str,
        received_at: Optional[datetime] = None,
    ) -> str:
        """Enregistre la transcription d'une vidéo ; une vidéo déjà digérée n'est pas redigérée. Retourne le statut."""
        ts = (received_at or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
        with self.get_connection() as conn:
            row = conn.execute("SELECT status, transcript FROM youtube_videos WHERE video_id = ?;", (video_id,)).fetchone()
            # « not_deep » : transcription arrivée avant que le visionnage ne soit qualifié, réévaluée
            if row and row["status"] not in ("pending", "expired", "not_deep"):
                return row["status"]
            if row and row["transcript"] and len(row["transcript"]) >= len(transcript):
                return row["status"]
            conn.execute(
                """
                INSERT INTO youtube_videos (video_id, url, title, channel, transcript, transcript_language, transcript_source,
                    transcript_received_at, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending')
                ON CONFLICT(video_id) DO UPDATE SET transcript = excluded.transcript, transcript_language = excluded.transcript_language,
                    transcript_source = excluded.transcript_source, transcript_received_at = excluded.transcript_received_at,
                    title = COALESCE(NULLIF(excluded.title, ''), title), channel = COALESCE(NULLIF(excluded.channel, ''), channel),
                    status = 'pending', text_purged_at = NULL;
                """,
                (video_id, url, title, channel, transcript, language, source, ts),
            )
        return "pending"

    def get_deep_watched_without_transcript(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Vidéos regardées en profondeur pour lesquelles aucune transcription n'a été reçue (repli optionnel)."""
        with self.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT s.video_id, MAX(s.url) AS url, MAX(s.title) AS title, MAX(s.channel) AS channel
                FROM video_watch_sessions s LEFT JOIN youtube_videos v ON v.video_id = s.video_id
                WHERE v.video_id IS NULL
                GROUP BY s.video_id
                HAVING MAX(s.watched_pct) >= ? OR MAX(s.max_continuous_sec) >= ?
                ORDER BY MIN(s.started_at) LIMIT ?;
                """,
                (settings.YOUTUBE_DEEP_WATCH_PCT, settings.YOUTUBE_DEEP_WATCH_MIN_SEC, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_pending_youtube_videos(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            videos = [dict(r) for r in conn.execute(
                """
                SELECT * FROM youtube_videos WHERE status = 'pending' AND transcript IS NOT NULL
                ORDER BY transcript_received_at LIMIT ?;
                """,
                (limit,),
            ).fetchall()]
        for v in videos:
            v.update({f"watch_{k}": val for k, val in self.get_video_watch_stats(v["video_id"]).items()})
        return videos

    def mark_youtube_video(self, video_id: str, status: str, semantic_topic: Optional[str] = None, sub_topic: Optional[str] = None,
                           entities: Optional[List[str]] = None, summary: Optional[str] = None, note_slug: Optional[str] = None) -> None:
        with self.get_connection() as conn:
            conn.execute(
                """
                UPDATE youtube_videos SET status = ?, semantic_topic = ?, sub_topic = ?, entities_json = ?, summary = ?,
                    note_slug = ?, digested_at = ? WHERE video_id = ?;
                """,
                (status, semantic_topic, sub_topic, json.dumps(entities, ensure_ascii=False) if entities else None, summary,
                 note_slug, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), video_id),
            )

    def get_videos_watched_on(self, day: str) -> List[Dict[str, Any]]:
        """Vidéos dont un visionnage a commencé ce jour-là, avec leur fiche éventuelle."""
        with self.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT s.video_id, MAX(s.url) AS url, MAX(s.title) AS title, MAX(s.channel) AS channel,
                       SUM(s.watched_sec) AS watched_sec, MAX(s.watched_pct) AS watched_pct,
                       MAX(v.status) AS status, MAX(v.note_slug) AS note_slug, MAX(v.summary) AS summary
                FROM video_watch_sessions s LEFT JOIN youtube_videos v ON v.video_id = s.video_id
                WHERE DATE(s.started_at) = ? GROUP BY s.video_id ORDER BY MIN(s.started_at);
                """,
                (day,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_video_watch_dates(self, since: str) -> List[str]:
        with self.get_connection() as conn:
            rows = conn.execute("SELECT DISTINCT DATE(started_at) FROM video_watch_sessions WHERE started_at >= ?;", (since,)).fetchall()
        return sorted(r[0] for r in rows if r[0])

    def link_video_sessions_to_footprints(self, window_hours: int = 12) -> int:
        """
        Relie chaque visionnage à l'empreinte YouTube (Takeout) de même titre à moins de `window_hours` heures.
        Borné (v0.9.6, O1) : seuls les visionnages couverts par l'historique Takeout sont examinés, et une fois
        examinés contre une couverture donnée, ils ne le sont de nouveau qu'après un nouvel import.
        """
        linked = 0
        state_path = settings.SYSTEM_BUFFER_DIR / "video_link_state.json"
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except (FileNotFoundError, ValueError):
            state = {}
        with self.get_connection() as conn:
            max_fp = conn.execute("SELECT MAX(timestamp) FROM historical_footprints WHERE source = 'youtube';").fetchone()[0]
            if not max_fp:
                return 0
            coverage = (datetime.strptime(str(max_fp)[:19], "%Y-%m-%d %H:%M:%S") + timedelta(hours=window_hours)).strftime("%Y-%m-%d %H:%M:%S")
            lower = state.get("examined_until") if state.get("max_fp") == str(max_fp) else None
            for s in conn.execute(
                """
                SELECT id, title, started_at FROM video_watch_sessions
                WHERE footprint_id IS NULL AND title IS NOT NULL AND title != '' AND started_at <= ?
                  AND (? IS NULL OR started_at > ?);
                """,
                (coverage, lower, lower),
            ).fetchall():
                start = datetime.strptime(str(s["started_at"])[:19], "%Y-%m-%d %H:%M:%S")
                low = (start - timedelta(hours=window_hours)).strftime("%Y-%m-%d %H:%M:%S")
                high = (start + timedelta(hours=window_hours)).strftime("%Y-%m-%d %H:%M:%S")
                row = conn.execute(
                    """
                    SELECT id FROM historical_footprints WHERE source = 'youtube' AND LOWER(title_or_query) = LOWER(?)
                      AND timestamp BETWEEN ? AND ? ORDER BY ABS(JULIANDAY(timestamp) - JULIANDAY(?)) LIMIT 1;
                    """,
                    (s["title"], low, high, s["started_at"]),
                ).fetchone()
                if row:
                    conn.execute("UPDATE video_watch_sessions SET footprint_id = ? WHERE id = ?;", (row[0], s["id"]))
                    linked += 1
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps({"max_fp": str(max_fp), "examined_until": coverage}), encoding="utf-8")
        return linked

    def purge_youtube_transcripts(self, older_than: str) -> int:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.get_connection() as conn:
            conn.execute(
                "UPDATE youtube_videos SET status = 'expired' WHERE status = 'pending' AND transcript_received_at < ?;", (older_than,)
            )
            return conn.execute(
                "UPDATE youtube_videos SET transcript = NULL, text_purged_at = ? WHERE transcript IS NOT NULL AND transcript_received_at < ?;",
                (now, older_than),
            ).rowcount

    # ==========================================================================
    # LECTEUR DOM : PAGES LUES (v0.7.1)
    # ==========================================================================

    @staticmethod
    def normalized_url_hash(url: str) -> str:
        """Empreinte d'une URL déjà nettoyée : schéma et hôte en minuscules, sans « / » final ni fragment."""
        import hashlib
        from urllib.parse import urlparse, urlunparse

        p = urlparse(url.strip())
        path = p.path.rstrip("/") or "/"
        canonical = urlunparse((p.scheme.lower(), p.netloc.lower(), path, p.params, p.query, ""))
        return hashlib.sha1(canonical.encode("utf-8")).hexdigest()

    def upsert_web_page(
        self,
        url: str,
        domain: str,
        title: str,
        text: str,
        byline: str = "",
        site_name: str = "",
        excerpt: str = "",
        seen_at: Optional[datetime] = None,
    ) -> str:
        """
        Enregistre le contenu principal d'une page lue. Une page déjà digérée n'est pas redigérée
        (seule la visite est comptée) ; une page en attente garde le texte le plus long reçu.
        Retourne le statut de la page.
        """
        ts = (seen_at or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
        url_hash = self.normalized_url_hash(url)
        with self.get_connection() as conn:
            row = conn.execute("SELECT id, status, char_count FROM web_pages WHERE url_hash = ?;", (url_hash,)).fetchone()
            if row is None:
                conn.execute(
                    """
                    INSERT INTO web_pages (url_hash, url, domain, title, byline, site_name, excerpt, text, char_count,
                                           first_seen, last_seen)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (url_hash, url, domain, title, byline, site_name, excerpt, text, len(text), ts, ts),
                )
                return "pending"
            conn.execute("UPDATE web_pages SET last_seen = ?, visits = visits + 1 WHERE id = ?;", (ts, row["id"]))
            if row["status"] == "pending" and len(text) > (row["char_count"] or 0):
                conn.execute(
                    "UPDATE web_pages SET text = ?, char_count = ?, title = ?, excerpt = ? WHERE id = ?;",
                    (text, len(text), title, excerpt, row["id"]),
                )
            return row["status"]

    def get_pending_web_pages(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Pages en attente de digestion, avec leur engagement cumulé (temps actif, défilement)."""
        with self.get_connection() as conn:
            pages = [dict(r) for r in conn.execute(
                "SELECT * FROM web_pages WHERE status = 'pending' AND text IS NOT NULL ORDER BY first_seen LIMIT ?;",
                (limit,),
            ).fetchall()]
        for page in pages:
            page.update(self.get_page_engagement(page["url"]))
        return pages

    def get_page_engagement(self, url: str) -> Dict[str, Any]:
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT COALESCE(SUM(active_sec), 0), COALESCE(MAX(max_scroll_pct), 0) FROM web_engagement WHERE url = ?;",
                (url,),
            ).fetchone()
        return {"active_sec": int(row[0] or 0), "max_scroll_pct": float(row[1] or 0)}

    def mark_web_page_digested(
        self,
        page_id: int,
        status: str,
        semantic_topic: Optional[str] = None,
        sub_topic: Optional[str] = None,
        entities: Optional[List[str]] = None,
        summary: Optional[str] = None,
        note_slug: Optional[str] = None,
    ) -> None:
        with self.get_connection() as conn:
            conn.execute(
                """
                UPDATE web_pages SET status = ?, semantic_topic = ?, sub_topic = ?, entities_json = ?, summary = ?,
                    note_slug = ?, digested_at = ?
                WHERE id = ?;
                """,
                (status, semantic_topic, sub_topic, json.dumps(entities, ensure_ascii=False) if entities else None,
                 summary, note_slug, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), page_id),
            )

    def get_web_pages_for_date(self, day: str) -> List[Dict[str, Any]]:
        """Pages dont la lecture a commencé ce jour-là (sans leur texte), avec leur engagement."""
        with self.get_connection() as conn:
            pages = [dict(r) for r in conn.execute(
                """
                SELECT id, url, domain, title, status, semantic_topic, sub_topic, summary, note_slug, first_seen
                FROM web_pages WHERE DATE(first_seen) = ? ORDER BY first_seen;
                """,
                (day,),
            ).fetchall()]
        for page in pages:
            page.update(self.get_page_engagement(page["url"]))
        return pages

    def get_web_page_by_url(self, url: str) -> Optional[Dict[str, Any]]:
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT id, url, title, status, note_slug FROM web_pages WHERE url_hash = ?;", (self.normalized_url_hash(url),)
            ).fetchone()
            return dict(row) if row else None

    def get_web_activity_dates(self, since: str) -> List[str]:
        """Dates (AAAA-MM-JJ) ayant des pages lues ou des surlignages depuis `since`."""
        with self.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT DATE(first_seen) FROM web_pages WHERE first_seen >= ?
                UNION SELECT DATE(timestamp) FROM web_highlights WHERE timestamp >= ?;
                """,
                (since, since),
            ).fetchall()
        return sorted(r[0] for r in rows if r[0])

    def purge_web_page_texts(self, older_than: str) -> int:
        """
        Efface le texte brut des pages vues pour la première fois avant `older_than` (rétention
        WEB_CONTENT_RETENTION_DAYS) ; une page jamais digérée passe au statut « expired ».
        """
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.get_connection() as conn:
            conn.execute(
                "UPDATE web_pages SET status = 'expired' WHERE status = 'pending' AND first_seen < ?;", (older_than,)
            )
            return conn.execute(
                "UPDATE web_pages SET text = NULL, text_purged_at = ? WHERE text IS NOT NULL AND first_seen < ?;",
                (now, older_than),
            ).rowcount

    # ==========================================================================
    # EXTENSION NAVIGATEUR : ENGAGEMENT & SURLIGNAGES (v0.7.0)
    # ==========================================================================

    def upsert_web_engagement(
        self,
        page_session_id: str,
        url: str,
        domain: str,
        title: str,
        active_sec: int,
        max_scroll_pct: float,
        scroll_speed_px_s: float,
        seen_at: Optional[datetime] = None,
    ) -> None:
        """
        Engagement cumulé d'une visite de page (une ligne par page_session_id) : l'extension renvoie
        des totaux, seuls les maxima sont retenus pour qu'un envoi rejoué ou désordonné ne régresse pas.
        """
        ts = (seen_at or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO web_engagement (page_session_id, url, domain, title, started_at, last_seen,
                    active_sec, max_scroll_pct, scroll_speed_px_s)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(page_session_id) DO UPDATE SET
                    last_seen = excluded.last_seen,
                    title = COALESCE(NULLIF(excluded.title, ''), title),
                    active_sec = MAX(active_sec, excluded.active_sec),
                    max_scroll_pct = MAX(max_scroll_pct, excluded.max_scroll_pct),
                    scroll_speed_px_s = excluded.scroll_speed_px_s;
                """,
                (page_session_id, url, domain, title, ts, ts, active_sec, max_scroll_pct, scroll_speed_px_s),
            )

    def insert_web_highlight(
        self,
        url: str,
        domain: str,
        title: str,
        text: str,
        context: str,
        trigger: str,
        page_session_id: Optional[str] = None,
        seen_at: Optional[datetime] = None,
    ) -> bool:
        """Enregistre un surlignage ; un même passage sur une même page n'est gardé qu'une fois."""
        import hashlib

        text_hash = hashlib.sha1(re.sub(r"\s+", " ", text).strip().lower().encode("utf-8")).hexdigest()
        ts = (seen_at or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
        with self.get_connection() as conn:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO web_highlights (timestamp, url, domain, title, text, context, trigger, text_hash, page_session_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (ts, url, domain, title, text, context, trigger, text_hash, page_session_id),
            )
            return cur.rowcount > 0

    def get_web_engagement(self, day: Optional[str] = None) -> List[Dict[str, Any]]:
        clause, params = ("WHERE DATE(started_at) = ?", [day]) if day else ("", [])
        with self.get_connection() as conn:
            return [dict(r) for r in conn.execute(
                f"SELECT * FROM web_engagement {clause} ORDER BY started_at;", params
            ).fetchall()]

    def get_web_highlights_for_url(self, url: str) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            return [dict(r) for r in conn.execute(
                "SELECT * FROM web_highlights WHERE url = ? ORDER BY timestamp;", (url,)
            ).fetchall()]

    def get_web_highlights(self, day: Optional[str] = None) -> List[Dict[str, Any]]:
        clause, params = ("WHERE DATE(timestamp) = ?", [day]) if day else ("", [])
        with self.get_connection() as conn:
            return [dict(r) for r in conn.execute(
                f"SELECT * FROM web_highlights {clause} ORDER BY timestamp;", params
            ).fetchall()]

    def link_web_rows_to_activities(self, max_age_days: int = 30) -> int:
        """
        Rattache engagements et surlignages à la fenêtre de navigateur active au même moment
        (raw_activity, exécutable navigateur ; l'URL identique est préférée). Retourne le nombre
        de lignes rattachées. Borné aux `max_age_days` derniers jours (v0.9.6, O1) : une ligne restée
        sans fenêtre (démon arrêté) n'est plus réexaminée chaque nuit indéfiniment.
        """
        from src.utils.privacy import is_browser_executable

        linked = 0
        since = (datetime.now() - timedelta(days=max_age_days)).strftime("%Y-%m-%d %H:%M:%S")
        with self.get_connection() as conn:
            for table, ts_col in (("web_engagement", "started_at"), ("web_highlights", "timestamp")):
                pending = conn.execute(
                    f"SELECT id, {ts_col} AS ts, url FROM {table} WHERE raw_activity_id IS NULL AND {ts_col} >= ?;", (since,)
                ).fetchall()
                for row in pending:
                    candidates = conn.execute(
                        """
                        SELECT id, executable, url_or_path FROM raw_activity
                        WHERE timestamp_start <= ? AND timestamp_end >= ? ORDER BY timestamp_start DESC;
                        """,
                        (row["ts"], row["ts"]),
                    ).fetchall()
                    browsers = [c for c in candidates if is_browser_executable(c["executable"])]
                    if not browsers:
                        continue
                    best = next((c for c in browsers if c["url_or_path"] == row["url"]), browsers[0])
                    conn.execute(f"UPDATE {table} SET raw_activity_id = ? WHERE id = ?;", (best["id"], row["id"]))
                    linked += 1
        return linked

    # ==========================================================================
    # VISUALISATION MULTI-ÉCHELLE (v0.6.2)
    # ==========================================================================

    @staticmethod
    def _since_clause(column: str, start: Optional[str], prefix: str = "AND", end: Optional[str] = None) -> Tuple[str, List[Any]]:
        """Filtre « column >= start » (et « < end » si fourni), préfixé par AND ou WHERE."""
        parts, params = [], []
        if start:
            parts.append(f"{column} >= ?")
            params.append(start)
        if end:
            parts.append(f"{column} < ?")
            params.append(end)
        return (f" {prefix} {' AND '.join(parts)}", params) if parts else ("", [])

    def fetch_hierarchy_rows(self, start: Optional[str] = None) -> List[Dict[str, Any]]:
        """Durées d'activité classées, groupées par pilier, sous-domaine, entités et mode."""
        clause, params = self._since_clause("timestamp_start", start)
        with self.get_ro_connection() as conn:
            rows = conn.execute(
                f"""
                SELECT semantic_topic, sub_topic, entities_json, cognitive_mode, SUM(duration_sec) AS total_sec
                FROM raw_activity WHERE processed = 1{clause}
                GROUP BY semantic_topic, sub_topic, entities_json, cognitive_mode;
                """,
                params,
            ).fetchall()
            return [dict(r) for r in rows]

    @staticmethod
    def _session_macro(topics_json: Optional[str]) -> Optional[str]:
        try:
            return (json.loads(topics_json or "[]") or [None])[0]
        except (TypeError, ValueError):
            return None

    def fetch_crystallization_sources(self, start: Optional[str] = None, end: Optional[str] = None) -> Dict[str, List[Dict[str, Any]]]:
        """Entrées et sorties par (pilier, sous-domaine) : activité, empreintes, sessions, commits (période [start, end[)."""
        act_clause, act_params = self._since_clause("timestamp_start", start, end=end)
        fp_clause, fp_params = self._since_clause("timestamp", start, end=end)
        chat_clause, chat_params = self._since_clause("timestamp_start", start, prefix="WHERE", end=end)
        git_clause, git_params = self._since_clause("timestamp", start, end=end)
        with self.get_ro_connection() as conn:
            activity = conn.execute(
                f"""
                SELECT semantic_topic, sub_topic, cognitive_mode, active_input, SUM(duration_sec) AS total_sec
                FROM raw_activity WHERE processed = 1{act_clause}
                GROUP BY semantic_topic, sub_topic, cognitive_mode, active_input;
                """,
                act_params,
            ).fetchall()
            footprints = conn.execute(
                f"""
                SELECT semantic_topic, sub_topic, COUNT(*) AS n FROM historical_footprints
                WHERE semantic_topic IS NOT NULL{fp_clause} GROUP BY semantic_topic, sub_topic;
                """,
                fp_params,
            ).fetchall()
            sessions = conn.execute(
                f"SELECT extracted_topics_json, sub_topic, turn_count, user_char_count FROM chat_sessions{chat_clause};",
                chat_params,
            ).fetchall()
            commits = conn.execute(
                f"""
                SELECT semantic_topic, sub_topic, COUNT(*) AS n FROM git_commits
                WHERE is_me = 1{git_clause} GROUP BY semantic_topic, sub_topic;
                """,
                git_params,
            ).fetchall()
        chats: Dict[Tuple[Optional[str], Optional[str]], Dict[str, Any]] = {}
        for s in sessions:
            macro = self._session_macro(s["extracted_topics_json"])
            if not macro:
                continue
            agg = chats.setdefault((macro, s["sub_topic"]), {"semantic_topic": macro, "sub_topic": s["sub_topic"], "turns": 0, "chars": 0})
            agg["turns"] += int(s["turn_count"] or 0)
            agg["chars"] += int(s["user_char_count"] or 0)
        return {
            "activity": [dict(r) for r in activity],
            "footprints": [dict(r) for r in footprints],
            "chats": list(chats.values()),
            "commits": [dict(r) for r in commits],
        }

    def fetch_daily_intensity_rows(self, start: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Intensité quotidienne (minutes-équivalent) par pilier, sous-domaine et entités : activité
        écran, empreintes Search/YouTube (2 min chacune), réponses d'IA lues (2 min chacune).
        """
        from src.utils.cognitive_metrics import CHAT_TURN_INPUT_MIN, FOOTPRINT_INPUT_MIN

        act_clause, act_params = self._since_clause("timestamp_start", start)
        fp_clause, fp_params = self._since_clause("timestamp", start)
        chat_clause, chat_params = self._since_clause("timestamp_start", start)
        with self.get_ro_connection() as conn:
            rows = [dict(r) for r in conn.execute(
                f"""
                SELECT DATE(timestamp_start) AS day, semantic_topic, sub_topic, entities_json,
                       SUM(duration_sec) / 60.0 AS minutes
                FROM raw_activity WHERE processed = 1 AND semantic_topic IS NOT NULL{act_clause}
                GROUP BY day, semantic_topic, sub_topic, entities_json;
                """,
                act_params,
            ).fetchall()]
            rows += [dict(r) for r in conn.execute(
                f"""
                SELECT DATE(timestamp) AS day, semantic_topic, sub_topic, entities_json, COUNT(*) * ? AS minutes
                FROM historical_footprints WHERE semantic_topic IS NOT NULL{fp_clause}
                GROUP BY day, semantic_topic, sub_topic, entities_json;
                """,
                [FOOTPRINT_INPUT_MIN, *fp_params],
            ).fetchall()]
            for s in conn.execute(
                f"""
                SELECT DATE(timestamp_start) AS day, extracted_topics_json, sub_topic, entities_json, turn_count
                FROM chat_sessions WHERE sub_topic IS NOT NULL{chat_clause};
                """,
                chat_params,
            ).fetchall():
                macro = self._session_macro(s["extracted_topics_json"])
                if macro:
                    rows.append({
                        "day": s["day"], "semantic_topic": macro, "sub_topic": s["sub_topic"],
                        "entities_json": s["entities_json"], "minutes": float(s["turn_count"] or 0) * CHAT_TURN_INPUT_MIN,
                    })
        return rows

    def get_unattributed_commits(self, limit: int = 2000, retry_since: Optional[str] = None) -> List[Dict[str, Any]]:
        """Commits sans pilier, et (retry_since) commits rangés A_Trier depuis cette date, à réexaminer."""
        clause, params = ("OR (semantic_topic = 'A_Trier' AND timestamp >= ?)", [retry_since]) if retry_since else ("", [])
        with self.get_connection() as conn:
            return [dict(r) for r in conn.execute(
                f"SELECT repo_path, commit_hash, timestamp FROM git_commits WHERE semantic_topic IS NULL {clause} ORDER BY timestamp LIMIT ?;",
                [*params, limit],
            ).fetchall()]

    def dominant_production_topic(self, end_ts: str, window_min: int = 60) -> Tuple[Optional[str], Optional[str]]:
        """(pilier, sous-domaine) dominant de la production active dans les `window_min` minutes avant end_ts."""
        end = datetime.strptime(str(end_ts)[:19], "%Y-%m-%d %H:%M:%S")
        start = (end - timedelta(minutes=window_min)).strftime("%Y-%m-%d %H:%M:%S")
        with self.get_connection() as conn:
            row = conn.execute(
                """
                SELECT semantic_topic, sub_topic, SUM(duration_sec) AS total FROM raw_activity
                WHERE cognitive_mode = 'production' AND semantic_topic IS NOT NULL AND semantic_topic != 'A_Trier'
                  AND timestamp_end >= ? AND timestamp_start <= ?
                GROUP BY semantic_topic, sub_topic ORDER BY total DESC LIMIT 1;
                """,
                (start, end.strftime("%Y-%m-%d %H:%M:%S")),
            ).fetchone()
        return (row[0], row[1]) if row else (None, None)

    def set_commit_topic(self, repo_path: str, commit_hash: str, macro_topic: str, sub_topic: Optional[str]) -> None:
        with self.get_connection() as conn:
            conn.execute(
                "UPDATE git_commits SET semantic_topic = ?, sub_topic = ? WHERE repo_path = ? AND commit_hash = ?;",
                (macro_topic, sub_topic, repo_path, commit_hash),
            )

    def fetch_archaeology_sessions(self) -> List[Dict[str, Any]]:
        """Charge les sessions Gemini pour l'analyse archéologique temporelle."""
        with self.get_ro_connection() as conn:
            cur = conn.execute(
                """
                SELECT timestamp_start, extracted_topics_json, turn_count, user_char_count
                FROM chat_sessions
                ORDER BY timestamp_start ASC;
                """
            )
            records = []
            for r in cur.fetchall():
                ts = r["timestamp_start"]
                topics_raw = r["extracted_topics_json"]
                try:
                    topics = json.loads(topics_raw) if topics_raw else []
                except Exception:
                    topics = []
                if not topics:
                    # Session sans topic distillé : comptée « Non_Classe », pas « Dev » (A9)
                    topics = ["Non_Classe"]
                for top in topics:
                    records.append({
                        "timestamp": ts,
                        "topic": normalize_to_macro_topic(top),
                        "turns": r["turn_count"],
                        "chars": r["user_char_count"],
                        "count": 1,
                    })
            return records

    def fetch_circadian_timestamps(self) -> List[str]:
        """Charge la liste de tous les horodatages disponibles pour l'analyse circadienne."""
        with self.get_ro_connection() as conn:
            cur = conn.execute("SELECT timestamp_start FROM chat_sessions;")
            chat_ts = [r[0] for r in cur.fetchall() if r[0]]
            cur = conn.execute("SELECT timestamp_start FROM raw_activity;")
            os_ts = [r[0] for r in cur.fetchall() if r[0]]
        return [str(ts) for ts in (chat_ts + os_ts)]

    def search_chat_sessions(
        self,
        query: str = "",
        topic_filter: Optional[str] = None,
        status_filter: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Recherche full-text dans les sessions et messages Gemini."""
        with self.get_ro_connection() as conn:
            params: List[Any] = []
            conditions = []

            if query.strip():
                q_like = f"%{query.strip()}%"
                conditions.append(
                    "(cs.session_id IN (SELECT session_id FROM chat_messages WHERE user_prompt LIKE ? OR ai_response LIKE ?) OR cs.summary LIKE ?)"
                )
                params.extend([q_like, q_like, q_like])

            if topic_filter and topic_filter != "Tous les topics":
                conditions.append("cs.extracted_topics_json LIKE ?")
                params.append(f"%{topic_filter}%")

            if status_filter and status_filter != "Tous":
                conditions.append("cs.distillation_status = ?")
                params.append(status_filter)

            where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
            sql = f"""
                SELECT cs.session_id, cs.timestamp_start, cs.timestamp_end, cs.turn_count,
                       cs.user_char_count, cs.extracted_topics_json, cs.generated_notes_json,
                       cs.summary, cs.distillation_status
                FROM chat_sessions cs
                {where_clause}
                ORDER BY cs.timestamp_start DESC
                LIMIT {limit};
            """
            cur = conn.execute(sql, params)
            return [dict(r) for r in cur.fetchall()]

    def fetch_messages_for_session(self, session_id: str) -> List[Dict[str, Any]]:
        """Récupère l'ensemble des tours de conversation d'une session de chat."""
        with self.get_ro_connection() as conn:
            cur = conn.execute(
                """
                SELECT id, turn_index, timestamp, user_prompt, ai_response, user_char_count
                FROM chat_messages
                WHERE session_id = ?
                ORDER BY turn_index ASC;
                """,
                (session_id,),
            )
            return [dict(r) for r in cur.fetchall()]

    def fetch_footprints_summary(self) -> Dict[str, Any]:
        """Calcule les métriques globales sur la table historical_footprints."""
        with self.get_ro_connection() as conn:
            cur = conn.execute(
                """
                SELECT 
                    COUNT(*) as total,
                    SUM(CASE WHEN source = 'youtube' THEN 1 ELSE 0 END) as youtube_count,
                    SUM(CASE WHEN source = 'google_search' THEN 1 ELSE 0 END) as search_count,
                    SUM(CASE WHEN cluster_id IS NOT NULL AND cluster_id != '' THEN 1 ELSE 0 END) as clustered_count,
                    SUM(CASE WHEN linked_gemini_session_id IS NOT NULL AND linked_gemini_session_id != '' THEN 1 ELSE 0 END) as linked_count
                FROM historical_footprints;
                """
            )
            r = cur.fetchone()
            return {
                "total": r["total"] or 0,
                "youtube": r["youtube_count"] or 0,
                "search": r["search_count"] or 0,
                "clustered": r["clustered_count"] or 0,
                "linked": r["linked_count"] or 0,
            }

    def fetch_top_channels_and_domains(self, limit: int = 15) -> List[Dict[str, Any]]:
        """Agrège le top des chaînes YouTube et domaines consultés."""
        with self.get_ro_connection() as conn:
            cur = conn.execute(
                f"""
                SELECT channel_or_domain, source, COUNT(*) as footprint_count
                FROM historical_footprints
                WHERE channel_or_domain IS NOT NULL AND channel_or_domain != ''
                GROUP BY channel_or_domain, source
                ORDER BY footprint_count DESC
                LIMIT {limit};
                """
            )
            return [dict(r) for r in cur.fetchall()]

    def fetch_burst_clusters_summary(self, limit: int = 25) -> List[Dict[str, Any]]:
        """Identifie les tunnels de recherche denses (Burst Clusters) d'au moins 3 événements."""
        with self.get_ro_connection() as conn:
            cur = conn.execute(
                f"""
                SELECT 
                    cluster_id,
                    source,
                    semantic_topic,
                    COUNT(*) as event_count,
                    MIN(timestamp) as start_time,
                    MAX(timestamp) as end_time,
                    GROUP_CONCAT(title_or_query, ' ➔ ') as samples
                FROM historical_footprints
                WHERE cluster_id IS NOT NULL AND cluster_id != ''
                GROUP BY cluster_id, source, semantic_topic
                HAVING event_count >= 3
                ORDER BY event_count DESC, start_time DESC
                LIMIT {limit};
                """
            )
            return [dict(r) for r in cur.fetchall()]

    def search_footprints(
        self,
        query: str = "",
        source_filter: str = "Toutes",
        only_clustered: bool = False,
        only_linked: bool = False,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """Recherche dynamique d'empreintes avec filtres multiples."""
        with self.get_ro_connection() as conn:
            conditions = []
            params = []
            if query.strip():
                conditions.append("(title_or_query LIKE ? OR channel_or_domain LIKE ?)")
                params.extend([f"%{query.strip()}%", f"%{query.strip()}%"])
            if source_filter and source_filter != "Toutes":
                conditions.append("source = ?")
                params.append(source_filter)
            if only_clustered:
                conditions.append("cluster_id IS NOT NULL AND cluster_id != ''")
            if only_linked:
                conditions.append("linked_gemini_session_id IS NOT NULL AND linked_gemini_session_id != ''")

            where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
            cur = conn.execute(
                f"""
                SELECT timestamp, source, channel_or_domain, title_or_query, cluster_id, semantic_topic, linked_gemini_session_id
                FROM historical_footprints
                {where_clause}
                ORDER BY timestamp DESC
                LIMIT {limit};
                """,
                params,
            )
            return [dict(r) for r in cur.fetchall()]

    # ==========================================================================
    # DÉLÉGATION TOPOLOGIQUE ÉTAPE 2 (SOURCE DE VÉRITÉ : packages/memory_topology)
    # ==========================================================================

    def upsert_knowledge_edge(
        self,
        source_id: str,
        target_id: str,
        edge_type: str,
        weight: float = 1.0,
        created_at: Optional[datetime] = None,
    ) -> None:
        from packages.memory_topology.sqlite_graph import upsert_knowledge_edge_conn

        with self.get_connection() as conn:
            upsert_knowledge_edge_conn(conn, source_id, target_id, edge_type, weight=weight, created_at=created_at)

    def get_typed_neighbors(
        self,
        seed_ids: List[str],
        max_hops: int = 2,
        edge_types: Optional[List[str]] = None,
        exclude_ids: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        from packages.memory_topology.sqlite_graph import get_typed_neighbors_conn

        with self.get_ro_connection() as conn:
            return get_typed_neighbors_conn(
                conn,
                seed_ids=seed_ids,
                max_hops=max_hops,
                edge_types=edge_types,
                exclude_ids=exclude_ids,
            )

    def insert_seam_event(self, seam: Any) -> str:
        from packages.memory_topology.sqlite_graph import insert_seam_event_conn

        with self.get_connection() as conn:
            return insert_seam_event_conn(conn, seam)

