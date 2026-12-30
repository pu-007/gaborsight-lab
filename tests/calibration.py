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


def capture(page, record, name, cdp=None, *, pending_entry=False):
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
        if pending_entry:
            assert data["fullscreen"] == "HTML" and data["buffer"] is None
            assert data["distance"] is None and "正在请求全屏" in data["result"]
        elif data["fullscreen"]:
            assert data["fullscreen"] == "HTML" and data["css"] == data["viewport"], data
            assert data["buffer"] == [round(x * data["dpr"]) for x in data["css"]], data
            assert data["screen"] == data["viewport"], data
            assert abs(data["centerError"]) <= 0.5, data
    return data


ENTRY_NAMES = {"home": "试用校准", "training": "全屏校准"}


def entry_button(page):
    surface = "home" if page.evaluate(
        "() => !!document.querySelector('main.gs-home')"
    ) else "training"
    name = ENTRY_NAMES[surface]
    assert page.locator("#enter").count() == 1, (surface, "#enter count")
    entry = page.get_by_role("button", name=name, exact=True)
    expect(entry).to_have_count(1)
    expect(entry).to_have_attribute("id", "enter")
    assert entry.evaluate("el => el.tagName === 'BUTTON'"), surface
    expect(entry).to_have_text(name)
    return entry


def enter(page):
    entry = entry_button(page)
    entry.focus()
    expect(entry).to_be_focused()
    page.keyboard.press("Enter")
    expect_entry(page)


def expect_entry(page):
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
    page.evaluate("""() => {
      window.hits = []
      document.addEventListener('click', e => hits.push(e.target.id), true)
    }""")
    if record["case"] == "wide":
        record["historicalHit"] = page.evaluate("document.elementFromPoint(1536, 712.71)?.id")
    capture(page, record, "before-click")
    page.mouse.click(x, y)
    expect(page.locator("#result")).to_contain_text("输入已确认")
    # Reuse the original coordinates after the feedback has been painted.
    page.mouse.click(x, y)
    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    capture(page, record, "after-click")
    record["hits"] = page.evaluate("window.hits")
    assert record["hits"] == ["confirm", "confirm"]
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
    capture_escape(page, record)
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


def capture_escape(page, record):
    expect(page.locator("#enter")).to_be_focused()
    page.wait_for_function("document.fullscreenElement === null", timeout=5000)
    after = capture(page, record, "escape")
    assert not after["fullscreen"] and after["focus"] == "enter" and "已清除" in after["result"]


def held_exit(page, record):
    enter(page)
    confirm(page)
    trace_entry(page)
    page.evaluate("""() => {
      const exit = document.exitFullscreen.bind(document)
      document.exitFullscreen = () => new Promise(resolve => {
        window.releaseExit = () => resolve(exit())
      })
    }""")
    page.keyboard.press("Escape")
    expect(page.locator("#enter")).to_be_focused()
    pending = record["pendingExit"] = metrics(page)
    assert pending["fullscreen"] == "HTML" and pending["focus"] == "enter"
    assert pending["buffer"] is None and pending["distance"] is None and "已清除" in pending["result"]
    page.evaluate("""() => {
      Object.defineProperty(document, 'fullscreenElement', {
        configurable: true,
        get() {
          delete document.fullscreenElement
          const current = document.fullscreenElement
          window.releaseExit()
          return current
        }
      })
    }""")
    try:
        capture_escape(page, record)
        page.wait_for_function("entryEvents.some(e => e.event === 'fullscreenchange' && !e.fullscreen && e.trusted)")
    finally:
        record["events"] = page.evaluate("entryEvents")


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
    page.wait_for_function(
        "scrollY + innerHeight >= document.documentElement.scrollHeight")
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
        # Stay in the body margin even when the heading position changes.
        page.mouse.click(1, 250)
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


