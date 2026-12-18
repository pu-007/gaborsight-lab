"""Synthetic fullscreen checks in isolated headless Chromium contexts."""
import base64
import json
import struct
import subprocess
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from playwright.sync_api import expect

from browser import headless_browser

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "_build" / "visual" / "calibration" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
OUTPUT.mkdir(parents=True)
print("Calibration evidence:", OUTPUT.relative_to(ROOT))


def revision():
    try:
        return subprocess.check_output(
            ["git", "describe", "--always", "--abbrev=40", "--dirty"], cwd=ROOT,
            stderr=subprocess.DEVNULL, text=True).strip()
    except (FileNotFoundError, subprocess.CalledProcessError):
        return "unknown"


def metrics(page):
    return page.evaluate("""() => {
      const canvas = document.querySelector('#surface')
      const box = canvas?.getBoundingClientRect()
      const card = document.querySelector('#card')?.getBoundingClientRect()
      const ruler = document.querySelector('#ruler')?.getBoundingClientRect()
      return {
        screen: [screen.width, screen.height], viewport: [innerWidth, innerHeight],
        window: [outerWidth, outerHeight], fullscreen: document.fullscreenElement?.tagName || null,
        dpr: devicePixelRatio, scale: visualViewport?.scale,
        focus: document.activeElement.id || document.activeElement.tagName,
        distance: document.querySelector('#distance')?.value,
        font: getComputedStyle(document.body).fontFamily, scroll: scrollY,
        css: box && [box.width, box.height], buffer: canvas && [canvas.width, canvas.height],
        card: card?.width, centerError: card && (card.left+card.right-ruler.left-ruler.right)/2,
        result: document.querySelector('[role=status]')?.innerText,
        overflow: document.documentElement.scrollWidth - innerWidth
      }
    }""")


def capture(page, record, name, cdp=None):
    data = metrics(page)
    # Playwright's scale='css' can restore the original emulated DPR while
    # capturing. Scale only the screenshot clip, leaving the page untouched.
    if cdp:
        width, height = data["viewport"]
        image = cdp.send("Page.captureScreenshot", {"format": "png", "clip": {
            "x": 0, "y": data["scroll"], "width": width, "height": height, "scale": 1 / data["dpr"]}})
        png = base64.b64decode(image["data"])
    else:
        png = page.screenshot(scale="css")
    (OUTPUT / f"{record['case']}-{name}.png").write_bytes(png)
    after = metrics(page)
    record["states"][name] = data
    data["stable"] = data == after
    data["png"] = list(struct.unpack(">II", png[16:24]))
    if name != "failure":
        assert data["stable"], (data, after)
        assert data["png"] == data["viewport"], data
        assert data["overflow"] <= 0, data
        if data["fullscreen"]:
            assert data["fullscreen"] == "HTML" and data["css"] == data["viewport"], data
            assert data["buffer"] == [round(x * data["dpr"]) for x in data["css"]], data
            assert data["screen"] == data["viewport"], data
            assert abs(data["centerError"]) <= 0.5, data
    return data


def enter(page):
    entry = page.get_by_role("button", name="全屏校准")
    entry.press("Enter")
    expect(page.locator("#card-width")).to_be_focused()
    page.wait_for_function("document.fullscreenElement === document.documentElement && document.querySelector('#surface').dataset.size")
    expect(page.locator("#distance")).to_have_value("")
    expect(page.locator("#confirm")).to_be_disabled()
    expect(page.locator("#result")).to_contain_text("仅本次全屏有效")


def confirm(page, distance="500"):
    page.locator("#distance").fill(distance)
    expect(page.locator("#confirm")).to_be_enabled()
    page.keyboard.press("Tab")
    expect(page.locator("#confirm")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("#result")).to_contain_text("输入已确认")


def repeat_click(page, record):
    distance = page.locator("#distance")
    distance.fill("500")
    button = page.locator("#confirm")
    expect(button).to_be_enabled()
    box = button.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    record["click"] = [x, y]
    capture(page, record, "before-click")
    page.mouse.click(x, y)
    expect(page.locator("#result")).to_contain_text("输入已确认")
    # Reuse the original coordinates after the feedback has been painted.
    page.mouse.click(x, y)
    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    capture(page, record, "after-click")
    expect(distance).to_have_value("500")
    expect(button).to_be_focused()
    expect(page.locator("#result")).to_contain_text("输入已确认")
    assert button.bounding_box() == box


