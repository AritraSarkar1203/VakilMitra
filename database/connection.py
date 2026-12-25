"""SQLite database connection and schema initialization for VAIDH.

Using SQLite locally as recommended by the project plan (no server setup required).
The schema is standard SQL so it can be migrated to PostgreSQL later if needed.
"""

import sqlite3
from pathlib import Path
from typing import Optional

import config


def get_connection(db_path: Optional[str | Path] = None) -> sqlite3.Connection:
    """Open a SQLite connection with row_factory enabled."""
    path = Path(db_path) if db_path is not None else config.VAIDH_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Optional[str | Path] = None) -> None:
    """Create the memory and session tables if they do not exist."""
    conn = get_connection(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS memory_records (
                memory_id TEXT PRIMARY KEY,
                matter_id TEXT NOT NULL,
                memory_type TEXT NOT NULL,      -- conversation, matter_fact, evidence, session_summary, experience
                visibility TEXT NOT NULL,       -- public_research, matter_shared, team_internal, lawyer_private
                content TEXT NOT NULL,
                source_id TEXT,
                source_version TEXT,
                version INTEGER NOT NULL DEFAULT 1,
                status TEXT NOT NULL DEFAULT 'active',  -- active, superseded, deleted, stale
                supersedes_id TEXT,
                confidence REAL NOT NULL DEFAULT 1.0,
                tags TEXT NOT NULL DEFAULT '[]',        -- JSON list
                created_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_memory_matter_status
                ON memory_records (matter_id, status, memory_type);

            CREATE INDEX IF NOT EXISTS idx_memory_visibility
                ON memory_records (visibility);

            CREATE TABLE IF NOT EXISTS session_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                matter_id TEXT NOT NULL,
                actor_id TEXT NOT NULL,
                visibility TEXT NOT NULL,
                role TEXT NOT NULL,             -- user, assistant, system
                content TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_session_lookup
                ON session_messages (session_id, matter_id, id);

            CREATE TABLE IF NOT EXISTS workflow_tasks (
                task_id TEXT PRIMARY KEY,
                matter_id TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                owner_id TEXT NOT NULL,
                priority TEXT NOT NULL DEFAULT 'medium',
                status TEXT NOT NULL DEFAULT 'pending_approval',
                idempotency_key TEXT UNIQUE NOT NULL,
                source_event_id TEXT,
                approved_by TEXT,
                result TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS execution_log (
                log_id TEXT PRIMARY KEY,
                task_id TEXT NOT NULL,
                idempotency_key TEXT NOT NULL,
                actor_id TEXT NOT NULL,
                status TEXT NOT NULL,
                details TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        conn.commit()
    finally:
        conn.close()
