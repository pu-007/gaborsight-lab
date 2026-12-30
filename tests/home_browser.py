"""Browser acceptance for the redesigned GaborSight Lab home page.

Runs only against a private local HTTP server with isolated headless Linux
Chromium contexts. No desktop display, personal profile or external network is
used. Screenshots and a JSON report are written under --output.
"""
import argparse
import json
import re
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect

from browser import headless_browser

ROOT = Path(__file__).resolve().parents[1]

PUBLIC_HREFS = [
    "?mode=single&session=a",
    "?mode=triplet&protocol=contrast&session=a",
    "?mode=triplet&protocol=spacing&session=a",
    "?mode=triplet&protocol=control&session=a",
    "?mode=triplet&protocol=contrast-full&session=a",
    "?mode=triplet&protocol=spacing-full&session=a",
    "?mode=triplet&protocol=control-full&session=a",
    "?mode=clear&session=a",
    "?mode=clear-full&session=a",
    "?mode=moving&session=a",
    "?mode=crowding&session=a",
    "?mode=crowding-direction&session=a",
    "?mode=single&session=a&configure=1",
    "?mode=clear-full&session=a&configure=1",
    "?mode=moving&session=a&configure=1",
    "?mode=crowding&session=a&configure=1",
    "?mode=crowding-direction&session=a&configure=1",
    "?mode=triplet&protocol=contrast-full&session=a&configure=1",
    "?mode=triplet&protocol=spacing-full&session=a&configure=1",
    "?mode=triplet&protocol=control-full&session=a&configure=1",
    "?mode=backup",
]

MODE_TITLES = ["单图检测", "三图实验", "清晰图像", "移图实验", "拥挤实验"]

VIEWPORTS = [
    ("1440x900-dpr1", 1440, 900, 1, "light"),
    ("1920x1080-dpr2", 1920, 1080, 2, "light"),
    ("1280x720", 1280, 720, 1, "light"),
    ("1024x768", 1024, 768, 1, "light"),
    ("390x844", 390, 844, 1, "light"),
    ("zoom-200", 720, 450, 2, "light"),
    ("dark-1440x900", 1440, 900, 1, "dark"),
]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve(root):
    handler = partial(QuietHandler, directory=str(root))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def attached_page(context, errors):
    page = context.new_page()
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on(
        "console",
        lambda msg: errors.append(msg.text) if msg.type == "error" else None,
    )
    return page


def no_overflow(page, label):
    overflow = page.evaluate(
        "document.documentElement.scrollWidth - innerWidth"
    )
    assert overflow <= 0, (label, overflow)


