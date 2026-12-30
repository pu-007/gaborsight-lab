"""P6.1 home/navigation fix acceptance test (new dedicated home test).

Runs only against a private local HTTP server and isolated headless Linux
Chromium contexts. No desktop display, personal profile or external network is
used. Screenshots and a JSON report are written under --output.
"""
import argparse
import json
import math
import re
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect

from browser import headless_browser

ROOT = Path(__file__).resolve().parents[1]

TRAINING_URLS = [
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
]
CONFIG_URLS = [
    "?mode=single&session=a&configure=1",
    "?mode=clear-full&session=a&configure=1",
    "?mode=moving&session=a&configure=1",
    "?mode=crowding&session=a&configure=1",
    "?mode=crowding-direction&session=a&configure=1",
    "?mode=triplet&protocol=contrast-full&session=a&configure=1",
    "?mode=triplet&protocol=spacing-full&session=a&configure=1",
    "?mode=triplet&protocol=control-full&session=a&configure=1",
]
EXPECTED_20 = TRAINING_URLS + CONFIG_URLS

TRIPLET_GROUPS = [
    (
        "中心对比度",
        "?mode=triplet&protocol=contrast&session=a",
        "?mode=triplet&protocol=contrast-full&session=a",
        "?mode=triplet&protocol=contrast-full&session=a&configure=1",
    ),
    (
        "侧翼间距（探索性）",
        "?mode=triplet&protocol=spacing&session=a",
        "?mode=triplet&protocol=spacing-full&session=a",
        "?mode=triplet&protocol=spacing-full&session=a&configure=1",
    ),
    (
        "无侧翼对照",
        "?mode=triplet&protocol=control&session=a",
        "?mode=triplet&protocol=control-full&session=a",
        "?mode=triplet&protocol=control-full&session=a&configure=1",
    ),
]
TRIPLET_ACTIONS = ["演示 4 题", "完整实验", "配置"]
NAV_NAMES = {"实验大厅", "历史记录", "备份与恢复", "视觉科学画廊", "使用说明", "GitHub"}

VIEWPORTS = [
    ("1440x900-light", 1440, 900, 1, "light"),
    ("1440x900-dark", 1440, 900, 1, "dark"),
    ("1920x1080-dpr2", 1920, 1080, 2, "light"),
    ("1024x768", 1024, 768, 1, "light"),
    ("768x1024", 768, 1024, 1, "light"),
    ("360x800-light", 360, 800, 1, "light"),
    ("390x844-light", 390, 844, 1, "light"),
    ("390x844-dark", 390, 844, 1, "dark"),
    ("zoom-200", 720, 450, 2, "light"),
]

CONTRAST_JS = r"""(el) => {
  const parse = value => {
    const m = value.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const parts = m[1].split(',').map(x => parseFloat(x));
    const alpha = parts.length >= 4 ? parts[3] : 1;
    return [parts[0], parts[1], parts[2], alpha];
  };
  const lum = rgb => {
    const f = c => { c /= 255; return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(rgb[0]) + 0.7152 * f(rgb[1]) + 0.0722 * f(rgb[2]);
  };
  const ratio = (a, b) => {
    const la = lum(a), lb = lum(b);
    return Math.round(((Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05)) * 100) / 100;
  };
  const bgOf = el => {
    let node = el;
    while (node && node.nodeType === 1) {
      const c = parse(getComputedStyle(node).backgroundColor);
      if (c && c[3] > 0.9) return c;
      node = node.parentElement;
    }
    return [255, 255, 255];
  };
  const style = getComputedStyle(el);
  const color = parse(style.color);
  const bg = bgOf(el);
  const rect = el.getBoundingClientRect();
  return {
    tag: el.tagName.toLowerCase(),
    cls: String(el.className || ''),
    text: (el.innerText || '').trim(),
    color: style.color,
    background: `rgb(${Math.round(bg[0])}, ${Math.round(bg[1])}, ${Math.round(bg[2])})`,
    ratio: color ? ratio(color, bg) : 0,
    fontSize: parseFloat(style.fontSize),
    fontWeight: parseInt(style.fontWeight) || 400,
    outlineWidth: parseFloat(style.outlineWidth) || 0,
    focusVisible: el.matches(':focus-visible'),
    visible: rect.width > 0 && rect.height > 0 && style.display !== 'none' &&
      style.visibility !== 'hidden',
  };
}"""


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


def goto_home(page, origin):
    response = page.goto(origin + "/")
    assert response is not None and response.status == 200
    page.evaluate("document.fonts.ready")


def no_overflow(page, label):
    overflow = page.evaluate(
        "document.documentElement.scrollWidth - innerWidth"
    )
    assert overflow <= 0, (label, "horizontal overflow", overflow)


def assert_contrast(data, label, minimum=4.5):
    assert data["visible"], (label, "not visible", data)
    assert data["ratio"] >= minimum, (label, "contrast", data)


