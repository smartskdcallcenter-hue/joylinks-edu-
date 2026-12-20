"""Telegram webhook for the Vercel deployment.

The local bot (bot/bot.py) polls Telegram and keeps a Cloudflare tunnel alive.
On Vercel there is no long-running process and the URL is permanent, so Telegram
pushes updates here instead. Set the webhook once with tools/set_webhook.py.
"""
from __future__ import annotations

import hmac
import os
import re

import httpx
from fastapi import APIRouter, Header, HTTPException, Request

from .bot_texts import FALLBACK, HELP, WELCOME, keyboard

router = APIRouter(prefix="/api/telegram", tags=["telegram"])


def webapp_url() -> str:
    return (os.environ.get("WEBAPP_URL") or "").strip().rstrip("/")


async def _send(chat_id: int, text: str, reply_markup: dict | None) -> None:
    token = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    if not token:
        return
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "Markdown"}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        async with httpx.AsyncClient(timeout=15, trust_env=False) as client:
            await client.post(f"https://api.telegram.org/bot{token}/sendMessage", json=payload)
    except Exception:  # noqa: BLE001 - a failed reply must not break the webhook
        pass


@router.post("/webhook")
async def webhook(request: Request,
                  x_telegram_bot_api_secret_token: str | None = Header(default=None)):
    secret = (os.environ.get("TELEGRAM_WEBHOOK_SECRET") or "").strip()
    if not secret or not x_telegram_bot_api_secret_token:
        raise HTTPException(403, "Ruxsat etilmagan.")
    if not hmac.compare_digest(x_telegram_bot_api_secret_token, secret):
        raise HTTPException(403, "Ruxsat etilmagan.")

    update = await request.json()
    message = update.get("message") or {}
    chat_id = (message.get("chat") or {}).get("id")
    if not chat_id:
        return {"ok": True}

    text = (message.get("text") or "").strip()
    command = re.split(r"\s|@", text, maxsplit=1)[0].lower() if text else ""
    url = webapp_url()
    if command == "/start":
        await _send(chat_id, WELCOME, keyboard(url))
    elif command == "/help":
        await _send(chat_id, HELP, keyboard(url))
    elif text:
        await _send(chat_id, FALLBACK, keyboard(url))
    return {"ok": True}
