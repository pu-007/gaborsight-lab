"""Independent UI/UX visual audit capture for the current Lab baseline.

Captures real headless Linux Chromium screenshots and DOM metrics for every
page, state and viewport named in the P6-D audit brief. Reuses the existing
isolated-browser harness (browser.py / quality_harness.py) instead of adding a
second browser stack. It never writes Lab source or user data; every context
is ephemeral and all training input is synthetic.

Usage (WSL Linux Python with Playwright):
  python -B tests/visual_audit_capture.py --base-url https://pu-007.github.io/gaborsight-lab/ OUT
  python -B tests/visual_audit_capture.py ROOT OUT
"""
import argparse
import json
import time
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError, expect

from browser import headless_browser
from quality_harness import (
    activate,
    answer_once,
    calibrate,
    exit_fullscreen_to_history,
    modes,
    practice,
    prompt_ready,
    serve,
    stored,
    wait_presentation,
    wait_stored,
)

REPO = Path(__file__).resolve().parent.parent
FIXTURES = REPO / 'tests' / 'fixtures' / 'backup'

METRICS_JS = r"""() => {
  const visible = el => {
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' &&
        s.display !== 'none';
  };
  const rect = el => { const r = el.getBoundingClientRect();
    return [Math.round(r.left * 10) / 10, Math.round(r.top * 10) / 10,
            Math.round(r.width * 10) / 10, Math.round(r.height * 10) / 10]; };
  const clipped = [];
  for (const el of document.querySelectorAll('body *')) {
    if (!visible(el)) continue;
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    if (r.right > innerWidth + 1 || r.left < -1) {
      clipped.push({tag: el.tagName, id: el.id,
        cls: String(el.className).slice(0, 60),
        text: (el.innerText || el.value || '').trim().slice(0, 70),
        left: r.left, right: r.right});
    }
    if (el.scrollWidth > el.clientWidth + 2 &&
        (s.overflowX === 'hidden' || s.overflowX === 'clip' ||
         s.textOverflow === 'ellipsis')) {
      clipped.push({tag: el.tagName, id: el.id,
        cls: String(el.className).slice(0, 60),
        text: (el.innerText || '').trim().slice(0, 70),
        scrollWidth: el.scrollWidth, clientWidth: el.clientWidth});
    }
  }
  const targets = [];
  for (const el of document.querySelectorAll(
      'a, button, summary, select, input, [role="button"]')) {
    if (!visible(el)) continue;
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    targets.push({
      tag: el.tagName, id: el.id,
      cls: String(el.className).slice(0, 60),
      text: (el.innerText || el.value || el.getAttribute('aria-label') || '')
        .trim().slice(0, 60),
      rect: rect(el), font: parseFloat(s.fontSize),
      lineHeight: s.lineHeight,
      color: s.color, background: s.backgroundColor,
      outline: parseFloat(s.outlineWidth) || 0,
    });
  }
  const h1 = document.querySelector('h1');
  const active = document.activeElement;
  return {
    title: document.title,
    viewport: [innerWidth, innerHeight], dpr: devicePixelRatio,
    scroll: [document.documentElement.scrollWidth,
             document.documentElement.scrollHeight],
    overflow: document.documentElement.scrollWidth - innerWidth,
    h1: h1 ? {text: h1.innerText, rect: rect(h1),
              font: getComputedStyle(h1).fontSize,
              lineHeight: getComputedStyle(h1).lineHeight} : null,
    links: [...document.querySelectorAll('a')].filter(visible).length,
    buttons: [...document.querySelectorAll('button')].filter(visible).length,
    targets,
    clipped: clipped.slice(0, 60),
    active: active ? {tag: active.tagName, id: active.id,
      outline: parseFloat(getComputedStyle(active).outlineWidth) || 0} : null,
    bodyBg: getComputedStyle(document.body).backgroundColor,
    bodyColor: getComputedStyle(document.body).color,
  };
}"""

