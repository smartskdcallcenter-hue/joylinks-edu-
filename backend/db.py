"""Storage: students, results, writing/speaking submissions.

SQLite locally, Postgres when DATABASE_URL is set (see pg.py).
"""
from __future__ import annotations

import json
import sqlite3
import time
import uuid
from pathlib import Path

from . import pg

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "edu.db"

SCHEMA_SQLITE = """
            CREATE TABLE IF NOT EXISTS students (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS results (
                id TEXT PRIMARY KEY,
                student_id TEXT NOT NULL,
                kind TEXT NOT NULL,        -- lesson | mock | writing | speaking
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
                created_at TEXT NOT NULL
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
        conn.executescript(SCHEMA_POSTGRES if pg.enabled() else SCHEMA_SQLITE)


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def new_id() -> str:
    return uuid.uuid4().hex[:12]


# ---------- students ----------

def create_student(name: str) -> dict:
    sid = new_id()
    ts = now_iso()
    with connect() as conn:
        conn.execute(
            "INSERT INTO students (id, name, created_at) VALUES (?, ?, ?)",
            (sid, name.strip()[:60], ts),
        )
    return {"id": sid, "name": name.strip()[:60], "created_at": ts}


def get_student(sid: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM students WHERE id = ?", (sid,)).fetchone()
    return dict(row) if row else None


def find_student_by_name(name: str) -> dict | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM students WHERE lower(name) = lower(?) ORDER BY created_at DESC LIMIT 1",
            (name.strip(),),
        ).fetchone()
    return dict(row) if row else None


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


def get_results(student_id: str, limit: int = 500) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM results WHERE student_id = ? ORDER BY created_at DESC LIMIT ?",
            (student_id, limit),
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["data"] = json.loads(d["data"])
        out.append(d)
    return out


def get_result(result_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM results WHERE id = ?", (result_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["data"] = json.loads(d["data"])
    return d


def last_writing_band(student_id: str, item_id: str) -> float | None:
    with connect() as conn:
        row = conn.execute(
            "SELECT score FROM results WHERE student_id = ? AND kind = 'writing' AND item_id = ?"
            " ORDER BY created_at DESC LIMIT 1",
            (student_id, item_id),
        ).fetchone()
    return row["score"] if row else None
