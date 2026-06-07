import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from app import config


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def init_db() -> None:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)

    with get_connection() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                total_seats INTEGER NOT NULL CHECK (total_seats > 0),
                event_date TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS registrations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id INTEGER NOT NULL,
                user_name TEXT NOT NULL,
                registered_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active', 'cancelled')),
                FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE
            )
            """
        )

        # Prevent duplicate active registrations for the same user/event.
        conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_active_registration
            ON registrations (event_id, user_name COLLATE NOCASE)
            WHERE status = 'active'
            """
        )

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_registrations_event_status
            ON registrations (event_id, status)
            """
        )


@contextmanager
def get_connection():
    conn = sqlite3.connect(config.DATABASE_PATH, timeout=30.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        yield conn
    finally:
        conn.close()


@contextmanager
def transaction():
    """Serializable write transaction using BEGIN IMMEDIATE for seat safety."""
    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            yield conn
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
