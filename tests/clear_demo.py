"""Run real Chromium input against an isolated clear-mode or registry build."""

import argparse
import functools
import json
import os
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import version
from pathlib import Path

from browser import headless_browser, headless_playwright
from playwright.sync_api import expect


KEY_PREFIX = 'gabor-sight:clear:linear-demo:v1:'
SINGLE_KEY = 'gabor-sight:single:training:v1:a'
COMBINED_REVISION = 'c1694687b784927f93ce15d4f0751a7bf0060c40'
COMBINED_SUFFIX = ':source:' + COMBINED_REVISION
STAMP = None


def combined_suffix():
    return f':{STAMP["kind"]}:{STAMP["sha256"]}' if STAMP else COMBINED_SUFFIX


def clear_key(slot='a'):
    suffix = f':{STAMP["kind"]}:{STAMP["sha256"]}' if STAMP else ''
    return KEY_PREFIX + slot + suffix


def assert_source(attempt):
    source = attempt['source']
    if STAMP:
        assert source.get('science_revision') is None and source.get('science_package') == STAMP
    else:
        assert source['science_revision'] == COMBINED_REVISION
PROTOCOLS = {
    'single': 'single_target_2ifc',
    'contrast': 'triplet_center_contrast_2ifc',
    'spacing': 'triplet_flanker_spacing_2ifc',
    'control': 'triplet_unflanked_control_2ifc',
    'clear': 'clear_image_2ifc_linear_demo_v1',
}


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def checkpoint(page, slot='a'):
    raw = page.evaluate('key => localStorage.getItem(key)', clear_key(slot))
    return json.loads(raw)['trial'] if raw else None


def tab_to(page, target):
    for _ in range(120):
        if target.evaluate('node => node === document.activeElement'):
            return
        page.keyboard.press('Tab')
    expect(target).to_be_focused()


def activate_target(page, target):
    tab_to(page, target)
    page.keyboard.press('Enter')


def activate(page, selector):
    activate_target(page, page.locator(selector))


def open_mode_link(page, href):
    target = page.locator(f'.training-entry a[href="{href}"]')
    if target.count() == 0:
        target = page.locator(f'.gs-mode-card a[href="{href}"]')
    if target.count() == 0:
        target = page.locator(f'a[href="{href}"]')
    target = target.first
    if not target.is_visible():
        details = page.locator('details').filter(
            has=page.locator(f'a[href="{href}"]'))
        expect(details).to_have_count(1)
        if not details.evaluate('el => el.open'):
            details.locator('> summary').click()
        expect(target).to_be_visible()
    activate_target(page, target)


def stored_trial(page, key):
    raw = page.evaluate('key => localStorage.getItem(key)', key)
    return json.loads(raw)['trial'] if raw else None


def target_choice(mode, target, correct=True):
    if mode == 'clear':
        good = 'ArrowLeft' if target == 'First' else 'ArrowRight'
        if correct:
            return good
        return 'ArrowRight' if good == 'ArrowLeft' else 'ArrowLeft'
    good = '1' if target == 'First' else '2'
    if correct:
        return good
    return '2' if good == '1' else '1'


def profile_processes(profile):
    marker = os.fsencode('--user-data-dir=' + str(profile))
    found = []
    for proc in Path('/proc').iterdir():
        if not proc.name.isdigit():
            continue
        try:
            args = (proc / 'cmdline').read_bytes().split(bytes(1))
        except OSError:
            continue
        if marker in args and not any(arg.startswith(b'--type=') for arg in args):
            found.append(int(proc.name))
    return found


def visible_focus(page, expected_id, margin=0):
    expect(page.locator(f'#{expected_id}')).to_be_focused()
    state = page.evaluate("""margin => {
        const el = document.activeElement;
        const r = el.getBoundingClientRect();
        return {id: el.id, top: r.top, left: r.left, bottom: r.bottom, right: r.right,
                width: innerWidth, height: innerHeight, scrollY: scrollY,
                visible: r.top >= margin && r.left >= margin &&
                         r.bottom + margin <= innerHeight && r.right + margin <= innerWidth};
    }""", margin)
    assert state['id'] == expected_id and state['visible'], state
    return state


def visible_focus_outline(page, selector):
    expect(page.locator(selector)).to_be_focused()
    state = page.evaluate("""selector => {
        const el = document.querySelector(selector);
        const r = el.getBoundingClientRect();
        const s = getComputedStyle(el);
        const edge = (parseFloat(s.outlineWidth) || 0) +
            Math.max(0, parseFloat(s.outlineOffset) || 0);
        return {selector, active: el === document.activeElement,
                top: r.top, left: r.left, bottom: r.bottom, right: r.right,
                edge, width: innerWidth, height: innerHeight,
                visible: r.top - edge >= 0 && r.left - edge >= 0 &&
                         r.bottom + edge <= innerHeight &&
                         r.right + edge <= innerWidth};
    }""", selector)
    assert state['active'] and state['visible'], state
    return state


def confirm(page, dpr, distance, card=401):
    expect(page.locator('#card-width')).to_be_focused()
    page.wait_for_function('document.hasFocus() && !!document.fullscreenElement')
    slider = page.locator('#card-width')
    current = int(slider.input_value())
    for _ in range(abs(card - current)):
        page.keyboard.press('ArrowRight' if card > current else 'ArrowLeft')
    page.keyboard.press('Tab')
    expect(page.locator('#distance')).to_be_focused()
    page.keyboard.type(str(distance))
    page.keyboard.press('Tab')
    expect(page.locator('#confirm')).to_be_focused()
    page.keyboard.press('Enter')
    expect(page.locator('#result')).to_contain_text(f'{card*dpr} 缓冲像素，视距 {distance} mm')
    assert page.locator('#card').evaluate('card => card.getBoundingClientRect().width') == card


def calibrate(page, dpr, distance):
    activate(page, '#enter')
    confirm(page, dpr, distance)


def phase(page, name):
    page.wait_for_function("name => document.querySelector('#surface').dataset.trialPhase === name",
                           arg=name, timeout=3000)


def shot(page, dest, label):
    page.screenshot(path=dest / f'{label}.png', scale='device')


