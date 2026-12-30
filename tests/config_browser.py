"""Headless browser regression for the Lab experiment configuration page.

Run in WSL/Linux with the repository's Playwright Chromium. All calibration
and response data are synthetic; no real display, brightness or clinical claim
is measured here.
"""
import argparse
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from browser import headless_browser
from playwright.sync_api import expect


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def shot(page, dest, name):
    page.screenshot(path=dest / name, full_page=True)


def tab_to(page, target):
    for _ in range(80):
        if target.evaluate("node => node === document.activeElement"):
            return
        page.keyboard.press("Tab")
    expect(target).to_be_focused()


def activate(page, selector):
    target = page.locator(selector)
    tab_to(page, target)
    page.keyboard.press("Enter")


def phase(page, name):
    page.wait_for_function(
        "name => document.querySelector('#surface')?.dataset.trialPhase === name",
        arg=name, timeout=5000)


def stored_key(page, prefix):
    return page.evaluate(
        "prefix => { for (const k of Object.keys(localStorage)) "
        "if (k.startsWith(prefix)) return k; return null }", prefix)


def stored(page, prefix):
    key = stored_key(page, prefix)
    if key is None:
        return None
    value = page.evaluate("k => localStorage.getItem(k)", key)
    return key, value


def calibrate(page, buffer_px, distance=500):
    activate(page, "#enter")
    expect(page.locator("#card-width")).to_be_focused()
    page.wait_for_function("document.hasFocus() && !!document.fullscreenElement")
    slider = page.locator("#card-width")
    current = int(slider.input_value())
    for _ in range(abs(401 - current)):
        page.keyboard.press("ArrowRight" if 401 > current else "ArrowLeft")
    page.keyboard.press("Tab")
    expect(page.locator("#distance")).to_be_focused()
    page.keyboard.type(str(distance))
    page.keyboard.press("Tab")
    expect(page.locator("#confirm")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("#result")).to_contain_text(
        f"{buffer_px} 缓冲像素，视距 {distance} mm")


def answer_single_practice(page):
    activate(page, "#trial-practice")
    phase(page, "first")
    phase(page, "second")
    expect(page.locator("#trial-status")).to_contain_text(
        "按 1 选择时段 01，按 2 选择时段 02。", timeout=5000)
    page.keyboard.press("1")
    expect(page.locator("#trial-status")).to_contain_text(
        "练习完成", timeout=5000)


def fill_field(page, field, value):
    locator = page.locator("#cfg-" + field)
    locator.wait_for(state="visible")
    locator.fill(value)
    # Rabbita listens for input events; wait for the re-rendered value.
    expect(page.locator("#cfg-" + field)).to_have_value(value)