CONTRAST_JS = r"""() => {
  const parse = value => {
    const m = value.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(',').map(Number);
    return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1];
  };
  const lum = ([r, g, b]) => {
    const f = c => { c /= 255; return c <= 0.03928 ? c / 12.92 :
        Math.pow((c + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  };
  const ratio = (a, b) => { const x = lum(a), y = lum(b);
    return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const bgOf = el => {
    let node = el;
    while (node && node.nodeType === 1) {
      const c = parse(getComputedStyle(node).backgroundColor);
      if (c && (c[3] ?? 1) > 0.9) return c;
      node = node.parentElement;
    }
    return parse(getComputedStyle(document.body).backgroundColor) || [245, 246, 239];
  };
  const rows = [];
  for (const el of document.querySelectorAll('body *')) {
    if (['SCRIPT', 'STYLE', 'CANVAS', 'svg', 'SVG'].includes(el.tagName)) continue;
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    if (s.visibility === 'hidden' || s.display === 'none' ||
        r.width === 0 || r.height === 0) continue;
    const own = Array.from(el.childNodes).some(
      n => n.nodeType === 3 && n.textContent.trim().length > 0);
    if (!own) continue;
    const color = parse(s.color);
    if (!color) continue;
    const bg = bgOf(el);
    const value = ratio(color, bg);
    const size = parseFloat(s.fontSize);
    const weight = parseInt(s.fontWeight) || 400;
    const large = size >= 24 || (size >= 18.66 && weight >= 700);
    const disabled = !!el.disabled || el.getAttribute('aria-disabled') === 'true';
    rows.push({tag: el.tagName, id: el.id,
      cls: String(el.className).slice(0, 50),
      text: (el.innerText || '').trim().slice(0, 60),
      ratio: Math.round(value * 100) / 100, size, weight, large,
      color: s.color, background: `rgb(${bg[0]}, ${bg[1]}, ${bg[2]})`,
      disabled});
  }
  return {rows: rows.length,
    below: rows.filter(row => !row.disabled &&
      row.ratio < (row.large ? 3.0 : 4.5)).slice(0, 40)};
}"""


def goto(page, url):
    last = None
    for attempt in range(4):
        try:
            response = page.goto(url, wait_until='load', timeout=60_000)
            page.wait_for_selector('#app > *', timeout=30_000)
            page.wait_for_function('document.fonts.ready')
            page.wait_for_timeout(20)
            return response
        except PlaywrightError as error:
            last = error
            time.sleep(1.5 * (attempt + 1))
    raise last


def shot(page, dest, name, report, *, full_page=True, clip=None):
    path = dest / f'{name}.png'
    if clip is None:
        page.screenshot(path=path, full_page=full_page)
    else:
        page.screenshot(path=path, clip=clip)
    metrics = page.evaluate(METRICS_JS)
    report[name] = metrics
    print(f'shot {name}: overflow={metrics["overflow"]} '
          f'clipped={len(metrics["clipped"])} '
          f'links={metrics["links"]} buttons={metrics["buttons"]}',
          flush=True)
    return metrics


def new_page(browser, width, height, dpr=1, *, screen=None, scheme='light',
             storage_state=None):
    context = browser.new_context(
        viewport={'width': width, 'height': height},
        screen=screen or {'width': width, 'height': height},
        device_scale_factor=dpr, color_scheme=scheme,
        accept_downloads=True, storage_state=storage_state)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    return context, page, errors


def capture_home(browser, base, dest, report):
    context, page, errors = new_page(browser, 1440, 900, 1)
    try:
        goto(page, base)
        page.wait_for_function('document.fonts.ready')
        shot(page, dest, 'home-1440x900', report)
        page.locator('.first-visit details summary').click()
        shot(page, dest, 'home-1440x900-guide-open', report)
        page.screenshot(path=dest / 'home-1440x900-viewport.png')
        report['home-1440x900-viewport'] = page.evaluate(METRICS_JS)
        report['home-contrast'] = page.evaluate(CONTRAST_JS)
        assert not errors, errors
    finally:
        context.close()


def capture_entries(browser, base, dest, report):
    context, page, errors = new_page(browser, 1440, 900, 1)
    routes = [
        ('single-entry', '?mode=single&session=a'),
        ('triplet-entry', '?mode=triplet&protocol=contrast&session=a'),
        ('triplet-full-entry', '?mode=triplet&protocol=spacing-full&session=a'),
        ('clear-entry', '?mode=clear&session=a'),
        ('clear-full-entry', '?mode=clear-full&session=a'),
        ('moving-entry', '?mode=moving&session=a'),
        ('crowding-entry', '?mode=crowding&session=a'),
        ('direction-entry', '?mode=crowding-direction&session=a'),
        ('config', '?mode=single&configure=1&session=a'),
        ('backup', '?mode=backup'),
        ('history-empty', '?view=history'),
    ]
    try:
        for name, route in routes:
            goto(page, base + route)
            page.wait_for_function('document.fonts.ready')
            shot(page, dest, f'{name}-1440x900', report)
            if name in ('single-entry', 'config', 'backup'):
                shot(page, dest, f'{name}-1440x900-viewport', report,
                     full_page=False)
            if name in ('single-entry', 'config', 'backup', 'history-empty'):
                report[f'{name}-contrast'] = page.evaluate(CONTRAST_JS)
        assert not errors, errors
    finally:
        context.close()


