from __future__ import annotations

import re

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:8001"


def visible_select(page):
    return page.locator("[data-lang-select]:visible").first


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    page.goto(BASE)
    expect(page.locator("#login")).to_be_visible()
    expect(page.get_by_text("O'qishni boshlang").first).to_be_visible()

    visible_select(page).select_option("en")
    expect(page.get_by_text("Start learning").first).to_be_visible()
    expect(page.get_by_text("First and last name").first).to_be_visible()
    assert page.evaluate("document.documentElement.lang") == "en"

    visible_select(page).select_option("ru")
    expect(page.get_by_text("Начните обучение").first).to_be_visible()
    assert page.evaluate("document.documentElement.lang") == "ru"

    visible_select(page).select_option("uz")
    expect(page.get_by_text("O'qishni boshlang").first).to_be_visible()

    page.locator("#loginName").fill("i18n test")
    page.locator("#loginForm button").click()
    expect(page.locator("#app .hero")).to_be_visible()
    expect(page.get_by_text("Bugungi reja va umumiy progress").first).to_be_visible()

    visible_select(page).select_option("en")
    expect(page.get_by_text("Today's plan and overall progress").first).to_be_visible()
    assert re.search(r"Home", page.title()), page.title()

    visible_select(page).select_option("ru")
    expect(page.get_by_text("План на сегодня и общий прогресс").first).to_be_visible()

    page.evaluate("location.hash = '/questions'")
    expect(page.locator("#askForm")).to_be_visible()
    expect(page.get_by_text("Отправить вопрос").first).to_be_visible()
    assert page.locator("#askTitle").get_attribute("placeholder") == "Например: не слышу числа в Listening"

    page.evaluate("location.hash = '/settings'")
    expect(page.get_by_text("Профиль, подключение ИИ и голосовые функции").first).to_be_visible()

    visible_select(page).select_option("en")
    expect(page.get_by_text("Profile, AI connection and voice features").first).to_be_visible()

    page.reload()
    expect(page.get_by_text("Profile, AI connection and voice features").first).to_be_visible()

    visible_select(page).select_option("uz")
    expect(page.get_by_text("Profil, AI ulanishi va ovoz imkoniyatlari").first).to_be_visible()
    page.evaluate("location.hash = '/questions'")
    expect(page.locator("#askForm")).to_be_visible()
    assert page.locator("#askTitle").get_attribute("placeholder") == "Masalan: Listening da raqamlarni eshitmayapman"

    assert not errors, errors
    print("PASS: language switching, dynamic pages, persistence and restore")
    browser.close()
