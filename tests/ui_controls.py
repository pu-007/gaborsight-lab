"""Headless checks for the P6-B design system, controls and scientific bounds.

Run in WSL/Linux with the repository Playwright Chromium:

  python3 -B tests/ui_controls.py ROOT DEST

The test uses only synthetic data and isolated ephemeral browser contexts. It
verifies the design tokens, button hierarchy, form alignment and error
placement, focus-visible rings, light/dark contrast, responsive wrapping,
and that interface CSS never filters, transforms, animates or resizes the
stimulus canvas, clear-image prompt or calibration reference card.
"""
import argparse
import json
import re
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect

from browser import headless_browser
from quality_harness import (
    activate,
    answer_key_for,
    calibrate,
    modes,
    practice,
    prompt_ready,
    stored,
    wait_presentation,
    wait_stored,
)


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


CONTRAST_JS = r"""() => {
  const parse = value => {
    const m = value.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const parts = m[1].split(',').map(x => parseFloat(x));
    const alpha = parts.length >= 4 ? parts[3] : 1;
    return [parts[0], parts[1], parts[2], alpha];
  };
  const lum = ([r, g, b]) => {
    const f = c => { c /= 255; return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  };
  const ratio = (a, b) => {
    const la = lum(a), lb = lum(b);
    return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
  };
  const bgOf = el => {
    let node = el;
    while (node && node.nodeType === 1) {
      const c = parse(getComputedStyle(node).backgroundColor);
      if (c && (c[3] ?? 1) > 0.9) return c;
      node = node.parentElement;
    }
    return [243, 240, 231];
  };
  const rows = [];
  for (const el of document.querySelectorAll('body *')) {
    if (['SCRIPT', 'STYLE', 'CANVAS'].includes(el.tagName)) continue;
    const rect = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    if (style.visibility === 'hidden' || style.display === 'none' ||
        rect.width === 0 || rect.height === 0) continue;
    const own = Array.from(el.childNodes).some(
      n => n.nodeType === 3 && n.textContent.trim().length > 0);
    const control = ['BUTTON', 'SUMMARY', 'INPUT', 'SELECT'].includes(el.tagName) ||
        el.getAttribute('role') === 'status';
    if (!own && !control) continue;
    if (el.tagName === 'INPUT' &&
        !['text', 'number', 'search', 'email', 'url', 'tel', 'password']
        .includes(el.type)) continue;
    const color = parse(style.color);
    if (!color) continue;
    const bg = bgOf(el);
    const r = ratio(color, bg);
    const size = parseFloat(style.fontSize);
    const weight = parseInt(style.fontWeight) || 400;
    const large = size >= 24 || (size >= 18.66 && weight >= 700);
    const disabled = !!el.disabled || el.getAttribute('aria-disabled') === 'true';
    const text = (el.innerText || el.value || el.getAttribute('aria-label') ||
        '').trim().slice(0, 80);
    rows.push({
      tag: el.tagName.toLowerCase(), id: el.id,
      cls: String(el.className && el.className.baseVal !== undefined
        ? el.className.baseVal : el.className || '').slice(0, 50),
      text, color: style.color,
      background: `rgb(${bg[0]}, ${bg[1]}, ${bg[2]})`,
      ratio: Math.round(r * 100) / 100, size, weight, large, disabled,
    });
  }
  return rows;
}"""


def check_contrast(page, label):
    rows = page.evaluate(CONTRAST_JS)
    bad = []
    for row in rows:
        threshold = 3.0 if row['large'] else 4.5
        if not row['disabled'] and row['ratio'] < threshold:
            bad.append({**row, 'threshold': threshold})
    assert not bad, (label, 'contrast failures', bad[:8])
    return {'rows': len(rows), 'enabled_failures': 0}


def element_info(page, selector):
    return page.evaluate("""selector => {
        const el = document.querySelector(selector);
        if (!el) return null;
        const r = el.getBoundingClientRect();
        const s = getComputedStyle(el);
        return {
            height: r.height, width: r.width, top: r.top, left: r.left,
            right: r.right, bottom: r.bottom,
            background: s.backgroundColor, color: s.color,
            borderColor: s.borderColor,
            paddingLeft: s.paddingLeft, paddingRight: s.paddingRight,
            fontWeight: s.fontWeight, cursor: s.cursor,
            outlineWidth: parseFloat(s.outlineWidth) || 0,
            outlineStyle: s.outlineStyle, outlineColor: s.outlineColor,
            className: String(el.className || ''),
            ariaDisabled: el.getAttribute('aria-disabled'),
            disabled: !!el.disabled,
        };
    }""", selector)


