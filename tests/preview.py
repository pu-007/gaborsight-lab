"""Run after `moon build` with the Python Playwright package and Chromium."""
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
    for width in (360, 1200):
        page = browser.new_page(viewport={"width": width, "height": 820})
        errors = []
        page.on("pageerror", errors.append)
        page.goto((Path(__file__).resolve().parents[1] / "index.html").as_uri())
        labels = page.locator("article strong")
        expect(labels).to_have_text(["中心目标", "空白背景"])
        page.get_by_role("button", name="侧向掩蔽").click()
        expect(labels).to_have_text(["侧翼 + 中心目标", "仅有侧翼"])
        expect(page.locator(".patch")).to_have_count(5)
        page.get_by_role("button", name="交换时段顺序").click()
        expect(labels).to_have_text(["仅有侧翼", "侧翼 + 中心目标"])
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
        page.close()
    browser.close()