def exercise(page, record, expected):
    page.get_by_role("button", name="侧向掩蔽").click()
    enter(page)
    capture(page, record, "enter")
    slider = page.locator("#card-width")
    distance = page.locator("#distance")
    result = page.locator("#result")
    for _ in range(28):
        page.keyboard.press("ArrowRight")
    expect(slider).to_have_value("428")
    page.keyboard.press("Tab")
    expect(distance).to_be_focused()
    for invalid in ("0", "-5", "NaN", "Infinity", "1e309", "50 cm"):
        distance.fill(invalid)
        expect(page.locator("#confirm")).to_be_disabled()
        expect(distance).to_have_attribute("aria-invalid", "true")
    expect(page.locator("#hint")).to_contain_text("例如 500")
    capture(page, record, "invalid")
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    expect(page.locator("#confirm")).to_be_focused()
    expect(distance).to_have_value("50 cm")
    expect(result).to_contain_text("仅本次全屏有效")
    confirm(page)
    data = capture(page, record, "confirmed")
    assert data["fullscreen"] == "HTML" and data["css"] == data["viewport"]
    assert data["card"] == 428
    pixels, buffer = expected
    assert data["buffer"] == buffer, data
    assert f"{pixels} 缓冲像素" in data["result"], data
    distance.fill("501")
    expect(result).to_contain_text("视距已更改")
    confirm(page, "501")
    slider.press("ArrowLeft")
    expect(result).to_contain_text("卡宽已更改")
    confirm(page)

    # Move real DOM focus into a same-origin child browsing context. Playwright
    # emulates focus for background tabs, so bring_to_front alone cannot test this.
    page.evaluate("""() => {
      const child = document.createElement('iframe')
      child.style = 'position:fixed; width:0; height:0; border:0'
      document.body.appendChild(child)
      child.contentWindow.focus()
    }""")
    expect(result).to_contain_text("失去焦点")
    expect(distance).to_have_value("")
    capture(page, record, "blur")
    slider.focus()
    page.evaluate("document.querySelector('iframe').remove()")
    expect(result).to_contain_text("焦点已恢复")
    confirm(page)
    capture(page, record, "recovered")

    cdp = page.context.new_cdp_session(page)
    # Chromium can ignore page-scale commands in fullscreen. Change the
    # effective pixel ratio while keeping the CSS viewport fixed instead.
    def set_metrics(dpr, width=data["viewport"][0], screen_width=data["screen"][0]):
        cdp.send("Emulation.setDeviceMetricsOverride", {
            "width": width, "height": data["viewport"][1], "mobile": False,
            "deviceScaleFactor": dpr, "screenWidth": screen_width,
            "screenHeight": data["screen"][1]})
        page.wait_for_function("([d,w,s]) => devicePixelRatio === d && innerWidth === w && screen.width === s",
                               arg=[dpr, width, screen_width])

    set_metrics(1.5)
    expect(result).to_contain_text("校准已失效")
    expect(distance).to_have_value("")
    expect(slider).to_be_focused()
    assert capture(page, record, "zoom", cdp)["dpr"] == 1.5
    set_metrics(data["dpr"])
    expect(page.locator(".resolution")).to_contain_text(f"{buffer[0]} × {buffer[1]} 缓冲像素")
    confirm(page)
    # Backing store may differ from CSS width * DPR. Change only the former.
    page.evaluate("document.querySelector('#surface').width = 1920")
    expect(distance).to_have_value("")
    confirm(page)
    width = page.viewport_size["width"]
    actual = round(427 * 1920 / width, 3)
    expect(result).to_contain_text(f"{actual:.3f}".rstrip("0").rstrip(".") + " 缓冲像素")
    page.evaluate("document.querySelector('#surface').width = 0")
    expect(result).to_contain_text("绘图区域不可用")
    expect(page.locator("#confirm")).to_be_disabled()
    set_metrics(data["dpr"], width=width - 100)
    expect(result).to_contain_text("校准已失效")
    confirm(page)
    set_metrics(data["dpr"])
    expect(distance).to_have_value("")
    expect(result).to_contain_text("校准已失效")
    confirm(page)
    set_metrics(data["dpr"], screen_width=width + 160)
    expect(distance).to_have_value("")
    expect(result).to_contain_text("校准已失效")
    confirm(page)

    page.evaluate("document.exitFullscreen()")
    expect(page.locator("#enter")).to_be_focused()
    set_metrics(data["dpr"])
    expect(page.locator("article strong")).to_have_text(["侧翼 + 中心目标", "仅有侧翼"])
    capture(page, record, "exit")
    enter(page)
    repeat_click(page, record)
    page.keyboard.press("Escape")
    expect(page.locator("#enter")).to_be_focused()
    assert not capture(page, record, "escape")["fullscreen"]
    enter(page)
    confirm(page)
    page.keyboard.press("Tab")
    expect(page.locator("#restart")).to_be_focused()
    page.keyboard.press("Enter")
    expect(slider).to_be_focused()
    expect(distance).to_have_value("")
    page.keyboard.press("Shift+Tab")
    expect(page.locator("#exit")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("#enter")).to_be_focused()
    assert page.evaluate("document.fullscreenElement === null")