def record_frames(page):
    # Save copies of the actual presentation at its software phase boundaries.
    # Decode these after the attempts so document screenshots never delay a frame.
    page.evaluate('''() => {
        const canvas = document.querySelector('#surface');
        const source = canvas.getContext('2d');
        window.clearCaptures = {};
        window.clearSamples = {};
        const observer = new MutationObserver(() => {
            const phase = canvas.dataset.trialPhase;
            if (!['first', 'gap', 'second'].includes(phase) || clearCaptures[phase]) return;
            const {left, top} = canvas.singleFrame;
            const copy = document.createElement('canvas');
            copy.width = copy.height = 512;
            copy.getContext('2d').putImageData(source.getImageData(left, top, 512, 512), 0, 0);
            clearCaptures[phase] = copy;
            const x = canvas.width / 2, y = canvas.height / 2;
            const pixels = source.getImageData(x - 70, y, 141, 1).data;
            clearSamples[phase] = {
                center: pixels[70 * 4], slice: Array.from(pixels.filter((_, i) => i % 4 === 0)),
                background: source.getImageData(0, 0, 1, 1).data[0],
                canvas: [canvas.width, canvas.height], window: [left, top, 512, 512],
            };
            if (phase === 'second') observer.disconnect();
        });
        observer.observe(canvas, {attributes: true, attributeFilter: ['data-trial-phase']});
    }''')


def save_frame_copies(page, dest, slot):
    import base64

    for label, png in page.evaluate('''() => Object.fromEntries(Object.entries(clearCaptures)
        .map(([label, canvas]) => [label, canvas.toDataURL().split(',')[1]]))''').items():
        (dest / f'{slot}-canvas-{label}.png').write_bytes(base64.b64decode(png))
    return page.evaluate('clearSamples')


def choice(page, how, dest=None):
    expect(page.locator('.clear-answer')).to_contain_text('哪段对比度更高？', timeout=3500)
    if dest:
        shot(page, dest, '03-answer')
    if how.startswith('Arrow'):
        page.keyboard.press(how)
    else:
        page.mouse.click(50, 50, button=how)
    page.keyboard.press('ArrowRight')
    expect(page.locator('.clear-answer')).to_have_count(0)


def practice(page, slot):
    expect(page.locator('#trial-start')).to_have_count(0)
    activate(page, '#trial-practice')
    phase(page, 'first')
    page.keyboard.press('ArrowRight')
    page.mouse.click(50, 50, button='right')
    phase(page, 'second')
    choice(page, 'ArrowLeft' if slot == 'a' else 'ArrowRight')
    expect(page.locator('#trial-status')).to_contain_text('练习完成')
    expect(page.locator('#trial-start')).to_be_focused()
    assert checkpoint(page, slot) is None


def download(page, dest, slot):
    for extension in ('json', 'csv'):
        button = page.get_by_role('button', name=f'导出 {extension.upper()}')
        tab_to(page, button)
        assert button.evaluate('button => button.matches(":focus-visible")')
        shot(page, dest, f'{slot}-focus-{extension}')
        with page.expect_download() as pending:
            page.keyboard.press('Enter')
        item = pending.value
        assert item.suggested_filename == f'gabor-sight-clear-demo-session-{slot}.{extension}'
        item.save_as(dest / f'{slot}.{extension}')


def exit_calibration(page):
    page.keyboard.press('Escape')
    page.wait_for_function('!document.fullscreenElement')


def visited_clear(page, dest, dpr):
    open_mode_link(page, '?mode=clear&session=a')
    expect(page.locator('#trial-session')).to_contain_text('清晰图像演示 · 会话 a')
    assert checkpoint(page) is None
    expect(page.locator('#trial-practice')).to_have_count(0)
    shot(page, dest, '00-entry')
    calibrate(page, dpr, 500)
    shot(page, dest, '01-calibration')
    practice(page, 'a')
    shot(page, dest, '02-practice')
    record_frames(page)
    page.keyboard.press('Enter')
    choice(page, 'left', dest)
    expect(page.locator('#trial-status')).to_contain_text('作答正确')
    frames = {'a': save_frame_copies(page, dest, 'a')}
    assert checkpoint(page)['accepted_responses'] == 1

    page.keyboard.press('Enter')
    phase(page, 'first')
    open_checkpoint = page.evaluate('key => localStorage.getItem(key)', clear_key('a'))
    # Moving focus to a real same-document iframe triggers Chromium's blur.
    with page.expect_event('console', predicate=lambda msg: msg.text == 'clear-blur:true'):
        page.evaluate('''() => {
            const iframe = document.createElement('iframe');
            iframe.id = 'test-focus';
            Object.assign(iframe.style, {position: 'fixed', inset: '0', zIndex: '99', width: '100px', height: '100px'});
            window.addEventListener('blur', e => console.log('clear-blur:' + e.isTrusted), {once:true});
            document.querySelector('.calibration').append(iframe);
        }''')
        page.mouse.click(30, 30)
    expect(page.locator('#trial-status')).to_contain_text('窗口失焦')
    assert checkpoint(page)['attempts'][-1]['outcome'] == ['Invalid', 'FocusLost']
    page.evaluate('document.querySelector("#test-focus").remove()')
    page.mouse.click(100, 100)
    shot(page, dest, '04-focus-lost')

    page.reload()
    expect(page.locator('#trial-session')).to_contain_text('会话 a')
    assert checkpoint(page)['accepted_responses'] == 1
    calibrate(page, dpr, 550)
    expect(page.locator('#trial-start')).to_have_text('重试同一计划')
    shot(page, dest, '05-recovery')
    activate(page, '#trial-start')
    choice(page, 'ArrowLeft')
    expect(page.locator('#trial-status')).to_contain_text('第 2 题')
    page.keyboard.press('Enter')
    assert checkpoint(page)['plan']['target'] == 'Second'
    choice(page, 'right')
    expect(page.locator('#trial-status')).to_contain_text('相对增量 Δ降低')
    page.keyboard.press('Enter')
    choice(page, 'ArrowLeft')
    expect(page.locator('#trial-result')).to_contain_text('有效 4 次，无效 1 次')
    expect(page.locator('#trial-status')).to_contain_text('作答错误')
    assert checkpoint(page)['staircase']['contrast'] == .6
    visible_focus(page, 'trial-history', 6)
    shot(page, dest, '06-result')
    page.keyboard.press('Enter')
    page.wait_for_function('!document.fullscreenElement')
    assert checkpoint(page)['accepted_responses'] == 4
    details = page.locator('#session-history summary').nth(1)
    tab_to(page, details)
    page.keyboard.press('Enter')
    expect(page.locator('#session-history details[open]')).to_contain_text('时段 01 对比度')
    shot(page, dest, '07-history')
    download(page, dest, 'a')

    activate(page, '#trial-session + .tools a[href*="session=b"]')
    expect(page.locator('#trial-session')).to_contain_text('会话 b')
    assert checkpoint(page, 'b') is None
    calibrate(page, dpr, 500)
    practice(page, 'b')
    record_frames(page)
    page.keyboard.press('Enter')
    expect(page.locator('.clear-answer')).to_be_visible()
    frames['b'] = save_frame_copies(page, dest, 'b')
    # Do not answer. A timeout leaves the first plan uncommitted.
    expect(page.locator('#trial-status')).to_contain_text('应答窗口已过', timeout=3500)
    activate(page, '#trial-stop')
    expect(page.locator('#trial-result')).to_contain_text('有效 0 次，无效 1 次')
    expect(page.locator('#trial-result')).to_contain_text('没有有效作答')
    visible_focus(page, 'trial-history', 6)
    exit_calibration(page)
    download(page, dest, 'b')
    assert checkpoint(page)['accepted_responses'] == 4
    assert page.evaluate('key => localStorage.getItem(key)', SINGLE_KEY) is None
    assert set(frames['a']) == set(frames['b']) == {'first', 'gap', 'second'}
    # Frequency differs by slot, so verify contrast order within each pair.
    assert 188 < frames['b']['first']['center'] < frames['b']['second']['center']
    assert 188 < frames['a']['second']['center'] < frames['a']['first']['center']
    assert set(frames['a']['gap']['slice']) == {188}
    assert set(frames['b']['gap']['slice']) == {188}
    # Recover the exact open boundary captured above. This represents an exit
    # before the page's blur handler saved a terminal state.
    page.evaluate('([key, value]) => localStorage.setItem(key, value)', [clear_key('a'), open_checkpoint])
    activate(page, '#trial-session + .tools a[href*="session=a"]')
    expect(page.locator('#session-history')).to_contain_text('页面关闭或刷新')
    calibrate(page, dpr, 575)
    activate(page, '#trial-start')
    phase(page, 'first')
    recovered = checkpoint(page)
    assert recovered['accepted_responses'] == 1
    assert recovered['active']['id'] == 3
    assert recovered['active']['plan_id'] == 2
    assert recovered['attempts'][-1]['outcome'] == ['Invalid', 'PageRestart']
    exit_calibration(page)
    return frames