def slider_keys(page, record, settled):
    page.evaluate("""() => {
      window.steps = []
      const sample = (kind, event) => {
        const slider = document.querySelector('#card-width')
        if (!slider) return
        steps.push({ms: performance.now(), kind, key: event?.key, target: event?.target.id,
          trusted: event?.isTrusted, prevented: event?.defaultPrevented,
          focus: document.activeElement.id, max: slider.max, value: slider.value,
          label: document.querySelector('label[for=card-width] span').textContent,
          width: document.querySelector('#card').getBoundingClientRect().width})
      }
      for (const kind of ['focusin', 'keydown', 'input', 'keyup']) {
        window.addEventListener(kind, event => sample(kind, event))
      }
      requestAnimationFrame(function frame() {
        sample('frame')
        if (steps.length < 240) requestAnimationFrame(frame)
      })
    }""")
    for _ in range(24):
        if page.evaluate("document.activeElement.id") == "enter":
            break
        page.keyboard.press("Tab")
    expect(page.locator("#enter")).to_be_focused()
    page.keyboard.press("Enter")
    page.wait_for_function("document.activeElement.id === 'card-width'")
    if settled:
        expect(page.locator("#result")).to_contain_text("仅本次全屏有效")
    for _ in range(28):
        page.keyboard.press("ArrowRight")
    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    right = capture(page, record, "right")
    page.keyboard.press("ArrowLeft")
    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    left = capture(page, record, "left")
    steps = record["steps"] = page.evaluate("steps")
    first = next(step for step in steps
                 if step["kind"] == "focusin" and step["target"] == "card-width")
    assert first["value"] == "400" and int(first["max"]) > 400, first
    downs = [step for step in steps if step["kind"] == "keydown"]
    assert [step["key"] for step in downs] == ["ArrowRight"] * 28 + ["ArrowLeft"]
    assert all(step["trusted"] and not step["prevented"] and step["target"] == "card-width" for step in downs)
    assert [int(step["value"]) for step in steps if step["kind"] == "input"] == [*range(401, 429), 427]
    assert right["card"] == 428 and left["card"] == 427
    expect(page.locator('label[for=card-width] span')).to_have_text("427 CSS px")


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
    if entering:
        # Even a real host change cannot authorize an unresolved request.
        page.press("#enter", "Enter")
        page.wait_for_function("document.fullscreenElement && window.release !== undefined")
        expect(page.get_by_role("status")).to_contain_text("正在请求全屏")
        capture(page, record, "pending", pending_entry=True)
        page.keyboard.press("Escape")
        page.wait_for_function("!document.fullscreenElement")
    else:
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
    check_listeners(page, record, "denied", 0)
    assert not capture(page, record, "denied")["fullscreen"]
    enter(page)
    capture(page, record, "retry")


def check_listeners(page, record, name, expected, changes=None):
    # Count actual listeners in the isolated test page without wrapping DOM APIs.
    cdp = page.context.new_cdp_session(page)
    try:
        counts = cdp.send("Runtime.evaluate", {
            "expression": "['keydown','fullscreenchange'].map(k => getEventListeners(document)[k]?.length || 0)",
            "includeCommandLineAPI": True, "returnByValue": True,
        })["result"]["value"]
    finally:
        cdp.detach()
    record.setdefault("listeners", {})[name] = counts
    # The shared header keeps one document keydown listener for the mobile
    # navigation menu (Escape restores focus); count calibration's listeners
    # on top of that persistent handler.
    persistent_keydown = 1
    assert counts == [
        expected + persistent_keydown,
        expected if changes is None else changes,
    ], (name, counts)


def trace_entry(page):
    # Use window capture so the document listener counts only include the app.
    page.evaluate("""() => {
      window.entryEvents = []
      for (const type of ['keydown', 'fullscreenchange', 'focusin']) {
        window.addEventListener(type, e => entryEvents.push({
          ms: performance.now(), event: e.key || e.type, trusted: e.isTrusted,
          target: e.target.id || e.target.tagName, fullscreen: document.fullscreenElement?.tagName || null,
          rendered: !!document.querySelector('#surface')
        }), true)
      }
    }""")


def pause_frames(page):
    page.evaluate("""() => {
      const frame = window.requestAnimationFrame.bind(window), queue = []
      window.requestAnimationFrame = f => queue.push(f)
      window.resumeFrames = () => { window.requestAnimationFrame = frame; queue.forEach(f => frame(f)) }
    }""")