def check_config_page_initial(page, dest):
    expect(page.locator("h1")).to_contain_text("实验配置 · 单图检测")
    expect(page.locator("#config-page")).to_contain_text("single_target_2ifc")
    expect(page.locator("#config-page")).to_contain_text("v1")
    expect(page.locator("#config-page")).to_contain_text("Michelson 对比度")
    expect(page.locator("#cfg-start_level")).to_have_value("0.4")
    expect(page.locator("#cfg-max_valid_trials")).to_have_value("12")
    expect(page.locator("#cfg-target_reversals")).to_have_value("2")
    expect(page.locator("#cfg-practice_trials")).to_have_value("1")
    expect(page.locator("#cfg-frequency_cpd")).to_have_value("2")
    expect(page.locator("#cfg-stimulus_ms")).to_have_value("500")
    expect(page.locator("#cfg-response_ms")).to_have_value("1500")
    # Applicable ranges/defaults/help are shown next to each field.
    help_text = page.locator("#cfg-help-start_level").inner_text()
    assert "允许范围" in help_text and "默认值" in help_text, help_text
    # Advanced fields are grouped and collapsed by default.
    assert not page.locator("#cfg-min_level").is_visible()
    expect(page.locator("#cfg-preset-standard")).to_have_attribute(
        "aria-pressed", "true")
    expect(page.locator("#config-summary")).to_contain_text("标准练习")
    expect(page.locator("#config-summary")).to_contain_text("12 次有效作答")
    expect(page.locator("#config-summary")).to_contain_text("2 cpd")
    expect(page.locator("#config-summary")).to_contain_text("首题按种子")
    expect(page.locator("#config-summary")).to_contain_text("非刺激呈现")
    shot(page, dest, "00-config-default.png")

    page.locator("#config-advanced summary").click()
    expect(page.locator("#cfg-min_level")).to_be_visible()
    expect(page.locator("#cfg-min_level")).to_have_value("0.1")
    expect(page.locator("#cfg-max_level")).to_have_value("0.9")
    expect(page.locator("#cfg-sigma_u_deg")).to_have_value("0.25")
    expect(page.locator("#cfg-sigma_v_deg")).to_have_value("0.5")
    expect(page.locator("#cfg-domain-geometric")).to_have_attribute(
        "aria-pressed", "true")
    shot(page, dest, "01-config-advanced.png")

    # Full-flow preset updates all dependent fields and summary from config.
    page.locator("#cfg-preset-full").click()
    expect(page.locator("#cfg-max_valid_trials")).to_have_value("30")
    expect(page.locator("#cfg-target_reversals")).to_have_value("4")
    expect(page.locator("#cfg-discard_initial_reversals")).to_have_value("1")
    expect(page.locator("#cfg-min_used_reversals")).to_have_value("3")
    expect(page.locator("#cfg-domain-linear")).to_have_attribute(
        "aria-pressed", "true")
    expect(page.locator("#cfg-decrease")).to_have_value("0.05")
    expect(page.locator("#config-summary")).to_contain_text("完整流程")
    expect(page.locator("#config-summary")).to_contain_text("最多 30 次有效作答")
    expect(page.locator("#config-summary")).to_contain_text("不提供置信区间")
    shot(page, dest, "02-config-full-preset.png")

    # Invalid input is rejected in place and never silently clamped.
    fill_field(page, "start_level", "0.95")
    expect(page.locator("#cfg-error-start_level")).to_be_visible()
    expect(page.locator("#cfg-error-start_level")).to_contain_text("起始难度")
    expect(page.locator("#config-error-summary")).to_be_visible()
    expect(page.locator("#config-apply")).to_have_attribute(
        "aria-disabled", "true")
    expect(page.locator("#cfg-start_level")).to_have_value("0.95")
    expect(page.locator("#config-summary")).to_contain_text("配置合法后")
    # aria-disabled keeps the button focusable; keyboard activation is
    # rejected by the state handler and never navigates.
    expect(page.locator("#cfg-help-start_level")).to_contain_text("[0.1, 0.9]")
    expect(page.locator(
        "#config-error-summary [data-field='start_level']")).to_contain_text(
        "起始难度")
    expect(page.locator(
        "#config-error-summary [data-field='start_level']")).to_contain_text(
        "[0.1, 0.9]")
    expect(page.locator(
        "#config-error-summary [data-field='start_level']")).to_contain_text(
        "0.95")
    expect(page.locator("#cfg-error-start_level")).to_contain_text(
        "当前允许范围：")
    expect(page.locator("#cfg-error-start_level")).to_contain_text(
        "[0.1, 0.9]")
    page.locator("#config-apply").focus()
    page.keyboard.press("Enter")
    expect(page.locator("#config-apply-error")).to_be_visible()
    expect(page.locator("#config-apply-error")).to_contain_text(
        "配置被拒绝：起始难度")
    expect(page.locator("#config-apply-error")).to_contain_text(
        "当前允许范围：")
    expect(page.locator("#config-apply-error")).to_contain_text(
        "[0.1, 0.9]（含端点）；当前输入：0.95")
    expect(page.locator("#cfg-start_level")).to_be_focused()
    expect(page.locator("#cfg-start_level")).to_have_value("0.95")
    assert "configure=1" in page.url
    shot(page, dest, "03-config-error.png")

    # Bounds update live when the dependent max_level changes.
    if not page.locator("#cfg-max_level").is_visible():
        page.locator("#config-advanced summary").click()
    fill_field(page, "max_level", "0.8")
    expect(page.locator("#cfg-help-start_level")).to_contain_text("[0.1, 0.8]")
    expect(page.locator("#cfg-error-start_level")).to_contain_text(
        "[0.1, 0.8]")
    expect(page.locator(
        "#config-error-summary [data-field='start_level']")).to_contain_text(
        "[0.1, 0.8]")

    page.locator("#config-restore").click()
    expect(page.locator("#cfg-start_level")).to_have_value("0.4")
    expect(page.locator("#cfg-max_level")).to_have_value("0.9")
    expect(page.locator("#cfg-error-start_level")).to_have_count(0)
    expect(page.locator("#config-summary")).to_contain_text("标准练习")

    # Rejecting an advanced field also focuses the first offending input
    # (opening the collapsed advanced panel when needed) and keeps input.
    if not page.locator("#cfg-max_level").is_visible():
        page.locator("#config-advanced summary").click()
    fill_field(page, "max_level", "2.0")
    expect(page.locator(
        "#config-error-summary [data-field='max_level']")).to_be_visible()
    page.locator("#config-apply").focus()
    page.keyboard.press("Enter")
    expect(page.locator("#cfg-max_level")).to_be_focused()
    expect(page.locator("#cfg-max_level")).to_have_value("2.0")
    expect(page.locator("#config-apply-error")).to_contain_text("当前输入：2.0")
    page.locator("#config-restore").click()
    expect(page.locator("#cfg-max_level")).to_have_value("0.9")
    expect(page.locator("#cfg-error-max_level")).to_have_count(0)

    # Quick demo then custom edits through simple and advanced fields.
    page.locator("#cfg-preset-quick").click()
    expect(page.locator("#cfg-max_valid_trials")).to_have_value("4")
    expect(page.locator("#cfg-target_reversals")).to_have_value("2")
    expect(page.locator("#config-summary")).to_contain_text("快速演示")
    expect(page.locator("#config-summary")).to_contain_text("不用于可靠测量")
    expect(page.locator("#config-summary")).to_contain_text("最多 4 次有效作答")

    fill_field(page, "frequency_cpd", "3.5")
    fill_field(page, "stimulus_ms", "400")
    fill_field(page, "response_ms", "1200")
    fill_field(page, "practice_trials", "2")
    if not page.locator("#cfg-direction_deg").is_visible():
        page.locator("#config-advanced summary").click()
    fill_field(page, "direction_deg", "15")
    fill_field(page, "sigma_u_deg", "0.3")
    expect(page.locator("#cfg-preset-custom")).to_have_attribute(
        "aria-pressed", "true")
    summary = page.locator("#config-summary")
    expect(summary).to_contain_text("自定义实验")
    expect(summary).to_contain_text("空间频率 3.5 cpd")
    expect(summary).to_contain_text("刺激 400 ms")
    expect(summary).to_contain_text("作答超时 1200 ms")
    expect(summary).to_contain_text("2 题练习")
    expect(summary).to_contain_text("方向 15°")
    expect(summary).to_contain_text("σu/σv 0.3/0.5")
    expect(summary).to_contain_text("最多 4 次有效作答")
    expect(summary).to_contain_text("非刺激呈现")
    shot(page, dest, "04-config-custom-summary.png")

    page.locator("#config-apply").click()
    page.wait_for_url("**/?mode=single&session=a")
    block = page.locator("#config-summary-block")
    expect(block).to_be_visible()
    expect(block).to_contain_text("自定义实验")
    expect(block).to_contain_text("lab-config-v1")
    block.locator("summary").click()
    page_text = block.inner_text()
    assert "空间频率 3.5 cpd" in page_text
    assert "最多 4 次有效作答" in page_text
    assert "2 题练习" in page_text
    draft = stored(page, "gabor-sight:config:draft:v1:single:a")
    assert draft is not None and '"preset":"Custom"' in draft[1]
    shot(page, dest, "05-training-custom-summary.png")


