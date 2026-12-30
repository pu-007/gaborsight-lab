"""Headless P6.1 B regression: training entry, gate, 200% calibration, exit focus.

Run from the Lab root in WSL/Linux with isolated Chromium:
  python3 -B tests/training_b_fix.py [ROOT] [SCREENSHOT_DIR]
"""
import json
import argparse
from pathlib import Path

from playwright.sync_api import expect

from browser import headless_browser
from quality_harness import (
    activate,
    answer_once,
    modes,
    practice,
    prompt_ready,
    run_session,
    serve,
    start_formal,
    stored,
    tab_to,
    wait_presentation,
    wait_stored,
    RESPONSES_SEVEN,
)


TRAINING_ROUTES = [
    'single-a',
    'triplet-contrast-demo',
    'triplet-spacing-demo',
    'triplet-control-demo',
    'triplet-contrast-full',
    'triplet-spacing-full',
    'triplet-control-full',
    'clear-demo',
    'clear-full',
    'moving-a',
    'crowding-a',
    'direction-a',
]


def box(page, selector):
    return page.evaluate(
        """selector => {
            const el = document.querySelector(selector);
            if (!el) return null;
            const r = el.getBoundingClientRect();
            const s = getComputedStyle(el);
            return {top: r.top, left: r.left, right: r.right, bottom: r.bottom,
                    width: r.width, height: r.height,
                    display: s.display, visibility: s.visibility,
                    transform: s.transform,
                    outlineWidth: parseFloat(s.outlineWidth) || 0};
        }""",
        selector,
    )


def assert_in_viewport(rect, width, height, label):
    assert rect is not None, f'{label}: missing element'
    assert rect['width'] > 0 and rect['height'] > 0, (label, rect)
    assert rect['top'] >= -0.5 and rect['bottom'] <= height + 0.5, (label, rect)
    assert rect['left'] >= -0.5 and rect['right'] <= width + 0.5, (label, rect)


def wait_calibration_union(page, width, height):
    page.wait_for_function(
        """([width, height]) => {
            const card = document.querySelector('#card')?.getBoundingClientRect();
            const slider = document.querySelector('#card-width')?.getBoundingClientRect();
            if (!card || !slider) return false;
            const inside = r => r.top >= -0.5 && r.bottom <= height + 0.5 &&
                r.left >= -0.5 && r.right <= width + 0.5;
            return inside(card) && inside(slider);
        }""",
        arg=[width, height],
        timeout=2000,
    )


def shot(page, dest, name, full_page=False):
    if dest is not None:
        dest.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=dest / name, full_page=full_page)


def calibrate_input(page, card, distance, dpr):
    activate(page, '#enter')
    expect(page.locator('#card-width')).to_be_focused()
    page.wait_for_function(
        'document.hasFocus() && !!document.fullscreenElement')
    slider = page.locator('#card-width')
    current = int(slider.input_value())
    for _ in range(abs(card - current)):
        page.keyboard.press('ArrowRight' if card > current else 'ArrowLeft')
    expect(slider).to_have_value(str(card))
    page.keyboard.press('Tab')
    expect(page.locator('#distance')).to_be_focused()
    page.keyboard.type(str(distance))
    page.keyboard.press('Tab')
    expect(page.locator('#confirm')).to_be_focused()
    page.keyboard.press('Enter')
    expect(page.locator('#result')).to_contain_text(
        f'{card * dpr} 缓冲像素，视距 {distance} mm')


def focus_visible(page, selector):
    return page.evaluate(
        """sel => {
            const el = document.querySelector(sel);
            if (!el) return false;
            const r = el.getBoundingClientRect();
            return document.activeElement === el && r.top >= -1 &&
                   r.bottom <= innerHeight + 1;
        }""",
        selector,
    )