def check_home_content(page, label):
    expect(page.locator(".gs-site-header .gs-brand strong")).to_have_text(
        "GaborSight Lab"
    )
    expect(page.locator("h1")).to_have_text("探索视觉感知")
    expect(page.locator(".gs-hero-copy .gs-lede")).to_contain_text(
        "观察两个时段"
    )
    expect(page.locator(".gs-hero-copy .gs-subtitle")).to_have_count(0)
    expect(page.locator(".gs-hero-note")).to_contain_text("需全屏校准")
    primary = page.get_by_role("link", name="进入单图练习", exact=True)
    expect(primary).to_be_visible()
    assert primary.get_attribute("href") == "?mode=single&session=a"
    browse = page.get_by_role("link", name="选其他模式", exact=True)
    expect(browse).to_be_visible()
    assert browse.get_attribute("href") == "#modes"
    assert page.locator(".gs-hero-actions .gs-btn-primary").count() == 1

    # Preview remains a teaching diagram: both intervals, swap, and calibration.
    expect(page.locator(".gs-preview")).to_be_visible()
    expect(page.locator(".gs-preview .field")).to_have_count(2)
    expect(page.locator(".gs-preview article strong")).to_have_text(
        ["中心目标", "空白背景"]
    )
    expect(page.get_by_role("button", name="单目标检测")).to_be_disabled()
    expect(page.get_by_role("button", name="单目标检测")).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(page.get_by_role("button", name="单目标检测")).to_contain_text("当前")
    expect(page.get_by_role("button", name="侧向掩蔽")).to_be_enabled()
    expect(page.get_by_role("button", name="交换时段顺序")).to_be_visible()
    expect(page.locator("#enter")).to_have_text("试用校准")
    expect(page.locator(".gs-preview")).to_contain_text("不计时")
    expect(page.locator(".gs-preview")).to_contain_text("不保存")

    # First-use guide and its folded detail panels.
    guide = page.locator(".first-visit.gs-guide")
    expect(guide).to_be_visible()
    expect(guide.locator("h2")).to_have_text("第一次使用？")
    assert guide.locator(".gs-step").count() == 3
    expect(guide).to_contain_text("选择实验")
    expect(guide).to_contain_text("校准屏幕")
    expect(guide).to_contain_text("完成作答并查看结果")
    expect(guide).to_contain_text("不是医学诊断")
    expect(guide).to_contain_text("记录只保存在当前浏览器本地")
    expect(guide).to_contain_text("如感不适请立即停止")
    assert guide.locator("details").count() == 3

    # Five mode cards with one degree of primary hierarchy.
    cards = page.locator(".gs-mode-card")
    expect(cards).to_have_count(5)
    assert cards.locator("h3").all_inner_texts() == MODE_TITLES
    assert page.locator(".gs-mode-card .gs-btn-primary").count() == 5
    for title in MODE_TITLES:
        expect(page.locator(".gs-mode-card").filter(has_text=title)).to_be_visible()

    # Every old public training/config URL remains reachable from the home DOM.
    hrefs = set(
        page.evaluate(
            "() => Array.from(document.querySelectorAll('a[href]'))"
            ".map(a => a.getAttribute('href'))"
        )
    )
    for required in PUBLIC_HREFS:
        assert required in hrefs, (label, "missing entry", required)
    assert "?view=history" in hrefs
    assert "https://github.com/pu-007/gaborsight-science" in hrefs
    assert any("github.com/pu-007/gaborsight-lab" in href for href in hrefs)
    assert any("docs/story/evolution.md" in href for href in hrefs)

    # Footer keeps version, source and privacy boundaries.
    footer = page.locator("footer")
    expect(footer).to_contain_text("本应用不提供医学评估")
    expect(footer).to_contain_text("GaborSight Lab 0.6.0")
    expect(footer).to_contain_text("Science 0.6.0")
    expect(footer).to_contain_text("静态托管方可能保留服务器访问日志")

    # No fake links/buttons: every anchor has a non-empty destination.
    bad = page.evaluate(
        "() => Array.from(document.querySelectorAll('a')).filter(a =>"
        " !a.getAttribute('href') || a.getAttribute('href') === '#')"
        ".map(a => a.innerText.trim())"
    )
    assert not bad, (label, "empty links", bad)


def card_rows(page):
    cards = page.evaluate(
        """() => Array.from(document.querySelectorAll('.gs-mode-card')).map(card => {
          const box = selector => {
            const el = card.querySelector(selector);
            if (!el) return null;
            const r = el.getBoundingClientRect();
            return [Math.round(r.top), Math.round(r.height),
                    Math.round(r.width)];
          };
          return {top: Math.round(card.getBoundingClientRect().top),
                  visual: box('.gs-card-visual'), title: box('h3'),
                  desc: box('.gs-card-desc'), actions: box('.gs-card-actions'),
                  button: box('.gs-card-actions .gs-btn')};
        })"""
    )
    rows = {}
    for card in cards:
        rows.setdefault(card["top"], []).append(card)
    return rows


def check_card_alignment(page, label):
    rows = card_rows(page)
    assert len(rows) in (1, 2, 3, 5), (label, len(rows), rows)
    for top, cards in rows.items():
        first = cards[0]
        for key in ("visual", "title", "desc", "actions", "button"):
            values = [card[key] for card in cards]
            assert all(value is not None for value in values), (label, key, values)
            tops = [value[0] for value in values]
            assert max(tops) - min(tops) <= 1, (label, top, key, values)
        heights = [card["visual"][1] for card in cards]
        assert max(heights) - min(heights) <= 1, (label, "visual height", heights)