def tab_to_id(page, target_id, limit=140):
    for _ in range(limit):
        if page.evaluate(
                "id => document.activeElement && document.activeElement.id === id",
                target_id):
            return True
        page.keyboard.press('Tab')
    return False


def assert_no_horizontal_overflow(page, label):
    data = page.evaluate("""() => {
        const clipped = [];
        for (const el of document.querySelectorAll(
                'button, input, select, nav a, .config-preset-buttons button')) {
            const r = el.getBoundingClientRect();
            if (r.width > 0 && (r.right > innerWidth + 1 || r.left < -1)) {
                clipped.push({tag: el.tagName, id: el.id,
                    text: (el.innerText || el.value || '').slice(0, 40),
                    left: r.left, right: r.right});
            }
        }
        return {
            overflow: document.documentElement.scrollWidth - innerWidth,
            clipped,
        };
    }""")
    assert data['overflow'] <= 0, (label, data)
    assert not data['clipped'], (label, data['clipped'])
    return data


def check_css_sources(root):
    tokens = (root / 'ui-tokens.css').read_text(encoding='utf-8')
    index = (root / 'index.html').read_text(encoding='utf-8')
    assert re.findall(r'<link rel="stylesheet" href="([^"]+)"', index) == [
        'ui-tokens.css', 'lab.css', 'history.css', 'home.css']
    for name in ('ui-tokens.css', 'lab.css', 'history.css', 'home.css'):
        text = (root / name).read_text(encoding='utf-8')
        assert '@import' not in text and '@font-face' not in text, name
        assert 'http://' not in text and 'https://' not in text, name
    for token in ('--gs-paper', '--gs-surface', '--gs-ink', '--gs-muted',
                  '--gs-primary', '--gs-border', '--gs-accent',
                  '--gs-radius', '--gs-focus'):
        assert token + ':' in tokens, token


def check_tokens_and_typography(page):
    data = page.evaluate("""() => {
        const s = getComputedStyle(document.documentElement);
        const names = ['--gs-paper', '--gs-surface', '--gs-ink', '--gs-muted',
            '--gs-primary', '--gs-border', '--gs-accent', '--gs-radius',
            '--gs-focus', '--gs-font-sans', '--gs-font-mono'];
        const values = {};
        for (const name of names) values[name] = s.getPropertyValue(name).trim();
        const body = getComputedStyle(document.body);
        const input = getComputedStyle(document.querySelector('#cfg-start_level'));
        const preview = getComputedStyle(document.querySelector('.config-preview'));
        return {
            values,
            body: {fontFamily: body.fontFamily, fontSize: body.fontSize,
                   background: body.backgroundColor, color: body.color},
            inputTabular: input.fontVariantNumeric,
            previewTabular: preview.fontVariantNumeric,
        };
    }""")
    values = {k: v.lower() for k, v in data['values'].items()}
    assert values['--gs-paper'] == '#f3f0e7', values
    assert values['--gs-surface'] == '#fffdf9', values
    assert values['--gs-ink'] == '#101826', values
    assert values['--gs-primary'] == '#155d52', values
    assert values['--gs-accent'] == '#2fb5b2', values
    assert values['--gs-radius'] == '10px', values
    assert values['--gs-focus'] == '#a44a1d', values
    assert values['--gs-border'] and values['--gs-muted']
    family = values['--gs-font-sans'].lower()
    assert 'system-ui' in family and 'noto sans' in family
    assert 'cjk' in family and 'pingfang' in family
    assert data['body']['fontSize'] == '16px', data['body']
    assert 'tabular-nums' in data['inputTabular'], data['inputTabular']
    assert 'tabular-nums' in data['previewTabular'], data['previewTabular']
    return {'tokens': values, 'body': data['body']}