def validate_calibration(page):
    activate(page, '#enter')
    expect(page.locator('#card-width')).to_be_focused()
    page.wait_for_function('document.hasFocus() && !!document.fullscreenElement')


def capture_flow(browser, base, dest, report):
    spec = modes()['single-a']
    context, page, errors = new_page(browser, 1440, 900, 1)
    try:
        goto(page, base + spec['url'])
        page.wait_for_function('document.fonts.ready')
        validate_calibration(page)
        shot(page, dest, 'calibration-1440x900', report)
        page.screenshot(path=dest / 'calibration-1440x900-viewport.png')
        # Invalid distance state.
        page.keyboard.press('Tab')
        expect(page.locator('#distance')).to_be_focused()
        page.keyboard.type('0')
        expect(page.locator('#hint')).to_contain_text('只填大于零')
        shot(page, dest, 'calibration-invalid-1440x900', report)
        page.locator('#distance').fill('500')
        slider = page.locator('#card-width')
        slider.focus()
        current = int(slider.input_value())
        for _ in range(abs(401 - current)):
            page.keyboard.press('ArrowRight' if 401 > current
                                else 'ArrowLeft')
        expect(slider).to_have_value('401')
        page.keyboard.press('Tab')
        expect(page.locator('#distance')).to_be_focused()
        page.keyboard.press('Tab')
        expect(page.locator('#confirm')).to_be_focused()
        page.keyboard.press('Enter')
        expect(page.locator('#result')).to_contain_text(
            '401 缓冲像素，视距 500 mm')
        shot(page, dest, 'calibration-confirmed-1440x900', report)
        # Practice with stimulus frame.
        activate(page, '#trial-practice')
        wait_presentation(page, spec['kind'])
        prompt_ready(page, spec['kind'])
        page.screenshot(path=dest / 'practice-prompt-1440x900.png')
        report['practice-prompt-1440x900'] = page.evaluate(METRICS_JS)
        page.keyboard.press('1')
        expect(page.locator('#trial-status')).to_contain_text('练习完成')
        shot(page, dest, 'practice-complete-1440x900', report)
        # Formal first attempt screenshot, then complete 7 attempts.
        activate(page, '#trial-start')
        wait_presentation(page, spec['kind'])
        prompt_ready(page, spec['kind'])
        shot(page, dest, 'formal-prompt-1440x900', report)
        answer_once(page, spec, True, 1)
        for index, correct in enumerate([True, True, False, True, True, True], 2):
            activate(page, '#trial-start')
            wait_presentation(page, spec['kind'])
            prompt_ready(page, spec['kind'])
            answer_once(page, spec, correct, index)
        expect(page.locator('#trial-history')).to_be_focused()
        shot(page, dest, 'formal-finished-1440x900', report)
        exit_fullscreen_to_history(page)
        expect(page.locator('#session-result')).to_be_visible()
        shot(page, dest, 'result-1440x900', report)
        page.evaluate(
            "document.getElementById('session-result')"
            "?.scrollIntoView({block: 'start'})")
        shot(page, dest, 'result-scrolled-1440x900', report, full_page=False)
        report['result-contrast'] = page.evaluate(CONTRAST_JS)
        report['result-storage-keys'] = page.evaluate(
            '() => Object.keys(localStorage).filter(k => k.includes("single"))')
        state = context.storage_state()
        # History center hydrated with the real completed session.
        goto(page, base + '?view=history')
        page.wait_for_selector('.history-page')
        shot(page, dest, 'history-single-1440x900', report)
        page.screenshot(path=dest / 'history-single-1440x900-viewport.png')
        report['history-single-contrast'] = page.evaluate(CONTRAST_JS)
        assert not errors, errors
        return state
    finally:
        context.close()