def check_fresh_routes(browser, origin, dest):
    errors = []
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        screen={'width': 1440, 'height': 900},
        device_scale_factor=1,
    )
    page = context.new_page()
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console',
            lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    specs = modes()
    try:
        for index, name in enumerate(TRAINING_ROUTES):
            spec = specs[name]
            page.goto(origin + spec['url'])
            page.evaluate('() => localStorage.clear()')
            page.reload()
            card = page.locator('.training-task-card')
            expect(card).to_be_visible()
            expect(card).to_contain_text('当前任务')
            expect(card).to_contain_text('会话 a')
            expect(card).to_contain_text('如何回答')
            expect(card.locator('#enter')).to_be_visible()
            nav = page.locator('nav.training-entry')
            expect(nav).to_have_attribute('aria-label', '训练模式')
            assert nav.locator(':scope > a').count() == 0
            details = nav.locator('details.training-switch-details')
            assert details.count() == 1
            assert details.evaluate('el => !el.open')
            expect(details.locator('> summary')).to_have_text('切换实验与设置')
            assert nav.locator('a').count() == 23
            assert nav.locator('a:visible').count() == 0
            if page.locator('#config-summary-block').count():
                expect(
                    page.locator('#config-summary-block summary').first
                ).to_have_text('本次设置')
            expect(
                page.locator('#session-phase-status')
            ).to_have_text('尚未开始 · 请先全屏校准')
            assert page.locator('#session-result').count() == 0
            assert page.locator('#session-export').count() == 0
            assert page.locator('#session-history .session-history-panel').count() == 0
            assert page.get_by_role('button', name='导出 JSON').count() == 0
            assert page.get_by_role('button', name='导出 CSV').count() == 0
            if name == 'single-a':
                expect(page.get_by_role('link', name='会话 a').first).to_be_visible()
                expect(page.get_by_role('link', name='会话 b').first).to_be_visible()
                # Closed native details removes links from the Tab order.
                summary = details.locator('> summary')
                summary.focus()
                page.keyboard.press('Tab')
                assert not page.evaluate(
                    "() => !!document.activeElement.closest('nav.training-entry')")
                summary.focus()
                page.keyboard.press('Enter')
                assert details.evaluate('el => el.open')
                expect(nav.locator('a:visible')).to_have_count(23)
                hrefs = set(
                    nav.locator('a:visible').evaluate_all(
                        "els => els.map(el => el.getAttribute('href'))")
                )
                assert {
                    './#modes', '?view=history', '?mode=backup',
                    '?mode=single&session=a',
                    '?mode=triplet&protocol=contrast&session=a',
                    '?mode=crowding-direction&session=a',
                } <= hrefs, hrefs
                page.keyboard.press('Enter')
                assert details.evaluate('el => !el.open')
                shot(page, dest, '1440-single-fresh.png', full_page=True)
        assert not errors, errors
    finally:
        context.close()


def check_gate_390(browser, origin, dest):
    context = browser.new_context(
        viewport={'width': 390, 'height': 844},
        screen={'width': 390, 'height': 844},
        device_scale_factor=1,
        accept_downloads=True,
    )
    page = context.new_page()
    spec = modes()['single-a']
    try:
        page.goto(origin + spec['url'])
        shot(page, dest, '390-entry.png', full_page=True)
        nav = page.locator('nav.training-entry')
        assert nav.locator('a:visible').count() == 0
        card = box(page, '.training-task-card')
        assert_in_viewport(card, 390, 844, '390 task card')
        enter = box(page, '#enter')
        assert_in_viewport(enter, 390, 844, '390 calibration entry')
        calibrate_input(page, 350, 500, 1)
        gate = page.locator('#display-gate')
        expect(gate).to_be_visible()
        expect(gate).to_be_focused()
        text = gate.inner_text()
        for needle in ('显示条件不足', '390×844', '512', '放大视口'):
            assert needle in text, (needle, text)
        rect = box(page, '#display-gate')
        assert_in_viewport(rect, 390, 844, '390 display gate')
        assert rect['outlineWidth'] >= 2, rect
        assert focus_visible(page, '#display-gate')
        expect(page.locator('#result')).to_contain_text('输入已确认')
        assert '显示条件不足' not in page.locator('#result').inner_text()
        expect(page.locator('#result')).to_have_class('guidance')
        expect(page.locator('#trial-phase')).to_have_text('无法开始训练')
        assert page.locator('#trial-status').inner_text().strip() == ''
        assert page.evaluate(
            "() => (document.body.innerText.match(/显示条件不足/g) || []).length"
        ) == 1
        assert '等待练习' not in page.evaluate('() => document.body.innerText')
        expect(page.locator('#trial-practice')).to_be_disabled()
        assert page.locator('#trial-start').count() == 0
        assert page.evaluate('() => Object.keys(localStorage).length') == 0
        shot(page, dest, '390-gate-focused.png', full_page=False)
        # The focused message is the last Tab stop the reason needs before
        # leaving the document; storage remains untouched.
        page.keyboard.press('Tab')
        assert page.evaluate('() => Object.keys(localStorage).length') == 0
        page.keyboard.press('Escape')
        page.wait_for_function('!document.fullscreenElement')
        expect(page.locator('#enter')).to_be_focused()
        assert page.evaluate('() => Object.keys(localStorage).length') == 0
        expect(page.locator('.notice')).to_contain_text('已退出全屏')
    finally:
        context.close()