def run(root, dest, browser, origin):
    report = {'screen_reader': 'NOT RUN: no real screen reader in headless WSL'}

    # ------------------------------------------------------------------
    # Light 1440: tokens, config controls, backup preview.
    # ------------------------------------------------------------------
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        screen={'width': 1440, 'height': 900},
        device_scale_factor=1, accept_downloads=True)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    try:
        page.goto(origin + '/?mode=single&configure=1&session=a')
        page.wait_for_selector('#cfg-start_level')
        page.wait_for_function('document.fonts.ready')
        report['tokens'] = check_tokens_and_typography(page)

        summary_rows = page.locator('.config-summary-rows .config-summary-row')
        assert summary_rows.count() >= 6, summary_rows.count()
        first_row = page.evaluate("""() => {
            const row = document.querySelector('.config-summary-row');
            return {label: row.querySelector('.config-summary-label')?.innerText.trim(),
                    value: row.querySelector('.config-summary-value')?.innerText.trim()};
        }""")
        assert first_row['label'] and first_row['value'], first_row
        presets = page.evaluate("""() => Array.from(
            document.querySelectorAll('.config-preset-buttons button')).map(el => {
            const r = el.getBoundingClientRect();
            const s = getComputedStyle(el);
            return {id: el.id, height: r.height, width: r.width,
                    background: s.backgroundColor,
                    pressed: el.getAttribute('aria-pressed'),
                    selected: el.classList.contains('selected')};
        })""")
        assert len(presets) == 4, presets
        assert len({round(p['height']) for p in presets}) == 1, presets
        assert min(p['height'] for p in presets) >= 44, presets
        assert sum(1 for p in presets if p['selected']) == 1, presets
        selected = next(p for p in presets if p['selected'])
        unselected = next(p for p in presets if not p['selected'])
        assert selected['background'] != unselected['background']
        assert selected['pressed'] == 'true'

        apply = element_info(page, '#config-apply')
        restore = element_info(page, '#config-restore')
        input_box = element_info(page, '#cfg-start_level')
        assert 44 <= apply['height'] <= 48, apply
        assert abs(apply['height'] - restore['height']) <= 0.6, (apply, restore)
        assert apply['background'] != restore['background'], (apply, restore)
        assert apply['background'] == 'rgb(21, 93, 82)', apply
        assert apply['color'] == 'rgb(255, 255, 255)', apply
        assert apply['paddingLeft'] == apply['paddingRight'], apply
        assert restore['paddingLeft'] == restore['paddingRight'], restore
        assert int(apply['fontWeight']) >= 600, apply
        assert abs(input_box['height'] - apply['height']) <= 0.6, (
            input_box, apply)
        assert input_box['background'] == 'rgb(255, 253, 249)', input_box
        report['buttons'] = {
            'primary': apply, 'secondary': restore, 'input': input_box,
            'presets': presets,
        }

        # Invalid input: disabled semantics, style shift and error proximity.
        page.locator('#cfg-start_level').fill('0.95')
        expect(page.locator('#cfg-error-start_level')).to_be_visible()
        expect(page.locator('#config-apply')).to_have_attribute(
            'aria-disabled', 'true')
        disabled_apply = element_info(page, '#config-apply')
        assert disabled_apply['background'] != apply['background'], (
            disabled_apply, apply)
        assert disabled_apply['cursor'] == 'not-allowed', disabled_apply
        placement = page.evaluate("""() => {
            const input = document.querySelector('#cfg-start_level').getBoundingClientRect();
            const err = document.querySelector('#cfg-error-start_level').getBoundingClientRect();
            const help = document.querySelector('#cfg-help-start_level').getBoundingClientRect();
            return {inputBottom: input.bottom, errTop: err.top,
                    errBottom: err.bottom, helpTop: help.top};
        }""")
        assert placement['errTop'] >= placement['inputBottom'] - 1, placement
        assert placement['errTop'] - placement['inputBottom'] <= 24, placement
        assert placement['errBottom'] <= placement['helpTop'] + 1, placement
        report['forms'] = {'error_placement': placement,
                           'disabled_apply': disabled_apply}
        report['contrast'] = {'config_light': check_contrast(page, 'config_light')}

        # Keyboard focus ring on the primary action.
        page.evaluate("document.querySelector('#cfg-start_level').focus()")
        assert tab_to_id(page, 'config-apply'), 'could not Tab to #config-apply'
        focus = page.evaluate("""() => {
            const el = document.activeElement;
            const s = getComputedStyle(el);
            return {id: el.id, outlineWidth: parseFloat(s.outlineWidth) || 0,
                    outlineStyle: s.outlineStyle, outlineColor: s.outlineColor};
        }""")
        assert focus['id'] == 'config-apply', focus
        assert focus['outlineWidth'] >= 2 and focus['outlineStyle'] == 'solid', focus
        assert focus['outlineColor'] not in ('', 'rgba(0, 0, 0, 0)'), focus
        report['focus'] = focus

        # Backup page layout and non-colour state marks.
        page.goto(origin + '/?mode=backup')
        page.wait_for_function('document.fonts.ready')
        assert page.locator('.backup-toolbar .backup-panel').count() == 2
        download = element_info(page, '#backup-download')
        choose = element_info(page, '#backup-choose')
        assert abs(download['height'] - choose['height']) <= 0.6, (
            download, choose)
        assert download['background'] != choose['background'], (download, choose)
        assert download['background'] == 'rgb(21, 93, 82)', download
        with page.expect_file_chooser() as chooser:
            page.click('#backup-choose')
        chooser.value.set_files(
            str(root / 'tests' / 'fixtures' / 'backup' / 'partial-corrupt.json'))
        expect(page.locator('#backup-summary')).to_contain_text('可导入 1')
        expect(page.locator('#backup-preview')).to_be_visible()
        confirm = element_info(page, '#backup-confirm')
        cancel = element_info(page, '#backup-cancel')
        assert abs(confirm['height'] - cancel['height']) <= 0.6, (
            confirm, cancel)
        assert 'danger' not in cancel['className'], cancel
        assert cancel['background'] != 'rgb(250, 232, 228)', cancel
        marks = page.locator('#backup-preview .backup-state-mark')
        mark_texts = [text.strip() for text in marks.all_inner_texts()]
        assert len(mark_texts) >= 2 and all(mark_texts), mark_texts
        states = page.evaluate("""() => Array.from(
            document.querySelectorAll('#backup-preview .backup-record')).map(
            el => el.className)""")
        assert any('backup-importable' in x for x in states), states
        assert any('backup-corrupt' in x for x in states), states
        report['contrast']['backup_light'] = check_contrast(page, 'backup_light')
        report['backup'] = {
            'download': download, 'choose': choose,
            'confirm': confirm, 'cancel': cancel,
            'state_marks': mark_texts, 'record_classes': states,
        }
        page.click('#backup-cancel')
        expect(page.locator('#backup-notice')).to_contain_text('已取消导入')
        expect(page.locator('#backup-preview')).to_have_count(0)
        assert not errors, errors
    finally:
        context.close()

    # ------------------------------------------------------------------
    # A completed synthetic single session for result + history checks.
    # ------------------------------------------------------------------
    spec = modes()['single-a']
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        screen={'width': 1440, 'height': 900},
        device_scale_factor=1, accept_downloads=True)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    try:
        page.goto(origin + spec['url'])
        page.wait_for_function('document.fonts.ready')
        calibrate(page, dpr=1)
        practice(page, spec)
        activate(page, '#trial-start')
        wait_presentation(page, spec['kind'])
        prompt_ready(page, spec['kind'])
        _, record = stored(page, spec['prefix'])
        plan = record['trial']['plan']
        page.keyboard.press(answer_key_for(spec['kind'], plan, True))
        wait_stored(
            page, spec['prefix'],
            'trial.accepted_responses === 1 && trial.attempts.length === 1')
        page.wait_for_selector('#trial-stop')
        stop = element_info(page, '#trial-stop')
        assert 'danger' in stop['className'], stop
        assert stop['background'] == 'rgb(250, 232, 228)', stop
        report['buttons']['danger'] = stop
        activate(page, '#trial-stop')
        wait_stored(page, spec['prefix'], 'trial.stopped === true')
        expect(page.locator('#trial-history')).to_be_focused()
        activate(page, '#trial-history')
        page.wait_for_function('!document.fullscreenElement')
        expect(page.locator('#session-phase-status')).to_have_text('已结束')
        expect(page.locator('#session-result')).to_be_visible()
        assert page.locator('#session-result').get_attribute('tabindex') == '-1'
        assert page.locator('#session-result').get_attribute('class') == 'result-card'
        assert page.locator('#session-result .result-threshold.missing').count() == 1
        expect(page.locator('#session-result')).to_contain_text('有效 1 次，无效 0 次')
        exports = page.evaluate("""() => {
            const buttons = Array.from(document.querySelectorAll(
                '.history-downloads button'));
            return buttons.map(el => {
                const r = el.getBoundingClientRect();
                return {text: el.innerText.trim(), height: r.height, top: r.top,
                        disabled: el.disabled};
            });
        }""")
        assert [b['text'] for b in exports] == ['导出 JSON', '导出 CSV'], exports
        assert all(abs(b['height'] - exports[0]['height']) <= 0.6 for b in exports)
        assert all(abs(b['top'] - exports[0]['top']) <= 1 for b in exports)
        assert all(not b['disabled'] for b in exports)
        report['result'] = {'exports': exports}
        report['contrast']['session_light'] = check_contrast(
            page, 'session_light')

        page.goto(origin + '/?view=history')
        page.wait_for_selector('#history-summary')
        assert int(page.locator('#history-summary-total').inner_text()) >= 1
        history_style = page.evaluate("""() => {
            const filters = getComputedStyle(
                document.querySelector('.history-filters-grid'));
            const summary = getComputedStyle(
                document.querySelector('#history-summary'));
            const stat = getComputedStyle(
                document.querySelector('.history-stat dd'));
            const chart = document.querySelector('.history-chart');
            const chartStyle = chart ? getComputedStyle(chart) : null;
            const axisTitle = document.querySelector('.history-axis-title');
            return {
                filterColumns: filters.gridTemplateColumns.split(' ').length,
                summaryDisplay: summary.display,
                statTabular: stat.fontVariantNumeric,
                cardCount: document.querySelectorAll('.history-card').length,
                legendCount: document.querySelectorAll('.history-legend > span').length,
                chartBackground: chartStyle ? chartStyle.backgroundColor : null,
                axisTitleSize: axisTitle ? parseFloat(getComputedStyle(axisTitle).fontSize) : null,
            };
        }""")
        assert history_style['filterColumns'] == 4, history_style
        assert history_style['summaryDisplay'] == 'grid', history_style
        assert 'tabular-nums' in history_style['statTabular'], history_style
        assert history_style['cardCount'] >= 1, history_style
        assert history_style['legendCount'] >= 5, history_style
        assert history_style['axisTitleSize'] >= 11, history_style
        report['contrast']['history_light'] = check_contrast(
            page, 'history_light')
        report['history'] = history_style
        storage_state = context.storage_state()
        assert not errors, errors
    finally:
        context.close()

    # ------------------------------------------------------------------
    # Dark mode: coordinated tokens, contrast, pinned calibration palette.
    # ------------------------------------------------------------------
    dark = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        screen={'width': 1440, 'height': 900},
        device_scale_factor=1, color_scheme='dark', accept_downloads=True,
        storage_state=storage_state)
    dpage = dark.new_page()
    derrors = []
    dpage.on('pageerror', lambda exc: derrors.append(str(exc)))
    dpage.on('console', lambda msg: derrors.append(msg.text)
             if msg.type == 'error' else None)
    try:
        dpage.goto(origin + '/?mode=single&configure=1&session=a')
        dpage.wait_for_function('document.fonts.ready')
        dark_tokens = dpage.evaluate("""() => {
            const s = getComputedStyle(document.documentElement);
            const b = getComputedStyle(document.body);
            return {
                paper: s.getPropertyValue('--gs-paper').trim().toLowerCase(),
                surface: s.getPropertyValue('--gs-surface').trim().toLowerCase(),
                ink: s.getPropertyValue('--gs-ink').trim().toLowerCase(),
                primary: s.getPropertyValue('--gs-primary').trim().toLowerCase(),
                focus: s.getPropertyValue('--gs-focus').trim().toLowerCase(),
                bodyBg: b.backgroundColor, bodyColor: b.color,
            };
        }""")
        assert dark_tokens['paper'] == '#0e1417', dark_tokens
        assert dark_tokens['surface'] == '#151f23', dark_tokens
        assert dark_tokens['bodyBg'] == 'rgb(14, 20, 23)', dark_tokens
        assert dark_tokens['primary'] != '#155d52', dark_tokens
        report['contrast']['config_dark'] = check_contrast(
            dpage, 'config_dark')

        dpage.goto(origin + '/?mode=backup')
        dpage.wait_for_function('document.fonts.ready')
        with dpage.expect_file_chooser() as chooser:
            dpage.click('#backup-choose')
        chooser.value.set_files(
            str(root / 'tests' / 'fixtures' / 'backup' / 'partial-corrupt.json'))
        expect(dpage.locator('#backup-summary')).to_contain_text('可导入 1')
        report['contrast']['backup_dark'] = check_contrast(
            dpage, 'backup_dark')

        dpage.goto(origin + '/?view=history')
        dpage.wait_for_selector('#history-summary')
        report['contrast']['history_dark'] = check_contrast(
            dpage, 'history_dark')
        assert_no_horizontal_overflow(dpage, 'history_dark')
        dark_history = dpage.evaluate("""() => {
            const page = getComputedStyle(document.querySelector('.history-page'));
            const chart = getComputedStyle(document.querySelector('.history-chart'));
            return {color: page.color, background: chart.backgroundColor};
        }""")
        assert dark_history['background'] == 'rgb(21, 31, 35)', dark_history

        # Calibration is a measurement surface: stays pinned to the light
        # instrument palette even when the app is in dark mode.
        dpage.goto(origin + spec['url'])
        activate(dpage, '#enter')
        expect(dpage.locator('#card-width')).to_be_focused()
        dpage.wait_for_function('document.hasFocus() && !!document.fullscreenElement')
        pinned = dpage.evaluate("""() => {
            const rootStyle = getComputedStyle(document.documentElement);
            const cal = document.querySelector('.calibration');
            const calStyle = getComputedStyle(cal);
            const bodyBg = getComputedStyle(document.body).backgroundColor;
            const canvas = document.getElementById('surface');
            const cs = getComputedStyle(canvas);
            return {
                rootPaper: rootStyle.getPropertyValue('--gs-paper').trim(),
                calPaper: calStyle.getPropertyValue('--gs-paper').trim(),
                calInk: calStyle.getPropertyValue('--gs-ink').trim(),
                bodyBg,
                canvasFilter: cs.filter, canvasOpacity: cs.opacity,
                canvasTransform: cs.transform,
            };
        }""")
        assert pinned['rootPaper'].lower() == '#0e1417', pinned
        assert pinned['calPaper'].lower() == '#f3f0e7', pinned
        assert pinned['calInk'].lower() == '#101826', pinned
        assert pinned['bodyBg'] == 'rgb(243, 240, 231)', pinned
        assert pinned['canvasFilter'] == 'none', pinned
        assert pinned['canvasOpacity'] == '1', pinned
        assert pinned['canvasTransform'] == 'none', pinned
        report['calibration_pinned'] = pinned
        report['contrast']['calibration_dark_context'] = check_contrast(
            dpage, 'calibration_dark_context')
        dpage.click('#exit')
        dpage.wait_for_function('!document.fullscreenElement')

        dpage.goto(origin + spec['url'])
        expect(dpage.locator('#session-result')).to_be_visible()
        report['contrast']['session_dark'] = check_contrast(
            dpage, 'session_dark')
        assert not derrors, derrors
    finally:
        dark.close()

    # ------------------------------------------------------------------
    # Scientific boundaries: canvas, DPR, calibration card and clear prompt.
    # ------------------------------------------------------------------
    boundary = {}

    def canvas_probe(page):
        return page.evaluate("""() => {
            const c = document.getElementById('surface');
            const s = getComputedStyle(c);
            const r = c.getBoundingClientRect();
            const f = c.singleFrame;
            const out = {
                css: [r.width, r.height],
                buffer: [c.width, c.height],
                position: s.position, zIndex: s.zIndex,
                filter: s.filter, opacity: s.opacity,
                transform: s.transform, animationName: s.animationName,
                transitionDuration: s.transitionDuration,
            };
            if (f) {
                const ctx = c.getContext('2d');
                const d = ctx.getImageData(f.left, f.top, f.image.width, f.image.height).data;
                let non = 0;
                for (let i = 0; i < d.length; i += 4) if (d[i] !== f.background) non++;
                const px = ctx.getImageData(0, 0, 1, 1).data;
                out.frame = {
                    window: [f.left, f.top, f.image.width, f.image.height],
                    non, background: f.background,
                    corner: [px[0], px[1], px[2]],
                };
            }
            return out;
        }""")

    for dpr, width, height in ((1, 1440, 900), (2, 1920, 1080)):
        context = browser.new_context(
            viewport={'width': width, 'height': height},
            screen={'width': width, 'height': height},
            device_scale_factor=dpr, accept_downloads=True)
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        page.on('console', lambda msg: errors.append(msg.text)
                if msg.type == 'error' else None)
        try:
            page.goto(origin + spec['url'])
            page.wait_for_function('document.fonts.ready')
            calibrate(page, dpr=dpr)
            cal = page.evaluate("""() => {
                const c = document.getElementById('surface');
                const cs = getComputedStyle(c);
                const cr = c.getBoundingClientRect();
                const card = document.getElementById('card');
                const k = getComputedStyle(card);
                const kr = card.getBoundingClientRect();
                const ruler = document.getElementById('ruler');
                const rs = getComputedStyle(ruler);
                return {
                    canvasCss: [cr.width, cr.height],
                    canvasBuffer: [c.width, c.height],
                    filter: cs.filter, opacity: cs.opacity,
                    transform: cs.transform, animationName: cs.animationName,
                    transitionDuration: cs.transitionDuration,
                    cardWidth: kr.width, cardHeight: kr.height,
                    cardFilter: k.filter, cardOpacity: k.opacity,
                    cardTransform: k.transform,
                    cardAnimation: k.animationName,
                    cardTransition: k.transitionDuration,
                    rulerFilter: rs.filter, rulerOpacity: rs.opacity,
                    rulerTransform: rs.transform,
                    rulerAnimation: rs.animationName,
                    rulerTransition: rs.transitionDuration,
                };
            }""")
            assert cal['canvasCss'] == [width, height], (dpr, cal)
            assert cal['canvasBuffer'] == [width * dpr, height * dpr], (dpr, cal)
            assert abs(cal['cardWidth'] - 401) <= 0.6, (dpr, cal)
            for key in ('filter', 'cardFilter', 'rulerFilter'):
                assert cal[key] == 'none', (dpr, key, cal[key])
            for key in ('opacity', 'cardOpacity', 'rulerOpacity'):
                assert cal[key] == '1', (dpr, key, cal[key])
            for key in ('transform', 'cardTransform', 'rulerTransform'):
                assert cal[key] == 'none', (dpr, key, cal[key])
            for key in ('animationName', 'cardAnimation', 'rulerAnimation'):
                assert cal[key] == 'none', (dpr, key, cal[key])
            for key in ('transitionDuration', 'cardTransition', 'rulerTransition'):
                assert cal[key] == '0s', (dpr, key, cal[key])

            activate(page, '#trial-practice')
            stats = None
            for _ in range(160):
                stats = canvas_probe(page)
                if stats.get('frame') and stats['frame']['non'] > 0:
                    break
                page.wait_for_timeout(15)
            assert stats and stats.get('frame'), (dpr, stats)
            assert stats['css'] == [width, height], (dpr, stats)
            assert stats['buffer'] == [width * dpr, height * dpr], (dpr, stats)
            assert stats['frame']['background'] == 188, (dpr, stats)
            assert stats['frame']['non'] > 0, (dpr, stats)
            assert stats['frame']['corner'] == [188, 188, 188], (dpr, stats)
            for key in ('filter', 'opacity', 'transform', 'animationName'):
                assert stats[key] == ('1' if key == 'opacity' else 'none'), (
                    dpr, key, stats[key])
            assert stats['position'] == 'fixed', (dpr, stats['position'])
            # The renderer raises #surface above interface chrome while a
            # trial runs (JS sets z-index 5); this is existing app behaviour.
            assert stats['zIndex'] == '5', (dpr, stats['zIndex'])
            boundary[f'dpr{dpr}'] = {'calibration': cal, 'stimulus': stats}
            assert not errors, errors
        finally:
            context.close()

    # Clear-image prompt uses fixed instrument grey, no theme overrides.
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        screen={'width': 1440, 'height': 900},
        device_scale_factor=1, accept_downloads=True)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    try:
        clear_spec = modes()['clear-demo']
        page.goto(origin + clear_spec['url'])
        page.wait_for_function('document.fonts.ready')
        calibrate(page, dpr=1)
        activate(page, '#trial-practice')
        wait_presentation(page, clear_spec['kind'])
        prompt_ready(page, clear_spec['kind'])
        clear_style = page.evaluate("""() => {
            const el = document.getElementById('trial-status');
            const s = getComputedStyle(el);
            const r = el.getBoundingClientRect();
            return {
                className: el.className,
                position: s.position, zIndex: s.zIndex,
                top: r.top, left: r.left, width: r.width, height: r.height,
                background: s.backgroundColor, color: s.color,
                filter: s.filter, opacity: s.opacity, transform: s.transform,
                animationName: s.animationName, transitionDuration: s.transitionDuration,
                text: el.innerText.trim().slice(0, 60),
            };
        }""")
        assert clear_style['className'] == 'clear-answer', clear_style
        assert clear_style['position'] == 'fixed', clear_style
        assert clear_style['zIndex'] == '6', clear_style
        assert clear_style['width'] == 1440 and clear_style['height'] == 900, clear_style
        assert clear_style['left'] == 0 and clear_style['top'] == 0, clear_style
        assert clear_style['background'] == 'rgb(188, 188, 188)', clear_style
        assert clear_style['color'] == 'rgb(20, 47, 52)', clear_style
        assert clear_style['filter'] == 'none', clear_style
        assert clear_style['opacity'] == '1', clear_style
        assert clear_style['transform'] == 'none', clear_style
        assert clear_style['animationName'] == 'none', clear_style
        assert clear_style['transitionDuration'] == '0s', clear_style
        boundary['clear_prompt'] = clear_style
        assert not errors, errors
    finally:
        context.close()
    report['scientific_boundary'] = boundary

    # ------------------------------------------------------------------
    # Narrow 390x844 and 200% zoom (720 CSS px @ DPR 2) layouts.
    # ------------------------------------------------------------------
    responsive = {}
    for label, width, height, dpr, screen_w, screen_h in (
            ('narrow_390x844', 390, 844, 1, 390, 844),
            ('zoom_200', 720, 450, 2, 1440, 900)):
        context = browser.new_context(
            viewport={'width': width, 'height': height},
            screen={'width': screen_w, 'height': screen_h},
            device_scale_factor=dpr, accept_downloads=True,
            storage_state=storage_state)
        page = context.new_page()
        try:
            page.goto(origin + '/?mode=single&configure=1&session=b')
            page.wait_for_function('document.fonts.ready')
            config_overflow = assert_no_horizontal_overflow(
                page, f'config_{label}')
            apply = element_info(page, '#config-apply')
            restore = element_info(page, '#config-restore')
            assert apply['right'] <= width + 1 and restore['right'] <= width + 1

            page.goto(origin + '/?mode=backup')
            page.wait_for_function('document.fonts.ready')
            backup_overflow = assert_no_horizontal_overflow(
                page, f'backup_{label}')

            page.goto(origin + '/?view=history')
            page.wait_for_selector('#history-summary')
            history_overflow = assert_no_horizontal_overflow(
                page, f'history_{label}')
            assert page.locator('.history-card').count() >= 1
            # A malformed record with a long storage key must wrap instead of
            # widening the page (problem list regression).
            page.evaluate("""() => {
                const key = Object.keys(localStorage).find(
                    k => k.includes(':single:training:v1:a:'));
                if (key) {
                    localStorage.setItem(key.replace(':a:', ':b:'), '{broken');
                }
            }""")
            page.reload()
            page.wait_for_selector('#history-problems')
            assert_no_horizontal_overflow(page, f'history_problem_{label}')

            page.goto(origin + spec['url'])
            expect(page.locator('#session-result')).to_be_visible()
            result_overflow = assert_no_horizontal_overflow(
                page, f'result_{label}')
            result_box = element_info(page, '#session-result')
            assert result_box['right'] <= width + 1, (label, result_box)
            responsive[label] = {
                'config': config_overflow, 'backup': backup_overflow,
                'history': history_overflow, 'result': result_overflow,
            }
        finally:
            context.close()
    report['responsive'] = responsive

    check_css_sources(root)
    (dest / 'ui-controls-report.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(f'ui controls report: {dest / "ui-controls-report.json"}')
    print('screen_reader: NOT RUN (no real screen reader in headless WSL)')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    args.destination.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(
        ('127.0.0.1', 0), partial(Handler, directory=str(root)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    origin = f'http://127.0.0.1:{server.server_port}'
    try:
        with headless_browser() as browser:
            run(root, args.destination, browser, origin)
    finally:
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    main()