def add_second_session(browser, base, dest, report, storage_state):
    """Run one triplet full adaptive session in the same profile state."""
    spec = modes()['triplet-contrast-full']
    context, page, errors = new_page(browser, 1440, 900, 1,
                                     storage_state=storage_state)
    try:
        goto(page, base + spec['url'])
        page.wait_for_function('document.fonts.ready')
        calibrate(page, dpr=1)
        practice(page, spec)
        activate(page, '#trial-start')
        for index, correct in enumerate([True, True, True, False, True, True, True], 1):
            wait_presentation(page, spec['kind'])
            prompt_ready(page, spec['kind'])
            answer_once(page, spec, correct, index)
            if index < 7:
                activate(page, '#trial-start')
        expect(page.locator('#trial-history')).to_be_focused()
        exit_fullscreen_to_history(page)
        expect(page.locator('#session-result')).to_be_visible()
        assert not errors, errors
        return context.storage_state()
    finally:
        context.close()


def capture_history(browser, base, dest, report, storage_state):
    context, page, errors = new_page(browser, 1440, 900, 1,
                                     storage_state=storage_state)
    try:
        goto(page, base + '?view=history')
        page.wait_for_selector('.history-page')
        shot(page, dest, 'history-two-sessions-1440x900', report)
        page.screenshot(path=dest / 'history-two-sessions-1440x900-viewport.png')
        # Detail chart.
        page.locator('#history-detail .history-chart-section').scroll_into_view_if_needed()
        page.wait_for_timeout(150)
        shot(page, dest, 'history-detail-chart-1440x900', report,
             full_page=False)
        # Trend section.
        page.locator('#history-trend').scroll_into_view_if_needed()
        page.wait_for_timeout(150)
        shot(page, dest, 'history-trend-1440x900', report, full_page=False)
        report['history-trend-contrast'] = page.evaluate(CONTRAST_JS)
        chart_metrics = page.evaluate("""() => {
          const svg = document.querySelector('#trend-chart');
          if (!svg) return null;
          const r = svg.getBoundingClientRect();
          const vb = svg.viewBox.baseVal;
          return {css: [r.width, r.height], viewBox: [vb.width, vb.height],
                  scale: r.width / vb.width,
                  labelFontPx: 9.5 * (r.width / vb.width),
                  axisFontPx: 10 * (r.width / vb.width),
                  labels: [...svg.querySelectorAll('text')].map(t => ({
                      text: t.textContent, cls: t.getAttribute('class'),
                      box: (() => { const b = t.getBBox(); return [b.x, b.y, b.width, b.height]; })()
                  })).slice(0, 40)};
        }""")
        report['history-trend-chart'] = chart_metrics
        # Compare section.
        page.locator('#history-compare').scroll_into_view_if_needed()
        page.wait_for_timeout(150)
        shot(page, dest, 'history-compare-1440x900', report, full_page=False)
        shot(page, dest, 'history-full-1440x900', report)
        assert not errors, errors
    finally:
        context.close()


def capture_config(browser, base, dest, report):
    context, page, errors = new_page(browser, 1440, 900, 1)
    try:
        goto(page, base + '?mode=single&configure=1&session=a')
        page.wait_for_function('document.fonts.ready')
        page.locator('#config-advanced summary').click()
        shot(page, dest, 'config-advanced-1440x900', report)
        page.locator('#cfg-start_level').fill('0.95')
        expect(page.locator('#cfg-error-start_level')).to_be_visible()
        shot(page, dest, 'config-error-1440x900', report)
        page.locator('#config-restore').click()
        page.locator('#cfg-preset-quick').click()
        expect(page.locator('#config-summary')).to_contain_text('快速演示')
        shot(page, dest, 'config-quick-1440x900', report)
        assert not errors, errors
    finally:
        context.close()