def check_home_content(page, label):
    expect(page.locator(".gs-site-header .gs-brand strong")).to_have_text(
        "GaborSight Lab"
    )
    expect(page.locator("h1")).to_have_text("探索视觉感知")

    # Duplicate platform / tech-stack lines were removed from the hero.
    hero_text = page.locator(".gs-hero-copy").inner_text()
    assert "VISUAL PSYCHOPHYSICS" not in hero_text, (label, hero_text)
    assert "基于 MoonBit" not in hero_text, (label, hero_text)
    assert page.locator(".gs-hero-copy .gs-eyebrow").count() == 0
    assert page.locator(".gs-hero-copy .gs-subtitle").count() == 0
    lede = page.locator(".gs-hero-copy .gs-lede")
    expect(lede).to_be_visible()
    assert len(lede.inner_text().strip()) >= 8, label
    hero_note = page.locator(".gs-hero-note").inner_text()
    assert "全屏校准" in hero_note and "本地" in hero_note, (label, hero_note)
    assert any(word in hero_note for word in ("不适", "停止")), (label, hero_note)

    primary = page.get_by_role("link", name="进入单图练习", exact=True)
    expect(primary).to_be_visible()
    assert primary.get_attribute("href") == "?mode=single&session=a"
    browse = page.get_by_role("link", name="选其他模式", exact=True)
    expect(browse).to_be_visible()
    assert browse.get_attribute("href") == "#modes"
    assert page.locator(".gs-hero-actions .gs-btn-primary").count() == 1

    # Preview keeps the teaching diagram and names calibration honestly.
    expect(page.locator(".gs-preview")).to_be_visible()
    expect(page.locator(".gs-preview .field")).to_have_count(2)
    expect(page.locator(".gs-preview article strong")).to_have_text(
        ["中心目标", "空白背景"]
    )
    expect(page.get_by_role("button", name="单目标检测")).to_be_disabled()
    expect(page.get_by_role("button", name="单目标检测")).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(page.get_by_role("button", name="侧向掩蔽")).to_be_enabled()
    expect(page.get_by_role("button", name="交换时段顺序")).to_be_visible()
    expect(page.locator("#enter")).to_have_text("试用校准")
    expect(page.locator(".gs-preview")).to_contain_text("不计时")
    expect(page.locator(".gs-preview")).to_contain_text("不保存")

    # Guide keeps three compact steps, safety/privacy text and folded details.
    guide = page.locator(".first-visit.gs-guide")
    expect(guide).to_be_visible()
    expect(guide.locator("h2")).to_have_text("第一次使用？")
    assert guide.locator(".gs-step").count() == 3
    for text in ("选择实验", "校准屏幕", "完成作答并查看结果"):
        expect(guide).to_contain_text(text)
    expect(guide).to_contain_text("不是医学诊断")
    expect(guide).to_contain_text("记录只保存在当前浏览器本地")
    expect(guide).to_contain_text("如感不适请立即停止")
    assert guide.locator("details").count() == 3

    # Five mode cards, 3 + 2 on desktop, with unified action/config rows.
    cards = page.locator(".gs-mode-card")
    expect(cards).to_have_count(5)
    assert cards.locator("h3").all_inner_texts() == [
        "单图检测",
        "三图实验",
        "清晰图像",
        "移图实验",
        "拥挤实验",
    ]
    assert page.locator(".gs-mode-card .gs-btn-primary").count() == 5
    assert page.locator(".gs-mode-card .gs-card-config").count() == 5
    for index in range(5):
        card = cards.nth(index)
        assert card.locator(".gs-card-config a[href]").count() >= 1, (
            label,
            index,
            "config row",
        )

    # Clear card: wording and distinct amber top rule.
    clear = page.locator(".gs-card-clear")
    assert "比哪段更清晰" in clear.inner_text(), clear.inner_text()
    clear_color = clear.evaluate(
        "el => getComputedStyle(el).borderTopColor"
    )
    triplet_color = page.locator(".gs-card-triplet").evaluate(
        "el => getComputedStyle(el).borderTopColor"
    )
    assert clear_color != triplet_color, (clear_color, triplet_color)
    clear_visual = clear.locator(".gs-gabor-faint")
    assert clear_visual.count() == 1
    faint_style = clear_visual.evaluate(
        "el => { const s = getComputedStyle(el); return {image: s.backgroundImage,"
        " opacity: s.opacity, width: el.getBoundingClientRect().width,"
        " height: el.getBoundingClientRect().height}; }"
    )
    assert faint_style["image"] != "none" and faint_style["width"] > 10, faint_style

    # Moving card: two-key wording and key legend consistent with the protocol.
    moving = page.locator(".gs-card-moving")
    moving_text = moving.inner_text()
    assert "单时段 · 两键判断" in moving_text, moving_text
    assert "四方向" not in moving_text, moving_text
    assert "1AFC" in moving_text, moving_text
    legend = moving.locator(".gs-key-hints").inner_text()
    for token in ("←", "1", "→", "2"):
        assert token in legend, (label, legend)
    assert moving.get_by_role("link", name=re.compile("进入移图训练")).count() == 1

    # Gallery shortcut stays available and uses one name.
    gallery_links = page.locator('a[href="./gallery/"]')
    assert gallery_links.count() >= 2, (label, gallery_links.count())
    assert page.locator(".gs-nav-link", has_text="视觉科学画廊").count() >= 1

    # Every old public URL is still reachable; unique training/config set is 20.
    hrefs = page.evaluate(
        "() => Array.from(document.querySelectorAll('a[href]'))"
        ".map(a => a.getAttribute('href'))"
    )
    href_set = set(hrefs)
    for required in EXPECTED_20 + ["?mode=backup"]:
        assert required in href_set, (label, "missing entry", required)
    training_config = {
        href for href in hrefs
        if href.startswith("?mode=") and href != "?mode=backup"
    }
    assert training_config == set(EXPECTED_20), (
        label,
        "unique URL set",
        sorted(training_config),
    )
    assert "?view=history" in href_set
    assert "https://github.com/pu-007/gaborsight-science" in href_set
    assert any("github.com/pu-007/gaborsight-lab" in href for href in hrefs)
    assert any("docs/story/evolution.md" in href for href in hrefs)

    # No fake or empty links.
    bad = page.evaluate(
        "() => Array.from(document.querySelectorAll('a')).filter(a =>"
        " !a.getAttribute('href') || a.getAttribute('href') === '#')"
        ".map(a => (a.innerText || '').trim())"
    )
    assert not bad, (label, "empty links", bad)

    footer = page.locator("footer")
    expect(footer).to_contain_text("本应用不提供医学评估")
    expect(footer).to_contain_text("GaborSight Lab 0.6.0")
    expect(footer).to_contain_text("Science 0.6.0")
    expect(footer).to_contain_text("静态托管方可能保留服务器访问日志")


