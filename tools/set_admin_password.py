"""Set the admin password on the configured database (local SQLite or Neon).

    .venv/Scripts/python.exe tools/set_admin_password.py 955430008

DATABASE_URL is read from the environment, otherwise from .env.vercel.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def database_url() -> str:
    url = (os.environ.get("DATABASE_URL") or "").strip()
    if url:
        return url
    env_file = ROOT / ".env.vercel"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("DATABASE_URL="):
                return line.partition("=")[2].strip()
    return ""


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Foydalanish: python tools/set_admin_password.py <parol>")
    password = sys.argv[1]
    url = database_url()
    if url:
        os.environ["DATABASE_URL"] = url

    from backend import admin_store, db, pg

    db.init_db()
    admin_store.init_db()
    changed = admin_store.change_password(password)
    if not changed:
        admin_store.set_password(password)
    print("Baza:", "Neon/Postgres" if pg.enabled() else "lokal SQLite")
    print("Admin paroli o'rnatildi:", admin_store.verify_password(password))


if __name__ == "__main__":
    main()
