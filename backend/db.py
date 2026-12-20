"""Storage: students, sessions, payments, settings, results and submissions.

SQLite locally, Postgres when DATABASE_URL is set (see pg.py).
"""
from __future__ import annotations

import hashlib
import json
import re
import secrets
import sqlite3
import time
import uuid
from pathlib import Path

from . import pg, security

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "edu.db"

STUDENT_SESSION_TTL = 30 * 24 * 3600

# Columns added after the first release; existing databases are migrated in place.
STUDENT_COLUMNS = {
    "phone": "TEXT",
    "password_hash": "TEXT",
    "password_salt": "TEXT",
    "access": "INTEGER NOT NULL DEFAULT 0",
    "plan": "TEXT NOT NULL DEFAULT ''",
    "expires_at": "TEXT",
}

DEFAULT_SETTINGS = {
    "plans": [
        {"id": "m1", "title": "1 oylik obuna", "days": 30, "price": 0},
        {"id": "m3", "title": "3 oylik obuna", "days": 90, "price": 0},
        {"id": "m6", "title": "Pro — 6 oylik obuna", "days": 180, "price": 0},
    ],
    "payment": {"card": "5614682029658038", "holder": "Narzullayev Orom", "telegram": "@x7moyun"},
    "gift": {"title": "Sirli sovg'a", "note": "Har oy oxirida eng ko'p XP to'plagan o'quvchi sovg'a oladi."},
}

SCHEMA_SQLITE = """
            CREATE TABLE IF NOT EXISTS students (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                phone TEXT,
                password_hash TEXT,
                password_salt TEXT,
                access INTEGER NOT NULL DEFAULT 0,
                plan TEXT NOT NULL DEFAULT '',
                expires_at TEXT,
                created_at TEXT NOT NULL
            );
            CREATE UNIQUE INDEX IF NOT EXISTS idx_students_phone ON students(phone);
            CREATE TABLE IF NOT EXISTS student_sessions (
                token_hash TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                created_at REAL NOT NULL,
                expires_at REAL NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_student_sessions ON student_sessions(student_id);
            CREATE TABLE IF NOT EXISTS payments (
                id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                plan TEXT NOT NULL,
                amount REAL NOT NULL DEFAULT 0,
                note TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                reviewed_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_payments_student ON payments(student_id, created_at);
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS results (
                id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                kind TEXT NOT NULL,        -- lesson | mock | writing | speaking | game
                item_id TEXT NOT NULL,
                course TEXT NOT NULL,
                score REAL NOT NULL,
                data TEXT NOT NULL,
                duration INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_results_student ON results(student_id);
            CREATE TABLE IF NOT EXISTS submissions (
                id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                item_id TEXT NOT NULL,
                text TEXT NOT NULL,
                data TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_sub_student ON submissions(student_id);
            """

SCHEMA_POSTGRES = """
            CREATE TABLE IF NOT EXISTS students (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                phone TEXT,
                password_hash TEXT,
                password_salt TEXT,
                access INTEGER NOT NULL DEFAULT 0,
                plan TEXT NOT NULL DEFAULT '',
                expires_at TEXT,
                created_at TEXT NOT NULL
            );
            CREATE UNIQUE INDEX IF NOT EXISTS idx_students_phone ON students(phone);
            CREATE TABLE IF NOT EXISTS student_sessions (
                token_hash TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                created_at DOUBLE PRECISION NOT NULL,
                expires_at DOUBLE PRECISION NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_student_sessions ON student_sessions(student_id);
            CREATE TABLE IF NOT EXISTS payments (
                id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                plan TEXT NOT NULL,
                amount DOUBLE PRECISION NOT NULL DEFAULT 0,
                note TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                reviewed_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_payments_student ON payments(student_id, created_at);
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS results (
                id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                item_id TEXT NOT NULL,
                course TEXT NOT NULL,
                score DOUBLE PRECISION NOT NULL,
                data TEXT NOT NULL,
                duration INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_results_student ON results(student_id);
            CREATE TABLE IF NOT EXISTS submissions (
                id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                item_id TEXT NOT NULL,
                text TEXT NOT NULL,
                data TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_sub_student ON submissions(student_id);
            """


def connect():
    if pg.enabled():
        return pg.connect()
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    with connect() as conn:
        schema = SCHEMA_POSTGRES if pg.enabled() else SCHEMA_SQLITE
        statements = [part.strip() for part in schema.split(";") if part.strip()]
        indexes = [s for s in statements if re.match(r"CREATE (UNIQUE )?INDEX", s, re.IGNORECASE)]
        for statement in statements:
            if statement not in indexes:
                conn.execute(statement)
        _migrate(conn)
        for statement in indexes:
            conn.execute(statement)