CARD_METRICS_JS = r"""() => {
  const rect = el => {
    const r = el.getBoundingClientRect();
    return {top: r.top, left: r.left, right: r.right, bottom: r.bottom,
            width: r.width, height: r.height};
  };
  const style = el => {
    const s = getComputedStyle(el);
    return {fontSize: parseFloat(s.fontSize), lineHeight: parseFloat(s.lineHeight),
            letterSpacing: s.letterSpacing, fontFamily: s.fontFamily};
  };
  const orphanTail = el => {
    const chars = [];
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      for (let i = 0; i < node.textContent.length; i++) {
        const ch = node.textContent[i];
        if (/\s/.test(ch)) continue;
        const range = document.createRange();
        range.setStart(node, i);
        range.setEnd(node, i + 1);
        const r = range.getBoundingClientRect();
        if (r.width === 0 && r.height === 0) continue;
        chars.push({mid: (r.top + r.bottom) / 2, ch, top: r.top});
      }
    }
    const lines = [];
    for (const item of chars) {
      let line = lines.find(line => Math.abs(line.mid - item.mid) < 5);
      if (!line) { line = {mid: item.mid, text: ''}; lines.push(line); }
      line.text += item.ch;
    }
    lines.sort((a, b) => a.mid - b.mid);
    return lines.length ? lines[lines.length - 1].text : '';
  };
  const cards = Array.from(document.querySelectorAll('.gs-mode-card')).map(card => {
    const desc = card.querySelector('.gs-card-desc');
    const actions = card.querySelector('.gs-card-actions');
    const primary = card.querySelector('.gs-card-actions .gs-btn-primary');
    const secondary = card.querySelector('.gs-card-actions .gs-btn-secondary');
    const config = card.querySelector('.gs-card-config');
    const configLink = config ? config.querySelector('a') : null;
    return {
      class: card.className,
      top: rect(card).top, height: rect(card).height,
      card: rect(card),
      visual: rect(card.querySelector('.gs-card-visual')),
      title: rect(card.querySelector('h3')),
      titleStyle: style(card.querySelector('h3')),
      kicker: rect(card.querySelector('.gs-card-kicker')),
      kickerStyle: style(card.querySelector('.gs-card-kicker')),
      indexStyle: style(card.querySelector('.gs-card-index')),
      desc: rect(desc), descStyle: style(desc),
      descText: desc ? desc.innerText : '', descTail: desc ? orphanTail(desc) : '',
      actions: actions ? rect(actions) : null,
      primary: primary ? rect(primary) : null,
      secondary: secondary ? rect(secondary) : null,
      config: config ? rect(config) : null,
      configLink: configLink ? rect(configLink) : null,
    };
  });
  const h1 = document.querySelector('.gs-home h1');
  const heroPrimary = document.querySelector('.gs-hero-actions .gs-btn-primary');
  const firstCard = document.querySelector('.gs-mode-card');
  const guide = document.querySelector('.gs-guide');
  return {
    h1: {...rect(h1), ...style(h1), text: h1.innerText},
    heroPrimary: heroPrimary ? rect(heroPrimary) : null,
    firstCardTop: firstCard ? rect(firstCard).top : null,
    guideHeight: guide ? rect(guide).height : null,
    cards,
  };
}"""


def cluster_rows(cards, tolerance=2.0):
    rows = []
    for card in sorted(cards, key=lambda c: c["top"]):
        if not rows or abs(card["top"] - rows[-1][0]["top"]) > tolerance:
            rows.append([card])
        else:
            rows[-1].append(card)
    return rows


