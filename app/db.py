"""DB-API adapter: PostgreSQL in deployment; SQLite for offline development."""
import sqlite3
from contextlib import contextmanager
from app import config

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS appointments (
        id TEXT PRIMARY KEY, title TEXT NOT NULL, starts_at TEXT NOT NULL,
        ends_at TEXT NOT NULL, members TEXT NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('booked','cancelled')),
        CHECK(starts_at < ends_at))""",
    "CREATE INDEX IF NOT EXISTS appointment_window ON appointments(status, starts_at, ends_at)",
    """CREATE TABLE IF NOT EXISTS turns (
        id TEXT PRIMARY KEY, session_id TEXT NOT NULL, created_at TEXT NOT NULL,
        request TEXT NOT NULL, response TEXT NOT NULL, last_id TEXT)""",
    "CREATE INDEX IF NOT EXISTS turns_session ON turns(session_id, created_at, id)",
    """CREATE TABLE IF NOT EXISTS audit (
        id TEXT PRIMARY KEY, session_id TEXT NOT NULL, turn_id TEXT NOT NULL,
        created_at TEXT NOT NULL, step INTEGER NOT NULL, tool TEXT NOT NULL,
        status TEXT NOT NULL, details TEXT NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS audit_session ON audit(session_id, created_at, step)",
)

class Database:
    def __init__(self, url):
        self.url = url
        self.sqlite = url.startswith("sqlite:///")

    def connect(self):
        if self.sqlite:
            conn = sqlite3.connect(self.url.removeprefix("sqlite:///"), timeout=10)
            conn.row_factory = sqlite3.Row
            return conn
        import psycopg
        from psycopg.rows import dict_row
        return psycopg.connect(self.url, row_factory=dict_row, connect_timeout=5)

    def execute(self, conn, sql, args=()):
        # The SQL strings are exclusively server-authored, never user input.
        return conn.execute(sql if self.sqlite else sql.replace("?", "%s"), args)

    @contextmanager
    def transaction(self, *, write=False, schedule_lock=False, readonly=False):
        conn = self.connect()
        try:
            if self.sqlite:
                if readonly:
                    conn.execute("PRAGMA query_only = ON")
                conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            else:
                if readonly:
                    conn.execute("SET TRANSACTION READ ONLY")
                conn.execute("SET LOCAL statement_timeout = '8000ms'")
                if schedule_lock:
                    conn.execute("SELECT pg_advisory_xact_lock(741029)")
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init(self):
        with self.transaction(write=True, schedule_lock=True) as conn:
            for sql in SCHEMA:
                self.execute(conn, sql)

db = Database(config.DATABASE_URL)