def check_dpr2_390(browser, origin, dest):
    context = browser.new_context(
        viewport={'width': 390, 'height': 844},
        screen={'width': 390, 'height': 844},
        device_scale_factor=2,
        accept_downloads=True,
    )
    page = context.new_page()
    spec = modes()['single-a']
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console',
            lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    try:
        page.goto(origin + spec['url'])
        calibrate_input(page, 350, 500, 2)
        assert page.locator('#display-gate').count() == 0
        expect(page.locator('#result')).to_contain_text('700 缓冲像素')
        expect(page.locator('#trial-practice')).to_be_enabled()
        practice(page, spec)
        run_session(page, spec, RESPONSES_SEVEN)
        # Explicit exit moves focus to the visible result; JSON is one Tab away.
        expect(page.locator('#trial-history')).to_be_focused()
        page.keyboard.press('Enter')
        page.wait_for_function('!document.fullscreenElement')
        expect(page.locator('#session-result')).to_be_focused()
        assert focus_visible(page, '#session-result')
        expect(page.locator('#session-result')).to_contain_text('有效 7 次')
        expect(page.locator('#session-result')).to_contain_text('阈值估计')
        shot(page, dest, '390-dpr2-finished.png', full_page=True)
        page.keyboard.press('Tab')
        expect(page.locator('#export-json')).to_be_focused()
        expect(page.locator('#export-json')).to_be_visible()
        assert focus_visible(page, '#export-json')
        with page.expect_download() as pending:
            page.keyboard.press('Enter')
        artifact = pending.value
        assert artifact.suggested_filename == 'gabor-sight-session-a.json', \
            artifact.suggested_filename
        if dest is not None:
            dest.mkdir(parents=True, exist_ok=True)
            artifact.save_as(dest / '390-dpr2-export.json')
        # Reload preserves the finished record, threshold and export.
        key, record = stored(page, spec['prefix'])
        raw = page.evaluate('key => localStorage.getItem(key)', key)
        page.reload()
        expect(page.locator('#session-phase-status')).to_have_text('已结束')
        expect(page.locator('#session-result')).to_contain_text('有效 7 次')
        expect(page.locator('#session-result')).to_contain_text('阈值估计')
        expect(page.locator('#export-json')).to_be_enabled()
        assert page.evaluate('key => localStorage.getItem(key)', key) == raw
        # 390 trend table keeps the group/condition caption outside the scroller,
        # numeric values unbroken, and supports keyboard horizontal scrolling.
        page.goto(origin + '/?view=history')
        expect(page.locator('#history-trend')).to_be_visible()
        page.locator('#trend-data summary').click()
        expect(page.locator('#trend-table')).to_be_visible()
        expect(page.locator('#trend-table-caption')).to_contain_text('校准')
        assert page.evaluate("""() => {
            const caption = document.getElementById('trend-table-caption');
            const wrap = document.querySelector('.history-table-wrap-scroll');
            const table = document.getElementById('trend-table');
            if (!caption || !wrap || !table) return false;
            if (caption.closest('.history-table-wrap')) return false;
            if (wrap.contains(caption)) return false;
            if (!wrap.contains(table)) return false;
            if (wrap.getAttribute('tabindex') !== '0') return false;
            if (wrap.getAttribute('role') !== 'group') return false;
            if (wrap.getAttribute('aria-describedby') !== 'trend-table-hint') return false;
            if (table.getAttribute('aria-labelledby') !== 'trend-table-caption') return false;
            const nums = [...table.querySelectorAll('td.history-table-num')];
            return nums.length > 0 && nums.every(td =>
                getComputedStyle(td).whiteSpace === 'nowrap') &&
                wrap.scrollWidth > wrap.clientWidth + 10;
        }""")
        hint = page.locator('#trend-table-hint')
        expect(hint).to_be_visible()
        expect(hint).to_contain_text('横向滚动')
        expect(hint).to_contain_text('Home / End')
        wrap = page.locator('.history-table-wrap-scroll')
        wrap.focus()
        page.wait_for_function(
            "() => document.activeElement?.classList.contains("
            "'history-table-wrap-scroll')")
        page.keyboard.press('End')
        page.wait_for_function(
            "() => { const w = document.querySelector('.history-table-wrap-scroll'); "
            "return Math.abs(w.scrollLeft - (w.scrollWidth - w.clientWidth)) <= 2; }")
        page.keyboard.press('Home')
        page.wait_for_function(
            "() => document.querySelector('.history-table-wrap-scroll')"
            ".scrollLeft <= 2")
        page.keyboard.press('ArrowRight')
        page.wait_for_function(
            "() => document.querySelector('.history-table-wrap-scroll')"
            ".scrollLeft > 0")
        expect(page.locator('#trend-chart')).to_have_attribute(
            'data-single', 'true')
        shot(page, dest, '390-dpr2-history-trend-table.png', full_page=True)
        assert not errors, errors
    finally:
        context.close()