def check_card_layout(browser, origin, out, report):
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
            goto_home(page, origin)
            check_home_content(page, label)
            no_overflow(page, label)
            data = page.evaluate(CARD_METRICS_JS)
            rows = cluster_rows(data["cards"])
            if width >= 1440:
                assert [len(row) for row in rows] == [3, 2], (
                    label,
                    [len(row) for row in rows],
                )
            elif width >= 1000:
                assert [len(row) for row in rows] == [2, 2, 1], (
                    label,
                    [len(row) for row in rows],
                )
            elif width <= 480:
                assert [len(row) for row in rows] == [1, 1, 1, 1, 1], (
                    label,
                    [len(row) for row in rows],
                )

            for row in rows:
                for key in ("visual", "title", "desc", "actions", "config"):
                    values = [card[key] for card in row]
                    assert all(value is not None for value in values), (
                        label, key, values,
                    )
                    tops = [value["top"] for value in values]
                    assert max(tops) - min(tops) <= 2.05, (
                        label, key, "top edge difference", tops,
                    )
                primary_tops = [card["primary"]["top"] for card in row]
                assert max(primary_tops) - min(primary_tops) <= 2.05, (
                    label, "primary row tops", primary_tops,
                )
                config_tops = [card["configLink"]["top"] for card in row]
                assert max(config_tops) - min(config_tops) <= 2.05, (
                    label, "config row tops", config_tops,
                )
                # One primary and one-level controls share the same top edge.
                for card in row:
                    if card["secondary"]:
                        assert abs(card["secondary"]["top"] - card["primary"]["top"]) <= 2.05, (
                            label, "secondary vs primary", card["primary"], card["secondary"],
                        )

            for card in data["cards"]:
                desc = card["desc"]
                line = card["descStyle"]["lineHeight"]
                assert desc["height"] <= 2 * line + 2.05, (
                    label, "description exceeds two lines", card["descText"],
                    desc["height"], line,
                )
                assert card["descStyle"]["fontSize"] >= 15.0 or width <= 480, (
                    label, "description font", card["descStyle"],
                )
                # No one-character final line in card descriptions.
                tail = card["descTail"].strip()
                assert len(tail) >= 2, (
                    label, "single-character orphan", card["descText"], tail,
                )

            if width >= 1440 and not label.endswith("dark"):
                h1 = data["h1"]
                assert 56 - 0.2 <= h1["fontSize"] <= 60 + 0.2, (
                    label, "h1 size", h1["fontSize"],
                )
                spacing = float(h1["letterSpacing"].replace("px", ""))
                em = spacing / h1["fontSize"]
                assert -0.022 <= em <= -0.018, (label, "h1 tracking", spacing, em)
                for card in data["cards"]:
                    assert 19 <= card["titleStyle"]["fontSize"] <= 20.5, (
                        label, "card title size", card["titleStyle"],
                    )
                    assert 15 <= card["descStyle"]["fontSize"] <= 16.5, (
                        label, "card body size", card["descStyle"],
                    )
                    assert 12 <= card["kickerStyle"]["fontSize"] <= 14.5, (
                        label, "task label size", card["kickerStyle"],
                    )
                    assert 12 <= card["indexStyle"]["fontSize"] <= 14.5, (
                        label, "card index size", card["indexStyle"],
                    )

            if scheme == "dark":
                bg = page.evaluate(
                    "getComputedStyle(document.querySelector('main.gs-home')).backgroundColor"
                )
                assert bg == "rgb(14, 20, 23)", (label, bg)

            report.setdefault("layout", {})[label] = {
                "viewport": [width, height],
                "dpr": dpr,
                "color_scheme": scheme,
                "scroll": page.evaluate(
                    "[document.documentElement.scrollWidth,"
                    " document.documentElement.scrollHeight]"
                ),
                "rows": [[round(c["top"], 1) for c in row] for row in rows],
                "h1Font": data["h1"]["fontSize"],
                "h1Tracking": data["h1"]["letterSpacing"],
                "firstCardTop": data["firstCardTop"],
                "heroPrimary": data["heroPrimary"],
                "guideHeight": data["guideHeight"],
            }
            page.screenshot(path=out / f"{label}-viewport.png")
            page.screenshot(path=out / f"{label}-full.png", full_page=True)
            if label == "1440x900-light":
                page.locator(".gs-guide").screenshot(path=out / "guide-1440x900.png")
                page.locator("#modes").screenshot(path=out / "modes-1440x900.png")
            assert not errors, (label, errors)
        finally:
            context.close()


def check_home_fold(browser, origin, out, report):
    # 390×844: hero primary stays in the first screen and the first mode card
    # enters the second screen.
    context = browser.new_context(
        viewport={"width": 390, "height": 844},
        screen={"width": 390, "height": 844},
        device_scale_factor=1,
        color_scheme="light",
    )
    errors = []
    page = attached_page(context, errors)
    try:
        goto_home(page, origin)
        no_overflow(page, "390 fold")
        data = page.evaluate(CARD_METRICS_JS)
        hero_top = data["heroPrimary"]["top"]
        hero_bottom = data["heroPrimary"]["bottom"]
        assert hero_top <= 380, ("390 hero primary regressed", hero_top)
        assert hero_bottom <= 844, ("390 hero primary below fold", hero_bottom)
        first_card = data["firstCardTop"]
        assert first_card < 2 * 844, (
            "390 first mode card not in second screen", first_card,
        )
        report["fold_390"] = {
            "heroPrimary": data["heroPrimary"],
            "firstCardTop": first_card,
            "guideHeight": data["guideHeight"],
            "pageHeight": page.evaluate("document.documentElement.scrollHeight"),
        }
        assert not errors, errors
    finally:
        context.close()

    # 720×450 DPR2 equivalent 200% zoom: after #modes anchor jump the whole
    # primary button of the first mode card is visible.
    context = browser.new_context(
        viewport={"width": 720, "height": 450},
        screen={"width": 1440, "height": 900},
        device_scale_factor=2,
        color_scheme="light",
    )
    errors = []
    page = attached_page(context, errors)
    try:
        goto_home(page, origin)
        page.screenshot(path=out / "zoom-200-before-modes.png")
        browse = page.get_by_role("link", name="选其他模式", exact=True)
        expect(browse).to_be_visible()
        browse.click()
        page.wait_for_function("location.hash === '#modes'")
        page.wait_for_timeout(150)
        active = page.evaluate(
            "() => { const el = document.activeElement;"
            " return {id: el ? el.id : '', tag: el ? el.tagName : ''}; }"
        )
        assert active["id"] == "modes-title", ("200% focus target", active)
        button = page.locator(".gs-mode-card .gs-card-actions .gs-btn-primary").first
        rect = button.evaluate(
            "el => { const r = el.getBoundingClientRect();"
            " return {top: r.top, bottom: r.bottom, height: r.height}; }"
        )
        assert rect["top"] >= -0.5 and rect["bottom"] <= 450.5, (
            "200% first primary button not fully visible", rect,
        )
        page.screenshot(path=out / "zoom-200-after-modes.png")
        report["fold_200"] = {
            "active": active,
            "button": rect,
            "scrollY": page.evaluate("scrollY"),
        }
        assert not errors, errors
    finally:
        context.close()


PROTOCOL_METRICS_JS = r"""() => {
  const rect = el => {
    const r = el.getBoundingClientRect();
    return {top: r.top, left: r.left, right: r.right, bottom: r.bottom,
            width: r.width, height: r.height};
  };
  const groups = Array.from(document.querySelectorAll('.gs-protocol-group')).map(group => {
    const heading = group.querySelector('h4');
    const links = Array.from(group.querySelectorAll('.gs-protocol-action')).map(a => {
      const style = getComputedStyle(a);
      return {
        text: a.innerText.trim(),
        aria: a.getAttribute('aria-label'),
        href: a.getAttribute('href'),
        rect: rect(a),
        fontSize: parseFloat(style.fontSize),
      };
    });
    return {title: heading ? heading.innerText.trim() : '', links};
  });
  const details = document.querySelector('.gs-triplet-details');
  const grid = document.querySelector('.gs-mode-grid');
  const cards = Array.from(document.querySelectorAll('.gs-mode-card')).map(card => ({
    cls: card.className, rect: rect(card),
  }));
  return {
    groups,
    details: details ? rect(details) : null,
    detailsWidth: details ? rect(details).width : 0,
    gridWidth: grid ? rect(grid).width : 0,
    cards,
  };
}"""


