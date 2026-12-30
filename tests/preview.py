"""Build first with moon build. Artifacts are local unless uploaded by CI."""
import json
from pathlib import Path

from playwright.sync_api import expect

from browser import headless_browser
from calibration import (
    check_calibration,
    check_entry_context,
    check_immediate_escape,
)

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "_build" / "visual"
OUTPUT.mkdir(parents=True, exist_ok=True)


def capture(page, width, name, labels, counts):
    expect(page.locator("article strong")).to_have_text(labels)
    fields = page.locator(".field")
    expect(fields).to_have_count(2)
    for index, count in enumerate(counts):
        expect(fields.nth(index).locator(".patch")).to_have_count(count)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.screenshot(path=OUTPUT / f"{width}-{name}.png", full_page=True)


with headless_browser() as browser:
    for width in (360, 1200):
        context = browser.new_context(viewport={"width": width, "height": 820},
                                      device_scale_factor=1)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        try:
            page.goto((ROOT / "index.html").as_uri())
            capture(page, width, "single", ["中心目标", "空白背景"], [1, 0])
            page.get_by_role("button", name="侧向掩蔽").click()
            capture(page, width, "masked", ["侧翼 + 中心目标", "仅有侧翼"], [3, 2])
            swap = page.get_by_role("button", name="交换时段顺序")
            swap.focus()
            page.keyboard.press("Enter")
            expect(swap).to_be_focused()
            capture(page, width, "swapped", ["仅有侧翼", "侧翼 + 中心目标"], [2, 3])
            page.get_by_role("button", name="单目标检测").click()
            capture(page, width, "return", ["空白背景", "中心目标"], [0, 1])
            assert not errors, errors
        finally:
            metadata = {"chromium": browser.version, "viewport": page.viewport_size,
                        "device_scale_factor": 1, "headless": True, "errors": errors}
            (OUTPUT / f"{width}.json").write_text(json.dumps(metadata, indent=2))
            context.close()
    check_entry_context(browser)
    check_calibration(browser)
check_immediate_escape()