def interrupted_retry(page, record, cancel, hold_frame=False):
    trace_entry(page)
    page.evaluate("""() => {
      const root = document.documentElement, enter = root.requestFullscreen.bind(root)
      const exit = document.exitFullscreen.bind(document)
      window.calls = 0
      root.requestFullscreen = () => ++calls === 2 ? Promise.resolve() : enter()
      document.exitFullscreen = () => new Promise((resolve, reject) => {
        delete document.exitFullscreen
        window.releaseExit = () => exit().then(resolve, reject)
      })
    }""")
    enter(page)
    page.keyboard.press("Escape")
    expect(page.locator("#enter")).to_be_focused()
    page.keyboard.press("Enter")
    expect_entry(page)
    if cancel:
        page.keyboard.press("Escape")
        expect(page.locator("#enter")).to_be_focused()
        page.wait_for_function("!document.fullscreenElement")
    else:
        # Give the superseded session a visible value and confirmation. The
        # third fullscreen grant can precede the DOM patch that clears them.
        confirm(page)
        if hold_frame:
            pause_frames(page)
    page.evaluate("window.releaseExit()")
    if cancel:
        expect(page.locator("#enter")).to_be_focused()
        check_listeners(page, record, "cancel", 0)
        assert not capture(page, record, "cancel")["fullscreen"]
    else:
        page.wait_for_function(
            "calls === 3 && document.fullscreenElement === document.documentElement",
            polling=10, timeout=5000,
        )
        if hold_frame:
            # Before rendering, the confirmed form still belongs to request 2.
            expect(page.locator("#distance")).to_have_value("500")
            check_listeners(page, record, "beforePaint", 1, 0)
            page.evaluate("window.resumeFrames()")
        # Readiness must belong to request 3 before counting listeners or
        # comparing screenshots. The canvas and its backing size can be reused.
        expect_entry(page)
        check_listeners(page, record, "retry", 1)
        capture(page, record, "retry")
        page.keyboard.press("Tab")
        expect(page.locator("#distance")).to_be_focused()
        page.keyboard.type("550")
        page.keyboard.press("Tab")
        expect(page.locator("#confirm")).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("#result")).to_contain_text("视距 550 mm")
        capture(page, record, "confirmed")
        # Use a native exit outside the app to exercise the rebound watcher.
        page.evaluate("document.exitFullscreen()")
        expect(page.locator("#enter")).to_be_focused()
        check_listeners(page, record, "exit", 0)
    record["events"] = page.evaluate("entryEvents")
    record["calls"] = page.evaluate("calls")
    assert record["calls"] == (2 if cancel else 3)


def immediate_escape(page, record, hold_frame=False, retry_before_frame=False):
    trace_entry(page)
    if hold_frame:
        pause_frames(page)
    page.press("#enter", "Enter")
    if hold_frame:
        page.wait_for_function("document.fullscreenElement === document.documentElement", polling=10)
    page.keyboard.press("Escape")
    if retry_before_frame:
        page.keyboard.press("Enter")
    if hold_frame:
        page.evaluate("window.resumeFrames()")
    page.wait_for_timeout(810)
    record["events"] = page.evaluate("window.entryEvents")
    keys = [e for e in record["events"] if e["event"] == "Escape"]
    assert len(keys) == 1 and keys[0]["trusted"]
    if hold_frame:
        assert keys[0]["fullscreen"] == "HTML" and not keys[0]["rendered"]
    if retry_before_frame:
        assert [e["target"] for e in record["events"] if e["event"] == "Enter"] == ["enter", "enter"]
        expect_entry(page)
        check_listeners(page, record, "retry", 1)
        capture(page, record, "retry")
        page.keyboard.press("Escape")
        expect(page.locator("#enter")).to_be_focused()
        check_listeners(page, record, "exit", 0)
        return
    data = capture(page, record, "after")
    assert not data["fullscreen"] and data["focus"] == "enter" and "已清除" in data["result"]
    expect(page.locator("#surface")).to_have_count(0)
    check_listeners(page, record, "after", 0)
    enter(page)
    check_listeners(page, record, "retry", 1)
    capture(page, record, "retry")