def _migrate(conn) -> None:
    if pg.enabled():
        for column, ddl in STUDENT_COLUMNS.items():
            conn.execute(f"ALTER TABLE students ADD COLUMN IF NOT EXISTS {column} {ddl}")
    else:
        existing = {row["name"] for row in conn.execute("PRAGMA table_info(students)")}
        for column, ddl in STUDENT_COLUMNS.items():
            if column not in existing:
                conn.execute(f"ALTER TABLE students ADD COLUMN {column} {ddl}")
    # Students who already had accounts before the platform became paid keep full access.
    row = conn.execute("SELECT value FROM settings WHERE key = 'legacy_access'").fetchone()
    if not row:
        conn.execute("UPDATE students SET access = 1 WHERE phone IS NULL AND access = 0")
        conn.execute(
            "INSERT INTO settings (key, value) VALUES ('legacy_access', '1')"
            " ON CONFLICT(key) DO NOTHING"
        )


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def normalize_phone(value: str) -> str:
    digits = re.sub(r"\D", "", str(value or ""))
    if not 7 <= len(digits) <= 15:
        raise ValueError("Telefon raqam noto'g'ri. Masalan: 998901234567")
    return digits


def _student(row) -> dict | None:
    if not row:
        return None
    data = dict(row)
    data.pop("password_hash", None)
    data.pop("password_salt", None)
    data["access"] = bool(data.get("access"))
    return data


# ---------- students ----------

def create_student(name: str, phone: str, password: str) -> dict:
    sid = new_id()
    ts = now_iso()
    salt = security.new_salt()
    with connect() as conn:
        conn.execute(
            "INSERT INTO students (id, name, phone, password_hash, password_salt, access, plan, expires_at, created_at)"
            " VALUES (?, ?, ?, ?, ?, 0, '', NULL, ?)",
            (sid, name.strip()[:60], phone, security.hash_password(password, salt), salt, ts),
        )
    return get_student(sid)


