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
        expect(page.locator('#result')).to_contain_text('显示条件不足')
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
        page.keyboard.press('ArrowLeft')
        expect(slider).to_have_value('399')
        page.wait_for_function(
            "() => Math.abs(document.querySelector('#card')"
            ".getBoundingClientRect().width - "
            "Number(document.querySelector('#card-width').value)) < 0.51")
        card = box(page, '#card')
        slider_box = box(page, '#card-width')
        assert_in_viewport(card, 720, 450, '720 adjusted card')
        assert_in_viewport(slider_box, 720, 450, '720 adjusted slider')
        assert abs(card['width'] - 399) < 0.51, card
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