def cancel_pending(page, record, retry, reject):
    trace_entry(page)
    # Hold the call itself, not just its notification. A late success really
    # enters Chromium fullscreen even if the app already cancelled the request.
    page.evaluate("""() => {
      const root = document.documentElement, native = root.requestFullscreen.bind(root)
      window.calls = 0
      root.requestFullscreen = () => {
        if (++calls > 1) return native()
        return new Promise((resolve, reject) => {
          window.release = fail => {
            if (fail) return reject(new TypeError())
            return native().then(resolve)
          }
        })
      }
    }""")
    page.press("#enter", "Enter")
    page.keyboard.press("Escape")
    if retry:
        page.keyboard.press("Enter")
        expect_entry(page)
        confirm(page)
    else:
        expect(page.get_by_role("status")).to_contain_text("已取消")
        expect(page.locator("#enter")).to_be_focused()
    record["calls"] = page.evaluate("window.calls")
    assert record["calls"] == (2 if retry else 1)
    check_listeners(page, record, "before", int(retry))
    before = capture(page, record, "before")
    page.evaluate("fail => window.release(fail)", reject)
    page.wait_for_timeout(810)
    record["events"] = page.evaluate("window.entryEvents")
    assert capture(page, record, "released") == before
    check_listeners(page, record, "released", int(retry))
    if not retry:
        assert not any(e["rendered"] for e in record["events"])
        enter(page)
    page.keyboard.press("Escape")
    expect(page.locator("#enter")).to_be_focused()
    check_listeners(page, record, "exit", 0)


def overlapping_entry(page, record):
    # The first change event has no id and must not be credited to the retry.
    trace_entry(page)
    page.evaluate("""() => {
      const root = document.documentElement, native = root.requestFullscreen.bind(root)
      window.calls = 0
      root.requestFullscreen = () => new Promise((resolve, reject) => {
        if (++calls === 1) window.release = () => native().then(resolve)
        else window.denyRetry = () => { delete root.requestFullscreen; reject(new TypeError()) }
      })
    }""")
    page.press("#enter", "Enter")
    page.keyboard.press("Escape")
    page.keyboard.press("Enter")
    record["calls"] = page.evaluate("window.calls")
    assert record["calls"] == 2
    page.evaluate("window.release()")
    page.wait_for_function("entryEvents.some(e => e.event === 'fullscreenchange')")
    page.evaluate("window.denyRetry()")
    expect(page.get_by_role("status")).to_contain_text("无法进入全屏")
    page.wait_for_function("!document.fullscreenElement")
    record["events"] = page.evaluate("window.entryEvents")
    assert not any(e["rendered"] for e in record["events"])
    assert capture(page, record, "denied")["focus"] == "enter"
    check_listeners(page, record, "denied", 0)
    enter(page)


