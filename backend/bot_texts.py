"""Telegram texts shared by the local polling bot and the Vercel webhook."""

MENU_TEXT = "Joylinks Edu"
BUTTON_TEXT = "🚀 Joylinks Edu'ni ochish"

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
FALLBACK = "Ilovani ochish uchun pastdagi tugmani bosing 👇"

COMMANDS = [
    {"command": "start", "description": "Joylinks Edu'ni ochish"},
    {"command": "help", "description": "Yordam"},
]


def keyboard(url: str) -> dict | None:
    if not url:
        return None
    return {"inline_keyboard": [[{"text": BUTTON_TEXT, "web_app": {"url": url}}]]}