def capture_backup(browser, base, dest, report):
    context, page, errors = new_page(browser, 1440, 900, 1)
    try:
        goto(page, base + '?mode=backup')
        page.wait_for_function('document.fonts.ready')
        shot(page, dest, 'backup-empty-1440x900', report)
        # Whole-file error state.
        with page.expect_file_chooser() as chooser:
            page.locator('#backup-choose').click()
        chooser.value.set_files(str(FIXTURES / 'malformed.json'))
        expect(page.locator('#backup-error')).to_be_visible()
        shot(page, dest, 'backup-error-1440x900', report)
        # Partial preview state.
        with page.expect_file_chooser() as chooser:
            page.locator('#backup-choose').click()
        chooser.value.set_files(str(FIXTURES / 'partial-corrupt.json'))
        expect(page.locator('#backup-preview')).to_be_visible()
        shot(page, dest, 'backup-preview-partial-1440x900', report)
        # Valid preview + confirm result.
        with page.expect_file_chooser() as chooser:
            page.locator('#backup-choose').click()
        chooser.value.set_files(str(FIXTURES / 'current-backup.json'))
        expect(page.locator('#backup-summary')).to_contain_text('可导入 2')
        shot(page, dest, 'backup-preview-current-1440x900', report)
        page.locator('#backup-confirm').click()
        expect(page.locator('#backup-result-summary')).to_contain_text('已导入 2 条')
        shot(page, dest, 'backup-result-1440x900', report)
        report['backup-contrast'] = page.evaluate(CONTRAST_JS)
        assert not errors, errors
    finally:
        context.close()


def capture_extremes(browser, base, dest, report, storage_state):
    # Long unbroken backup filename.
    long_name = 'a' * 180 + '.json'
    for label, width, height in (('1440x900', 1440, 900),
                                 ('390x844', 390, 844)):
        context, page, errors = new_page(browser, width, height, 1)
        try:
            goto(page, base + '?mode=backup')
            with page.expect_file_chooser() as chooser:
                page.locator('#backup-choose').click()
            chooser.value.set_files({
                'name': long_name, 'mimeType': 'application/json',
                'buffer': (FIXTURES / 'current-backup.json').read_bytes()})
            expect(page.locator('#backup-summary')).to_be_visible()
            shot(page, dest, f'extreme-long-filename-{label}', report)
            if label == '390x844':
                page.screenshot(path=dest / 'extreme-long-filename-390x844-viewport.png')
                report['extreme-long-filename-390x844-viewport'] = page.evaluate(
                    METRICS_JS)
            assert not errors, errors
        finally:
            context.close()
    # Storage blocked state (corrupt live checkpoint).
    context, page, errors = new_page(browser, 1440, 900, 1,
                                     storage_state=storage_state)
    try:
        goto(page, base + '?mode=single&session=a')
        key = page.evaluate(
            "() => Object.keys(localStorage).find(k => k.includes('single'))")
        report['single-key'] = key
        if key:
            page.evaluate("key => localStorage.setItem(key, '{broken')", key)
            goto(page, base + '?mode=single&session=a')
            page.wait_for_function('document.fonts.ready')
            shot(page, dest, 'error-storage-blocked-1440x900', report)
        assert not errors, errors
    finally:
        context.close()
    context, page, errors = new_page(browser, 1440, 900, 1)
    try:
        goto(page, base + '?mode=backup')
        with page.expect_file_chooser() as chooser:
            page.locator('#backup-choose').click()
        chooser.value.set_files(str(FIXTURES / 'legacy-versions-backup.json'))
        expect(page.locator('#backup-preview')).to_be_visible()
        shot(page, dest, 'backup-preview-legacy-1440x900', report)
        if page.locator('#backup-confirm').is_enabled():
            page.locator('#backup-confirm').click()
            expect(page.locator('#backup-result')).to_be_visible()
            shot(page, dest, 'backup-result-legacy-1440x900', report)
        goto(page, base + '?view=history')
        page.wait_for_selector('.history-page')
        shot(page, dest, 'legacy-history-1440x900', report)
        state = context.storage_state()
        assert not errors, errors
    finally:
        context.close()
    context, page, errors = new_page(browser, 390, 844, 1,
                                     storage_state=state)
    try:
        goto(page, base + '?view=history')
        page.wait_for_selector('.history-page')
        shot(page, dest, 'legacy-history-390x844', report)
        page.screenshot(path=dest / 'legacy-history-390x844-viewport.png')
        report['legacy-history-390x844-viewport'] = page.evaluate(METRICS_JS)
        assert not errors, errors
    finally:
        context.close()