def fallback(page, record):
    entry = page.locator("#enter")
    for name, replacement, text in [
        ("unsupported", "undefined", "不支持全屏"),
        ("denied", "() => Promise.reject(new TypeError())", "无法进入全屏"),
    ]:
        page.evaluate(f"() => {{ document.documentElement.requestFullscreen = {replacement} }}")
        entry.press("Enter")
        expect(page.get_by_role("status")).to_contain_text(text)
        expect(entry).to_be_focused()
        assert not capture(page, record, name)["fullscreen"]
    page.evaluate("delete document.documentElement.requestFullscreen")
    enter(page)
    capture(page, record, "retry")
    page.keyboard.press("Tab")
    expect(page.locator("#distance")).to_be_focused()
    confirm(page)
    expect(page.locator("#confirm")).to_be_in_viewport(ratio=1)
    page.keyboard.press("Tab")
    expect(page.locator("#restart")).to_be_focused()
    expect(page.locator("#restart")).to_be_in_viewport(ratio=1)
    page.keyboard.press("End")
    expect(page.locator("#result")).to_be_in_viewport(ratio=1)
    page.wait_for_function("scrollY + innerHeight >= document.documentElement.scrollHeight - 1")
    capture(page, record, "scrolled")
    for control in ["confirm", "distance", "card-width", "exit"]:
        page.keyboard.press("Shift+Tab")
        expect(page.locator(f"#{control}")).to_be_focused()
    expect(page.locator("#exit")).to_be_in_viewport(ratio=1)
    page.keyboard.press("Enter")
    expect(entry).to_be_focused()
    expect(entry).to_be_in_viewport(ratio=1)


def aligned(page):
    enter(page)
    for _ in range(28):
        page.keyboard.press("ArrowRight")
    expect(page.locator("#card-width")).to_have_value("428")
    confirm(page)
    assert metrics(page)["card"] == 428


def escape(page, record, target, delay):
    aligned(page)
    page.evaluate("""() => document.addEventListener('keydown', e => {
      if (e.key === 'Escape') window.escapeKey = [e.isTrusted, e.target.id || e.target.tagName]
    }, true)""")
    if target == "card":
        page.locator("#card").click(position={"x": 24, "y": 32})
    elif target == "blank":
        page.mouse.click(100, 250)
    before = capture(page, record, "before")
    assert before["distance"] == "500" and "输入已确认" in before["result"]
    page.keyboard.press("Escape")
    page.wait_for_timeout(delay)
    record["escapeKey"] = page.evaluate("window.escapeKey")
    assert record["escapeKey"] == [True, "confirm" if target == "control" else "BODY"]
    after = capture(page, record, "after")
    assert not after["fullscreen"] and after["focus"] == "enter" and "已清除" in after["result"]
    expect(page.locator("#distance")).to_have_count(0)
    enter(page)
    expect(page.locator("#card-width")).to_have_value("400")
    capture(page, record, "reentry")


def fast_keys(page, record):
    # No assertion, delay or frame barrier between slider focus and activation.
    page.evaluate("""() => document.addEventListener('click', e => {
      window.lastClick = [e.isTrusted, e.target.id]
    }, true)""")
    page.locator("#enter").press("Enter")
    page.wait_for_function("document.activeElement.id === 'card-width'")
    page.keyboard.press("Tab")
    page.keyboard.type("500")
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    record["click"] = page.evaluate("window.lastClick")
    expect(page.locator("#result")).to_contain_text("输入已确认")
    data = capture(page, record, "after")
    assert record["click"] == [True, "confirm"] and data["focus"] == "confirm"
    assert data["distance"] == "500" and data["card"] == 400 and "400 缓冲像素" in data["result"]


