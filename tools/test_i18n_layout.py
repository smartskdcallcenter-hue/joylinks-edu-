from __future__ import annotations

from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:8001"
OUTPUT = Path(__file__).resolve().parent / ".cache"

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE)
    page.locator("#loginName").fill("i18n layout test")
    page.locator("#loginForm button").click()
    expect(page.locator("#app .hero")).to_be_visible()

    catalog = page.request.get(BASE + "/api/catalog").json()
    courses = {course["id"]: course for course in catalog["courses"]}
    routes = [
        ("/home", ".hero"), ("/course/sat", ".stage"), ("/course/ielts", ".stage"),
        ("/lesson/" + courses["sat"]["lessons"][0]["id"], ".q-card"),
        ("/mock/" + courses["sat"]["mocks"][0]["id"], "#startBtn"),
        ("/speaking", ".chat-wrap"), ("/writing", ".editor"),
        ("/settings", "#app .card"), ("/progress", "#app .card"),
        ("/vocabulary", ".vocab-card"), ("/questions", "#askForm"),
    ]

    def overflow():
        return page.evaluate("""() => {
            const width = document.documentElement.clientWidth;
            return {width, scroll: document.documentElement.scrollWidth,
                elements: [...document.querySelectorAll('#app *, .topbar *')]
                  .filter(el => el.getBoundingClientRect().right > width + 1 && el.getClientRects().length)
                  .slice(0, 8).map(el => ({tag: el.tagName, cls: el.className, text: el.textContent.slice(0, 60)}))};
        }""")

    for lang in ("en", "ru"):
        page.locator("[data-lang-select]:visible").first.select_option(lang)
        for width in (320, 390, 1280):
            page.set_viewport_size({"width": width, "height": 844})
            for path, ready in routes:
                page.evaluate("value => { location.hash = value; }", path)
                expect(page.locator(ready).first).to_be_visible()
                dims = overflow()
                assert dims["scroll"] <= dims["width"] + 1, (lang, width, path, dims)
        page.set_viewport_size({"width": 390, "height": 844})
        page.evaluate("location.hash = '/home'")
        expect(page.locator(".hero")).to_be_visible()
        page.screenshot(path=str(OUTPUT / f"i18n-{lang}-390.png"), full_page=False)
        print(f"PASS: {lang}, 11 routes x 3 widths, no horizontal overflow")

    assert not errors, errors
    browser.close()
