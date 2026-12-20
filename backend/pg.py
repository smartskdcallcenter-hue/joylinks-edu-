"""Postgres storage used when DATABASE_URL is set (Neon on Vercel).

`db.py` and `admin_store.py` were written against SQLite. This module gives them a
drop-in connection with the same small surface: `?` placeholders, mapping rows,
`with connect() as conn` and explicit transaction blocks. Without DATABASE_URL
both modules keep using their local SQLite files, so local development and the
existing test suite are unchanged.
"""
from __future__ import annotations

import os
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row


def enabled() -> bool:
    return bool((os.environ.get("DATABASE_URL") or "").strip())


def _translate(sql: str, params) -> str:
    """SQLite `?` placeholders -> psycopg `%s`; literal `%` must be doubled."""
    if params:
        return sql.replace("%", "%%").replace("?", "%s")
    return sql


def _statements(script: str) -> list[str]:
    return [part.strip() for part in script.split(";") if part.strip()]


class Connection:
    """Thin psycopg wrapper with the sqlite3 surface the storage modules use."""

    def __init__(self, conn: psycopg.Connection):
        self._conn = conn

    def execute(self, sql: str, params=None):
        cur = self._conn.cursor(row_factory=dict_row)
        cur.execute(_translate(sql, params), params if params else None)
        return cur

    def executescript(self, script: str) -> None:
        for statement in _statements(script):
            self._conn.execute(statement)

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "Connection":
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        try:
            if exc_type is None:
                self._conn.commit()
            else:
                self._conn.rollback()
        finally:
            self._conn.close()
        return False


def connect(autocommit: bool = False) -> Connection:
    """Open a connection to DATABASE_URL. Callers must close it."""
    conn = psycopg.connect(
        os.environ["DATABASE_URL"], autocommit=autocommit, connect_timeout=10
    )
    return Connection(conn)


@contextmanager
def transaction():
    """Atomic block: commits on success, rolls back on any exception."""
    conn = psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=10)
    try:
        with conn.transaction():
            yield Connection(conn)
    finally:
        conn.close()
