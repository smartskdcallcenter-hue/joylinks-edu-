"""Admin credentials, sessions, content overrides and student questions.

Kept separate from learner data and the read-only content library. SQLite
locally, Postgres when DATABASE_URL is set (see pg.py).
"""
from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from . import pg, security

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "admin.sqlite3"
SESSION_TTL = 8 * 3600
FAILURE_WINDOW = 600
FAILURE_LIMIT = 5

SCHEMA_SQLITE = """
            CREATE TABLE IF NOT EXISTS admin_config (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS admin_sessions (
                token_hash TEXT PRIMARY KEY,
                csrf TEXT NOT NULL,
                created_at REAL NOT NULL,
                expires_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS auth_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ip TEXT NOT NULL,
                at REAL NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_auth_attempts ON auth_attempts(ip, at);
            CREATE TABLE IF NOT EXISTS content_overrides (
                item_id TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                course TEXT NOT NULL,
                payload TEXT NOT NULL,
                revision INTEGER NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS student_questions (
                id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                student_name TEXT NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                context TEXT NOT NULL DEFAULT '',
                answer TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                answered_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_questions_student
                ON student_questions(student_id, created_at);
            """

SCHEMA_POSTGRES = """
            CREATE TABLE IF NOT EXISTS admin_config (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS admin_sessions (
                token_hash TEXT PRIMARY KEY,
                csrf TEXT NOT NULL,
                created_at DOUBLE PRECISION NOT NULL,
                expires_at DOUBLE PRECISION NOT NULL
            );
            CREATE TABLE IF NOT EXISTS auth_attempts (
                id BIGSERIAL PRIMARY KEY,
                ip TEXT NOT NULL,
                at DOUBLE PRECISION NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_auth_attempts ON auth_attempts(ip, at);
            CREATE TABLE IF NOT EXISTS content_overrides (
                item_id TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                course TEXT NOT NULL,
                payload TEXT NOT NULL,
                revision INTEGER NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS student_questions (
                id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                student_name TEXT NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                context TEXT NOT NULL DEFAULT '',
                answer TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                answered_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_questions_student
                ON student_questions(student_id, created_at);
            """


class Conflict(Exception):
    """Raised when a saved revision no longer matches the stored one."""


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def connect(create: bool = True):
    if pg.enabled():
        return pg.connect(autocommit=True)
    if not DB_PATH.exists():
        if not create:
            return None
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


@contextmanager
def _session(create: bool = True):
    conn = connect(create)
    if conn is None:
        yield None
        return
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def _transaction():
    if pg.enabled():
        with pg.transaction() as conn:
            yield conn
        return
    with _session() as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            yield conn
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise


def init_db() -> None:
    with _session() as conn:
        conn.executescript(SCHEMA_POSTGRES if pg.enabled() else SCHEMA_SQLITE)


# ----------------------------- password -----------------------------

def is_configured() -> bool:
    with _session(False) as conn:
        if conn is None:
            return False
        return conn.execute("SELECT 1 FROM admin_config WHERE id = 1").fetchone() is not None


def set_password(password: str) -> bool:
    """Store the first admin password. Returns False when one already exists."""
    salt = security.new_salt()
    digest = security.hash_password(password, salt)
    with _transaction() as conn:
        if conn.execute("SELECT 1 FROM admin_config WHERE id = 1").fetchone():
            return False
        conn.execute(
            "INSERT INTO admin_config (id, password_hash, salt, created_at) VALUES (1, ?, ?, ?)",
            (digest, salt, now_iso()),
        )
    return True


def change_password(password: str) -> bool:
    """Replace the stored admin password."""
    salt = security.new_salt()
    digest = security.hash_password(password, salt)
    with _transaction() as conn:
        cur = conn.execute(
            "UPDATE admin_config SET password_hash = ?, salt = ? WHERE id = 1", (digest, salt)
        )
    return cur.rowcount > 0


def verify_password(password: str) -> bool:
    with _session(False) as conn:
        if conn is None:
            return False
        row = conn.execute("SELECT password_hash, salt FROM admin_config WHERE id = 1").fetchone()
    if not row:
        return False
    return security.verify_password(password, row["salt"], row["password_hash"])


# ----------------------------- rate limiting -----------------------------

def register_failure(ip: str) -> None:
    now = time.time()
    with _transaction() as conn:
        conn.execute("DELETE FROM auth_attempts WHERE at < ?", (now - FAILURE_WINDOW * 6,))
        conn.execute("INSERT INTO auth_attempts (ip, at) VALUES (?, ?)", (ip, now))


def failures(ip: str) -> int:
    now = time.time()
    with _session(False) as conn:
        if conn is None:
            return 0
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM auth_attempts WHERE ip = ? AND at > ?",
            (ip, now - FAILURE_WINDOW),
        ).fetchone()
    return int(row["n"]) if row else 0


def clear_failures(ip: str) -> None:
    with _transaction() as conn:
        conn.execute("DELETE FROM auth_attempts WHERE ip = ?", (ip,))


# ----------------------------- sessions -----------------------------