def capture_home(browser, origin, dest, report):
    for label, width, height, dpr, scheme in VIEWPORTS:
        context = browser.new_context(
            viewport={"width": width, "height": height},
            screen={"width": 1440 if label == "zoom-200" else width,
                    "height": 900 if label == "zoom-200" else height},
            device_scale_factor=dpr,
            color_scheme=scheme,
        )
        errors = []
        page = attached_page(context, errors)
        try:
            response = page.goto(origin + "/")
            assert response is not None and response.status == 200
            page.evaluate("document.fonts.ready")
            check_home_content(page, label)
            no_overflow(page, label)
            check_card_alignment(page, label)
            page.screenshot(path=dest / f"{label}-viewport.png")
            page.screenshot(path=dest / f"{label}-full.png", full_page=True)
            if label == "1440x900-dpr1":
                page.locator(".gs-guide").screenshot(
                    path=dest / "guide-1440x900.png"
                )
                page.locator("#modes").screenshot(
                    path=dest / "modes-1440x900.png"
                )
            if scheme == "dark":
                bg = page.evaluate(
                    "getComputedStyle(document.querySelector('main.gs-home'))"
                    ".backgroundColor"
                )
                assert bg == "rgb(14, 20, 23)", bg
            report[label] = {
                "viewport": [width, height],
                "dpr": dpr,
                "color_scheme": scheme,
                "scroll": page.evaluate(
                    "[document.documentElement.scrollWidth,"
                    " document.documentElement.scrollHeight]"
                ),
                "errors": errors,
            }
            assert not errors, (label, errors)
        finally:
            context.close()


def test_interactions(browser, origin, dest, report):
    context = browser.new_context(
        viewport={"width": 1440, "height": 900},
        screen={"width": 1440, "height": 900},
        device_scale_factor=1,
    )
    errors = []
    page = attached_page(context, errors)
    try:
        page.goto(origin + "/")
        page.evaluate("document.fonts.ready")

        # Keyboard toggling and swap preserve the real teaching preview.
        mask = page.get_by_role("button", name="侧向掩蔽")
        mask.focus()
        page.keyboard.press("Enter")
        expect(page.get_by_role("button", name="侧向掩蔽")).to_be_disabled()
        expect(page.get_by_role("button", name="侧向掩蔽")).to_have_attribute(
            "aria-pressed", "true"
        )
        expect(page.get_by_role("button", name="单目标检测")).to_be_enabled()
        expect(page.locator(".gs-preview article strong")).to_have_text(
            ["侧翼 + 中心目标", "仅有侧翼"]
        )
        fields = page.locator(".gs-preview .field")
        expect(fields.nth(0).locator(".patch")).to_have_count(3)
        expect(fields.nth(1).locator(".patch")).to_have_count(2)
        swap = page.get_by_role("button", name="交换时段顺序")
        swap.focus()
        page.keyboard.press("Enter")
        expect(swap).to_be_focused()
        expect(page.locator(".gs-preview article strong")).to_have_text(
            ["仅有侧翼", "侧翼 + 中心目标"]
        )
        expect(fields.nth(0).locator(".patch")).to_have_count(2)
        expect(fields.nth(1).locator(".patch")).to_have_count(3)
        page.screenshot(path=dest / "preview-swapped-1440x900.png")
        page.get_by_role("button", name="单目标检测").click()
        expect(page.locator(".gs-preview article strong")).to_have_text(
            ["空白背景", "中心目标"]
        )

        # Keyboard focus is clearly visible on nav, primary CTA and preview.
        page.goto(origin + "/")
        assert page.evaluate("document.activeElement === document.body")
        focus_seen = {}
        for _ in range(12):
            page.keyboard.press("Tab")
            data = page.evaluate(
                """() => {
                  const el = document.activeElement;
                  const s = getComputedStyle(el);
                  return {tag: el.tagName, id: el.id, text: (el.innerText || ''),
                    outline: parseFloat(s.outlineWidth) || 0,
                    visible: el.matches(':focus-visible'),
                    inView: el.getBoundingClientRect().top >= 0};
                }"""
            )
            focus_seen.setdefault(data["text"].strip()[:20], data)
            if data["text"].strip().startswith("进入单图练习"):
                assert data["outline"] >= 2 and data["visible"], data
                page.screenshot(path=dest / "keyboard-focus-1440x900.png")
                break
        else:
            raise AssertionError(f"primary CTA not reached by Tab: {focus_seen}")
        report["keyboard_focus"] = focus_seen

        # Triplet advanced protocol panel expands with all demo/full/config links.
        details = page.locator("details.gs-protocols").filter(
            has_text="演示与完整协议"
        )
        details.locator("summary").focus()
        page.keyboard.press("Enter")
        expect(details).to_have_attribute("open", "")
        for group in ("中心对比度", "侧翼间距（探索性）", "无侧翼对照"):
            for action in ("演示 4 题", "完整实验", "配置"):
                expect(
                    details.get_by_role(
                        "link", name=f"{group}：{action}", exact=True
                    )
                ).to_be_visible()
        assert details.locator(".gs-protocol-action").count() == 9
        page.locator("#modes").screenshot(
            path=dest / "modes-triplet-expanded-1440x900.png"
        )
        no_overflow(page, "triplet-expanded")
        details.locator("summary").click()
        expect(details).not_to_have_attribute("open", "")

        # Real navigation, refresh and back/forward.
        page.get_by_role("link", name="进入单图练习", exact=True).click()
        expect(page).to_have_url(re.compile(r"\?mode=single&session=a"))
        expect(page.locator("#trial-session")).to_contain_text("单图训练")
        expect(page.locator(".gs-site-header")).to_be_visible()
        expect(page.get_by_role("button", name="全屏校准")).to_be_visible()
        page.go_back()
        expect(page.locator("h1")).to_have_text("探索视觉感知")
        expect(page.locator(".gs-preview")).to_be_visible()
        page.go_forward()
        expect(page.locator("#trial-session")).to_contain_text("单图训练")
        page.go_back()
        expect(page.locator("h1")).to_have_text("探索视觉感知")
        page.reload()
        expect(page.locator("h1")).to_have_text("探索视觉感知")
        no_overflow(page, "reload")

        # Fullscreen calibration hides all site navigation.
        page.locator("#enter").press("Enter")
        page.wait_for_function(
            "document.fullscreenElement === document.documentElement"
        )
        expect(page.locator(".gs-site-header")).to_have_count(0)
        expect(page.locator(".gs-home")).to_have_count(0)
        page.keyboard.press("Escape")
        page.wait_for_function("!document.fullscreenElement")
        expect(page.locator("#enter")).to_be_focused()
        expect(page.locator(".gs-preview")).to_be_visible()

        report["interactions"] = "ok"
        assert not errors, errors
    finally:
        context.close()


