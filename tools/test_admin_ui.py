from __future__ import annotations

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:8001"

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(BASE)
    page.locator("#loginName").fill("Admin flow test")
    page.locator("#loginForm button").click()
    expect(page.locator("#app .hero")).to_be_visible()

    page.evaluate("location.hash = '/admin'")
    expect(page.locator("#adminAuth")).to_be_visible()
    page.locator("#adminPass").fill("admin-flow-test-1")
    if page.locator("#adminPass2").count():
        page.locator("#adminPass2").fill("admin-flow-test-1")
    page.locator("#adminAuth button").click()
    expect(page.locator("#adminNew")).to_be_visible()

    page.locator("#adminNew").click()
    expect(page.locator("#saveItem")).to_be_visible()
    page.locator('[data-f="id"]').fill("sat-flow-1")
    page.locator('[data-f="title"]').fill("Flow test darsi")
    page.locator('[data-qf="prompt"]').first.fill("2 + 2 = ?")
    page.locator("[data-opt]").nth(0).fill("3")
    page.locator("[data-opt]").nth(1).fill("4")
    page.locator('[data-ans][value="1"]').first.check()
    page.locator("#saveItem").click()
    expect(page.locator(".admin-item", has_text="Flow test darsi")).to_be_visible()

    page.evaluate("location.hash = '/questions'")
    expect(page.locator("#askForm")).to_be_visible()
    page.locator("#askTitle").fill("Listening savoli")
    page.locator("#askBody").fill("Raqamlarni eshitib qololmayapman, nima qilay?")
    page.locator("#askForm button").click()
    expect(page.locator(".admin-item", has_text="Listening savoli")).to_be_visible()

    page.evaluate("location.hash = '/admin'")
    expect(page.locator('[data-tab="questions"]')).to_be_visible()
    page.locator('[data-tab="questions"]').click()
    expect(page.locator("[data-send]").first).to_be_visible()
    page.locator("[data-answer]").first.fill("Raqamlarni oldindan yozib oling.")
    page.locator("[data-send]").first.click()
    expect(page.locator(".pill.good", has_text="javob berilgan")).to_be_visible()

    page.evaluate("location.hash = '/questions'")
    expect(page.locator(".note", has_text="Raqamlarni oldindan yozib oling.")).to_be_visible()

    page.evaluate("location.hash = '/lesson/sat-flow-1'")
    expect(page.locator(".q-card")).to_be_visible()
    page.locator(".opt").nth(1).click()
    page.locator("#submitBtn").click()
    expect(page.locator(".result-hero")).to_be_visible()
    expect(page.locator(".result-hero .big")).to_have_text("100%")

    for width in (390, 1280):
        page.set_viewport_size({"width": width, "height": 844})
        for path, ready in [("/questions", "#askForm"), ("/admin", ".tabs")]:
            page.evaluate("p => { location.hash = p; }", path)
            expect(page.locator(ready)).to_be_visible()
            if path == "/admin":
                page.locator('[data-tab="items"]').click()
                expect(page.locator("#adminNew")).to_be_visible()
            dims = page.evaluate("""() => ({w: document.documentElement.clientWidth,
                s: document.documentElement.scrollWidth})""")
            assert dims["s"] <= dims["w"] + 1, (width, path, dims)

    assert not errors, errors
    print("PASS: admin setup, lesson creation, Q&A and learner flow")
    browser.close()