def combined_key(mode, slot='a'):
    suffix = combined_suffix()
    if mode == 'single':
        return 'gabor-sight:single:training:v1:' + slot + suffix
    if mode == 'clear':
        return clear_key(slot)
    return f'gabor-sight:{PROTOCOLS[mode]}:v1:{slot}{suffix}'


def combined_flow(session, dest, dpr, historical_single, historical_triplet):
    page = session['page']
    origin = session['origin']

    def all_records():
        return page.evaluate('() => Object.fromEntries(Object.entries(localStorage))')

    def live_records(records=None):
        records = all_records() if records is None else records
        return {k: v for k, v in records.items()
                if not k.startswith('gabor-sight:history:')}

    def download_to(name, label):
        button = page.get_by_role('button', name=label, exact=True)
        tab_to(page, button)
        assert button.evaluate("""button => {
            const r = button.getBoundingClientRect();
            return button.matches(':focus-visible') && r.top >= 6 && r.left >= 0 &&
                   r.bottom + 6 <= innerHeight && r.right <= innerWidth;
        }"""), label
        with page.expect_download() as pending:
            page.keyboard.press('Enter')
        pending.value.save_as(dest / name)
        return pending.value.suggested_filename

    def navigate(mode, slot='a'):
        def href_for(target_slot):
            if mode in ('single', 'clear'):
                return f'?mode={mode}&session={target_slot}'
            return f'?mode=triplet&protocol={mode}&session={target_slot}'

        href = href_for('a')
        if page.locator(f'a[href="{href}"]').count() == 0:
            href = href_for('b')
        open_mode_link(page, href)
        page.wait_for_function('href => location.search === href', arg=href)
        expect(page.locator('#trial-session')).to_contain_text('会话')
        landed = 'a' if '会话 a' in page.locator('#trial-session').inner_text() else 'b'
        if landed != slot:
            activate_target(page, page.get_by_role('link', name=f'会话 {slot}', exact=True))
        expect(page.locator('#trial-session')).to_contain_text(f'会话 {slot}')
        assert not page.evaluate('!!document.fullscreenElement')

    def select(mode, how):
        if mode == 'clear':
            choice(page, how)
        else:
            expect(page.locator('#trial-status')).to_contain_text('按 1 选择', timeout=4000)
            page.keyboard.press(how)
            page.keyboard.press('2' if how == '1' else '1')

    if historical_single:
        original_bytes = (historical_single / dest.name / 'a-open-checkpoint.json').read_bytes()
        original = original_bytes.decode('utf-8')
        page.evaluate('([key, value]) => localStorage.setItem(key, value)', [SINGLE_KEY, original])
        navigate('single')
        tab_to(page, page.get_by_role('link', name='查看旧会话', exact=True))
        page.keyboard.press('Enter')
        expect(page.locator('#legacy-notice')).to_contain_text('续跑需使用原构建')
        assert page.locator('#enter, #trial-start').count() == 0
        download_to('old-single-checkpoint.json', '下载原始检查点')
        assert (dest / 'old-single-checkpoint.json').read_bytes() == original_bytes
        assert page.evaluate('key => localStorage.getItem(key)', SINGLE_KEY) == original
        download_to('old-single.json', '导出 JSON')
        download_to('old-single.csv', '导出 CSV')
        assert page.evaluate('key => localStorage.getItem(key)', SINGLE_KEY) == original
        archived = json.loads((dest / 'old-single.json').read_text())['checkpoint']['trial']
        assert archived['attempts'][-1]['outcome'] == ['Invalid', 'PageRestart']
        assert archived['attempts'][-1]['source']['science_revision'] == '1c5ae7764b2d479d2c2916fbb76e544935b936f0'
        shot(page, dest, 'old-single-read-only')
        tab_to(page, page.get_by_role('link', name='返回当前构建的会话', exact=True))
        page.keyboard.press('Enter')
        expect(page.locator('#trial-session')).to_contain_text('单图训练')

    if historical_triplet:
        for mode in ('contrast', 'spacing', 'control'):
            path = historical_triplet / dest.name / f'{mode}-a.json'
            old = json.loads(path.read_text())
            raw_path = path.with_name(f'{mode}-a-checkpoint.json')
            if raw_path.exists():
                original_bytes = raw_path.read_bytes()
                original = original_bytes.decode('utf-8')
            else:
                original = json.dumps(old['checkpoint'], separators=(',', ':'))
                original_bytes = original.encode('utf-8')
            key = f'gabor-sight:{PROTOCOLS[mode]}:v1:a'
            page.evaluate('([key, value]) => localStorage.setItem(key, value)', [key, original])
            navigate(mode)
            tab_to(page, page.get_by_role('link', name='查看旧会话', exact=True))
            page.keyboard.press('Enter')
            expect(page.locator('#legacy-notice')).to_contain_text('续跑需使用原构建')
            assert download_to(f'old-{mode}-checkpoint.json', '下载原始检查点').endswith('-checkpoint.json')
            assert (dest / f'old-{mode}-checkpoint.json').read_bytes() == original_bytes
            assert page.evaluate('key => localStorage.getItem(key)', key) == original
            download_to(f'old-{mode}.json', '导出 JSON')
            download_to(f'old-{mode}.csv', '导出 CSV')
            assert page.evaluate('key => localStorage.getItem(key)', key) == original
            exported = json.loads((dest / f'old-{mode}.json').read_text())
            contrast_keys = ('contrast_sensitivity', 'contrast_sensitivity_unit',
                             'contrast_sensitivity_source', 'contrast_sensitivity_reason')
            result = dict(exported['result'])
            for key in contrast_keys:
                result.pop(key, None)
            assert result == old['result']
            if 'contrast_sensitivity_reason' in exported['result']:
                expected_reason = ('threshold_missing' if mode == 'control'
                                   else 'not_applicable_protocol')
                assert exported['result']['contrast_sensitivity'] is None
                assert exported['result']['contrast_sensitivity_reason'] == expected_reason
            assert exported['checkpoint']['trial']['attempts'] == old['checkpoint']['trial']['attempts']
            tab_to(page, page.get_by_role('link', name='返回当前构建的会话', exact=True))
            page.keyboard.press('Enter')
            expect(page.locator('#trial-session')).to_contain_text('6 cpd')

    def practice_slot(mode, slot):
        key = combined_key(mode, slot)
        before = all_records()
        expect(page.locator('#trial-start')).to_have_count(0)
        activate(page, '#trial-practice')
        select(mode, 'ArrowLeft' if mode == 'clear' else '1')
        expect(page.locator('#trial-status')).to_contain_text('练习完成')
        expect(page.locator('#trial-start')).to_be_focused()
        assert all_records() == before and page.evaluate('key => localStorage.getItem(key)', key) is None

    def answer_formal(mode, slot, how):
        select(mode, how)
        expect(page.locator('#trial-status')).to_contain_text('第 ')
        raw = page.evaluate('key => localStorage.getItem(key)', combined_key(mode, slot))
        assert raw is not None
        before = all_records()
        for key in ('1', '2', 'ArrowLeft', 'ArrowRight'):
            page.keyboard.press(key)
        assert all_records() == before
        return json.loads(raw)['trial']

    def fresh_start(mode, slot):
        key = combined_key(mode, slot)
        before = all_records()
        navigate(mode, slot)
        assert all_records() == before and page.evaluate('key => localStorage.getItem(key)', key) is None
        activate(page, '#enter')
        expect(page.locator('#trial-practice')).to_have_count(0)
        confirm(page, dpr, 500)
        expect(page.locator('#trial-practice')).to_be_enabled()
        practice_slot(mode, slot)
        activate(page, '#trial-start')
        phase(page, 'first')
        raw = page.evaluate('key => localStorage.getItem(key)', key)
        trial = json.loads(raw)['trial']
        assert trial['active'] is not None
        return raw, trial

    def verify_retry_begin(mode, slot, opening, reason, distance):
        raw = page.evaluate('key => localStorage.getItem(key)', combined_key(mode, slot))
        trial = json.loads(raw)['trial']
        assert len(trial['attempts']) == 1
        invalid = trial['attempts'][0]
        assert invalid['outcome'] == ['Invalid', reason], invalid.get('outcome')
        assert invalid['id'] == 1 and invalid['calibration_epoch'] == 1
        assert trial['plan'] == opening['plan']
        assert trial['staircase'] == opening['staircase']
        assert trial['accepted_responses'] == 0
        active = trial['active']
        assert active['id'] == 2 and active['plan_id'] == 1
        assert active['calibration_epoch'] == 2
        assert active['calibration']['distance_mm'] == distance
        assert active['plan_snapshot'] == opening['plan']
        assert active['staircase_before'] == opening['staircase']
        assert_source(active)
        return trial

    def stop_and_export(mode, slot, valid, invalid, threshold_text, reasons, file_stem):
        expect(page.locator('#trial-stop')).to_be_visible()
        activate(page, '#trial-stop')
        result_text = f'有效 {valid} 次，无效 {invalid} 次'
        expect(page.locator('#trial-result')).to_contain_text(result_text)
        expect(page.locator('#trial-result')).to_contain_text('用户结束。')
        expect(page.locator('#trial-result')).to_contain_text(threshold_text)
        focus = visible_focus(page, 'trial-history', 6)
        after_stop = all_records()
        for key in ('1', '2', 'ArrowLeft', 'ArrowRight'):
            page.keyboard.press(key)
        assert all_records() == after_stop
        shot(page, dest, f'{mode}-{slot}-stopped')
        activate(page, '#trial-history')
        page.wait_for_function('!document.fullscreenElement')
        visible_focus_outline(page, '#session-result')
        expect(page.locator('#session-result')).to_contain_text(result_text)
        expect(page.locator('#session-result')).to_contain_text('用户结束。')
        expect(page.locator('#session-result')).to_contain_text(threshold_text)
        before = all_records()
        for key in ('1', '2'):
            page.keyboard.press(key)
        assert all_records() == before
        summary = page.locator('#session-history summary').first
        tab_to(page, summary)
        visible_focus_outline(page, '#session-history ol > li:first-child summary')
        page.keyboard.press('Enter')
        expect(page.locator('details[open]')).to_contain_text('视距 500 mm')
        history_text = page.locator('#session-history').inner_text()
        for reason in reasons:
            assert reason in history_text, (mode, slot, reason)
        shot(page, dest, f'{mode}-{slot}-history' if slot == 'b' else f'{mode}-history')
        label = '' if mode == 'single' else 'clear-demo-' if mode == 'clear' else PROTOCOLS[mode] + '-'
        for ext in ('json', 'csv'):
            assert download_to(f'{file_stem}.{ext}', f'导出 {ext.upper()}') == \
                f'gabor-sight-{label}session-{slot}.{ext}'
        assert all_records() == before
        return focus

    interrupted = {}
    openings = {}
    for mode in PROTOCOLS:
        key = combined_key(mode)
        before = all_records()
        raw, opening = fresh_start(mode, 'a')
        openings[mode] = opening
        open_attempt = opening['active']
        exit_calibration(page)
        after = all_records()
        assert {k: v for k, v in live_records(after).items() if k != key} == \
            live_records(before)
        interrupted[mode] = json.loads(after[key])['trial']['attempts'][0]
        assert interrupted[mode]['id'] == 1
        assert interrupted[mode]['calibration_epoch'] == 1
        assert interrupted[mode]['outcome'] == ['Invalid', 'FullscreenExit']
        assert interrupted[mode]['plan_snapshot'] == open_attempt['plan_snapshot']
        assert interrupted[mode]['staircase_before'] == open_attempt['staircase_before']
        assert interrupted[mode]['calibration'] == open_attempt['calibration']
        assert_source(interrupted[mode])
        assert 'staircase_after' not in interrupted[mode]
        assert json.loads(after[key])['trial']['plan'] == opening['plan']
        assert json.loads(after[key])['trial']['staircase'] == opening['staircase']

    for mode in reversed(PROTOCOLS):
        key = combined_key(mode)
        before = all_records()
        navigate(mode)
        expect(page.locator('#session-result')).to_contain_text('有效 0 次，无效 1 次')
        assert all_records() == before
        activate(page, '#enter')
        expect(page.locator('#trial-start')).to_be_disabled()
        confirm(page, dpr, 550)
        expect(page.locator('#trial-start')).to_have_text('重试同一计划')
        expect(page.locator('#trial-practice')).to_have_count(0)
        expect(page.locator('#trial-start')).to_be_enabled()
        shot(page, dest, f'{mode}-retry')
        activate(page, '#trial-start')
        phase(page, 'first')
        verify_retry_begin(mode, 'a', openings[mode], 'FullscreenExit', 550)
        answer_formal(mode, 'a', target_choice(mode, interrupted[mode]['target'], True))
        expect(page.locator('#trial-status')).to_contain_text('第 2 次尝试')
        stop_and_export(
            mode, 'a', 1, 1,
            '阈值缺失：会话尚未由阶梯规则停止。' if mode == 'single'
            else '阈值缺失：该协议尚未启用估计器。',
            ['无效 · 退出全屏', '有效 · 作答时段'], mode)
        after = all_records()
        assert {k: v for k, v in live_records(after).items() if k != key} == \
            {k: v for k, v in live_records(before).items() if k != key}
        trial = json.loads(after[key])['trial']
        assert trial['attempts'][0] == interrupted[mode]
        assert trial['attempts'][1]['plan_snapshot'] == interrupted[mode]['plan_snapshot']
        assert trial['attempts'][1]['staircase_before'] == interrupted[mode]['staircase_before']
        assert trial['attempts'][1]['id'] == 2
        assert trial['attempts'][1]['calibration_epoch'] == 2
        assert trial['attempts'][1]['calibration']['distance_mm'] == 550
        assert trial['accepted_responses'] == 1

    # Session b carries the remaining failure and recovery paths on the same
    # origin. Each mode keeps its own slot; slot a records stay byte-identical.
    key = combined_key('single', 'b')
    raw, opening = fresh_start('single', 'b')
    opening_active = opening['active']
    with page.expect_event('console', predicate=lambda msg: msg.text.startswith('combined-blur:')):
        page.evaluate('''() => {
            const iframe = document.createElement('iframe');
            iframe.id = 'test-focus';
            Object.assign(iframe.style, {position: 'fixed', inset: '0', zIndex: '99', width: '100px', height: '100px'});
            window.addEventListener('blur', e => console.log('combined-blur:' + e.isTrusted), {once: true});
            document.querySelector('.calibration').append(iframe);
        }''')
        page.mouse.click(30, 30)
    expect(page.locator('#trial-status')).to_contain_text('窗口失焦')
    lost = stored_trial(page, key)
    invalid = lost['attempts'][-1]
    assert invalid['outcome'] == ['Invalid', 'FocusLost']
    assert invalid['id'] == 1 and invalid['calibration_epoch'] == 1
    assert invalid['plan_snapshot'] == opening['plan']
    assert invalid['staircase_before'] == opening['staircase']
    assert invalid['calibration'] == opening_active['calibration']
    assert lost['plan'] == opening['plan'] and lost['staircase'] == opening['staircase']
    assert lost.get('active') is None and lost['next_attempt_id'] == 1
    assert page.locator('#distance').input_value() == ''
    expect(page.locator('#trial-practice')).to_have_count(0)
    page.evaluate('document.querySelector("#test-focus").remove()')
    page.mouse.click(100, 100)
    page.wait_for_function('document.hasFocus()')
    shot(page, dest, 'single-b-focus-lost')
    tab_to(page, page.locator('#card-width'))
    expect(page.locator('#trial-start')).to_be_disabled()
    confirm(page, dpr, 575)
    expect(page.locator('#trial-start')).to_have_text('重试同一计划')
    shot(page, dest, 'single-b-focuslost-retry')
    activate(page, '#trial-start')
    phase(page, 'first')
    verify_retry_begin('single', 'b', opening, 'FocusLost', 575)
    expect(page.locator('#trial-status')).to_contain_text('按 1 选择', timeout=4000)
    pending_raw = page.evaluate('key => localStorage.getItem(key)', key)
    target = opening['plan']['target']
    wrong = target_choice('single', target, False)
    selected = 'First' if wrong == '1' else 'Second'
    page.evaluate('''key => {
        const write = Storage.prototype.setItem;
        window.__combinedOrigSetItem = write;
        window.combinedWriteProbe = {blocked: true, refused: [], saved: []};
        Storage.prototype.setItem = function(k, v) {
            if (k !== key) return write.call(this, k, v);
            if (window.combinedWriteProbe.blocked) {
                window.combinedWriteProbe.refused.push(v);
                throw new DOMException('synthetic write failure', 'QuotaExceededError');
            }
            write.call(this, k, v);
            window.combinedWriteProbe.saved.push(v);
        };
    }''', key)
    page.keyboard.press(wrong)
    page.keyboard.press('2' if wrong == '1' else '1')
    expect(page.locator('#trial-save')).to_be_visible()
    expect(page.locator('#trial-storage-status')).to_contain_text('未能保存')
    expect(page.locator('#trial-status')).to_have_text('')
    expect(page.locator('body')).to_be_focused()
    probe = lambda: page.evaluate('window.combinedWriteProbe')
    refused = probe()['refused']
    assert len(refused) == 1 and not probe()['saved']
    assert page.evaluate('key => localStorage.getItem(key)', key) == pending_raw
    for extra in ('1', '2', 'Enter'):
        page.keyboard.press(extra)
    assert len(probe()['refused']) == 1 and not probe()['saved']
    assert page.evaluate('key => localStorage.getItem(key)', key) == pending_raw
    shot(page, dest, 'single-b-save-failed')
    page.evaluate('window.combinedWriteProbe.blocked = false')
    tab_to(page, page.locator('#trial-save'))
    expect(page.locator('#trial-save')).to_be_focused()
    outline = page.locator('#trial-save').evaluate(
        "node => node.matches(':focus-visible') ? parseFloat(getComputedStyle(node).outlineWidth) : 0")
    assert outline > 0
    shot(page, dest, 'single-b-save-focused')
    page.keyboard.press('Enter')
    expect(page.locator('#trial-status')).to_contain_text('第 2 次尝试')
    expect(page.locator('#trial-start')).to_be_focused()
    assert probe()['saved'] == refused
    restored = json.loads(page.evaluate('key => localStorage.getItem(key)', key))['trial']
    assert restored == json.loads(refused[0])['trial']
    assert restored['accepted_responses'] == 1 and len(restored['attempts']) == 2
    valid = restored['attempts'][1]
    assert valid['id'] == 2 and valid['calibration_epoch'] == 2
    assert valid['calibration']['distance_mm'] == 575
    assert valid['plan_snapshot'] == opening['plan']
    assert valid['staircase_before'] == opening['staircase']
    assert valid['outcome'] == ['Valid', selected] and valid['selected'] == selected
    before_retry = all_records()
    for extra in ('1', '2'):
        page.keyboard.press(extra)
    assert all_records() == before_retry
    page.evaluate('''() => {
        Storage.prototype.setItem = window.__combinedOrigSetItem;
        delete window.__combinedOrigSetItem;
    }''')
    stop_and_export(
        'single', 'b', 1, 1,
        '阈值缺失：会话尚未由阶梯规则停止。',
        ['无效 · 窗口失焦', '有效 · 作答时段'], 'single-b')
    final = stored_trial(page, key)
    assert final['attempts'][0]['outcome'] == ['Invalid', 'FocusLost']
    assert final['attempts'][1] == valid
    assert final['accepted_responses'] == 1 and len(final['attempts']) == 2

    key = combined_key('contrast', 'b')
    raw, opening = fresh_start('contrast', 'b')
    expect(page.locator('#trial-status')).to_contain_text('按 1 选择', timeout=4000)
    expect(page.locator('#trial-status')).to_contain_text('应答窗口已过', timeout=3500)
    timed = stored_trial(page, key)
    invalid = timed['attempts'][-1]
    assert invalid['outcome'] == ['Invalid', 'ResponseTimeout']
    assert invalid['id'] == 1 and invalid['calibration_epoch'] == 1
    assert invalid['plan_snapshot'] == opening['plan']
    assert invalid['staircase_before'] == opening['staircase']
    assert timed['plan'] == opening['plan'] and timed['staircase'] == opening['staircase']
    assert timed.get('active') is None and timed['next_attempt_id'] == 1
    assert page.locator('#distance').input_value() == ''
    expect(page.locator('#trial-start')).to_be_disabled()
    shot(page, dest, 'contrast-b-timeout')
    confirm(page, dpr, 575)
    expect(page.locator('#trial-start')).to_have_text('重试同一计划')
    shot(page, dest, 'contrast-b-retry')
    activate(page, '#trial-start')
    phase(page, 'first')
    verify_retry_begin('contrast', 'b', opening, 'ResponseTimeout', 575)
    answer_formal('contrast', 'b', target_choice('contrast', opening['plan']['target'], False))
    expect(page.locator('#trial-status')).to_contain_text('第 2 次尝试')
    stop_and_export(
        'contrast', 'b', 1, 1,
        '阈值缺失：该协议尚未启用估计器。',
        ['无效 · 应答超时', '有效 · 作答时段'], 'contrast-b')
    final = stored_trial(page, key)
    assert final['attempts'][0]['outcome'] == ['Invalid', 'ResponseTimeout']
    assert final['attempts'][1]['id'] == 2 and final['attempts'][1]['calibration_epoch'] == 2
    assert final['attempts'][1]['calibration']['distance_mm'] == 575
    assert final['attempts'][1]['plan_snapshot'] == opening['plan']
    assert final['attempts'][1]['staircase_before'] == opening['staircase']
    assert final['accepted_responses'] == 1

    key = combined_key('spacing', 'b')
    raw, opening = fresh_start('spacing', 'b')
    page.reload()
    expect(page.locator('#trial-session')).to_contain_text('会话 b')
    reloaded = stored_trial(page, key)
    assert len(reloaded['attempts']) == 1
    invalid = reloaded['attempts'][0]
    assert invalid['outcome'] == ['Invalid', 'FocusLost']
    assert invalid['id'] == 1 and invalid['calibration_epoch'] == 1
    assert invalid['plan_snapshot'] == opening['plan']
    assert invalid['staircase_before'] == opening['staircase']
    assert reloaded['plan'] == opening['plan'] and reloaded['staircase'] == opening['staircase']
    assert reloaded.get('active') is None and reloaded['next_attempt_id'] == 1
    assert not page.evaluate('!!document.fullscreenElement')
    shot(page, dest, 'spacing-b-reloaded')
    activate(page, '#enter')
    expect(page.locator('#trial-start')).to_be_disabled()
    confirm(page, dpr, 575)
    expect(page.locator('#trial-start')).to_have_text('重试同一计划')
    shot(page, dest, 'spacing-b-retry')
    activate(page, '#trial-start')
    phase(page, 'first')
    verify_retry_begin('spacing', 'b', opening, 'FocusLost', 575)
    answer_formal('spacing', 'b', target_choice('spacing', opening['plan']['target'], False))
    expect(page.locator('#trial-status')).to_contain_text('第 2 次尝试')
    stop_and_export(
        'spacing', 'b', 1, 1,
        '阈值缺失：该协议尚未启用估计器。',
        ['无效 · 窗口失焦', '有效 · 作答时段'], 'spacing-b')
    final = stored_trial(page, key)
    assert final['attempts'][0]['outcome'] == ['Invalid', 'FocusLost']
    assert final['attempts'][1]['id'] == 2 and final['attempts'][1]['calibration_epoch'] == 2
    assert final['attempts'][1]['calibration']['distance_mm'] == 575
    assert final['attempts'][1]['plan_snapshot'] == opening['plan']
    assert final['attempts'][1]['staircase_before'] == opening['staircase']
    assert final['accepted_responses'] == 1

    key = combined_key('control', 'b')
    raw, opening = fresh_start('control', 'b')
    old_pid = session['pid']
    old_records = all_records()
    assert old_pid in profile_processes(session['profile'])
    page = session['relaunch']()
    assert session['pid'] != old_pid
    assert old_pid not in profile_processes(session['profile'])
    assert session['pid'] in profile_processes(session['profile'])
    page.goto(origin + '/')
    assert all_records() == old_records
    assert page.evaluate('key => localStorage.getItem(key)', key) == raw
    navigate('control', 'b')
    assert all_records() == old_records
    assert page.evaluate('key => localStorage.getItem(key)', key) == raw
    expect(page.locator('#session-history')).to_contain_text('页面关闭或刷新')
    shot(page, dest, 'control-b-process-restart')
    activate(page, '#enter')
    expect(page.locator('#trial-start')).to_be_disabled()
    confirm(page, dpr, 575)
    expect(page.locator('#trial-start')).to_have_text('重试同一计划')
    shot(page, dest, 'control-b-retry')
    activate(page, '#trial-start')
    phase(page, 'first')
    verify_retry_begin('control', 'b', opening, 'PageRestart', 575)
    assert {k: v for k, v in live_records().items() if k != key} == \
        {k: v for k, v in live_records(old_records).items() if k != key}
    answer_formal('control', 'b', target_choice('control', opening['plan']['target'], False))
    expect(page.locator('#trial-status')).to_contain_text('第 2 次尝试')
    stop_and_export(
        'control', 'b', 1, 1,
        '阈值缺失：该协议尚未启用估计器。',
        ['无效 · 页面关闭或刷新', '有效 · 作答时段'], 'control-b')
    final = stored_trial(page, key)
    assert final['attempts'][0]['outcome'] == ['Invalid', 'PageRestart']
    assert final['attempts'][1]['id'] == 2 and final['attempts'][1]['calibration_epoch'] == 2
    assert final['attempts'][1]['calibration']['distance_mm'] == 575
    assert final['attempts'][1]['plan_snapshot'] == opening['plan']
    assert final['attempts'][1]['staircase_before'] == opening['staircase']
    assert final['accepted_responses'] == 1

    key = combined_key('clear', 'b')
    raw, opening = fresh_start('clear', 'b')
    expect(page.locator('#trial-status')).to_contain_text('哪段对比度更高？', timeout=4000)
    expect(page.locator('#trial-status')).to_contain_text('应答窗口已过', timeout=3500)
    timed = stored_trial(page, key)
    invalid = timed['attempts'][-1]
    assert invalid['outcome'] == ['Invalid', 'ResponseTimeout']
    assert invalid['id'] == 1 and invalid['calibration_epoch'] == 1
    assert invalid['plan_snapshot'] == opening['plan']
    assert invalid['staircase_before'] == opening['staircase']
    assert timed['plan'] == opening['plan'] and timed['staircase'] == opening['staircase']
    assert timed['accepted_responses'] == 0 and timed['next_attempt_id'] == 1
    assert timed.get('active') is None
    expect(page.locator('#trial-start')).to_be_disabled()
    shot(page, dest, 'clear-b-timeout')
    stop_and_export(
        'clear', 'b', 0, 1,
        '阈值缺失：没有有效作答。',
        ['无效 · 应答超时'], 'clear-b')
    final = stored_trial(page, key)
    assert final['attempts'][0]['outcome'] == ['Invalid', 'ResponseTimeout']
    assert final['accepted_responses'] == 0 and len(final['attempts']) == 1
    assert final['staircase'] == opening['staircase']
    assert final['stopped'] is True

    # Returning to every stopped session by keyboard/link navigation must not
    # write, score again, or trigger a control by accident.
    counts = {'single': (1, 1), 'contrast': (1, 1), 'spacing': (1, 1),
              'control': (1, 1), 'clear': (1, 1)}
    for slot in ('a', 'b'):
        for mode in PROTOCOLS:
            before = all_records()
            navigate(mode, slot)
            valid, invalid = (0, 1) if slot == 'b' and mode == 'clear' else counts[mode]
            expect(page.locator('#session-result')).to_contain_text(
                f'有效 {valid} 次，无效 {invalid} 次')
            expect(page.locator('#session-result')).to_contain_text('用户结束。')
            assert all_records() == before
            for key in ('1', '2'):
                page.keyboard.press(key)
            assert all_records() == before
    navigate('clear')
    expect(page.locator('#session-result')).to_contain_text('有效 1 次，无效 1 次')
    shot(page, dest, 'returned-clear')
    return {}