def queued_change(page, record, outcome, exit_mode, painted=False):
    # The first entry promise has settled. Its change notification can still
    # reach the app while the previous exit failed or remains unresolved.
    trace_entry(page)
    page.evaluate("""mode => {
      const root = document.documentElement, enter = root.requestFullscreen.bind(root)
      const exit = document.exitFullscreen.bind(document)
      window.calls = 0
      window.exits = 0
      root.requestFullscreen = () => {
        if (++calls !== 2) return enter()
        return new Promise((resolve, reject) => {
          window.finishRetry = ok => ok ? enter().then(resolve, reject) : reject(new TypeError())
        })
      }
      document.exitFullscreen = () => {
        if (++exits !== 1) return exit()
        if (mode === 'failed') return Promise.reject(new TypeError())
        return new Promise((_, reject) => { window.failExit = () => reject(new TypeError()) })
      }
    }""", exit_mode)
    if painted:
        enter(page)
        page.wait_for_function("entryEvents.some(e => e.event === 'fullscreenchange' && e.trusted)")
        pause_frames(page)
    else:
        pause_frames(page)
        page.press("#enter", "Enter")
        page.wait_for_function("document.fullscreenElement === document.documentElement", polling=10)
    page.keyboard.press("Escape")
    page.keyboard.press("Enter")
    check_listeners(page, record, "beforePaint", 1, 0)
    page.evaluate("window.resumeFrames()")
    # Replay a change after the retry starts, regardless of the native event order.
    page.evaluate("document.dispatchEvent(new Event('fullscreenchange'))")
    expect(page.get_by_role("status")).to_contain_text("正在请求全屏")
    check_listeners(page, record, "pending", 1, 0)
    assert capture(page, record, "pending", pending_entry=True)["focus"] == "enter"
    expect(page.locator("#confirm")).to_have_count(0)
    page.keyboard.press("Enter")
    record["counts"] = page.evaluate("[calls, exits]")
    assert record["counts"] == [2, 1]
    if exit_mode == "held" and outcome == "denied":
        page.evaluate("window.failExit()")
        expect(page.get_by_role("status")).to_contain_text("正在请求全屏")
    page.evaluate("ok => window.finishRetry(ok)", outcome == "granted")
    if outcome == "denied":
        expect(page.get_by_role("status")).to_contain_text("无法进入全屏")
        page.wait_for_function("!document.fullscreenElement", polling=10)
        record["deniedCounts"] = page.evaluate("[calls, exits]")
        assert record["deniedCounts"] == [2, 2]
        page.evaluate("document.dispatchEvent(new Event('fullscreenchange'))")
        check_listeners(page, record, "denied", 0)
        assert capture(page, record, "denied")["focus"] == "enter"
        enter(page)
    else:
        expect_entry(page)
    confirm(page)
    before = capture(page, record, "confirmed")
    if exit_mode == "held" and outcome == "granted":
        page.evaluate("window.failExit()")
    page.evaluate("document.dispatchEvent(new Event('fullscreenchange'))")
    page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
    assert capture(page, record, "late") == before
    check_listeners(page, record, "late", 1)
    record["events"] = page.evaluate("window.entryEvents")
    keys = [e for e in record["events"] if e["event"] in ("Enter", "Escape")]
    # After a painted calibration, Chromium may restore focus to #enter during
    # native fullscreen exit before the synthetic retry arrives; both #enter
    # and the held #card-width slider are valid retry targets.
    expected_targets = ("card-width", "enter") if painted else ("enter",)
    assert keys[2]["target"] in expected_targets, keys[2]
    assert keys[2]["fullscreen"] == "HTML" and keys[2]["trusted"]
    assert any(e["event"] == "fullscreenchange" and not e["trusted"] for e in record["events"])
    page.keyboard.press("Escape")
    expect(page.locator("#enter")).to_be_focused()
    check_listeners(page, record, "exit", 0)


def adjacent_retry(page, record, hold_exit=False):
    trace_entry(page)
    if hold_exit:
        enter(page)
        # Normal Enter on the slider or distance field must not restart entry.
        page.keyboard.press("Enter")
        page.locator("#distance").fill("500")
        page.keyboard.press("Enter")
        expect(page.locator("#distance")).to_be_focused()
        expect(page.locator("#distance")).to_have_value("500")
        page.locator("#card-width").focus()
        # Drain the input paint before installing the synthetic exit barrier.
        page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
        pause_frames(page)
    else:
        page.press("#enter", "Enter")
    page.keyboard.press("Escape")
    if hold_exit:
        page.wait_for_function("!document.fullscreenElement", polling=10)
    page.keyboard.press("Enter")
    if hold_exit:
        page.evaluate("window.resumeFrames()")
    record["events"] = page.evaluate("window.entryEvents")
    keys = [e for e in record["events"] if e["event"] in ("Enter", "Escape")]
    assert [e["event"] for e in keys[-3:]] == ["Enter", "Escape", "Enter"]
    assert all(e["trusted"] for e in keys)
    last = keys[-1]
    assert last["trusted"] and last["target"] in ("enter", "card-width", "calibration-heading")
    if hold_exit:
        assert last["target"] == "card-width" and not last["fullscreen"]
    expect_entry(page)
    record["events"] = page.evaluate("window.entryEvents")
    check_listeners(page, record, "retry", 1)
    capture(page, record, "retry")
    page.keyboard.press("Escape")
    expect(page.locator("#enter")).to_be_focused()
    check_listeners(page, record, "exit", 0)