def capture_dark(browser, base, dest, report, storage_state):
    context, page, errors = new_page(browser, 1440, 900, 1, scheme='dark',
                                     storage_state=storage_state)
    try:
        goto(page, base)
        shot(page, dest, 'dark-home-1440x900', report)
        report['dark-home-contrast'] = page.evaluate(CONTRAST_JS)
        goto(page, base + '?mode=single&session=a')
        shot(page, dest, 'dark-single-entry-1440x900', report)
        report['dark-single-contrast'] = page.evaluate(CONTRAST_JS)
        goto(page, base + '?view=history')
        page.wait_for_selector('.history-page')
        shot(page, dest, 'dark-history-1440x900', report)
        report['dark-history-contrast'] = page.evaluate(CONTRAST_JS)
        page.locator('#history-detail .history-chart-section').scroll_into_view_if_needed()
        page.wait_for_timeout(150)
        shot(page, dest, 'dark-history-detail-1440x900', report,
             full_page=False)
        goto(page, base + '?mode=single&configure=1&session=a')
        shot(page, dest, 'dark-config-1440x900', report)
        report['dark-config-contrast'] = page.evaluate(CONTRAST_JS)
        goto(page, base + '?mode=backup')
        shot(page, dest, 'dark-backup-1440x900', report)
        report['dark-backup-contrast'] = page.evaluate(CONTRAST_JS)
        assert not errors, errors
    finally:
        context.close()


def capture_responsive(browser, base, dest, report, storage_state):
    specs = [
        ('1920x1080-dpr2', 1920, 1080, 2, None),
        ('1366x768', 1366, 768, 1, None),
        ('1280x720', 1280, 720, 1, None),
        ('1024x768', 1024, 768, 1, None),
        ('768x1024', 768, 1024, 1, None),
        ('390x844', 390, 844, 1, None),
        ('zoom200-720x450-dpr2', 720, 450, 2, {'width': 1440, 'height': 900}),
    ]
    for label, width, height, dpr, screen in specs:
        context, page, errors = new_page(browser, width, height, dpr,
                                         screen=screen)
        try:
            goto(page, base)
            shot(page, dest, f'home-{label}', report)
            goto(page, base + '?mode=single&session=a')
            shot(page, dest, f'single-entry-{label}', report)
            goto(page, base + '?mode=single&configure=1&session=a')
            shot(page, dest, f'config-{label}', report)
            goto(page, base + '?mode=backup')
            shot(page, dest, f'backup-{label}', report)
            if label in ('390x844', 'zoom200-720x450-dpr2'):
                page.screenshot(path=dest / f'backup-{label}-viewport.png')
                report[f'backup-{label}-viewport'] = page.evaluate(METRICS_JS)
            assert not errors, (label, errors)
        finally:
            context.close()
        context, page, errors = new_page(browser, width, height, dpr,
                                         screen=screen,
                                         storage_state=storage_state)
        try:
            goto(page, base + '?view=history')
            page.wait_for_selector('.history-page')
            shot(page, dest, f'history-{label}', report)
            page.screenshot(path=dest / f'history-{label}-viewport.png')
            report[f'history-{label}-viewport'] = page.evaluate(METRICS_JS)
            if label in ('390x844', 'zoom200-720x450-dpr2'):
                page.locator('#history-detail .history-chart-section').scroll_into_view_if_needed()
                page.wait_for_timeout(150)
                page.screenshot(path=dest / f'history-detail-{label}-viewport.png')
                page.locator('#history-trend').scroll_into_view_if_needed()
                page.wait_for_timeout(150)
                shot(page, dest, f'history-trend-{label}', report,
                     full_page=False)
                report[f'history-charts-{label}'] = page.evaluate("""() => {
                  return [...document.querySelectorAll('svg.history-chart')]
                    .map(svg => {
                      const r = svg.getBoundingClientRect();
                      const vb = svg.viewBox.baseVal;
                      const scale = Math.min(r.width / vb.width,
                                             r.height / vb.height);
                      const fs = [...svg.querySelectorAll('text')]
                        .map(t => parseFloat(getComputedStyle(t).fontSize) || 0);
                      return {id: svg.id, cls: svg.getAttribute('class'),
                              css: [r.width, r.height],
                              viewBox: [vb.width, vb.height],
                              scale, minRenderedPx: fs.length ?
                                Math.min(...fs) * scale : null};
                    });
                }""")
            assert not errors, (label, errors)
        finally:
            context.close()