def point_checks(page, inset=3.0):
    return page.evaluate(
        r"""(inset) => {
  const links = Array.from(document.querySelectorAll('.gs-protocol-action'));
  const results = [];
  const hit = (link, x, y) => {
    const el = document.elementFromPoint(x, y);
    if (!el) return {same: false, hit: null};
    return {same: el === link || link.contains(el),
            hit: el.closest('a') ? el.closest('a').getAttribute('aria-label') : el.tagName};
  };
  for (let i = 0; i < links.length; i++) {
    const link = links[i];
    link.scrollIntoView({block: 'center', inline: 'center'});
    const r = link.getBoundingClientRect();
    const points = {
      center: [r.left + r.width / 2, r.top + r.height / 2],
      left: [r.left + inset, r.top + r.height / 2],
      right: [r.right - inset, r.top + r.height / 2],
      top: [r.left + r.width / 2, r.top + inset],
      bottom: [r.left + r.width / 2, r.bottom - inset],
    };
    const out = {};
    for (const [name, [x, y]] of Object.entries(points)) out[name] = hit(link, x, y);
    results.push({aria: link.getAttribute('aria-label'), href: link.getAttribute('href'),
                  rect: {left: r.left, top: r.top, right: r.right, bottom: r.bottom,
                         width: r.width, height: r.height}, points: out});
  }
  const gaps = [];
  for (const group of document.querySelectorAll('.gs-protocol-group')) {
    const row = Array.from(group.querySelectorAll('.gs-protocol-action'));
    for (let i = 0; i + 1 < row.length; i++) {
      const a = row[i].getBoundingClientRect();
      const b = row[i + 1].getBoundingClientRect();
      const sameRow = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 0;
      let x, y;
      if (sameRow) {
        x = (a.right + b.left) / 2;
        y = (Math.max(a.top, b.top) + Math.min(a.bottom, b.bottom)) / 2;
      } else {
        x = (Math.max(a.left, b.left) + Math.min(a.right, b.right)) / 2;
        y = (a.bottom + b.top) / 2;
      }
      const el = document.elementFromPoint(x, y);
      gaps.push({
        group: group.querySelector('h4')?.innerText.trim() || '',
        between: [row[i].getAttribute('aria-label'), row[i + 1].getAttribute('aria-label')],
        x, y, hitAnchor: !!(el && el.closest('a')),
      });
    }
  }
  return {results, gaps};
}""",
        inset,
    )


def pair_gap_ok(rects, minimum=8.0):
    issues = []
    for i in range(len(rects)):
        for j in range(i + 1, len(rects)):
            a, b = rects[i], rects[j]
            gap_x = max(0.0, b["left"] - a["right"], a["left"] - b["right"])
            gap_y = max(0.0, b["top"] - a["bottom"], a["top"] - b["bottom"])
            if gap_x == 0 and gap_y == 0:
                issues.append(("overlap", i, j))
                continue
            distance = math.hypot(gap_x, gap_y)
            if distance < minimum - 0.2:
                issues.append((round(distance, 2), i, j, a, b))
    return issues


def open_triplet_details(page):
    summary = page.locator(".gs-triplet-details > summary")
    expect(summary).to_be_visible()
    if not page.locator(".gs-triplet-details").get_attribute("open") is not None:
        summary.click()
    expect(page.locator(".gs-triplet-details")).to_have_attribute("open", "")


def verify_group_data(data):
    assert len(data["groups"]) == 3, data["groups"]
    for group, (title, demo, full, config) in zip(data["groups"], TRIPLET_GROUPS):
        assert group["title"] == title, (group["title"], title)
        assert [link["text"] for link in group["links"]] == TRIPLET_ACTIONS, (
            title, [link["text"] for link in group["links"]],
        )
        for link, action, href in zip(
            group["links"], TRIPLET_ACTIONS, (demo, full, config)
        ):
            assert link["href"] == href, (title, action, link["href"], href)
            assert link["aria"] == f"{title}：{action}", (title, action, link["aria"])