def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session() -> tuple[str, str, float]:
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(24)
    now = time.time()
    with _transaction() as conn:
        conn.execute("DELETE FROM admin_sessions WHERE expires_at < ?", (now,))
        conn.execute(
            "INSERT INTO admin_sessions (token_hash, csrf, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (_token_hash(token), csrf, now, now + SESSION_TTL),
        )
    return token, csrf, now + SESSION_TTL


def get_session(token: str) -> dict | None:
    if not token:
        return None
    digest = _token_hash(token)
    with _session(False) as conn:
        if conn is None:
            return None
        row = conn.execute(
            "SELECT csrf, expires_at FROM admin_sessions WHERE token_hash = ?", (digest,)
        ).fetchone()
        if not row:
            return None
        if row["expires_at"] < time.time():
            conn.execute("DELETE FROM admin_sessions WHERE token_hash = ?", (digest,))
            return None
    return {"csrf": row["csrf"], "expires_at": row["expires_at"]}


def delete_session(token: str) -> None:
    if not token:
        return
    with _transaction() as conn:
        conn.execute("DELETE FROM admin_sessions WHERE token_hash = ?", (_token_hash(token),))


# ----------------------------- content overrides -----------------------------

def _override_row(row: sqlite3.Row) -> dict:
    return {
        "item_id": row["item_id"],
        "kind": row["kind"],
        "course": row["course"],
        "payload": json.loads(row["payload"]),
        "revision": row["revision"],
        "updated_at": row["updated_at"],
    }


def overrides() -> list[dict]:
    with _session(False) as conn:
        if conn is None:
            return []
        rows = conn.execute(
            "SELECT item_id, kind, course, payload, revision, updated_at FROM content_overrides"
        ).fetchall()
    return [_override_row(r) for r in rows]


def get_override(item_id: str) -> dict | None:
    with _session(False) as conn:
        if conn is None:
            return None
        row = conn.execute(
            "SELECT item_id, kind, course, payload, revision, updated_at"
            " FROM content_overrides WHERE item_id = ?",
            (item_id,),
        ).fetchone()
    return _override_row(row) if row else None


def save_override(item_id: str, kind: str, course: str, payload: dict, expected_revision: int) -> int:
    body = json.dumps(payload, ensure_ascii=False)
    with _transaction() as conn:
        row = conn.execute(
            "SELECT kind, course, revision FROM content_overrides WHERE item_id = ?", (item_id,)
        ).fetchone()
        current = int(row["revision"]) if row else 0
        if row and (row["kind"] != kind or row["course"] != course):
            raise Conflict("Bu ID boshqa turdagi materialga tegishli.")
        if expected_revision != current:
            raise Conflict("Material boshqa oynada o'zgartirilgan. Qayta oching.")
        revision = current + 1
        conn.execute(
            "INSERT INTO content_overrides (item_id, kind, course, payload, revision, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?)"
            " ON CONFLICT(item_id) DO UPDATE SET payload = excluded.payload,"
            " revision = excluded.revision, updated_at = excluded.updated_at",
            (item_id, kind, course, body, revision, now_iso()),
        )
    return revision


# ----------------------------- student questions -----------------------------

def _question_row(row: sqlite3.Row) -> dict:
    return {k: row[k] for k in row.keys()}


def create_question(student_id: str, student_name: str, title: str, body: str, context: str = "") -> dict:
    qid = uuid.uuid4().hex[:12]
    ts = now_iso()
    with _transaction() as conn:
        conn.execute(
            "INSERT INTO student_questions"
            " (id, student_id, student_name, title, body, context, answer, created_at, answered_at)"
            " VALUES (?, ?, ?, ?, ?, ?, '', ?, NULL)",
            (qid, student_id, student_name, title, body, context, ts),
        )
        row = conn.execute("SELECT * FROM student_questions WHERE id = ?", (qid,)).fetchone()
    return _question_row(row)


def questions(student_id: str | None = None, status: str = "", page: int = 1, page_size: int = 30) -> dict:
    page = max(1, min(100000, int(page or 1)))
    page_size = max(1, min(100, int(page_size or 30)))
    clauses, params = [], []
    if student_id:
        clauses.append("student_id = ?")
        params.append(student_id)
    if status == "open":
        clauses.append("answer = ''")
    elif status == "answered":
        clauses.append("answer != ''")
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    with _session(False) as conn:
        if conn is None:
            return {"items": [], "total": 0, "page": page, "pages": 1}
        total = int(conn.execute(f"SELECT COUNT(*) AS n FROM student_questions{where}", params).fetchone()["n"])
        rows = conn.execute(
            f"SELECT * FROM student_questions{where} ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?",
            [*params, page_size, (page - 1) * page_size],
        ).fetchall()
    return {
        "items": [_question_row(r) for r in rows],
        "total": total,
        "page": page,
        "pages": max(1, -(-total // page_size)),
    }


def answer_question(question_id: str, answer: str) -> dict | None:
    with _transaction() as conn:
        cur = conn.execute(
            "UPDATE student_questions SET answer = ?, answered_at = ? WHERE id = ?",
            (answer, now_iso(), question_id),
        )
        if cur.rowcount == 0:
            return None
        row = conn.execute("SELECT * FROM student_questions WHERE id = ?", (question_id,)).fetchone()
    return _question_row(row) if row else None