def run_viewport(browser, origin, dest, width, height, dpr):
    dest.mkdir(parents=True)
    context = browser.new_context(
        viewport={"width": width, "height": height},
        device_scale_factor=dpr)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("console", lambda msg: errors.append(msg.text)
            if msg.type == "error" else None)
    try:
        page.goto(origin + "/?mode=single&session=a&configure=1")
        check_config_page_initial(page, dest)

        # Continue into training from the saved custom configuration.
        calibrate(page, 401 * dpr)
        expect(page.locator("#trial-phase")).to_have_text("等待练习")
        # Practice twice (configured practice_trials = 2), not persisted.
        assert stored(page, "gabor-sight:single:training:v1:a") is None
        answer_single_practice(page)
        assert stored(page, "gabor-sight:single:training:v1:a") is None
        expect(page.locator("#trial-practice")).to_contain_text("继续单图练习")
        answer_single_practice(page)
        assert stored(page, "gabor-sight:single:training:v1:a") is None
        expect(page.locator("#trial-start")).to_contain_text("开始正式单图")

        # Start one formal attempt, answer according to the saved plan target.
        activate(page, "#trial-start")
        phase(page, "first")
        phase(page, "second")
        record = stored(page, "gabor-sight:single:training:v1:a")
        assert record is not None
        formal_key, formal_raw = record
        assert ":cfg:" in formal_key, formal_key
        saved = json.loads(formal_raw)
        assert saved["trial"]["config_snapshot"]["preset"] == "Custom"
        assert saved["trial"]["config_snapshot"]["stimulus"]["frequency_cpd"] == 3.5
        target = saved["trial"]["plan"]["target"]
        expect(page.locator("#trial-status")).to_contain_text(
            "按 1 选择时段 01，按 2 选择时段 02。", timeout=5000)
        page.keyboard.press("1" if target == "First" else "2")
        page.wait_for_function(
            "prefix => { for (const k of Object.keys(localStorage)) "
            "if (k.startsWith(prefix)) { const t = JSON.parse(localStorage.getItem(k)).trial; "
            "return t.accepted_responses === 1 && t.attempts.length === 1; } return false }",
            arg="gabor-sight:single:training:v1:a", timeout=5000)
        after_attempt = stored(page, "gabor-sight:single:training:v1:a")
        assert after_attempt is not None
        formal_key, formal_raw = after_attempt
        assert ":cfg:" in formal_key

        # Exit fullscreen and reopen the configuration page: locked snapshot.
        page.evaluate(
            "if (document.fullscreenElement) document.exitFullscreen()")
        page.wait_for_function("!document.fullscreenElement")
        page.goto(origin + "/?mode=single&session=a&configure=1")
        expect(page.locator("#config-locked")).to_be_visible()
        expect(page.locator("#config-locked")).to_contain_text("实验已开始，配置已锁定")
        expect(page.locator("#config-summary")).to_contain_text("自定义实验")
        expect(page.locator("#config-summary")).to_contain_text("空间频率 3.5 cpd")
        expect(page.locator("#config-summary")).to_contain_text("最多 4 次有效作答")
        expect(page.locator("#config-summary")).to_contain_text("2 题练习")
        assert page.locator("#cfg-start_level").count() == 0
        shot(page, dest, "06-config-locked.png")

        # Locked page never changes saved history bytes.
        before = stored(page, "gabor-sight:single:training:v1:a")
        assert before == (formal_key, formal_raw)

        # New configuration keeps old history and uses a distinct key.
        page.locator("#config-new").click()
        expect(page.locator("#config-new-notice")).to_be_visible()
        expect(page.locator("#cfg-frequency_cpd")).to_have_value("3.5")
        fill_field(page, "frequency_cpd", "4.5")
        expect(page.locator("#config-summary")).to_contain_text("4.5 cpd")
        expect(page.locator("#config-summary")).to_contain_text("自定义实验")
        shot(page, dest, "07-config-new-editable.png")
        page.locator("#config-apply").click()
        page.wait_for_url("**/?mode=single&session=a")
        block = page.locator("#config-summary-block")
        expect(block).to_be_visible()
        block.locator("summary").click()
        expect(block).to_contain_text("4.5 cpd")
        expect(block).to_contain_text("空间频率 4.5 cpd")
        expect(page.locator("#session-phase-status")).to_have_text(
            "尚未开始 · 请先全屏校准")
        # Old custom record is byte-identical; no new key written before start.
        after = stored(page, "gabor-sight:single:training:v1:a")
        assert after == (formal_key, formal_raw), after
        draft = stored(page, "gabor-sight:config:draft:v1:single:a")
        assert draft is not None and '"frequency_cpd":4.5' in draft[1]
        shot(page, dest, "08-training-new-summary.png")

        # Every formal mode opens its own configuration page with one form per
        # field and a generated summary (smoke for mode wiring and units).
        for query, heading in (
            ("?mode=clear-full&session=a&configure=1", "清晰图像实验"),
            ("?mode=triplet&protocol=contrast-full&session=a&configure=1",
             "固定间距测中心对比度"),
            ("?mode=triplet&protocol=spacing-full&session=a&configure=1",
             "固定对比度调间距"),
            ("?mode=triplet&protocol=control-full&session=a&configure=1",
             "三图匹配对照"),
            ("?mode=moving&session=a&configure=1", "移图训练"),
            ("?mode=crowding&session=a&configure=1", "拥挤训练"),
            ("?mode=crowding-direction&session=a&configure=1", "拥挤方向识别"),
        ):
            page.goto(origin + "/" + query)
            expect(page.locator("#config-page")).to_be_visible()
            expect(page.locator("h1")).to_contain_text(heading)
            expect(page.locator("#config-summary")).to_contain_text("开始前配置摘要")
            expect(page.locator("#config-summary")).to_contain_text("阈值单位")
            assert page.locator("#cfg-start_level").count() == 1
            assert page.locator("#cfg-max_valid_trials").count() == 1

        # Invalid saved draft is reported and never silently interpreted.
        page.evaluate(
            "localStorage.setItem('gabor-sight:config:draft:v1:single:a', '{')")
        page.goto(origin + "/?mode=single&session=a")
        expect(page.locator("#config-draft-notice")).to_be_visible()
        expect(page.locator("#config-draft-notice")).to_contain_text("配置草稿")
        assert not errors, errors
    finally:
        metadata = {
            "chromium": browser.version,
            "viewport": page.viewport_size,
            "device_scale_factor": dpr,
            "headless": True,
            "errors": errors,
        }
        (dest / f"{width}x{height}-dpr{dpr}.json").write_text(
            json.dumps(metadata, indent=2))
        context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    args.destination.mkdir(parents=True)
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(Handler, directory=str(args.root)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    origin = f"http://127.0.0.1:{server.server_port}"
    try:
        with headless_browser() as browser:
            for width, height, dpr in [(1440, 900, 1), (1920, 1080, 2)]:
                label = f"{width}x{height}-dpr{dpr}"
                run_viewport(browser, origin, args.destination / label,
                             width, height, dpr)
                print(f"config {label}: ok", flush=True)
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