def check_triplet_targets(browser, origin, out, report):
    # Desktop: click boxes >= 32, gaps >= 8, font >= 14, center/inner edges/gaps.
    context = browser.new_context(
        viewport={"width": 1440, "height": 900},
        screen={"width": 1440, "height": 900},
        device_scale_factor=1,
        color_scheme="light",
    )
    errors = []
    page = attached_page(context, errors)
    try:
        goto_home(page, origin)
        row1_before = [
            page.locator(".gs-mode-card").nth(i).bounding_box()
            for i in range(3)
        ]
        summary = page.locator(".gs-triplet-details > summary")
        summary.focus()
        page.keyboard.press("Enter")
        expect(page.locator(".gs-triplet-details")).to_have_attribute("open", "")
        metadata = page.evaluate(PROTOCOL_METRICS_JS)
        verify_group_data(metadata)
        # Details span the full grid row on desktop and sit below the first row.
        assert metadata["detailsWidth"] >= metadata["gridWidth"] - 2, metadata
        cards = metadata["cards"]
        row1 = sorted(cards[:3], key=lambda c: c["rect"]["top"])
        row2 = sorted(cards[3:], key=lambda c: c["rect"]["top"])
        assert metadata["details"]["top"] >= max(c["rect"]["bottom"] for c in row1) - 1, (
            "details must sit below first card row", metadata["details"], row1,
        )
        assert metadata["details"]["bottom"] <= min(c["rect"]["top"] for c in row2) + 1, (
            "details must precede second card row", metadata["details"], row2,
        )
        # Opening the details must not stretch the first-row cards.
        row1_after = [
            page.locator(".gs-mode-card").nth(i).bounding_box()
            for i in range(3)
        ]
        for before, after in zip(row1_before, row1_after):
            assert abs(before["height"] - after["height"]) <= 1.5, (
                "opening triplet details stretched a card", before, after,
            )

        all_links = [link for group in metadata["groups"] for link in group["links"]]
        assert len(all_links) == 9
        for group in metadata["groups"]:
            for link in group["links"]:
                assert link["fontSize"] >= 14 - 0.05, (group["title"], link)
                assert link["rect"]["height"] >= 32 - 0.05, (group["title"], link)
                assert link["rect"]["width"] >= 32 - 0.05, (group["title"], link)
        issues = pair_gap_ok([link["rect"] for link in all_links], 8.0)
        assert not issues, ("desktop link spacing below 8px", issues)

        checks = point_checks(page, 3.0)
        for item, link in zip(checks["results"], all_links):
            assert item["href"] == link["href"]
            for point, result in item["points"].items():
                assert result["same"], ("desktop hit check", item["aria"], point, result)
        assert all(not gap["hitAnchor"] for gap in checks["gaps"]), checks["gaps"]

        # Keyboard order through the open details panel and visible focus.
        order = []
        for _ in range(9):
            page.keyboard.press("Tab")
            data = page.evaluate(
                "() => { const el = document.activeElement;"
                " const s = getComputedStyle(el);"
                " return {aria: el.getAttribute('aria-label'),"
                " outline: parseFloat(s.outlineWidth) || 0,"
                " focusVisible: el.matches(':focus-visible')}; }"
            )
            order.append(data)
        expected_order = [f"{title}：{action}" for title, *_ in TRIPLET_GROUPS for action in TRIPLET_ACTIONS]
        assert [item["aria"] for item in order] == expected_order, order
        assert all(item["outline"] >= 2 and item["focusVisible"] for item in order), order
        page.keyboard.press("Shift+Tab")
        assert page.evaluate("document.activeElement.getAttribute('aria-label')") == expected_order[-2]
        page.locator("#modes").screenshot(path=out / "modes-triplet-expanded-1440x900.png")

        report["triplet_desktop"] = {
            "links": [
                {
                    "aria": link["aria"], "href": link["href"],
                    "width": round(link["rect"]["width"], 2),
                    "height": round(link["rect"]["height"], 2),
                    "fontSize": link["fontSize"],
                }
                for link in all_links
            ],
            "points": checks["results"],
        }
        assert not errors, errors
    finally:
        context.close()

    # Touch / narrow: 390×844 with coarse pointer. All 9 links >= 44×44,
    # font >= 14, gaps >= 8; actual taps at centers, inner edges, and gaps.
    context = browser.new_context(
        viewport={"width": 390, "height": 844},
        screen={"width": 390, "height": 844},
        device_scale_factor=1,
        color_scheme="light",
        has_touch=True,
        is_mobile=True,
    )
    errors = []
    page = attached_page(context, errors)
    try:
        goto_home(page, origin)
        coarse = page.evaluate("matchMedia('(pointer: coarse)').matches")
        assert coarse, "touch context is not coarse pointer"
        open_triplet_details(page)
        metadata = page.evaluate(PROTOCOL_METRICS_JS)
        verify_group_data(metadata)
        # On narrow screens the details open below the triplet card and before
        # the following card.
        cards = metadata["cards"]
        triplet = next(c for c in cards if "gs-card-triplet" in c["cls"])
        clear = next(c for c in cards if "gs-card-clear" in c["cls"])
        assert metadata["details"]["top"] >= triplet["rect"]["bottom"] - 1, metadata
        assert metadata["details"]["bottom"] <= clear["rect"]["top"] + 1, metadata
        all_links = [link for group in metadata["groups"] for link in group["links"]]
        for link in all_links:
            assert link["fontSize"] >= 14 - 0.05, link
            assert link["rect"]["height"] >= 44 - 0.05, link
            assert link["rect"]["width"] >= 44 - 0.05, link
        issues = pair_gap_ok([link["rect"] for link in all_links], 8.0)
        assert not issues, ("narrow link spacing below 8px", issues)

        checks = point_checks(page, 4.0)
        for item in checks["results"]:
            for point, result in item["points"].items():
                assert result["same"], ("touch hit check", item["aria"], point, result)
        assert all(not gap["hitAnchor"] for gap in checks["gaps"]), checks["gaps"]
        page.locator("#modes").screenshot(path=out / "modes-triplet-expanded-390x844.png")

        # Actual touch taps at center and inner edge for all nine links.
        tapped = []
        for group, (title, demo, full, config) in zip(metadata["groups"], TRIPLET_GROUPS):
            for action, href in zip(TRIPLET_ACTIONS, (demo, full, config)):
                label = f"{title}：{action}"
                page.goto(origin + "/")
                page.evaluate("document.fonts.ready")
                open_triplet_details(page)
                link = page.get_by_role("link", name=label, exact=True)
                link.scroll_into_view_if_needed()
                box = link.bounding_box()
                x = box["x"] + box["width"] / 2
                y = box["y"] + box["height"] / 2
                page.touchscreen.tap(x, y)
                page.wait_for_function(
                    "u => location.search === u", arg=href, timeout=5000
                )
                tapped.append({"aria": label, "point": "center", "href": href})

                page.goto(origin + "/")
                page.evaluate("document.fonts.ready")
                open_triplet_details(page)
                link = page.get_by_role("link", name=label, exact=True)
                link.scroll_into_view_if_needed()
                box = link.bounding_box()
                x = box["x"] + box["width"] - 4
                y = box["y"] + box["height"] / 2
                page.touchscreen.tap(x, y)
                page.wait_for_function(
                    "u => location.search === u", arg=href, timeout=5000
                )
                tapped.append({"aria": label, "point": "right-inner", "href": href})

        # Actual taps in the gaps must not navigate to a neighboring link.
        page.goto(origin + "/")
        page.evaluate("document.fonts.ready")
        open_triplet_details(page)
        gap_points = point_checks(page, 4.0)["gaps"]
        for gap in gap_points:
            page.touchscreen.tap(gap["x"], gap["y"])
            page.wait_for_timeout(250)
            assert page.url.startswith(origin + "/") and page.url == origin + "/", (
                "touch in gap navigated", gap, page.url,
            )
            assert page.locator(".gs-triplet-details").get_attribute("open") is not None

        report["triplet_touch"] = {
            "links": [
                {
                    "aria": link["aria"], "href": link["href"],
                    "width": round(link["rect"]["width"], 2),
                    "height": round(link["rect"]["height"], 2),
                    "fontSize": link["fontSize"],
                }
                for link in all_links
            ],
            "points": checks["results"],
            "taps": tapped,
            "gap_taps": gap_points,
        }
        assert not errors, errors
    finally:
        context.close()