def test_narrow_menu(browser, origin, dest, report):
    context = browser.new_context(
        viewport={"width": 390, "height": 844},
        screen={"width": 390, "height": 844},
        device_scale_factor=1,
    )
    errors = []
    page = attached_page(context, errors)
    try:
        page.goto(origin + "/")
        expect(page.locator(".gs-nav-desktop")).to_be_hidden()
        summary = page.locator(".gs-nav-menu > summary")
        expect(summary).to_be_visible()
        summary.click()
        expect(page.locator(".gs-nav-menu")).to_have_attribute("open", "")
        expect(
            page.locator(".gs-nav-menu").get_by_role("link", name="历史记录")
        ).to_be_visible()
        expect(
            page.locator(".gs-nav-menu").get_by_role("link", name="备份与恢复")
        ).to_be_visible()
        no_overflow(page, "narrow-menu-open")
        page.screenshot(path=dest / "narrow-menu-open-390x844.png")
        summary.click()
        expect(page.locator(".gs-nav-menu")).not_to_have_attribute("open", "")
        # The menu links are real routes.
        page.locator(".gs-nav-menu > summary").click()
        page.locator(".gs-nav-menu").get_by_role(
            "link", name="历史记录"
        ).click()
        expect(page.locator(".history-page")).to_be_visible()
        report["narrow_menu"] = "ok"
        assert not errors, errors
    finally:
        context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, default=ROOT / "_build" / "home")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    report = {}
    server = serve(args.root)
    try:
        origin = f"http://127.0.0.1:{server.server_port}"
        with headless_browser() as browser:
            capture_home(browser, origin, args.output, report)
            test_interactions(browser, origin, args.output, report)
            test_narrow_menu(browser, origin, args.output, report)
        (args.output / "report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        )
        print(f"home browser: ok ({len(report)} checks)")
        print(args.output)
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