def check_720_calibration_and_exit(browser, origin, dest):
    context = browser.new_context(
        viewport={'width': 720, 'height': 450},
        screen={'width': 1440, 'height': 900},
        device_scale_factor=2,
        accept_downloads=True,
    )
    page = context.new_page()
    spec = modes()['single-a']
    try:
        page.goto(origin + spec['url'])
        activate(page, '#enter')
        expect(page.locator('#card-width')).to_be_focused()
        page.wait_for_function(
            'document.hasFocus() && !!document.fullscreenElement')
        slider = page.locator('#card-width')
        expect(slider).to_have_value('400')
        card = box(page, '#card')
        slider_box = box(page, '#card-width')
        assert_in_viewport(card, 720, 450, '720 initial card')
        assert_in_viewport(slider_box, 720, 450, '720 initial slider')
        assert abs(card['width'] - 400) < 0.51, card
        assert card['transform'] in ('none', 'matrix(1, 0, 0, 1, 0, 0)'), card
        shot(page, dest, '720-calibration-focus.png')
        # Tab to distance and Shift+Tab back: the native focus scroll must not
        # leave the card above the fold, while focus stays on the slider.
        page.keyboard.press('Tab')
        expect(page.locator('#distance')).to_be_focused()
        page.keyboard.press('Shift+Tab')
        expect(slider).to_be_focused()
        page.keyboard.press('ArrowLeft')
        expect(slider).to_have_value('399')
        page.wait_for_function(
            "() => Math.abs(document.querySelector('#card')"
            ".getBoundingClientRect().width - "
            "Number(document.querySelector('#card-width').value)) < 0.51")
        wait_calibration_union(page, 720, 450)
        card = box(page, '#card')
        slider_box = box(page, '#card-width')
        assert_in_viewport(card, 720, 450, '720 adjusted card')
        assert_in_viewport(slider_box, 720, 450, '720 adjusted slider')
        assert abs(card['width'] - 399) < 0.51, card
        assert card['transform'] in ('none', 'matrix(1, 0, 0, 1, 0, 0)'), card
        expect(slider).to_be_focused()
        shot(page, dest, '720-calibration-adjust.png')
        # Invalid distance is rejected without losing the draft.
        page.keyboard.press('Tab')
        expect(page.locator('#distance')).to_be_focused()
        page.keyboard.type('0')
        expect(page.locator('#hint')).to_contain_text('只填大于零')
        expect(page.locator('#confirm')).to_have_attribute(
            'aria-disabled', 'true')
        page.locator('#distance').fill('500')
        expect(page.locator('#confirm')).to_have_attribute(
            'aria-disabled', 'false')
        page.keyboard.press('Tab')
        expect(page.locator('#confirm')).to_be_focused()
        page.keyboard.press('Enter')
        expect(page.locator('#result')).to_contain_text(
            '798 缓冲像素，视距 500 mm')
        assert page.locator('#display-gate').count() == 0
        expect(page.locator('#trial-practice')).to_be_enabled()
        result_box = box(page, '#result')
        next_box = box(page, '#trial-practice')
        assert_in_viewport(result_box, 720, 450, '720 confirmed result')
        assert_in_viewport(next_box, 720, 450, '720 confirmed next action')
        shot(page, dest, '720-confirmed.png')
        # Confirm leaves focus on #confirm; two Shift+Tabs return to the slider
        # and adjusting must keep both the card and slider on screen.
        page.keyboard.press('Shift+Tab')
        page.keyboard.press('Shift+Tab')
        expect(slider).to_be_focused()
        page.keyboard.press('ArrowLeft')
        expect(slider).to_have_value('398')
        page.wait_for_function(
            "() => Math.abs(document.querySelector('#card')"
            ".getBoundingClientRect().width - "
            "Number(document.querySelector('#card-width').value)) < 0.51")
        wait_calibration_union(page, 720, 450)
        card = box(page, '#card')
        slider_box = box(page, '#card-width')
        assert_in_viewport(card, 720, 450, '720 submitted adjusted card')
        assert_in_viewport(slider_box, 720, 450, '720 submitted adjusted slider')
        assert abs(card['width'] - 398) < 0.51, card
        assert card['transform'] in ('none', 'matrix(1, 0, 0, 1, 0, 0)'), card
        expect(slider).to_be_focused()
        expect(page.locator('#result')).to_contain_text('卡宽已更改')
        expect(page.locator('#trial-phase')).to_have_text('等待校准')
        assert page.locator('#trial-practice').count() == 0
        shot(page, dest, '720-submitted-change.png')
        page.keyboard.press('ArrowRight')
        expect(slider).to_have_value('399')
        page.wait_for_function(
            "() => Math.abs(document.querySelector('#card')"
            ".getBoundingClientRect().width - "
            "Number(document.querySelector('#card-width').value)) < 0.51")
        wait_calibration_union(page, 720, 450)
        assert_in_viewport(box(page, '#card'), 720, 450, '720 reconfirm card')
        assert_in_viewport(
            box(page, '#card-width'), 720, 450, '720 reconfirm slider')
        expect(slider).to_be_focused()
        # Reconfirm the same 500 mm distance before practice.
        page.keyboard.press('Tab')
        expect(page.locator('#distance')).to_be_focused()
        page.keyboard.press('Tab')
        expect(page.locator('#confirm')).to_be_focused()
        page.keyboard.press('Enter')
        expect(page.locator('#result')).to_contain_text(
            '798 缓冲像素，视距 500 mm')
        expect(page.locator('#trial-practice')).to_be_enabled()
        practice(page, spec)
        expect(page.locator('#trial-start')).to_be_focused()
        shot(page, dest, '720-practice-complete.png')
        start_formal(page, spec)
        wait_presentation(page, spec['kind'])
        answer_once(page, spec, True, 1)
        activate(page, '#trial-stop')
        expect(page.locator('#trial-history')).to_be_focused()
        page.keyboard.press('Enter')
        page.wait_for_function('!document.fullscreenElement')
        expect(page.locator('#session-result')).to_be_focused()
        assert focus_visible(page, '#session-result')
        shot(page, dest, '720-exit-result.png')
        # Actual Tab path: result -> export JSON -> export CSV.
        page.keyboard.press('Tab')
        expect(page.locator('#export-json')).to_be_focused()
        assert focus_visible(page, '#export-json')
        page.keyboard.press('Tab')
        expect(page.locator('#export-csv')).to_be_focused()
        page.keyboard.press('Shift+Tab')
        expect(page.locator('#export-json')).to_be_focused()
        with page.expect_download() as pending:
            page.keyboard.press('Enter')
        artifact = pending.value
        assert artifact.suggested_filename == 'gabor-sight-session-a.json'
        if dest is not None:
            dest.mkdir(parents=True, exist_ok=True)
            artifact.save_as(dest / '720-export.json')
        # Esc and the header exit both restore focus to #enter.
        key, record = stored(page, spec['prefix'])
        raw_before = page.evaluate('key => localStorage.getItem(key)', key)
        page.reload()
        expect(page.locator('#session-phase-status')).to_have_text('已结束')
        expect(page.locator('#session-result')).to_contain_text('有效 1 次')
        expect(page.locator('#export-json')).to_be_enabled()
        assert page.evaluate(
            'key => localStorage.getItem(key)', key) == raw_before
        activate(page, '#enter')
        expect(page.locator('#card-width')).to_be_focused()
        page.keyboard.press('Escape')
        page.wait_for_function('!document.fullscreenElement')
        expect(page.locator('#enter')).to_be_focused()
        activate(page, '#enter')
        expect(page.locator('#card-width')).to_be_focused()
        page.locator('#exit').focus()
        page.keyboard.press('Enter')
        page.wait_for_function('!document.fullscreenElement')
        expect(page.locator('#enter')).to_be_focused()
        activate(page, '#enter')
        expect(page.locator('#card-width')).to_be_focused()
        page.evaluate('() => document.exitFullscreen()')
        page.wait_for_function('!document.fullscreenElement')
        expect(page.locator('#enter')).to_be_focused()
    finally:
        context.close()