def test_menu_behavior(browser, origin, out, report):
    context = browser.new_context(
        viewport={"width": 390, "height": 844},
        screen={"width": 390, "height": 844},
        device_scale_factor=1,
        color_scheme="light",
    )
    errors = []
    page = attached_page(context, errors)
    try:
        goto_home(page, origin)
        summary = page.locator(".gs-nav-menu > summary")
        expect(summary).to_be_visible()
        expect(page.locator(".gs-nav-desktop")).to_be_hidden()

        # Esc closes and restores focus to the menu trigger, even from a link.
        summary.click()
        expect(page.locator(".gs-nav-menu")).to_have_attribute("open", "")
        page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement.closest('.gs-nav-menu') !== null")
        page.keyboard.press("Escape")
        expect(page.locator(".gs-nav-menu")).not_to_have_attribute("open", "")
        assert page.evaluate("document.activeElement === document.querySelector('.gs-nav-menu > summary')")

        # Outside click closes.
        summary.click()
        expect(page.locator(".gs-nav-menu")).to_have_attribute("open", "")
        page.mouse.click(8, 830)
        expect(page.locator(".gs-nav-menu")).not_to_have_attribute("open", "")

        # In-page jump closes the menu and focuses the target heading.
        summary.click()
        expect(page.locator(".gs-nav-menu")).to_have_attribute("open", "")
        page.locator(".gs-nav-menu").get_by_role("link", name="实验大厅", exact=True).click()
        expect(page.locator(".gs-nav-menu")).not_to_have_attribute("open", "")
        page.wait_for_function("location.hash === '#modes'")
        page.wait_for_function("document.activeElement && document.activeElement.id === 'modes-title'")

        # Hero secondary link also focuses the target heading.
        page.locator("h1").click()
        page.get_by_role("link", name="选其他模式", exact=True).click()
        page.wait_for_function("document.activeElement && document.activeElement.id === 'modes-title'")

        # Cross-page nav from a training page lands home, closes the menu, and
        # focuses the modes heading after the fragment navigation.
        page.goto(origin + "/?mode=single&session=a")
        page.evaluate("document.fonts.ready")
        summary = page.locator(".gs-nav-menu > summary")
        summary.click()
        expect(page.locator(".gs-nav-menu")).to_have_attribute("open", "")
        page.locator(".gs-nav-menu").get_by_role("link", name="实验大厅", exact=True).click()
        page.wait_for_function("location.pathname === '/' && location.hash === '#modes'")
        page.wait_for_function("document.activeElement && document.activeElement.id === 'modes-title'")

        report["menu"] = "ok"
        assert not errors, errors
    finally:
        context.close()


def check_contrast_context(
    browser, origin, out, report, label, path, scheme, width, height,
    open_menu=False, screenshot_hover=False,
):
    context = browser.new_context(
        viewport={"width": width, "height": height},
        screen={"width": width, "height": height},
        device_scale_factor=1,
        color_scheme=scheme,
    )
    errors = []
    page = attached_page(context, errors)
    try:
        page.goto(origin + path)
        page.evaluate("document.fonts.ready")
        if open_menu:
            page.locator(".gs-nav-menu > summary").click()
            expect(page.locator(".gs-nav-menu")).to_have_attribute("open", "")
        links = page.locator(".gs-site-header .gs-nav-link:visible")
        assert links.count() == 6, (label, links.count())
        names = [links.nth(i).inner_text().strip() for i in range(6)]

        states = {}
        for i in range(6):
            link = links.nth(i)
            name = names[i]
            page.mouse.move(2, 2)
            page.wait_for_timeout(30)
            default = link.evaluate(CONTRAST_JS)
            assert_contrast(default, f"{label}/{name}/default")

            link.hover()
            page.wait_for_timeout(60)
            hover = link.evaluate(CONTRAST_JS)
            assert_contrast(hover, f"{label}/{name}/hover")
            if screenshot_hover and i == 0:
                page.screenshot(path=out / "dark-training-hover-1440.png")

            box = link.bounding_box()
            page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            page.mouse.down()
            page.wait_for_timeout(30)
            active = link.evaluate(CONTRAST_JS)
            page.mouse.move(2, 2)
            page.mouse.up()
            page.wait_for_timeout(20)
            assert_contrast(active, f"{label}/{name}/active")
            states[name] = {
                "default": default["ratio"],
                "hover": hover["ratio"],
                "active": active["ratio"],
            }

        assert set(names) == NAV_NAMES, (label, names)

        # Keyboard focus-visible for all six links in sequence.
        page.mouse.move(2, 2)
        page.evaluate("document.activeElement && document.activeElement.blur()")
        focus_states = {}
        for _ in range(160):
            page.keyboard.press("Tab")
            info = page.evaluate(
                "() => { const el = document.activeElement;"
                " if (!el) return null;"
                " const r = el.getBoundingClientRect();"
                " return {cls: String(el.className || ''), visible:"
                " r.width > 0 && r.height > 0}; }"
            )
            if not info or not info["visible"] or "gs-nav-link" not in info["cls"]:
                continue
            item = page.evaluate(
                "() => (" + CONTRAST_JS + ")(document.activeElement)"
            )
            name = item["text"]
            if name not in NAV_NAMES or not item["focusVisible"]:
                continue
            assert_contrast(item, f"{label}/{name}/focus-visible")
            assert item["outlineWidth"] >= 2, (label, name, "focus outline", item)
            focus_states[name] = item["ratio"]
            if len(focus_states) == 6:
                break
        assert set(focus_states) == NAV_NAMES, (label, "focus-visible coverage", focus_states)
        for name in states:
            states[name]["focus"] = focus_states[name]

        measure_paper = page.evaluate(
            "getComputedStyle(document.documentElement)"
            ".getPropertyValue('--gs-measure-paper').trim().toLowerCase()"
        )
        assert measure_paper == "#f3f0e7", (label, "measurement token changed", measure_paper)
        report.setdefault("contrast", {})[label] = states
        assert not errors, (label, errors)
    finally:
        context.close()


