"""Capture Joylinks Edu product screenshots for the pitch deck.

Runs against the isolated server on :8001 (copied databases), never the real data/edu.db.
"""
import json
import sqlite3
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "content" / "library.sqlite3"


def mock_answer_key(source_id):
    con = sqlite3.connect(f"file:{LIB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    row = con.execute("SELECT payload FROM learning_items WHERE source_id=?", (source_id,)).fetchone()
    con.close()
    payload = json.loads(row["payload"])
    return [(q["id"], int(q["answer"]), len(q["options"])) for s in payload["sections"] for q in s["questions"]]

BASE = "http://127.0.0.1:8001/"
OUT = Path(__file__).resolve().parent.parent / "presentation" / "shots"
OUT.mkdir(parents=True, exist_ok=True)

DESKTOP = {"width": 1440, "height": 900}
PHONE = {"width": 390, "height": 844}


def login(page, name="Humoyun"):
    page.goto(BASE, wait_until="networkidle")
    if page.locator("#login").is_visible():
        page.fill("#loginName", name)
        page.click("#loginForm button[type=submit]")
    page.wait_for_selector("#shell:not(.hidden)", timeout=15000)
    page.wait_for_timeout(700)


def route(page, path):
    page.evaluate(f"location.hash = {path!r}")
    page.wait_for_timeout(900)


def answer_mock(page, source_id):
    key = mock_answer_key(source_id)
    wrong_at = {2, 6, 10, 14, 18, 22, 26, 29}
    picks = []
    for i, (qid, answer, n_opts) in enumerate(key):
        picks.append((qid, (answer + 1) % n_opts if i in wrong_at else answer))
    page.evaluate(
        """(picks) => {
            for (const [qid, pick] of picks) {
                const el = document.querySelector(`input[name="${CSS.escape(qid)}"][value="${pick}"]`);
                if (!el) continue;
                el.checked = true;
                el.dispatchEvent(new Event('change', { bubbles: true }));
            }
        }""",
        picks,
    )


def shot(page, name):
    page.screenshot(path=str(OUT / f"{name}.png"))
    print("shot", name, flush=True)


def desktop_shots(p, browser):
    ctx = browser.new_context(viewport=DESKTOP, device_scale_factor=1.5)
    page = ctx.new_page()
    page.add_init_script("try{localStorage.setItem('eduprep-theme','light')}catch(e){}")
    login(page)

    route(page, "#/home")
    shot(page, "01-home")

    route(page, "#/course/sat")
    shot(page, "02-course-sat")

    route(page, "#/lesson/sat-math-1")
    page.wait_for_selector(".lesson-split", timeout=10000)
    shot(page, "03-lesson-sat")

    route(page, "#/lesson/ir-headings")
    page.wait_for_timeout(600)
    shot(page, "04-lesson-ielts")

    route(page, "#/mock/sat-mock-1")
    page.click("#startBtn")
    page.wait_for_selector("#runner:not(.hidden)", timeout=10000)
    page.wait_for_timeout(800)
    shot(page, "05-mock-runner")

    page.locator(".pane-quiz .q-card").first.scroll_into_view_if_needed()
    page.wait_for_timeout(500)
    shot(page, "05b-mock-question")
    card = page.locator(".pane-quiz .q-card").first.bounding_box()
    page.screenshot(
        path=str(OUT / "05c-question-card.png"),
        clip={"x": card["x"] - 12, "y": card["y"] - 12, "width": card["width"] + 24, "height": card["height"] + 24},
    )
    print("shot 05c-question-card", flush=True)

    answer_mock(page, "sat-mock-1")
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(400)
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(400)
    page.click("#submitBtn")
    page.wait_for_selector("#app", timeout=15000)
    page.wait_for_timeout(1800)
    shot(page, "06-result")

    route(page, "#/speaking")
    shot(page, "07-speaking")

    route(page, "#/writing")
    shot(page, "08-writing")

    route(page, "#/vocabulary")
    shot(page, "09-vocabulary")

    route(page, "#/progress")
    page.wait_for_timeout(900)
    shot(page, "10-progress")

    ctx.close()


def phone_shots(browser):
    ctx = browser.new_context(viewport=PHONE, device_scale_factor=3, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.add_init_script("try{localStorage.setItem('eduprep-theme','light')}catch(e){}")
    login(page, "Humoyun")

    route(page, "#/home")
    shot(page, "11-phone-home")

    route(page, "#/mock/sat-mock-1")
    page.click("#startBtn")
    page.wait_for_selector("#runner:not(.hidden)", timeout=10000)
    page.wait_for_timeout(800)
    shot(page, "12-phone-mock")
    answer_mock(page, "sat-mock-1")
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(400)
    page.click("#submitBtn")
    page.wait_for_selector("#app", timeout=15000)
    page.wait_for_timeout(1500)

    route(page, "#/writing")
    shot(page, "13-phone-writing")

    route(page, "#/progress")
    page.wait_for_timeout(900)
    shot(page, "14-phone-progress")

    ctx.close()


def phone_dark_shot(browser):
    ctx = browser.new_context(viewport=PHONE, device_scale_factor=3, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.add_init_script("try{localStorage.setItem('eduprep-theme','dark')}catch(e){}")
    login(page, "Humoyun")
    route(page, "#/home")
    shot(page, "15-phone-telegram")
    ctx.close()


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        desktop_shots(p, browser)
        phone_shots(browser)
        phone_dark_shot(browser)
        browser.close()


if __name__ == "__main__":
    main()