def check_triplet_task_cards(browser, origin, dest):
    errors = []
    specs = modes()
    context = browser.new_context(
        viewport={'width': 390, 'height': 844},
        screen={'width': 390, 'height': 844},
        device_scale_factor=1,
    )
    page = context.new_page()
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console',
            lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    try:
        # Contrast demo: explicit demo stop rule, collapsed settings entry
        # showing 3σ (0.6°) from the configuration without binary tail noise.
        page.goto(origin + specs['triplet-contrast-demo']['url'])
        expect(page.locator('.training-task-card')).to_be_visible()
        card = page.locator('.training-task-card')
        expect(card).to_contain_text('演示协议 · 最多 4 题')
        demo_settings = card.locator('.training-demo-config')
        assert demo_settings.count() == 1
        demo_details = demo_settings.locator('details')
        assert not demo_details.evaluate('el => el.open')
        expect(demo_settings.locator('summary')).to_have_text('本次设置')
        demo_settings.locator('summary').click()
        assert demo_details.evaluate('el => el.open')
        expanded = card.inner_text()
        assert '3σ（0.6°）' in expanded, expanded
        assert '0.6000000000000001' not in expanded
        assert '演示协议' in expanded
        shot(page, dest, '390-triplet-contrast-demo.png', full_page=True)

        # Switch panel grouped by protocol with short visible labels while
        # preserving complete accessible link names.
        nav = page.locator('nav.training-entry')
        nav.locator('details.training-switch-details > summary').click()
        assert nav.locator('details.training-switch-details').evaluate(
            'el => el.open')
        titles = nav.locator('.training-switch-group > strong').evaluate_all(
            'els => els.map(el => el.textContent)')
        assert titles == [
            '入口', '单图检测', '清晰图像', '中心对比度',
            '侧翼间距（探索性）', '无侧翼对照', '移图实验', '拥挤实验',
        ], titles
        center_group = nav.locator('.training-switch-group').nth(3)
        assert center_group.locator('a').evaluate_all(
            'els => els.map(el => el.textContent)') == [
                '演示 4 题 · 当前', '完整实验', '实验配置']
        expect(nav.get_by_role(
            'link', name='三图 · 固定间距测中心对比度 · 当前', exact=True
        )).to_have_count(1)
        expect(nav.get_by_role(
            'link', name='三图实验 · 固定间距测中心对比度', exact=True
        )).to_have_count(1)
        shot(page, dest, '390-triplet-switch-grouped.png', full_page=True)

        # Contrast full: actual configured stop rule and condition copy.
        page.goto(origin + specs['triplet-contrast-full']['url'])
        expect(page.locator('.training-task-card')).to_be_visible()
        card = page.locator('.training-task-card')
        expect(card).to_contain_text(
            '完整协议 · 每个会话最多 12 次有效作答或达到 2 次反转')
        block = page.locator('#config-summary-block')
        expect(block).to_be_visible()
        assert not block.locator('details').evaluate('el => el.open')
        block.locator('summary').click()
        expanded = block.inner_text()
        assert '3σ（0.6°）' in expanded, expanded
        assert '0.6000000000000001' not in expanded
        edit_link = page.locator('.training-config-edit')
        expect(edit_link).to_have_text('查看或编辑实验配置')
        assert edit_link.bounding_box()['height'] >= 44
        shot(page, dest, '390-triplet-contrast-full.png', full_page=True)

        # Spacing full: exploratory 2–4λ overlap and phase caveat always visible.
        page.goto(origin + specs['triplet-spacing-full']['url'])
        expect(page.locator('.training-task-card')).to_be_visible()
        card = page.locator('.training-task-card')
        expect(card).to_contain_text(
            '完整协议 · 每个会话最多 12 次有效作答或达到 2 次反转')
        text = card.inner_text()
        for needle in ('探索性', '2–4λ', '载波相位', '0.5λ'):
            assert needle in text, (needle, text)
        spacing_block = page.locator('#config-summary-block')
        spacing_block.locator('summary').click()
        spacing_text = spacing_block.inner_text()
        assert '探索性' in spacing_text and '2–4λ' in spacing_text
        shot(page, dest, '390-triplet-spacing-full.png', full_page=True)

        # Spacing demo carries the same always-visible exploratory caveat.
        page.goto(origin + specs['triplet-spacing-demo']['url'])
        expect(page.locator('.training-task-card')).to_be_visible()
        card = page.locator('.training-task-card')
        expect(card).to_contain_text('演示协议 · 最多 4 题')
        text = card.inner_text()
        assert '探索性' in text and '2–4λ' in text and '载波相位' in text
        assert card.locator('.training-demo-config').count() == 1
        assert not errors, errors
    finally:
        context.close()
    # Desktop independent configuration action target height is at least 32px.
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        screen={'width': 1440, 'height': 900},
        device_scale_factor=1,
    )
    page = context.new_page()
    try:
        page.goto(origin + specs['triplet-contrast-full']['url'])
        expect(page.locator('.training-task-card')).to_be_visible()
        edit_link = page.locator('.training-config-edit')
        expect(edit_link).to_be_visible()
        assert edit_link.bounding_box()['height'] >= 32
    finally:
        context.close()


