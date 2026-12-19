"""Telegram bot that opens Joylinks Edu as a Mini App.

Run from the repo root:  .venv/Scripts/python.exe bot/bot.py

The bot needs a public HTTPS URL for the Mini App. If WEBAPP_URL is not set,
it starts a Cloudflare quick tunnel (cloudflared) to the local server and keeps
it alive, re-registering the Telegram menu button whenever the URL changes.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent

WELCOME = (
    "👋 *Joylinks Edu* — SAT va IELTS tayyorlov\n\n"
    "Noldan darslar, mock imtihonlar, speaking, yozish va lug'at — hammasi shu yerda.\n"
    "Ilovani ochish uchun pastdagi tugmani bosing."
)
HELP = (
    "Ilova Telegram ichida ochiladi — alohida sayt ochish shart emas.\n\n"
    "• /start — ilovani ochish tugmasi\n"
    "• Pastdagi *Joylinks Edu* menyu tugmasi ham ilovani ochadi\n\n"
    "Progress Telegram ismingiz bilan saqlanadi."
)
READY_LATER = "Ilova hozir ulanmoqda, 10-15 soniyadan keyin yana /start bering."

STATE = {"url": ""}
API = ""


def http_client(timeout: float = 70) -> httpx.Client:
    # trust_env=False: NO_PROXY containing "[::1]" crashes httpx's URLPattern parser
    proxy = (os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or "").strip()
    return httpx.Client(timeout=timeout, trust_env=False, proxy=proxy or None)


def load_env() -> None:
    path = Path(__file__).resolve().parent / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def cloudflared_binary() -> str:
    local = ROOT / "tools" / "bin" / "cloudflared.exe"
    if local.exists():
        return str(local)
    return "cloudflared"


def open_tunnel(port: str) -> tuple[subprocess.Popen, str]:
    cmd = [cloudflared_binary(), "tunnel", "--no-autoupdate",
           "--url", f"http://127.0.0.1:{port}"]
    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL, text=True, bufsize=1,
    )
    deadline = time.time() + 60
    url = ""
    while time.time() < deadline:
        line = proc.stdout.readline() if proc.stdout else ""
        if not line:
            if proc.poll() is not None:
                break
            time.sleep(0.2)
            continue
        print(line.rstrip(), flush=True)
        match = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", line)
        if match:
            url = match.group(0)
            break
    if not url:
        proc.terminate()
        raise RuntimeError("tunnel URL topilmadi")
    threading.Thread(target=_drain, args=(proc,), daemon=True).start()
    return proc, url


def _drain(proc: subprocess.Popen) -> None:
    if not proc.stdout:
        return
    for line in proc.stdout:
        text = line.rstrip()
        if text:
            print("[tunnel]", text, flush=True)


def register_webapp(url: str) -> bool:
    payload = {"menu_button": {"type": "web_app", "text": "Joylinks Edu", "web_app": {"url": url}}}
    try:
        with http_client(20) as client:
            data = client.post(f"{API}/setChatMenuButton", json=payload).json()
        if not data.get("ok"):
            print("setChatMenuButton rejected:", data.get("description"), flush=True)
            return False
        return True
    except Exception as exc:  # noqa: BLE001 - network errors must not kill the bot
        print("setChatMenuButton error:", exc, flush=True)
        return False


def keep_menu_button() -> None:
    while True:
        time.sleep(60)
        url = STATE["url"]
        if url:
            register_webapp(url)


def tunnel_loop(port: str) -> None:
    while True:
        try:
            proc, url = open_tunnel(port)
        except Exception as exc:  # noqa: BLE001
            print("tunnel error:", exc, flush=True)
            time.sleep(5)
            continue
        STATE["url"] = url
        print("Mini App:", url, flush=True)
        for _ in range(10):
            if register_webapp(url):
                break
            time.sleep(6)
        proc.wait()
        STATE["url"] = ""
        print("tunnel closed, reconnecting...", flush=True)
        time.sleep(3)


def keyboard() -> dict | None:
    url = STATE["url"]
    if not url:
        return None
    return {"inline_keyboard": [[{"text": "🚀 Joylinks Edu'ni ochish", "web_app": {"url": url}}]]}


def send(chat_id: int, text: str, reply_markup: dict | None = None) -> None:
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "Markdown"}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        with http_client(20) as client:
            client.post(f"{API}/sendMessage", json=payload)
    except Exception as exc:  # noqa: BLE001
        print("sendMessage error:", exc, flush=True)


def main() -> None:
    load_env()
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN topilmadi (bot/.env yoki env orqali bering)")
    global API
    API = f"https://api.telegram.org/bot{token}"
    port = os.environ.get("EDUPREP_PORT", "8000")

    with http_client() as client:
        me = client.get(f"{API}/getMe").json()
        if not me.get("ok"):
            raise SystemExit(f"Token ishlamayapti: {me.get('description')}")
        username = me["result"].get("username", "")
        print("Bot:", "@" + username, flush=True)

        client.post(f"{API}/setMyCommands", json={"commands": [
            {"command": "start", "description": "Joylinks Edu'ni ochish"},
            {"command": "help", "description": "Yordam"},
        ]})
        direct = os.environ.get("WEBAPP_URL", "").strip()
        if direct:
            STATE["url"] = direct
            register_webapp(direct)
            print("Mini App:", direct, flush=True)
        else:
            threading.Thread(target=tunnel_loop, args=(port,), daemon=True).start()
            threading.Thread(target=keep_menu_button, daemon=True).start()

        offset = None
        stale = client.get(f"{API}/getUpdates", params={"offset": -1, "timeout": 0}).json()
        for update in stale.get("result", []):
            offset = update["update_id"] + 1
        while True:
            try:
                params = {"timeout": 50}
                if offset is not None:
                    params["offset"] = offset
                # fresh connection per poll: the local proxy drops keep-alive sockets
                with http_client(70) as poll:
                    data = poll.get(f"{API}/getUpdates", params=params).json()
            except Exception as exc:  # noqa: BLE001
                print("polling error:", exc, flush=True)
                time.sleep(3)
                continue
            for update in data.get("result", []):
                offset = update["update_id"] + 1
                message = update.get("message") or {}
                chat_id = (message.get("chat") or {}).get("id")
                text = (message.get("text") or "").strip()
                if not chat_id:
                    continue
                command = re.split(r"\s|@", text, maxsplit=1)[0].lower() if text else ""
                if command == "/start":
                    send(chat_id, WELCOME, keyboard() or {"inline_keyboard": []})
                    if not STATE["url"]:
                        time.sleep(0.5)
                        send(chat_id, READY_LATER)
                elif command == "/help":
                    send(chat_id, HELP, keyboard())
                elif text:
                    send(chat_id, "Ilovani ochish uchun pastdagi tugmani bosing 👇", keyboard())


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
