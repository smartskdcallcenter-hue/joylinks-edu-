"""Point Telegram at the deployed site (webhook + Mini App menu button).

Run once after deploying to Vercel:

    WEBAPP_URL=https://your-app.vercel.app \
    TELEGRAM_WEBHOOK_SECRET=... \
    .venv/Scripts/python.exe tools/set_webhook.py

The token is read from TELEGRAM_BOT_TOKEN or bot/.env. While a webhook is set,
the local polling bot (bot/bot.py) must stay stopped.
"""
from __future__ import annotations

import json
import os
import secrets
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend import bot_texts  # noqa: E402


def load_env() -> None:
    path = ROOT / "bot" / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def client() -> httpx.Client:
    proxy = (os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or "").strip()
    return httpx.Client(timeout=30, trust_env=False, proxy=proxy or None)


def call(api: str, method: str, payload: dict) -> dict:
    with client() as http:
        data = http.post(f"{api}/{method}", json=payload).json()
    if not data.get("ok"):
        raise SystemExit(f"{method} rejected: {data.get('description')}")
    return data


def main() -> None:
    load_env()
    token = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    url = (os.environ.get("WEBAPP_URL") or "").strip().rstrip("/")
    secret = (os.environ.get("TELEGRAM_WEBHOOK_SECRET") or "").strip()
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN topilmadi (bot/.env yoki env orqali bering)")
    if not url.startswith("https://"):
        raise SystemExit("WEBAPP_URL https:// bilan boshlanishi kerak")
    if not secret:
        secret = secrets.token_urlsafe(32)
        print("TELEGRAM_WEBHOOK_SECRET yangi yaratildi — Vercel env'iga qo'shing:")
        print(secret)

    api = f"https://api.telegram.org/bot{token}"
    hook = call(api, "setWebhook", {
        "url": f"{url}/api/telegram/webhook",
        "secret_token": secret,
        "allowed_updates": ["message"],
        "drop_pending_updates": True,
    })
    print("webhook:", hook["result"])
    call(api, "setChatMenuButton", {
        "menu_button": {"type": "web_app", "text": bot_texts.MENU_TEXT,
                        "web_app": {"url": url}},
    })
    call(api, "setMyCommands", {"commands": bot_texts.COMMANDS})
    print("menyu tugmasi va buyruqlar yangilandi:", url)
    with client() as http:
        info = http.get(f"{api}/getWebhookInfo").json()
    print("getWebhookInfo:", json.dumps(info.get("result", {}), ensure_ascii=False))


if __name__ == "__main__":
    main()
