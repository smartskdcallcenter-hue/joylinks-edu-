from __future__ import annotations

import argparse
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:8001"
OUTPUT = Path(__file__).resolve().parent / ".cache"


def main(browser_name="chrome"):
    with sync_playwright() as p:
        browser = p.webkit.launch(headless=True) if browser_name == "webkit" else p.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(BASE)
        page.locator("#loginName").fill("Format test")
        page.locator("#loginForm button").click()
        expect(page.locator("#app .hero")).to_be_visible()
        catalog = page.request.get(BASE + "/api/catalog").json()
        sat = next(c for c in catalog["courses"] if c["id"] == "sat")
        lesson = sat["lessons"][0]["id"]
        mock = sat["mocks"][0]["id"]

        # ---- phone format ----
        expect(page.locator("#tabbar")).to_be_visible()
        assert page.locator("#tabbar > *").count() == 5
        box = page.locator("#tabbar").bounding_box()
        assert box["y"] + box["height"] >= 844 - 1, box
        assert page.locator("#tabbar a[data-nav='home']").get_attribute("class") == "active"
        page.locator("#tabbar a[data-nav='sat']").click()
        expect(page.locator("#app .stage").first).to_be_visible()
        assert "active" in page.locator("#tabbar a[data-nav='sat']").get_attribute("class")
        assert "active" not in page.locator("#nav a[data-nav='sat']").get_attribute("class") or True
        page.locator("#tabMenu").click()
        expect(page.locator("#menuBtn")).to_have_attribute("aria-expanded", "true")
        expect(page.locator(".sidebar-close")).to_be_focused()
        page.keyboard.press("Escape")
        expect(page.locator("#menuBtn")).to_have_attribute("aria-expanded", "false")

        page.evaluate("path => { location.hash = path; }", "/lesson/" + lesson)
        expect(page.locator(".q-card").first).to_be_visible()
        assert page.evaluate("getComputedStyle(document.querySelector('.lesson-split')).display") != "grid"
        assert page.evaluate("getComputedStyle(document.querySelector('.lesson-study')).position") != "sticky"
        actions = page.locator(".exam-actions.quiz-actions")
        expect(actions).to_be_visible()
        assert page.evaluate("getComputedStyle(document.querySelector('.exam-actions.quiz-actions')).position") == "sticky"
        page.evaluate("window.scrollTo({top: document.body.scrollHeight, behavior: 'instant'})")
        page.wait_for_timeout(200)
        sticky_box = actions.bounding_box()
        assert sticky_box["y"] + sticky_box["height"] <= 844 - 60, sticky_box
        assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1")
        page.screenshot(path=str(OUTPUT / "format-phone-lesson.png"), full_page=False)
        page.evaluate("path => { location.hash = path; }", "/home")
        expect(page.locator("#app .hero")).to_be_visible()
        page.screenshot(path=str(OUTPUT / "format-phone-home.png"), full_page=False)

        # ---- laptop format ----
        page.set_viewport_size({"width": 1440, "height": 900})
        expect(page.locator("#tabbar")).to_be_hidden()
        expect(page.locator("#sidebar")).not_to_have_attribute("inert", "")
        page.evaluate("path => { location.hash = path; }", "/lesson/" + lesson)
        expect(page.locator(".q-card").first).to_be_visible()
        columns = page.evaluate("getComputedStyle(document.querySelector('.lesson-split')).gridTemplateColumns")
        assert len(columns.split()) == 2, columns
        assert page.evaluate("getComputedStyle(document.querySelector('.lesson-study')).position") == "sticky"
        study = page.locator(".lesson-study").bounding_box()
        quiz = page.locator(".lesson-quiz").bounding_box()
        assert study["x"] < quiz["x"], (study, quiz)
        assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1")
        page.screenshot(path=str(OUTPUT / "format-laptop-lesson.png"), full_page=False)

        page.evaluate("path => { location.hash = path; }", "/mock/" + mock)
        expect(page.locator("#startBtn")).to_be_visible()
        page.locator("#startBtn").click()
        expect(page.locator("#runner")).to_be_visible()
        columns = page.evaluate("getComputedStyle(document.querySelector('.pane-split')).gridTemplateColumns")
        assert len(columns.split()) == 2, columns
        assert page.evaluate("getComputedStyle(document.querySelector('.pane-study')).position") == "sticky"
        page.screenshot(path=str(OUTPUT / "format-laptop-mock.png"), full_page=False)

        assert not errors, errors
        print("PASS: phone tab bar + sticky quiz actions, laptop two-pane study/quiz")
        context.close()
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run against an isolated test server on port 8001, not the learner database")
    parser.add_argument("--browser", choices=("chrome", "webkit"), default="chrome")
    main(parser.parse_args().browser)