def check_invalid_and_zero_valid(browser, origin, dest):
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        screen={'width': 1440, 'height': 900},
        device_scale_factor=1,
    )
    page = context.new_page()
    spec = modes()['single-a']
    try:
        page.goto(origin + spec['url'])
        page.evaluate('() => localStorage.clear()')
        page.reload()
        calibrate_input(page, 401, 500, 1)
        practice(page, spec)
        start_formal(page, spec)
        wait_presentation(page, spec['kind'])
        page.keyboard.press('Escape')
        page.wait_for_function('!document.fullscreenElement')
        expect(page.locator('#session-phase-status')).to_have_text('已中断')
        expect(page.locator('#session-history ol > li')).to_have_count(1)
        expect(page.locator('#session-history')).to_contain_text('退出全屏')
        expect(page.locator('#export-json')).to_be_enabled()
        expect(page.locator('#session-result')).to_contain_text('有效 0 次，无效 1 次')
        activate(page, '#trial-stop')
        expect(page.locator('#session-phase-status')).to_have_text('已结束')
        expect(page.locator('#session-result')).to_contain_text('有效 0 次，无效 1 次')
        expect(page.locator('#session-result')).to_contain_text('阈值缺失：没有有效作答')
        expect(page.locator('#export-json')).to_be_enabled()
        expect(page.locator('#session-history ol > li')).to_have_count(1)
        shot(page, dest, '1440-zero-valid.png', full_page=True)
        # An open checkpoint from a closed page becomes PageRestart recovery.
        page.evaluate('() => localStorage.clear()')
        page.reload()
        calibrate_input(page, 401, 500, 1)
        practice(page, spec)
        start_formal(page, spec)
        wait_presentation(page, spec['kind'])
        key, _ = stored(page, spec['prefix'])
        raw = page.evaluate('k => localStorage.getItem(k)', key)
        recovered = browser.new_context(
            viewport={'width': 1440, 'height': 900},
            screen={'width': 1440, 'height': 900},
            device_scale_factor=1,
        )
        rpage = recovered.new_page()
        try:
            rpage.goto(origin + '/')
            rpage.evaluate(
                '([k, v]) => localStorage.setItem(k, v)', [key, raw])
            rpage.goto(origin + spec['url'])
            expect(rpage.locator('#session-phase-status')).to_have_text('等待恢复')
            expect(rpage.locator('#session-history ol > li')).to_have_count(1)
            expect(rpage.locator('#session-history')).to_contain_text(
                '页面关闭或刷新')
            expect(rpage.locator('#export-json')).to_be_enabled()
            expect(rpage.locator('#session-result')).to_contain_text(
                '有效 0 次，无效 1 次')
        finally:
            recovered.close()
    finally:
        context.close()