CALIBRATION_LAYOUT_JS = r"""() => {
  const box = selector => {
    const el = document.querySelector(selector);
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return {top: Math.round(r.top), bottom: Math.round(r.bottom),
            left: Math.round(r.left), right: Math.round(r.right),
            width: Math.round(r.width), height: Math.round(r.height)};
  };
  const ruler = box('#ruler'), slider = box('#card-width'),
        exit = box('#exit'), confirm = box('#confirm');
  const visible = b => b && b.bottom > 0 && b.top < innerHeight &&
      b.right > 0 && b.left < innerWidth;
  return {viewport: [innerWidth, innerHeight], scrollY: Math.round(scrollY),
          ruler, slider, exit, confirm,
          rulerVisible: visible(ruler), sliderVisible: visible(slider),
          exitVisible: visible(exit), confirmVisible: visible(confirm),
          rulerAndSliderTogether: visible(ruler) && visible(slider),
          documentHeight: document.documentElement.scrollHeight};
}"""


def capture_zoom_calibration(browser, base, dest, report):
    context, page, errors = new_page(browser, 720, 450, 2,
                                     screen={'width': 1440, 'height': 900})
    try:
        goto(page, base + '?mode=single&session=a')
        validate_calibration(page)
        report['calibration-zoom200-layout'] = page.evaluate(
            CALIBRATION_LAYOUT_JS)
        shot(page, dest, 'calibration-zoom200-home', report)
        shot(page, dest, 'calibration-zoom200', report, full_page=False)
        page.keyboard.press('Tab')
        expect(page.locator('#distance')).to_be_focused()
        page.keyboard.type('0')
        report['calibration-zoom200-distance-layout'] = page.evaluate(
            CALIBRATION_LAYOUT_JS)
        shot(page, dest, 'calibration-zoom200-invalid', report, full_page=False)
        assert not errors, errors
    finally:
        context.close()


def capture_narrow_calibration(browser, base, dest, report):
    context, page, errors = new_page(browser, 390, 844, 1)
    try:
        goto(page, base + '?mode=single&session=a')
        validate_calibration(page)
        report['calibration-390x844-layout'] = page.evaluate(
            CALIBRATION_LAYOUT_JS)
        shot(page, dest, 'calibration-390x844', report)
        shot(page, dest, 'calibration-390x844-viewport', report, full_page=False)
        assert not errors, errors
    finally:
        context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', nargs='?', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--base-url')
    parser.add_argument('--only', default='all')
    args = parser.parse_args()
    sections = {s.strip() for s in args.only.split(',') if s.strip()}
    if 'all' in sections:
        sections = {'home', 'entries', 'flow', 'history', 'config', 'backup',
                    'extremes', 'dark', 'responsive', 'zoom'}
    dest = args.destination
    dest.mkdir(parents=True, exist_ok=True)
    report = {}
    import contextlib

    @contextlib.contextmanager
    def base_url():
        if args.base_url:
            url = args.base_url if args.base_url.endswith('/') else args.base_url + '/'
            yield url
        else:
            if args.root is None:
                raise SystemExit('pass ROOT or --base-url')
            with serve(args.root.resolve()) as origin:
                yield origin + '/'

    with base_url() as base, headless_browser() as browser:
        state = None
        if 'home' in sections:
            capture_home(browser, base, dest, report)
        if 'entries' in sections:
            capture_entries(browser, base, dest, report)
        if 'flow' in sections or 'history' in sections or 'dark' in sections \
                or 'responsive' in sections or 'extremes' in sections:
            if 'flow' in sections or 'history' in sections:
                state = capture_flow(browser, base, dest, report)
                state = add_second_session(browser, base, dest, report, state)
            else:
                # Provide one hydrated record for responsive/dark/history checks.
                state = capture_flow(browser, base, dest, report)
        if 'history' in sections:
            capture_history(browser, base, dest, report, state)
        if 'config' in sections:
            capture_config(browser, base, dest, report)
        if 'backup' in sections:
            capture_backup(browser, base, dest, report)
        if 'extremes' in sections:
            capture_extremes(browser, base, dest, report, state)
        if 'dark' in sections and state is not None:
            capture_dark(browser, base, dest, report, state)
        if 'responsive' in sections and state is not None:
            capture_responsive(browser, base, dest, report, state)
        if 'zoom' in sections:
            capture_zoom_calibration(browser, base, dest, report)
            capture_narrow_calibration(browser, base, dest, report)
    report_path = dest / 'visual-audit-capture.json'
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(f'report: {report_path}')


if __name__ == '__main__':
    main()