def test_header_contrast(browser, origin, out, report):
    check_contrast_context(
        browser, origin, out, report, "home-1440-light", "/", "light", 1440, 900,
    )
    check_contrast_context(
        browser, origin, out, report, "home-1440-dark", "/", "dark", 1440, 900,
    )
    check_contrast_context(
        browser, origin, out, report, "training-1440-light",
        "/?mode=single&session=a", "light", 1440, 900,
    )
    check_contrast_context(
        browser, origin, out, report, "training-1440-dark",
        "/?mode=single&session=a", "dark", 1440, 900,
        screenshot_hover=True,
    )
    check_contrast_context(
        browser, origin, out, report, "menu-390-light",
        "/?mode=single&session=a", "light", 390, 844, open_menu=True,
    )
    check_contrast_context(
        browser, origin, out, report, "menu-390-dark",
        "/?mode=single&session=a", "dark", 390, 844, open_menu=True,
    )


def test_page_actionable_sizes(browser, origin, out, report):
    # Every visible home action outside the footer meets desktop >=32 or
    # narrow/coarse >=44, including config rows, guide links and header menu.
    for label, width, height, has_touch, minimum in [
        ("1440x900", 1440, 900, False, 32),
        ("390x844", 390, 844, True, 44),
    ]:
        context = browser.new_context(
            viewport={"width": width, "height": height},
            screen={"width": width, "height": height},
            device_scale_factor=1,
            color_scheme="light",
            has_touch=has_touch,
            is_mobile=has_touch,
        )
        errors = []
        page = attached_page(context, errors)
        try:
            goto_home(page, origin)
            if has_touch:
                page.locator(".gs-nav-menu > summary").click()
            sizes = page.evaluate(
                r"""(minimum) => {
  const visible = el => {
    if (!el.getClientRects().length) return false;
    const det = el.closest('details:not([open])');
    if (det && !el.closest('summary')) return false;
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden') return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  const items = [];
  const nodes = document.querySelectorAll(
    '.gs-home a[href], .gs-home button, .gs-home summary,' +
    ' .gs-site-header a[href], .gs-site-header button,' +
    ' .gs-site-header summary');
  for (const el of nodes) {
    if (el.closest('footer')) continue;
    if (el.getAttribute('aria-disabled') === 'true') continue;
    if (!visible(el)) continue;
    const r = el.getBoundingClientRect();
    const id = el.id || el.getAttribute('aria-label') ||
      (el.innerText || '').trim().slice(0, 40) || el.getAttribute('href');
    items.push({id, tag: el.tagName.toLowerCase(), width: r.width, height: r.height,
                href: el.getAttribute('href')});
    if (r.height < minimum - 0.05 || r.width < minimum - 0.05) {
      items[items.length - 1].small = true;
    }
  }
  return items;
}""",
                minimum,
            )
            small = [item for item in sizes if item.get("small")]
            assert not small, (label, "small home targets", small[:20])
            report.setdefault("target_sizes", {})[label] = {
                "minimum": minimum,
                "checked": len(sizes),
            }
            assert not errors, (label, errors)
        finally:
            context.close()


TESTS = [
    ("layout", check_card_layout),
    ("fold", check_home_fold),
    ("targets", check_triplet_targets),
    ("menu", test_menu_behavior),
    ("contrast", test_header_contrast),
    ("sizes", test_page_actionable_sizes),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, default=ROOT / "_build" / "home-fix")
    parser.add_argument("--only", default="")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    selected = {part.strip() for part in args.only.split(",") if part.strip()}
    report = {}
    server = serve(args.root)
    failures = []
    try:
        origin = f"http://127.0.0.1:{server.server_port}"
        with headless_browser() as browser:
            for name, fn in TESTS:
                if selected and name not in selected:
                    continue
                try:
                    if name == "layout":
                        fn(browser, origin, args.output, report)
                    else:
                        fn(browser, origin, args.output, report)
                    print(f"home fix {name}: ok")
                except Exception as exc:  # noqa: BLE001 - collect all sections
                    failures.append((name, exc))
                    print(f"home fix {name}: FAIL {exc}")
        (args.output / "report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        )
        print(args.output)
        if failures:
            raise SystemExit(1)
        print("home fix browser: ok")
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