def check_read_failure(browser, origin, dest, key, raw):
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        screen={'width': 1440, 'height': 900},
        device_scale_factor=1,
        accept_downloads=True,
    )
    page = context.new_page()
    spec = modes()['single-a']
    try:
        page.goto(origin + '/')
        broken = '{"trial":'
        page.evaluate(
            '([k, v]) => localStorage.setItem(k, v)', [key, broken])
        page.goto(origin + spec['url'])
        expect(page.locator('#trial-storage-status')).to_contain_text(
            '本地会话记录无法读取或与当前版本不兼容')
        expect(page.locator('#session-history')).to_have_class(
            'session-blocked')
        expect(page.locator('#session-phase-status')).to_have_text('读取失败')
        expect(page.locator('#session-history')).to_contain_text(
            '本地会话记录无法读取或与当前版本不兼容')
        expect(page.locator('#export-original')).to_be_visible()
        assert page.evaluate(
            'k => localStorage.getItem(k)', key) == broken
        target = page.locator('#export-original')
        tab_to(page, target)
        with page.expect_download() as pending:
            page.keyboard.press('Enter')
        artifact = pending.value
        assert artifact.suggested_filename == 'gabor-sight-original-a.json'
        if dest is not None:
            dest.mkdir(parents=True, exist_ok=True)
            artifact.save_as(dest / 'read-failure-original.json')
    finally:
        context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', nargs='?',
                        type=Path,
                        default=Path(__file__).resolve().parents[1])
    parser.add_argument('dest', nargs='?', type=Path, default=None)
    args = parser.parse_args()
    root = args.root.resolve()
    dest = args.dest
    with serve(root) as origin, headless_browser() as browser:
        check_fresh_routes(browser, origin, dest)
        check_gate_390(browser, origin, dest)
        check_dpr2_390(browser, origin, dest)
        check_triplet_task_cards(browser, origin, dest)
        check_720_calibration_and_exit(browser, origin, dest)
        check_invalid_and_zero_valid(browser, origin, dest)
        spec = modes()['single-a']
        # Recreate a current key to test unreadable-record handling.
        context = browser.new_context(
            viewport={'width': 1440, 'height': 900},
            screen={'width': 1440, 'height': 900},
            device_scale_factor=1,
        )
        page = context.new_page()
        try:
            page.goto(origin + spec['url'])
            calibrate_input(page, 401, 500, 1)
            practice(page, spec)
            start_formal(page, spec)
            wait_presentation(page, spec['kind'])
            answer_once(page, spec, True, 1)
            stored_key, _ = stored(page, spec['prefix'])
        finally:
            context.close()
        check_read_failure(browser, origin, dest, stored_key, '')
    print('P6.1 B training, calibration, gate and export focus checks passed')


if __name__ == '__main__':
    main()
