"""Collect every visible UI string (text nodes + placeholder/title/aria-label) across app states."""
from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:8001"
OUT = Path(__file__).resolve().parent / ".cache" / "dom_strings.json"

COLLECT = """() => {
  const out = new Set();
  const skip = new Set(['SCRIPT','STYLE','TEXTAREA','INPUT','CODE','PRE']);
  const walker = document.createTreeWalker(document.body,
    NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, {
      acceptNode(n) {
        if (n.nodeType === 3) return NodeFilter.FILTER_ACCEPT;
        if (skip.has(n.tagName) || n.hasAttribute('data-no-translate')) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_SKIP;
      }});
  let node = walker.nextNode();
  while (node) {
    if (node.nodeType === 3) {
      const t = node.nodeValue.trim();
      if (t) out.add(t);
    } else {
      for (const a of ['placeholder','title','aria-label']) {
        const v = node.getAttribute(a);
        if (v && v.trim()) out.add(v.trim());
      }
    }
    node = walker.nextNode();
  }
  if (document.title) out.add(document.title);
  return [...out];
}"""


def main():
    strings: dict[str, set[str]] = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()
        page.on("pageerror", lambda e: print("pageerror:", e))

        def snap(label):
            for s in page.evaluate(COLLECT):
                strings.setdefault(s, set()).add(label)

        def step(label, fn):
            try:
                fn()
            except Exception as err:  # keep collecting even if one state is unreachable
                print("SKIP", label, type(err).__name__, str(err)[:160])
            snap(label)

        page.goto(BASE)
        expect(page.locator("#login")).to_be_visible()
        snap("login")
        step("login-error", lambda: (page.locator("#loginName").fill("A"),
                                     page.locator("#loginForm button").click(),
                                     expect(page.locator("#loginError")).to_be_visible()))
        step("login-ok", lambda: (page.locator("#loginName").fill("Collector"),
                                  page.locator("#loginForm button").click(),
                                  expect(page.locator("#app .hero")).to_be_visible()))
        catalog = page.request.get(BASE + "/api/catalog").json()
        courses = {c["id"]: c for c in catalog["courses"]}

        def route(path, ready):
            page.evaluate("p => { location.hash = p; }", path)
            expect(page.locator(ready).first).to_be_visible(timeout=15000)

        step("home", lambda: route("/home", ".hero"))
        step("course-sat", lambda: route("/course/sat", ".stage"))
        step("course-ielts", lambda: route("/course/ielts", ".stage"))

        lesson_id = courses["sat"]["lessons"][0]["id"]
        step("lesson", lambda: route("/lesson/" + lesson_id, ".q-card"))
        step("lesson-answered", lambda: page.locator(".opt").first.click())
        step("lesson-submit", lambda: (page.locator("#submitBtn").click(),
                                       expect(page.locator(".result-hero")).to_be_visible()))

        mock_id = courses["ielts"]["mocks"][0]["id"]
        step("mock-intro", lambda: route("/mock/" + mock_id, "#startBtn"))
        step("mock-runner", lambda: (page.locator("#startBtn").click(),
                                     expect(page.locator("#runner")).to_be_visible()))
        step("mock-submit-dialog", lambda: page.locator("#submitBtn").click())
        step("mock-submitted", lambda: (page.locator('[data-ok]').first.click(),
                                        expect(page.locator(".result-hero")).to_be_visible()))

        step("speaking", lambda: route("/speaking", ".chat-wrap"))
        step("speaking-started", lambda: (page.locator("#topicList button, #topicList .topic").first.click(),
                                          page.wait_for_timeout(800)))
        step("speaking-answer", lambda: (page.locator("#answerInput").fill("I think technology helps students learn faster."),
                                          page.locator("#sendBtn").click(),
                                          page.wait_for_timeout(2500)))
        step("speaking-finish", lambda: page.locator("#finishBtn").click())

        step("writing", lambda: route("/writing", ".editor"))
        step("writing-empty", lambda: (page.locator("#checkBtn").click(), page.wait_for_timeout(600)))
        step("writing-checked", lambda: (page.locator("#essay").fill(
            "Technology plays a major role in modern education. Students use online resources to study. "
            "However, teachers remain important because they guide learners. In conclusion, a balance is needed."),
            page.locator("#checkBtn").click(), page.wait_for_timeout(3000)))
        step("writing-clear", lambda: page.locator("#clearBtn").click())

        step("progress", lambda: route("/progress", "#app .card"))
        step("settings", lambda: route("/settings", "#app .card"))
        step("settings-saved", lambda: page.locator("#saveAi").click())
        step("settings-clear", lambda: page.locator("#clearAi").click())
        step("settings-switch", lambda: (page.locator('[data-ok]').count() and page.locator('[data-cancel]').first.click()))
        step("settings-voice", lambda: page.locator("#voiceTest").click())

        step("vocabulary", lambda: route("/vocabulary", ".vocab-card"))
        step("vocabulary-empty", lambda: (page.locator("#vocabQuery").fill("zzzznotaword"),
                                          expect(page.locator("#vocabResults")).to_contain_text("topilmadi")))
        step("vocabulary-filters", lambda: (page.locator("#resetVocab").click(),
                                            page.locator("#vocabLevel").select_option("advanced"),
                                            page.locator("#vocabPos").select_option("v"),
                                            page.wait_for_timeout(800)))
        step("vocabulary-details", lambda: page.locator(".vocab-card details summary").first.click())

        step("questions", lambda: route("/questions", "#askForm"))
        step("questions-sent", lambda: (page.locator("#askTitle").fill("Listening savoli"),
                                        page.locator("#askBody").fill("Raqamlarni eshitib qololmayapman."),
                                        page.locator("#askForm button").click(),
                                        page.wait_for_timeout(1200)))

        step("admin-auth", lambda: route("/admin", "#adminAuth"))
        step("admin-panel", lambda: (page.locator("#adminPass").fill("collector-pass-1"),
                                     page.locator("#adminPass2").fill("collector-pass-1") if page.locator("#adminPass2").count() else None,
                                     page.locator("#adminAuth button").click(),
                                     expect(page.locator("#adminNew")).to_be_visible()))
        step("admin-editor", lambda: page.locator("#adminNew").click())
        step("admin-questions", lambda: (page.locator('[data-tab="questions"]').click(),
                                         page.wait_for_timeout(600)))

        step("music", lambda: (route("/home", ".hero"), page.locator("#musicBtn").click(), page.wait_for_timeout(500)))
        step("music-off", lambda: page.locator("#musicBtn").click())
        step("theme", lambda: page.locator("#themeBtn").click())
        step("drawer", lambda: (page.set_viewport_size({"width": 390, "height": 844}),
                                page.locator("#menuBtn").click(), page.wait_for_timeout(400)))

        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps({k: sorted(v) for k, v in sorted(strings.items(), key=lambda kv: kv[0].lower())},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        print(len(strings), "unique strings ->", OUT)
        browser.close()


if __name__ == "__main__":
    main()