def first_paint_retry(page, record):
    # Let calibration render once, then hold the frame that would focus the
    # measured slider. Deliver all three keys through Chromium.
    trace_entry(page)
    page.evaluate("""() => {
      const frame = window.requestAnimationFrame.bind(window), queue = []
      let held = false
      window.requestAnimationFrame = function request(callback) {
        if (held) { queue.push(callback); return }
        return frame(time => {
          callback(time)
          if (document.querySelector('#surface')) held = true
        })
      }
      window.resumeFrames = () => {
        window.requestAnimationFrame = frame
        queue.forEach(callback => frame(callback))
      }
    }""")
    page.press("#enter", "Enter")
    page.wait_for_function("document.querySelector('#surface')?.dataset.size", polling=10)
    page.keyboard.press("Escape")
    page.wait_for_function("!document.fullscreenElement", polling=10)
    page.keyboard.press("Enter")
    page.evaluate("window.resumeFrames()")
    record["events"] = page.evaluate("entryEvents")
    expect_entry(page)
    keys = [e for e in record["events"] if e["event"] in ("Enter", "Escape")]
    assert [(e["event"], e["target"]) for e in keys] == [
        ("Enter", "enter"), ("Escape", "calibration-heading"), ("Enter", "calibration-heading"),
    ]
    assert all(e["trusted"] for e in keys)
    check_listeners(page, record, "retry", 1)
    capture(page, record, "retry")
    page.keyboard.press("Escape")
    expect(page.locator("#enter")).to_be_focused()
    check_listeners(page, record, "exit", 0)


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
    run(browser, "held-exit", {"width": 1920, "height": 1080}, 2, held_exit)
    for outcome in ["denied", "granted"]:
        for mode in ["failed", "held"]:
            run(browser, f"queued-{mode}-{outcome}", base, 1, queued_change, outcome, mode)
            run(browser, f"painted-{mode}-{outcome}", base, 1, queued_change, outcome, mode, True)
    run(browser, "slider-handoff", base, 1, adjacent_retry, True)
    run(browser, "first-paint-handoff", base, 1, first_paint_retry)
    run(browser, "held-frame", base, 1, immediate_escape, True)
    run(browser, "held-frame-retry", base, 1, immediate_escape, True, True)
    run(browser, "interrupted-retry", base, 1, interrupted_retry, False)
    run(browser, "interrupted-retry-held-frame", base, 1, interrupted_retry, False, True)
    run(browser, "interrupted-cancel", base, 1, interrupted_retry, True)
    for width, height, dpr in [(1440, 900, 1), (1920, 1080, 2)]:
        for settled in [False, True]:
            run(browser, f"slider-{width}-{'stable' if settled else 'immediate'}",
                {"width": width, "height": height}, dpr, slider_keys, settled)
    run(browser, "overlap", base, 1, overlapping_entry)
    for retry in [False, True]:
        for reject in [False, True]:
            case = f"cancel-{'retry' if retry else 'idle'}-{'reject' if reject else 'success'}"
            run(browser, case, base, 1, cancel_pending, retry, reject)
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


def check_entry_context(browser):
    """Lock each surface's #enter to its exact accessible name and behavior."""
    for surface, path, name, other in [
        ("home", "", "试用校准", "全屏校准"),
        ("training", "?mode=single&session=a", "全屏校准", "试用校准"),
    ]:
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        try:
            response = page.goto((ROOT / "index.html").as_uri() + path)
            assert response is not None and response.status == 200
            page.evaluate("document.fonts.ready")
            expect(page.locator("main.gs-home")).to_have_count(1 if surface == "home" else 0)
            entry = entry_button(page)
            expect(entry).to_have_text(name)
            expect(page.locator("#enter")).to_have_text(name)
            expect(page.get_by_role("button", name=other, exact=True)).to_have_count(0)
            entry.focus()
            expect(entry).to_be_focused()
            page.keyboard.press("Enter")
            expect_entry(page)
            page.keyboard.press("Escape")
            page.wait_for_function("document.fullscreenElement === null")
            expect(page.locator("#enter")).to_be_focused()
            expect(page.locator("#enter")).to_have_text(name)
            assert not errors, (surface, errors)
        finally:
            context.close()


def check_immediate_escape():
    for i in range(12):
        with headless_browser() as browser:
            run(browser, f"native-escape-{i}", {"width": 1440, "height": 900}, 1, immediate_escape)
            run(browser, f"native-retry-{i}", {"width": 1440, "height": 900}, 1, adjacent_retry)


if __name__ == "__main__":
    with headless_browser() as browser:
        check_calibration(browser)
    check_immediate_escape()