def transient_buffer(page, record, axis):
    aligned(page)
    before = capture(page, record, "before")
    # An injected same-value write and a full polling interval are stable controls.
    page.evaluate("axis => { const c = document.querySelector('#surface'); c[axis] = c[axis] }", axis)
    page.wait_for_timeout(650)
    assert capture(page, record, "stable") == before
    record["injected"] = page.evaluate("""axis => {
      const c = document.querySelector('#surface'), n = c[axis], values = [n]
      c[axis] = 0
      values.push(c[axis])
      c[axis] = n
      values.push(c[axis])
      return values
    }""", axis)
    n = record["viewport"][axis]
    assert record["injected"] == [n, 0, n]
    page.wait_for_timeout(650)
    after = capture(page, record, "restored")
    assert after["buffer"] == before["buffer"] and "校准已失效" in after["result"]
    assert after["distance"] == "" and after["focus"] == "card-width"
    expect(page.locator("#confirm")).to_be_disabled()
    confirm(page)


def late_promise(page, record, entering):
    # Allow the native change event, delay only the first promise notification.
    page.evaluate("""entering => {
      const obj = entering ? document.documentElement : document
      const key = entering ? 'requestFullscreen' : 'exitFullscreen'
      const native = obj[key].bind(obj)
      obj[key] = () => {
        delete obj[key]
        return native().then(() => new Promise((resolve, reject) => {
          window.release = () => entering ? reject(new TypeError()) : resolve()
        }))
      }
    }""", entering)
    enter(page)
    page.locator("#exit").click()
    expect(page.locator("#enter")).to_be_focused()
    aligned(page)
    before = capture(page, record, "before")
    page.evaluate("window.release()")
    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    assert capture(page, record, "released") == before


def pending(page, record):
    for control, text in [("enter", "无法进入全屏"), ("exit", "退出失败")]:
        page.evaluate("""control => {
          const obj = control === 'enter' ? document.documentElement : document
          const key = control === 'enter' ? 'requestFullscreen' : 'exitFullscreen'
          window.calls = 0
          obj[key] = () => new Promise((_, reject) => {
            window.calls++
            window.release = () => { delete obj[key]; reject(new TypeError()) }
          })
        }""", control)
        page.locator(f"#{control}").press("Enter")
        page.keyboard.press("Enter")
        record[control] = page.evaluate("window.calls")
        assert record[control] == 1
        page.evaluate("window.release()")
        expect(page.get_by_role("status")).to_contain_text(text)
        capture(page, record, control + "-rejected")
        if control == "enter":
            enter(page)
        else:
            page.keyboard.press("Escape")
            expect(page.locator("#enter")).to_be_focused()


def native_denial(page, record):
    # Playwright evaluate normally grants user activation. Explicitly omit it.
    cdp = page.context.new_cdp_session(page)
    cdp.send("Runtime.evaluate", {"expression": "document.querySelector('#enter').click()",
                                  "userGesture": False})
    expect(page.get_by_role("status")).to_contain_text("无法进入全屏")
    assert not capture(page, record, "denied")["fullscreen"]
    enter(page)
    capture(page, record, "retry")


def run(browser, case, viewport, dpr, action, *args):
    context = browser.new_context(viewport=viewport, device_scale_factor=dpr)
    page = context.new_page()
    errors = []
    record = {"case": case, "chromium": browser.version, "playwright": version("playwright"),
              "viewport": viewport, "emulated": True, "headless": True, "states": {}, "errors": errors,
              "commit": revision()}
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    try:
        page.goto((ROOT / "index.html").as_uri())
        action(page, record, *args)
        assert not errors, errors
    except Exception:
        capture(page, record, "failure")
        raise
    finally:
        (OUTPUT / f"{case}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
        context.close()


def check_calibration(browser):
    base = {"width": 1440, "height": 900}
    for name, viewport, dpr, expected in [
        ("wide", {"width": 1920, "height": 1080}, 2, (856, [3840, 2160])),
        ("laptop", base, 1.25, (535, [1800, 1125])),
        ("desktop", {"width": 2560, "height": 1440}, 1, (428, [2560, 1440])),
        ("baseline", base, 1, (428, [1440, 900])),
    ]:
        run(browser, name, viewport, dpr, exercise, expected)
        for target in ["control", "blank", "card"]:
            run(browser, f"{name}-{target}", viewport, dpr, escape, target,
                700 if name == "baseline" else 1100)
    run(browser, "narrow", {"width": 360, "height": 820}, 1, fallback)
    run(browser, "native-denial", base, 1, native_denial)
    run(browser, "pending", base, 1, pending)
    run(browser, "late-entry", base, 1, late_promise, True)
    run(browser, "late-exit", base, 1, late_promise, False)
    for axis in ["width", "height"]:
        run(browser, f"transient-{axis}", base, 1, transient_buffer, axis)
    for i in range(12):
        run(browser, f"fast-{i}", base, 1, fast_keys)


if __name__ == "__main__":
    with headless_browser() as browser:
        check_calibration(browser)
