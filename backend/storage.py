"""Small transactional storage layer: SQLite by default, optional PostgreSQL."""
from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
import threading

DEFAULT_DB = Path(__file__).resolve().parent / "data" / "sentinel.sqlite3"
_initialized = set()
_init_lock = threading.Lock()

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS schema_meta (version INTEGER PRIMARY KEY)""",
    """CREATE TABLE IF NOT EXISTS users (
        username TEXT PRIMARY KEY, password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('admin','analyst','viewer')))""",
    """CREATE TABLE IF NOT EXISTS login_limits (
        scope TEXT NOT NULL, window_start INTEGER NOT NULL, attempts INTEGER NOT NULL,
        PRIMARY KEY(scope,window_start))""",
    """CREATE TABLE IF NOT EXISTS sessions (
        token_hash TEXT PRIMARY KEY, username TEXT NOT NULL REFERENCES users(username) ON DELETE CASCADE,
        expires INTEGER NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS account_codes (
        token_hash TEXT PRIMARY KEY, username TEXT NOT NULL, purpose TEXT NOT NULL,
        role TEXT, expires INTEGER NOT NULL, UNIQUE(username,purpose))""",
    """CREATE TABLE IF NOT EXISTS sensors (
        id TEXT PRIMARY KEY, name TEXT NOT NULL, token_hash TEXT NOT NULL UNIQUE,
        mode TEXT NOT NULL CHECK(mode IN ('local','cloud')),
        provider TEXT NOT NULL, created_at TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0)""",
    """CREATE TABLE IF NOT EXISTS events (
        id TEXT PRIMARY KEY, mode TEXT NOT NULL CHECK(mode IN ('simulation','local','cloud')),
        sensor_id TEXT NOT NULL, source_event_id TEXT NOT NULL, provider TEXT NOT NULL,
        source_ip TEXT NOT NULL, event_type TEXT NOT NULL, service TEXT NOT NULL,
        observed_at TEXT, received_at TEXT NOT NULL,
        UNIQUE(mode,sensor_id,source_event_id))""",
    """CREATE INDEX IF NOT EXISTS events_mode_time ON events(mode, observed_at)""",
    """CREATE INDEX IF NOT EXISTS events_mode_received ON events(mode, received_at)""",
    """CREATE TABLE IF NOT EXISTS incidents (
        id TEXT PRIMARY KEY, mode TEXT NOT NULL, source_ip TEXT NOT NULL,
        severity TEXT NOT NULL, evidence TEXT NOT NULL, status TEXT NOT NULL,
        created_by TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
        reviewed_by TEXT, UNIQUE(mode,source_ip,id))""",
    """CREATE INDEX IF NOT EXISTS incidents_mode_time ON incidents(mode,created_at)""",
    """CREATE TABLE IF NOT EXISTS review_exceptions (
        id TEXT PRIMARY KEY, mode TEXT NOT NULL, network TEXT NOT NULL, note TEXT NOT NULL,
        created_by TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(mode,network))""",
    """CREATE TABLE IF NOT EXISTS audit (
        id TEXT PRIMARY KEY, actor TEXT NOT NULL, action TEXT NOT NULL, mode TEXT NOT NULL,
        recorded_at TEXT NOT NULL, detail TEXT NOT NULL)""",
)


class Connection:
    def __init__(self, raw, postgres):
        self.raw, self.postgres = raw, postgres

    def execute(self, sql, parameters=()):
        return self.raw.execute(sql.replace("?", "%s") if self.postgres else sql, parameters)


@contextmanager
def db():
    dsn = os.environ.get("SENTINEL_DATABASE_URL", "")
    if dsn:
        if not dsn.startswith(("postgresql://", "postgres://")):
            raise RuntimeError("SENTINEL_DATABASE_URL must use PostgreSQL")
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise RuntimeError("Install backend/requirements-postgres.txt to use PostgreSQL") from exc
        raw = psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5)
        key = ("postgresql", dsn)
    else:
        if os.environ.get("VERCEL"):
            raise RuntimeError("Hosted deployment requires SENTINEL_DATABASE_URL")
        path = Path(os.environ.get("SENTINEL_DB_PATH", str(DEFAULT_DB))).expanduser().resolve()
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        # Create private database file without changing an existing file's permissions.
        fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
        os.close(fd)
        raw = sqlite3.connect(path, timeout=5)
        raw.row_factory = sqlite3.Row
        raw.execute("PRAGMA foreign_keys = ON")
        raw.execute("PRAGMA busy_timeout = 5000")
        key = ("sqlite", str(path))
    conn = Connection(raw, bool(dsn))
    try:
        with _init_lock:
            if key not in _initialized:
                if conn.postgres:
                    conn.execute("SELECT pg_advisory_xact_lock(14273085)")
                for sql in SCHEMA:
                    conn.execute(sql)
                conn.execute("INSERT INTO schema_meta(version) VALUES (?) ON CONFLICT(version) DO NOTHING", (1,))
                conn.execute("INSERT INTO schema_meta(version) VALUES (?) ON CONFLICT(version) DO NOTHING", (2,))
                conn.execute("INSERT INTO schema_meta(version) VALUES (?) ON CONFLICT(version) DO NOTHING", (3,))
                conn.execute("INSERT INTO schema_meta(version) VALUES (?) ON CONFLICT(version) DO NOTHING", (4,))
                conn.execute("INSERT INTO schema_meta(version) VALUES (?) ON CONFLICT(version) DO NOTHING", (5,))
                raw.commit()
                _initialized.add(key)
        yield conn
        raw.commit()
    except BaseException:
        raw.rollback()
        raise
    finally:
        raw.close()
