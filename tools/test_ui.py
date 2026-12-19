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
        context.add_init_script("""(() => {
            const Native = window.AudioContext;
            window.__audioContexts = [];
            if (Native) window.AudioContext = class extends Native {
                constructor(...args) { super(...args); window.__audioContexts.push(this); }
            };
        })();""")
        page = context.new_page()
        errors, failed = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("response", lambda response: failed.append((response.status, response.url)) if response.status >= 400 and not response.url.endswith('/api/students/login') else None)
        page.goto(BASE)
        expect(page.locator("#login")).to_be_visible()
        page.locator("#loginName").fill("Browser SQL mobile test")
        page.locator("#loginForm button").click()
        expect(page.locator("#app .hero")).to_be_visible()
        catalog = page.request.get(BASE + "/api/catalog").json()
        courses = {course["id"]: course for course in catalog["courses"]}

        def route(path, ready):
            page.evaluate("path => { location.hash = path; }", path)
            try:
                expect(page.locator(ready).first).to_be_visible()
            except AssertionError:
                print("Route failed:", path, page.url, page.locator('#app').inner_text()[:500], errors)
                raise

        def overflow():
            return page.evaluate("""() => {
                const width = document.documentElement.clientWidth;
                return {width, scroll: document.documentElement.scrollWidth,
                    elements: [...document.querySelectorAll('#app *, .topbar *')]
                      .filter(el => el.getBoundingClientRect().right > width + 1 && el.getClientRects().length)
                      .slice(0, 10).map(el => ({tag:el.tagName, cls:el.className, text:el.textContent.slice(0,60)}))};
            }""")

        expect(page.locator("#sidebar")).to_have_attribute("inert", "")
        page.locator("#menuBtn").click()
        expect(page.locator("#menuBtn")).to_have_attribute("aria-expanded", "true")
        expect(page.locator(".main")).to_have_attribute("inert", "")
        expect(page.locator(".sidebar-close")).to_be_focused()
        page.keyboard.press("Shift+Tab")
        expect(page.locator("#switchProfile")).to_be_focused()
        page.keyboard.press("Tab")
        expect(page.locator(".sidebar-close")).to_be_focused()
        page.keyboard.press("Escape")
        expect(page.locator("#menuBtn")).to_be_focused()
        page.locator("#menuBtn").click()
        page.locator('#nav a[data-nav="vocabulary"]').click()
        expect(page.locator("#menuBtn")).to_have_attribute("aria-expanded", "false")
        expect(page.locator(".vocab-card")).to_have_count(24)
        expect(page.locator("#libraryStats")).to_contain_text("14,564")
        audio_supported = page.evaluate("typeof (window.AudioContext || window.webkitAudioContext) === 'function'")
        if audio_supported:
            expect(page.locator("#musicBtn")).to_have_attribute("data-music-state", "playing")
            assert page.evaluate("window.__audioContexts.some(c => c.state === 'running')")
        else:
            expect(page.locator("#musicBtn")).to_have_attribute("data-music-state", "unavailable")
            expect(page.locator("#musicBtn")).to_be_disabled()
            print("AudioContext absent in this engine build: checking disabled controls, not playback")
        first = page.locator(".vocab-card h2").all_text_contents()
        page.locator("#vocabNext").click()
        expect(page.locator("#vocabPage")).to_contain_text("2 /")
        assert not set(first).intersection(page.locator(".vocab-card h2").all_text_contents())
        page.locator("#vocabQuery").fill("SIGNIFICANT")
        expect(page.locator(".vocab-card h2").first).to_have_text("significant")
        page.locator(".vocab-card details").first.locator("summary").click()
        assert page.locator(".synonym-chip").count() > 1
        synonym = page.locator(".synonym-chip").first.inner_text()
        page.locator(".synonym-chip").first.click()
        expect(page.locator("#vocabQuery")).to_have_value(synonym)
        expect(page.locator("#vocabResults")).to_have_attribute("aria-busy", "false")
        assert page.locator(".vocab-card h2").first.inner_text().startswith(synonym)
        page.locator("#vocabQuery").fill("zzzznotaword")
        expect(page.locator("#vocabResults")).to_contain_text("So'z topilmadi")
        expect(page.locator("#vocabNext")).to_be_disabled()
        page.locator("#resetVocab").click()
        expect(page.locator(".vocab-card")).to_have_count(24)
        page.locator("#vocabLevel").select_option("advanced")
        page.locator("#vocabPos").select_option("v")
        expect(page.locator("#vocabResults")).to_have_attribute("aria-busy", "false")
        expect(page.locator(".vocab-card .vocab-sense .pill").first).to_have_text("Fe'l")
        page.reload()
        expect(page.locator("#vocabLevel")).to_have_value("advanced")
        expect(page.locator("#vocabPos")).to_have_value("v")
        expect(page.locator(".vocab-card")).to_have_count(24)
        page.locator("#resetVocab").click()
        expect(page.locator("#vocabCount")).to_have_text("14,564 so'z")

        if audio_supported:
            page.locator("#vocabQuery").click()
            expect(page.locator("#musicBtn")).to_have_attribute("data-music-state", "playing")
            page.evaluate("document.dispatchEvent(new CustomEvent('eduprep:speech', {detail:{active:true}}))")
            expect(page.locator("#musicBtn")).to_have_attribute("data-music-state", "paused")
            page.wait_for_function("window.__audioContexts.every(c => c.state === 'suspended')")
            page.evaluate("document.dispatchEvent(new CustomEvent('eduprep:speech', {detail:{active:false}}))")
            expect(page.locator("#musicBtn")).to_have_attribute("data-music-state", "playing")
            page.locator("#musicBtn").click()
            expect(page.locator("#musicBtn")).to_have_attribute("data-music-state", "off")
            page.reload()
            expect(page.locator("#musicBtn")).to_have_attribute("data-music-state", "off")
            expect(page.locator(".vocab-card")).to_have_count(24)
            assert page.evaluate("window.__audioContexts.length === 0")
            page.locator("#musicBtn").click()
            expect(page.locator("#musicBtn")).to_have_attribute("data-music-state", "playing")
            page.locator("#musicVolume").fill("0")
            expect(page.locator("#musicBtn")).to_have_attribute("data-music-state", "muted")
            page.locator("#musicVolume").fill("15")
            expect(page.locator("#musicBtn")).to_have_attribute("data-music-state", "playing")

        routes = [
            ("/home", ".hero"), ("/course/sat", ".stage"), ("/course/ielts", ".stage"),
            ("/lesson/" + courses["sat"]["lessons"][0]["id"], ".q-card"),
            ("/lesson/" + courses["ielts"]["lessons"][0]["id"], ".q-card"),
            ("/mock/" + courses["sat"]["mocks"][0]["id"], "#startBtn"),
            ("/mock/" + courses["ielts"]["mocks"][0]["id"], "#startBtn"),
            ("/speaking", ".chat-wrap"), ("/writing", ".editor"),
            ("/settings", "#app .card"), ("/progress", "#app .card"),
            ("/vocabulary", ".vocab-card"),
        ]
        for width in (320, 375, 390, 768, 1280):
            page.set_viewport_size({"width": width, "height": 844})
            for path, ready in routes:
                route(path, ready)
                if path.startswith("/mock/"):
                    expect(page.locator("#musicBtn")).to_have_attribute("data-music-state", "paused" if audio_supported else "unavailable")
                    page.locator("#startBtn").click()
                    expect(page.locator("#runner")).to_be_visible()
                dimensions = overflow()
                assert dimensions["scroll"] <= dimensions["width"] + 1, (width, path, dimensions)
                if path == "/speaking":
                    expect(page.locator("#musicBtn")).to_have_attribute("data-music-state", "paused" if audio_supported else "unavailable")
            if width in (390, 1280):
                page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
                page.screenshot(path=str(OUTPUT / f"vocabulary-{browser_name}-{width}.png"), full_page=False)
            print(f"PASS: {width}px, {len(routes)} routes, no horizontal overflow")

        page.set_viewport_size({"width": 390, "height": 844})
        route("/home", ".hero")
        page.locator("#menuBtn").click()
        page.set_viewport_size({"width": 1280, "height": 844})
        expect(page.locator("#sidebar")).not_to_have_attribute("inert", "")
        expect(page.locator(".main")).not_to_have_attribute("inert", "")
        expect(page.locator("body")).not_to_have_class("mobile-nav-open")
        route("/vocabulary", ".vocab-card")
        page.locator("#themeBtn").click()
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        expect(page.locator("body")).to_have_css("background-color", "rgb(8, 13, 24)")
        expect(page.locator("body")).to_have_css("color", "rgb(233, 238, 251)")
        page.screenshot(path=str(OUTPUT / f"vocabulary-{browser_name}-dark.png"))
        page.locator("#themeBtn").click()
        notices = page.locator('#vocabSources a').evaluate_all("els => els.map(a => a.href)")
        assert len(notices) == 3
        for url in notices:
            assert page.request.get(url).status == 200

        page.route("**/api/vocabulary?*", lambda request: request.abort())
        page.locator("#vocabQuery").fill("benefit")
        expect(page.locator("[data-retry]")).to_be_visible()
        page.unroute("**/api/vocabulary?*")
        page.locator("[data-retry]").click()
        expect(page.locator(".vocab-card h2").first).to_have_text("benefit")
        assert not errors, errors
        assert not failed, failed
        print("PASS: search, synonyms, filters, pagination, empty/error retry, source notices, music and drawer")
        context.close()
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run against an isolated test server on port 8001, not the learner database")
    parser.add_argument("--browser", choices=("chrome", "webkit"), default="chrome")
    main(parser.parse_args().browser)
