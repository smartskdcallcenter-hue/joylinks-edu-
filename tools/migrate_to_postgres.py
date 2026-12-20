"""Copy the local SQLite data into Postgres (Neon) for the Vercel deployment.

    .venv/Scripts/python.exe tools/migrate_to_postgres.py

DATABASE_URL is read from the environment, otherwise from data/neon-db-url.txt.
The SQLite files are opened read-only, rows are inserted with ON CONFLICT DO
NOTHING, so the script is safe to run again. auth_attempts (old rate-limit
history) is intentionally not copied.
"""
from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

PLAN = [
    ("data/edu.db", [
        ("students", ["id", "name", "created_at"]),
        ("results", ["id", "student_id", "kind", "item_id", "course", "score",
                     "data", "duration", "created_at"]),
        ("submissions", ["id", "student_id", "kind", "item_id", "text", "data",
                         "created_at"]),
    ]),
    ("data/admin.sqlite3", [
        ("admin_config", ["id", "password_hash", "salt", "created_at"]),
        ("admin_sessions", ["token_hash", "csrf", "created_at", "expires_at"]),
        ("content_overrides", ["item_id", "kind", "course", "payload", "revision",
                               "updated_at"]),
        ("student_questions", ["id", "student_id", "student_name", "title", "body",
                               "context", "answer", "created_at", "answered_at"]),
    ]),
]


def database_url() -> str:
    url = (os.environ.get("DATABASE_URL") or "").strip()
    if url:
        return url
    path = ROOT / "data" / "neon-db-url.txt"
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    raise SystemExit("DATABASE_URL topilmadi (env yoki data/neon-db-url.txt)")


def main() -> None:
    os.environ["DATABASE_URL"] = database_url()
    from backend import admin_store, db, pg

    if not pg.enabled():
        raise SystemExit("Postgres ulanishi yoqilmadi")
    db.init_db()
    admin_store.init_db()

    total_copied = total_skipped = 0
    with pg.connect() as conn:
        for rel, tables in PLAN:
            src_path = ROOT / rel
            if not src_path.exists():
                print(f"{rel}: topilmadi, o'tkazib yuborildi")
                continue
            src = sqlite3.connect(f"file:{src_path.as_posix()}?mode=ro", uri=True)
            src.row_factory = sqlite3.Row
            try:
                for table, cols in tables:
                    rows = src.execute(f'SELECT {", ".join(cols)} FROM "{table}"').fetchall()
                    copied = skipped = 0
                    for row in rows:
                        values = tuple(row[c] for c in cols)
                        placeholders = ", ".join("?" * len(cols))
                        cur = conn.execute(
                            f'INSERT INTO "{table}" ({", ".join(cols)}) '
                            f'VALUES ({placeholders}) ON CONFLICT DO NOTHING',
                            values,
                        )
                        if cur.rowcount == 1:
                            copied += 1
                        else:
                            skipped += 1
                    after = conn.execute(f'SELECT COUNT(*) AS n FROM "{table}"').fetchone()["n"]
                    print(f"{rel} :: {table}: manba {len(rows)}, ko'chirildi {copied}, "
                          f"bor edi {skipped}, bazada {after}")
                    total_copied += copied
                    total_skipped += skipped
            finally:
                src.close()
        conn.commit()

    print(f"Jami: {total_copied} yangi qator, {total_skipped} qator bor edi")
    print("Admin paroli ko'chirildi:", admin_store.is_configured())


if __name__ == "__main__":
    main()