def run(handle, origin, destination, *, combined, historical_single,
        historical_triplet, profiles_root=None):
    for width, height, dpr in [(1440, 900, 1), (1920, 1080, 2), (390, 844, 1)]:
        viewport = dict(width=width, height=height)
        errors = []
        console = []
        browser_version = None
        case = destination / f'{width}x{height}-dpr{dpr}'
        case.mkdir()
        if combined:
            assert profiles_root is not None
            profile = (profiles_root / case.name).resolve()
            profile.mkdir()

            def launch_combined():
                nonlocal browser_version
                ctx = handle.chromium.launch_persistent_context(
                    str(profile), executable_path=os.getenv('CHROMIUM_PATH') or None,
                    headless=True, viewport=viewport, screen=viewport,
                    device_scale_factor=dpr, locale='zh-CN',
                    accept_downloads=True, service_workers='block')
                ctx.route('**/*', lambda route: route.continue_()
                          if route.request.url.startswith(origin + '/') else route.abort())
                pg = ctx.pages[0] if ctx.pages else ctx.new_page()
                pg.on('pageerror', lambda error: errors.append(str(error)))
                pg.on('console', lambda msg: console.append([msg.type, msg.text]))
                pg.on('crash', lambda _: errors.append('page crashed'))
                pg.set_default_timeout(10000)
                cdp = ctx.new_cdp_session(pg)
                browser_version = cdp.send('Browser.getVersion')['product']
                cdp.detach()
                pids = profile_processes(profile)
                assert len(pids) == 1, pids
                return ctx, pg, pids[0]

            context, page, pid = launch_combined()
            restarts = []
            session = {'page': page, 'context': context, 'pid': pid,
                       'profile': profile, 'origin': origin, 'restarts': restarts}

            def relaunch():
                nonlocal context, page
                old_pid = session['pid']
                session['context'].close()
                assert old_pid not in profile_processes(profile)
                ctx, pg, new_pid = launch_combined()
                assert new_pid != old_pid
                assert new_pid in profile_processes(profile)
                restarts.append({'old_pid': old_pid, 'new_pid': new_pid})
                session.update(page=pg, context=ctx, pid=new_pid)
                context, page = ctx, pg
                return pg

            session['relaunch'] = relaunch
        else:
            context = handle.new_context(
                viewport=viewport, screen=viewport, device_scale_factor=dpr,
                accept_downloads=True, service_workers='block')
            context.route('**/*', lambda route: route.continue_()
                          if route.request.url.startswith(origin + '/') else route.abort())
            page = context.new_page()
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.on('console', lambda msg: console.append([msg.type, msg.text]))
            page.on('crash', lambda _: errors.append('page crashed'))
            page.set_default_timeout(10000)
            browser_version = handle.version
            restarts = []
            session = {'page': page, 'context': context, 'origin': origin,
                       'restarts': restarts}
        try:
            page.goto(origin + '/')
            expect(page.locator('.field')).to_have_count(2)
            assert page.evaluate('localStorage.length') == 0
            if width < 512:
                page.get_by_role('link', name='进入清晰图像演示').click()
                expect(page.locator('#trial-session')).to_contain_text('清晰图像演示')
                assert page.evaluate('document.documentElement.scrollWidth === innerWidth')
                shot(page, case, '00-entry')
                activate(page, '#enter')
                confirm(page, dpr, 500, card=300)
                gate = page.locator('#display-gate')
                expect(gate).to_be_visible()
                expect(gate).to_contain_text('显示条件不足')
                expect(gate).to_contain_text('宽高均需至少 512 像素')
                expect(page.locator('#result')).to_have_class('guidance')
                assert '显示条件不足' not in page.locator('#result').inner_text()
                expect(page.locator('#trial-phase')).to_have_text('无法开始训练')
                if page.locator('#trial-practice').count():
                    expect(page.locator('#trial-practice')).to_be_disabled()
                assert page.locator('#trial-start').count() == 0
                assert checkpoint(page) is None
                shot(page, case, '01-window-too-small')
                frames = {}
            elif combined:
                shot(page, case, 'entry-all-modes')
                frames = combined_flow(session, case, dpr, historical_single, historical_triplet)
                page = session['page']
            else:
                frames = visited_clear(page, case, dpr)
            assert not errors and not [msg for msg in console if msg[0] == 'error'], (errors, console)
            meta = dict(
                browser=browser_version, playwright=version('playwright'),
                viewport=viewport, dpr=dpr, frames=frames,
                console=console, page_errors=errors)
            if combined:
                meta['process_restarts'] = restarts
            (case / 'meta.json').write_text(json.dumps(meta, indent=2, ensure_ascii=False))
            print(f'{case.name} passed', flush=True)
        except Exception:
            capture = session.get('page')
            if capture is not None and not capture.is_closed():
                try:
                    (case / 'failure-state.txt').write_text(
                        capture.locator('body').inner_text()[:8000])
                    (case / 'failure-meta.json').write_text(json.dumps(
                        dict(url=capture.url, console=console, page_errors=errors),
                        indent=2, ensure_ascii=False))
                except Exception:
                    pass
                shot(capture, case, 'failure')
            raise
        finally:
            try:
                session['context'].close()
            except Exception:
                pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--combined', action='store_true')
    parser.add_argument('--historical-single', type=Path)
    parser.add_argument('--historical-triplet', type=Path)
    parser.add_argument('--stamp', type=Path)
    args = parser.parse_args()
    global STAMP
    if args.stamp:
        STAMP = json.loads(args.stamp.read_text())
    args.destination.mkdir()
    server = ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Handler, directory=args.root))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    origin = f'http://127.0.0.1:{server.server_port}'
    try:
        if args.combined:
            with headless_playwright() as playwright, \
                    tempfile.TemporaryDirectory(prefix='lab-combined-profiles-') as profiles:
                run(playwright, origin, args.destination,
                    combined=args.combined,
                    historical_single=args.historical_single,
                    historical_triplet=args.historical_triplet,
                    profiles_root=Path(profiles))
        else:
            with headless_browser() as browser:
                run(browser, origin, args.destination,
                    combined=args.combined,
                    historical_single=args.historical_single,
                    historical_triplet=args.historical_triplet)
    finally:
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    main()