def get_student(sid: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM students WHERE id = ?", (sid,)).fetchone()
    return _student(row)


def find_student_by_phone(phone: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM students WHERE phone = ?", (phone,)).fetchone()
    return _student(row)


def check_password(phone: str, password: str) -> dict | None:
    """Returns the student when the phone/password pair matches."""
    with connect() as conn:
        row = conn.execute("SELECT * FROM students WHERE phone = ?", (phone,)).fetchone()
    if not row:
        return None
    data = dict(row)
    if not security.verify_password(password, data.get("password_salt") or "", data.get("password_hash") or ""):
        return None
    return _student(row)


def set_student_password(sid: str, password: str) -> bool:
    salt = security.new_salt()
    with connect() as conn:
        cur = conn.execute(
            "UPDATE students SET password_hash = ?, password_salt = ? WHERE id = ?",
            (security.hash_password(password, salt), salt, sid),
        )
    return cur.rowcount > 0


def set_student_phone(sid: str, phone: str) -> bool:
    with connect() as conn:
        cur = conn.execute("UPDATE students SET phone = ? WHERE id = ?", (phone, sid))
    return cur.rowcount > 0


def set_student_access(sid: str, access: bool, plan: str = "", expires_at: str | None = None) -> bool:
    with connect() as conn:
        cur = conn.execute(
            "UPDATE students SET access = ?, plan = ?, expires_at = ? WHERE id = ?",
            (1 if access else 0, plan, expires_at, sid),
        )
    return cur.rowcount > 0


def list_students() -> list[dict]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM students ORDER BY created_at DESC").fetchall()
        counts = {
            row["student_id"]: row["n"]
            for row in conn.execute(
                "SELECT student_id, COUNT(*) AS n FROM results GROUP BY student_id"
            ).fetchall()
        }
    out = []
    for row in rows:
        student = _student(row)
        student["results"] = int(counts.get(student["id"], 0))
        out.append(student)
    return out


# ---------- student sessions ----------

def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(student_id: str) -> str:
    token = secrets.token_urlsafe(32)
    now = time.time()
    with connect() as conn:
        conn.execute("DELETE FROM student_sessions WHERE expires_at < ?", (now,))
        conn.execute(
            "INSERT INTO student_sessions (token_hash, student_id, created_at, expires_at)"
            " VALUES (?, ?, ?, ?)",
            (_token_hash(token), student_id, now, now + STUDENT_SESSION_TTL),
        )
    return token


def session_student(token: str) -> str | None:
    if not token:
        return None
    digest = _token_hash(token)
    with connect() as conn:
        row = conn.execute(
            "SELECT student_id, expires_at FROM student_sessions WHERE token_hash = ?", (digest,)
        ).fetchone()
        if not row:
            return None
        if row["expires_at"] < time.time():
            conn.execute("DELETE FROM student_sessions WHERE token_hash = ?", (digest,))
            return None
    return row["student_id"]


def delete_session(token: str) -> None:
    if not token:
        return
    with connect() as conn:
        conn.execute("DELETE FROM student_sessions WHERE token_hash = ?", (_token_hash(token),))


# ---------- payments ----------

def add_payment(student_id: str, plan: str, amount: float, note: str) -> dict:
    pid = new_id()
    ts = now_iso()
    with connect() as conn:
        conn.execute(
            "INSERT INTO payments (id, student_id, plan, amount, note, status, created_at, reviewed_at)"
            " VALUES (?, ?, ?, ?, ?, 'pending', ?, NULL)",
            (pid, student_id, plan, amount, note, ts),
        )
        row = conn.execute("SELECT * FROM payments WHERE id = ?", (pid,)).fetchone()
    return dict(row)


def list_payments(status: str = "") -> list[dict]:
    with connect() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM payments WHERE status = ? ORDER BY created_at DESC", (status,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM payments ORDER BY created_at DESC").fetchall()
    return [dict(r) for r in rows]


def get_payment(payment_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM payments WHERE id = ?", (payment_id,)).fetchone()
    return dict(row) if row else None


def review_payment(payment_id: str, status: str) -> dict | None:
    with connect() as conn:
        cur = conn.execute(
            "UPDATE payments SET status = ?, reviewed_at = ? WHERE id = ?",
            (status, now_iso(), payment_id),
        )
        if cur.rowcount == 0:
            return None
        row = conn.execute("SELECT * FROM payments WHERE id = ?", (payment_id,)).fetchone()
    return dict(row)


# ---------- settings ----------

def get_setting(key: str, default=None):
    with connect() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    if not row:
        return DEFAULT_SETTINGS.get(key, default)
    try:
        return json.loads(row["value"])
    except json.JSONDecodeError:
        return default


def set_setting(key: str, value) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?)"
            " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, json.dumps(value, ensure_ascii=False)),
        )


def public_settings() -> dict:
    """Settings safe to show to learners: plans, payment details and the monthly gift."""
    return {
        "plans": get_setting("plans"),
        "payment": get_setting("payment"),
        "gift": get_setting("gift"),
    }


# ---------- results ----------

def add_result(
    student_id: str,
    kind: str,
    item_id: str,
    course: str,
    score: float,
    data: dict,
    duration: int = 0,
) -> str:
    rid = new_id()
    with connect() as conn:
        conn.execute(
            "INSERT INTO results (id, student_id, kind, item_id, course, score, data, duration, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (rid, student_id, kind, item_id, course, score, json.dumps(data, ensure_ascii=False), duration, now_iso()),
        )
        if kind in ("writing", "speaking"):
            conn.execute("DELETE FROM submissions WHERE student_id = ? AND kind = ? AND item_id = ?",
                         (student_id, kind, item_id))
            conn.execute(
                "INSERT INTO submissions (id, student_id, kind, item_id, text, data, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (new_id(), student_id, kind, item_id,
                 json.dumps(data.get("text", ""), ensure_ascii=False),
                 json.dumps(data, ensure_ascii=False), now_iso()),
            )
    return rid


def _result(row) -> dict:
    d = dict(row)
    d["data"] = json.loads(d["data"])
    return d


def get_results(student_id: str, limit: int = 500) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM results WHERE student_id = ? ORDER BY created_at DESC LIMIT ?",
            (student_id, limit),
        ).fetchall()
    return [_result(r) for r in rows]


def all_results(limit: int = 20000) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM results ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return [_result(r) for r in rows]


def get_result(result_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM results WHERE id = ?", (result_id,)).fetchone()
    return _result(row) if row else None


def last_writing_band(student_id: str, item_id: str) -> float | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT score FROM results WHERE student_id = ? AND kind = 'writing' AND item_id = ?"
            " ORDER BY created_at DESC LIMIT 1",
            (student_id, item_id),
        ).fetchone()
    return row["score"] if row else None
