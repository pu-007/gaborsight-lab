"""Additional fault/recovery, storage-integrity and redraw regressions.

Complements the existing single/modes/clear/full-mode suites with the gaps:
mid-calibration restart, viewport and DPR/zoom change before and during an
attempt, focus loss and reload in full modes, response timeout with repeated
keys/clicks, storage-write failure at start/answer/stop, malformed/old/tampered
storage, and runtime page state diverging from later storage writes.
"""
import argparse
import copy
import json
import os
from pathlib import Path

from playwright.sync_api import expect

from browser import headless_browser
from quality_harness import (
    activate,
    all_records,
    answer_key_for,
    calibrate,
    download,
    modes,
    phase,
    practice,
    prompt_ready,
    serve,
    stored,
    tab_to,
    wait_presentation,
    wait_stored,
)
from quality_reference import verify_download

SPECS = modes()


def new_page(browser, origin, errors, width=1440, height=900, dpr=1):
    context = browser.new_context(
        viewport={'width': width, 'height': height},
        screen={'width': width, 'height': height},
        device_scale_factor=dpr, accept_downloads=True)
    page = context.new_page()
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    return context, page


def set_metrics(page, width, height, dpr, screen_width=None, screen_height=None):
    cdp = page.context.new_cdp_session(page)
    cdp.send('Emulation.setDeviceMetricsOverride', {
        'width': width, 'height': height, 'mobile': False,
        'deviceScaleFactor': dpr,
        'screenWidth': screen_width or width,
        'screenHeight': screen_height or height,
    })
    page.wait_for_function(
        "([d, w]) => devicePixelRatio === d && innerWidth === w",
        arg=[dpr, width])
    return cdp


def settle_display(page, timeout=2500):
    """Wait for the 500 ms display poller to emit a stable sample."""
    page.wait_for_timeout(750)


def focus_confirm(page, distance, card=401, dpr=1):
    """Recalibrate in the already-fullscreen calibration panel."""
    slider = page.locator('#card-width')
    expect(slider).to_be_focused()
    current = int(slider.input_value())
    for _ in range(abs(card - current)):
        page.keyboard.press('ArrowRight' if card > current else 'ArrowLeft')
    page.keyboard.press('Tab')
    expect(page.locator('#distance')).to_be_focused()
    page.keyboard.type(str(distance))
    page.keyboard.press('Tab')
    expect(page.locator('#confirm')).to_be_focused()
    page.keyboard.press('Enter')
    expect(page.locator('#result')).to_contain_text(
        f'{card * dpr} 缓冲像素，视距 {distance} mm')


def make_stopped_record(browser, origin, spec, correct):
    errors = []
    context, page = new_page(browser, origin, errors)
    try:
        page.goto(origin + spec['url'])
        calibrate(page, dpr=1)
        practice(page, spec)
        activate(page, '#trial-start')
        wait_presentation(page, spec['kind'])
        prompt_ready(page, spec['kind'])
        key_, record = stored(page, spec['prefix'])
        plan = record['trial']['plan']
        page.keyboard.press(answer_key_for(spec['kind'], plan, correct))
        wait_stored(page, spec['prefix'],
                    'trial.accepted_responses === 1 && '
                    'trial.attempts.length === 1')
        activate(page, '#trial-stop')
        wait_stored(page, spec['prefix'], 'trial.stopped === true')
        raw = page.evaluate('key => localStorage.getItem(key)', key_)
        assert raw
        return key_, raw, json.loads(raw)
    finally:
        context.close()
        assert not errors, errors


def scenario_storage_integrity(browser, origin, dest, raw_a, raw_a_obj,
                               spec):
    """Malformed, incomplete, tampered, old and cross-mode records."""
    cases = {}

    def mutate(label, fn):
        doc = copy.deepcopy(raw_a_obj)
        fn(doc)
        cases[label] = json.dumps(doc, separators=(',', ':'))

    cases['malformed_json'] = '{'
    cases['truncated'] = raw_a[: len(raw_a) // 2]
    cases['null_string'] = 'null'
    cases['empty_string'] = ''
    cases['wrong_version'] = json.dumps({**raw_a_obj, 'version': 0})
    mutate('wrong_slot', lambda d: d.__setitem__('slot', 'SessionB'))
    mutate('wrong_protocol_version',
           lambda d: d.__setitem__('protocol_version', 1))
    mutate('missing_trial', lambda d: d.pop('trial'))
    mutate('missing_staircase',
           lambda d: d['trial'].pop('staircase'))
    mutate('tampered_plan_target',
           lambda d: d['trial']['plan'].__setitem__(
               'target', 'Second' if d['trial']['plan']['target'] == 'First'
               else 'First'))
    mutate('tampered_attempt_outcome',
           lambda d: d['trial']['attempts'][0].__setitem__(
               'outcome', ['Valid', 'Second']))
    mutate('tampered_accepted',
           lambda d: d['trial'].__setitem__('accepted_responses', 2))
    mutate('tampered_staircase_response',
           lambda d: d['trial']['staircase']['session'].__setitem__(
               'responses', [False]))
    mutate('old_version_package',
           lambda d: d['trial']['plan']['source']['science_package'].__setitem__(
               'version', '0.4.0'))
    # A valid single-target record placed under each other mode's current key.
    cross_cases = {
        'triplet-contrast-full': SPECS['triplet-contrast-full'],
        'clear-full': SPECS['clear-full'],
        'moving-a': SPECS['moving-a'],
        'crowding-a': SPECS['crowding-a'],
        'direction-a': SPECS['direction-a'],
    }
    errors = []
    context, page = new_page(browser, origin, errors)
    results = {}
    try:
        page.goto(origin + '/')
        suffix = raw_a_obj['trial']['plan']['source']['science_package']
        assert suffix['kind'] and suffix['sha256']
        full_key = spec['prefix'] + suffix['kind'] + ':' + suffix['sha256']
        # Control: valid record loads and is exportable.
        page.evaluate('([key, value]) => localStorage.setItem(key, value)',
                      [full_key, raw_a])
        page.goto(origin + spec['url'])
        expect(page.locator('#session-phase-status')).to_have_text('已结束')
        assert page.locator('#session-history ol > li').count() == 1
        expect(page.get_by_role('button', name='导出 JSON')).to_be_enabled()
        assert page.locator('#trial-storage-status').count() == 0
        assert page.evaluate('key => localStorage.getItem(key)', full_key) == raw_a
        results['valid_control'] = 'loaded'
        page.goto(origin + '/')
        # Injected bad records must block and stay byte-identical.
        for label, value in cases.items():
            page.evaluate('([key, value]) => localStorage.setItem(key, value)',
                          [full_key, value])
            page.goto(origin + spec['url'])
            expect(page.locator('#trial-storage-status')).to_contain_text(
                '本地会话记录无法读取或与当前版本不兼容')
            assert page.locator('#trial-start').count() == 0, (label, 'start')
            assert page.locator('#trial-practice').count() == 0, (
                label, 'practice')
            expect(page.locator('#session-history')).to_have_class(
                'session-blocked')
            expect(page.locator('#session-phase-status')).to_have_text('读取失败')
            expect(page.locator('#export-original')).to_be_visible()
            assert page.locator('#trial-history').count() == 0, (
                label, 'history button')
            assert page.evaluate(
                'key => localStorage.getItem(key)', full_key) == value, (
                label, 'raw modified')
            results[label] = 'blocked'
            page.goto(origin + '/')
        for label, cross_spec in cross_cases.items():
            page.evaluate('([key, value]) => localStorage.setItem(key, value)',
                          [cross_spec['prefix'] + suffix['kind'] + ':' + suffix['sha256'],
                           raw_a])
            page.goto(origin + cross_spec['url'])
            expect(page.locator('#trial-storage-status')).to_contain_text(
                '本地会话记录无法读取或与当前版本不兼容')
            expect(page.locator('#session-history')).to_have_class(
                'session-blocked')
            assert page.evaluate(
                'key => localStorage.getItem(key)',
                cross_spec['prefix'] + suffix['kind'] + ':' + suffix['sha256']
            ) == raw_a
            results[f'wrong_mode_{label}'] = 'blocked at own key'
            page.goto(origin + '/')
            page.evaluate('key => localStorage.removeItem(key)',
                          cross_spec['prefix'] + suffix['kind'] + ':' + suffix['sha256'])
        # Old key without registry suffix: ignored by current route, raw kept,
        # legacy link appears; the mismatched legacy record is refused.
        legacy_key = 'gabor-sight:single:training:v1:a'
        page.evaluate('([key, value]) => localStorage.setItem(key, value)',
                      [legacy_key, raw_a])
        page.evaluate('key => localStorage.removeItem(key)', full_key)
        page.goto(origin + spec['url'])
        assert page.locator('#trial-storage-status').count() == 0
        assert page.locator('#session-history ol > li').count() == 0
        expect(page.get_by_role('link', name='查看旧会话')).to_be_visible()
        assert page.evaluate(
            'key => localStorage.getItem(key)', legacy_key) == raw_a
        page.get_by_role('link', name='查看旧会话').click()
        expect(page.locator('#legacy-notice')).to_contain_text(
            '未找到通过校验的旧会话记录')
        assert page.evaluate(
            'key => localStorage.getItem(key)', legacy_key) == raw_a
        results['old_key_legacy_link'] = 'ignored current, legacy mismatch refused'
        assert not errors, errors
    finally:
        context.close()
    return results


def scenario_viewport_dpr(browser, origin, dest, spec, stamp):
    errors = []
    context, page = new_page(browser, origin, errors)
    try:
        page.goto(origin + spec['url'])
        calibrate(page, dpr=1)
        expect(page.locator('#trial-phase')).to_have_text('等待练习')
        practice(page, spec)
        # Restart the calibration form after confirmation/practice.
        activate(page, '#restart')
        expect(page.locator('#card-width')).to_be_focused()
        expect(page.locator('#distance')).to_have_value('')
        assert page.locator('#confirm').get_attribute('aria-disabled') == 'true'
        focus_confirm(page, 500)
        expect(page.locator('#trial-phase')).to_have_text('尚未开始')
        expect(page.locator('#trial-start')).to_be_enabled()
        # DPR / zoom change after confirmation, before starting.
        cdp = set_metrics(page, 1440, 900, 1.25, 1440, 900)
        expect(page.locator('#result')).to_contain_text('校准已失效')
        expect(page.locator('#trial-phase')).to_have_text('等待校准')
        expect(page.locator('#trial-start')).to_be_disabled()
        expect(page.locator('#distance')).to_have_value('')
        expect(page.locator('#card-width')).to_be_focused()
        cdp.send('Emulation.setDeviceMetricsOverride', {
            'width': 1440, 'height': 900, 'mobile': False,
            'deviceScaleFactor': 1, 'screenWidth': 1440, 'screenHeight': 900})
        page.wait_for_function('devicePixelRatio === 1')
        settle_display(page)
        expect(page.locator('#result')).to_contain_text('校准已失效')
        expect(page.locator('#distance')).to_have_value('')
        # Recalibrate with the same 401/500 calibration and start attempt 1.
        focus_confirm(page, 500)
        expect(page.locator('#trial-phase')).to_have_text('尚未开始')
        activate(page, '#trial-start')
        wait_presentation(page, spec['kind'])
        prompt_ready(page, spec['kind'])
        original = stored(page, spec['prefix'])[1]
        original_plan = original['trial']['plan']
        original_staircase = original['trial']['staircase']
        attempt_epoch = original['trial']['active']['calibration_epoch']
        assert attempt_epoch > 1
        # Viewport change during the active attempt must invalidate it.
        cdp = set_metrics(page, 1200, 800, 1, 1440, 900)
        expect(page.locator('#trial-status')).to_contain_text(
            '校准条件已变化', timeout=4500)
        page.wait_for_function(
            """prefix => {
                for (const key of Object.keys(localStorage)) {
                    if (!key.startsWith(prefix)) continue;
                    const t = JSON.parse(localStorage.getItem(key)).trial;
                    return t.attempts.length === 1 &&
                        t.attempts[0].outcome[0] === 'Invalid';
                }
                return false;
            }""", arg=spec['prefix'])
        _, record = stored(page, spec['prefix'])
        trial = record['trial']
        attempt = trial['attempts'][0]
        assert attempt['outcome'] == ['Invalid', 'CalibrationChanged']
        assert attempt['id'] == 1
        assert attempt['calibration_epoch'] == attempt_epoch
        assert attempt['plan_snapshot'] == original_plan
        assert attempt['staircase_before'] == original_staircase
        assert trial.get('active') is None
        assert trial['accepted_responses'] == 0
        assert trial['next_attempt_id'] == 1
        assert trial['staircase'] == original_staircase
        assert trial['required_calibration_epoch'] == attempt_epoch + 1
        assert trial['stage'] == 'Retry'
        expect(page.locator('#trial-phase')).to_have_text('已中断')
        # Restore the original viewport, recalibrate at 575 mm and retry the
        # exact same plan.
        cdp.send('Emulation.setDeviceMetricsOverride', {
            'width': 1440, 'height': 900, 'mobile': False,
            'deviceScaleFactor': 1, 'screenWidth': 1440, 'screenHeight': 900})
        page.wait_for_function(
            'devicePixelRatio === 1 && innerWidth === 1440 && innerHeight === 900')
        settle_display(page)
        expect(page.locator('#result')).to_contain_text('校准已失效')
        tab_to(page, page.locator('#card-width'))
        expect(page.locator('#card-width')).to_be_focused()
        focus_confirm(page, 575)
        expect(page.locator('#trial-phase')).to_have_text('已中断')
        expect(page.locator('#trial-start')).to_have_text('重试同一计划')
        activate(page, '#trial-start')
        wait_presentation(page, spec['kind'])
        wait_stored(page, spec['prefix'],
                    'trial.active && trial.active.id === 2')
        _, retried = stored(page, spec['prefix'])
        active = retried['trial']['active']
        assert active['plan_snapshot'] == original_plan
        assert active['staircase_before'] == original_staircase
        assert active['id'] == 2 and active['plan_id'] == 1
        assert active['calibration_epoch'] == attempt_epoch + 1
        assert active['calibration']['distance_mm'] == 575
        prompt_ready(page, spec['kind'])
        plan = retried['trial']['plan']
        page.keyboard.press(answer_key_for(spec['kind'], plan, True))
        wait_stored(page, spec['prefix'],
                    'trial.accepted_responses === 1 && '
                    'trial.attempts.length === 2')
        _, after = stored(page, spec['prefix'])
        valid = after['trial']['attempts'][1]
        assert valid['outcome'][0] == 'Valid' and valid['id'] == 2
        assert after['trial']['staircase']['session']['responses'] == [True]
        assert after['trial']['accepted_responses'] == 1
        before_extra = all_records(page)
        for key in ('1', '2', 'ArrowLeft', 'ArrowRight'):
            page.keyboard.press(key)
        assert all_records(page) == before_extra
        activate(page, '#trial-stop')
        wait_stored(page, spec['prefix'], 'trial.stopped === true')
        if page.evaluate('!!document.fullscreenElement'):
            activate(page, '#trial-history')
            page.wait_for_function('!document.fullscreenElement')
        mode_dir = dest / 'viewport-dpr'
        files = {
            'json': download(page, mode_dir, spec, 'json'),
            'csv': download(page, mode_dir, spec, 'csv'),
        }
        summary = verify_download(
            spec, files['json'], files['csv'], stamp=stamp,
            expected_invalid={'CalibrationChanged'},
            allowed_calibrations=[(401, 500), (401, 575)],
            first_epoch=attempt_epoch)
        assert summary['valid'] == 1 and summary['invalid'] == 1
        assert not errors, errors
        return {'outcome': 'CalibrationChanged retry same plan', 'valid': 1,
                'invalid': 1}
    finally:
        context.close()


def scenario_focus_lost_full(browser, origin, dest, spec, stamp):
    errors = []
    context, page = new_page(browser, origin, errors)
    try:
        page.goto(origin + spec['url'])
        calibrate(page, dpr=1)
        practice(page, spec)
        activate(page, '#trial-start')
        wait_presentation(page, spec['kind'])
        prompt_ready(page, spec['kind'])
        _, opening = stored(page, spec['prefix'])
        plan = opening['trial']['plan']
        staircase = opening['trial']['staircase']
        page.evaluate("""() => {
            const iframe = document.createElement('iframe');
            iframe.id = 'test-focus';
            Object.assign(iframe.style, {position: 'fixed', inset: '0',
                zIndex: '99', width: '100px', height: '100px'});
            document.querySelector('.calibration').append(iframe);
        }""")
        page.mouse.click(30, 30)
        expect(page.locator('#trial-status')).to_contain_text('窗口失焦')
        wait_stored(page, spec['prefix'],
                    'trial.attempts.length === 1 && '
                    'trial.attempts[0].outcome[0] === "Invalid"')
        _, lost = stored(page, spec['prefix'])
        attempt = lost['trial']['attempts'][0]
        assert attempt['outcome'] == ['Invalid', 'FocusLost']
        assert attempt['plan_snapshot'] == plan
        assert attempt['staircase_before'] == staircase
        assert lost['trial']['staircase'] == staircase
        assert lost['trial']['accepted_responses'] == 0
        assert lost['trial'].get('active') is None
        expect(page.locator('#distance')).to_have_value('')
        expect(page.locator('#trial-start')).to_be_disabled()
        page.evaluate("document.querySelector('#test-focus').remove()")
        page.mouse.click(100, 100)
        page.wait_for_function('document.hasFocus()')
        tab_to(page, page.locator('#card-width'))
        expect(page.locator('#card-width')).to_be_focused()
        focus_confirm(page, 575)
        expect(page.locator('#trial-start')).to_have_text('重试同一计划')
        activate(page, '#trial-start')
        wait_presentation(page, spec['kind'])
        wait_stored(page, spec['prefix'],
                    'trial.active && trial.active.id === 2')
        prompt_ready(page, spec['kind'])
        page.keyboard.press(answer_key_for(spec['kind'], plan, True))
        wait_stored(page, spec['prefix'],
                    'trial.accepted_responses === 1 && '
                    'trial.attempts.length === 2')
        activate(page, '#trial-stop')
        wait_stored(page, spec['prefix'], 'trial.stopped === true')
        if page.evaluate('!!document.fullscreenElement'):
            activate(page, '#trial-history')
            page.wait_for_function('!document.fullscreenElement')
        mode_dir = dest / 'focus-lost-full'
        files = {
            'json': download(page, mode_dir, spec, 'json'),
            'csv': download(page, mode_dir, spec, 'csv'),
        }
        summary = verify_download(
            spec, files['json'], files['csv'], stamp=stamp,
            expected_invalid={'FocusLost'},
            allowed_calibrations=[(401, 500), (401, 575)])
        assert summary['valid'] == 1 and summary['invalid'] == 1
        assert not errors, errors
        return {'outcome': 'FocusLost retry same plan', 'valid': 1,
                'invalid': 1}
    finally:
        context.close()


def scenario_timeout_duplicates(browser, origin, dest, spec, stamp):
    errors = []
    context, page = new_page(browser, origin, errors)
    try:
        page.goto(origin + spec['url'])
        calibrate(page, dpr=1)
        practice(page, spec)
        # Synchronous double click on the start control.
        page.evaluate("""() => {
            const b = document.getElementById('trial-start');
            b.click(); b.click();
        }""")
        wait_presentation(page, spec['kind'])
        wait_stored(page, spec['prefix'], 'trial.active && trial.attempts.length === 0')
        _, opening = stored(page, spec['prefix'])
        plan = opening['trial']['plan']
        staircase = opening['trial']['staircase']
        active = opening['trial']['active']
        assert active['id'] == 1 and opening['trial']['next_attempt_id'] == 1
        # Do not answer: wait for the response timeout.
        expect(page.locator('#trial-status')).to_contain_text(
            '应答窗口已过', timeout=5000)
        wait_stored(page, spec['prefix'],
                    'trial.attempts.length === 1 && '
                    'trial.attempts[0].outcome[0] === "Invalid"')
        _, timed = stored(page, spec['prefix'])
        attempt = timed['trial']['attempts'][0]
        assert attempt['outcome'] == ['Invalid', 'ResponseTimeout']
        assert attempt['id'] == 1 and attempt['calibration_epoch'] == 1
        assert attempt['plan_snapshot'] == plan
        assert attempt['staircase_before'] == staircase
        assert timed['trial']['staircase'] == staircase
        assert timed['trial']['accepted_responses'] == 0
        assert timed['trial'].get('active') is None
        assert timed['trial']['next_attempt_id'] == 1
        assert timed['trial']['required_calibration_epoch'] == 2
        expect(page.locator('#trial-phase')).to_have_text('已中断')
        expect(page.locator('#distance')).to_have_value('')
        expect(page.locator('#card-width')).to_be_focused()
        focus_confirm(page, 575)
        expect(page.locator('#trial-start')).to_have_text('重试同一计划')
        activate(page, '#trial-start')
        wait_presentation(page, spec['kind'])
        # Continuous keys during the stimulus are ignored.
        before_keys = all_records(page)
        for _ in range(3):
            for key in ('1', '2', 'ArrowLeft', 'ArrowRight'):
                page.keyboard.press(key)
        assert all_records(page) == before_keys
        wait_stored(page, spec['prefix'],
                    'trial.active && trial.active.id === 2')
        prompt_ready(page, spec['kind'])
        plan = stored(page, spec['prefix'])[1]['trial']['plan']
        good = answer_key_for(spec['kind'], plan, True)
        bad = answer_key_for(spec['kind'], plan, False)
        page.keyboard.press(good)
        page.keyboard.press(bad)
        page.keyboard.press(good)
        wait_stored(page, spec['prefix'],
                    'trial.accepted_responses === 1 && '
                    'trial.attempts.length === 2')
        _, after = stored(page, spec['prefix'])
        valid = after['trial']['attempts'][1]
        assert valid['id'] == 2 and valid['calibration_epoch'] == 2
        assert valid['plan_snapshot'] == plan
        assert valid['staircase_before'] == staircase
        assert valid['outcome'][0] == 'Valid'
        assert valid['selected'] == plan['target']
        assert after['trial']['staircase']['session']['responses'] == [True]
        assert after['trial']['accepted_responses'] == 1
        assert after['trial']['next_plan']['id'] == 2
        before_idle = all_records(page)
        for key in ('1', '2', 'ArrowLeft', 'ArrowRight'):
            page.keyboard.press(key)
        assert all_records(page) == before_idle
        # Synchronous double click on stop must commit one stop state.
        expect(page.locator('#trial-stop')).to_be_enabled()
        page.evaluate("""() => {
            const b = document.getElementById('trial-stop');
            b.click(); b.click();
        }""")
        wait_stored(page, spec['prefix'], 'trial.stopped === true')
        page.wait_for_timeout(100)
        _, stopped = stored(page, spec['prefix'])
        assert len(stopped['trial']['attempts']) == 2
        assert stopped['trial']['accepted_responses'] == 1
        assert stopped['trial']['stopped'] is True
        if page.evaluate('!!document.fullscreenElement'):
            activate(page, '#trial-history')
            page.wait_for_function('!document.fullscreenElement')
        mode_dir = dest / 'timeout-duplicates'
        files = {
            'json': download(page, mode_dir, spec, 'json'),
            'csv': download(page, mode_dir, spec, 'csv'),
        }
        summary = verify_download(
            spec, files['json'], files['csv'], stamp=stamp,
            expected_invalid={'ResponseTimeout'},
            allowed_calibrations=[(401, 500), (401, 575)])
        assert summary['valid'] == 1 and summary['invalid'] == 1
        assert not errors, errors
        return {'outcome': 'double start/timeout/rapid keys/double stop safe'}
    finally:
        context.close()


def scenario_storage_write_failure(browser, origin, dest, spec, stamp):
    errors = []
    context, page = new_page(browser, origin, errors)
    try:
        page.goto(origin + spec['url'])
        calibrate(page, dpr=1)
        practice(page, spec)
        page.evaluate("""prefix => {
            const original = Storage.prototype.setItem;
            window.__writeProbe = {blocked: true, refused: [], saved: []};
            Storage.prototype.setItem = function(k, v) {
                if (!k.startsWith(prefix)) return original.call(this, k, v);
                if (window.__writeProbe.blocked) {
                    window.__writeProbe.refused.push(v);
                    throw new DOMException('synthetic write failure',
                        'QuotaExceededError');
                }
                original.call(this, k, v);
                window.__writeProbe.saved.push(v);
            };
        }""", spec['prefix'])
        # Failure saving the attempt start: no record, no active attempt.
        activate(page, '#trial-start')
        expect(page.locator('#trial-storage-status')).to_contain_text(
            '未能保存尝试的起点')
        assert stored(page, spec['prefix']) is None
        assert page.locator('#trial-save').count() == 0
        probe = page.evaluate('window.__writeProbe')
        assert len(probe['refused']) == 1 and not probe['saved']
        # A second blocked attempt start is also refused and still unwritten.
        activate(page, '#trial-start')
        page.wait_for_function(
            "() => window.__writeProbe && window.__writeProbe.refused.length >= 2",
            timeout=5_000)
        expect(page.locator('#trial-storage-status')).to_contain_text(
            '未能保存尝试的起点')
        assert stored(page, spec['prefix']) is None
        assert len(page.evaluate('window.__writeProbe')['refused']) == 2
        # Unblock: start succeeds and persists active attempt 1.
        page.evaluate('window.__writeProbe.blocked = false')
        activate(page, '#trial-start')
        wait_presentation(page, spec['kind'])
        wait_stored(page, spec['prefix'],
                    'trial.active && trial.active.id === 1')
        _, active_record = stored(page, spec['prefix'])
        plan = active_record['trial']['plan']
        # Block the answer write: pending save must hold the completed trial
        # without mutating the stored active checkpoint.
        page.evaluate('window.__writeProbe.blocked = true')
        raw_before = page.evaluate(
            """prefix => { for (const k of Object.keys(localStorage))
                if (k.startsWith(prefix)) return localStorage.getItem(k); }""",
            spec['prefix'])
        prompt_ready(page, spec['kind'])
        page.keyboard.press(answer_key_for(spec['kind'], plan, True))
        expect(page.locator('#trial-save')).to_be_visible()
        expect(page.locator('#trial-storage-status')).to_contain_text(
            '未能保存这次尝试')
        raw_during = page.evaluate(
            """prefix => { for (const k of Object.keys(localStorage))
                if (k.startsWith(prefix)) return localStorage.getItem(k); }""",
            spec['prefix'])
        assert raw_during == raw_before, 'stored checkpoint mutated on failure'
        stored_now = json.loads(raw_during)['trial']
        assert stored_now['active']['id'] == 1
        assert stored_now['attempts'] == [] and stored_now['accepted_responses'] == 0
        refused_before = len(page.evaluate('window.__writeProbe')['refused'])
        for key in ('1', '2', 'ArrowLeft', 'ArrowRight', 'Enter'):
            page.keyboard.press(key)
        assert len(page.evaluate('window.__writeProbe')['refused']) == refused_before
        # Retry while still blocked fails again, keeping pending save.
        activate(page, '#trial-save')
        page.wait_for_function(
            "n => window.__writeProbe.refused.length === n",
            arg=refused_before + 1)
        expect(page.locator('#trial-save')).to_be_visible()
        expect(page.locator('#trial-storage-status')).to_contain_text(
            '未能保存这次尝试')
        assert len(page.evaluate('window.__writeProbe')['refused']) == refused_before + 1
        # Unblock and retry save: commits exactly once.
        page.evaluate('window.__writeProbe.blocked = false')
        activate(page, '#trial-save')
        wait_stored(page, spec['prefix'],
                    'trial.accepted_responses === 1 && '
                    'trial.attempts.length === 1 && !trial.active')
        _, committed = stored(page, spec['prefix'])
        assert len(page.evaluate('window.__writeProbe')['saved']) == 2
        assert committed['trial']['attempts'][0]['outcome'][0] == 'Valid'
        # Block stop write, verify pending stop is not adopted/lost, then retry.
        page.evaluate('window.__writeProbe.blocked = true')
        raw_stop_before = page.evaluate(
            """prefix => { for (const k of Object.keys(localStorage))
                if (k.startsWith(prefix)) return localStorage.getItem(k); }""",
            spec['prefix'])
        activate(page, '#trial-stop')
        expect(page.locator('#trial-storage-status')).to_contain_text(
            '未能保存会话的结束状态')
        expect(page.locator('#trial-save')).to_be_visible()
        raw_stop_during = page.evaluate(
            """prefix => { for (const k of Object.keys(localStorage))
                if (k.startsWith(prefix)) return localStorage.getItem(k); }""",
            spec['prefix'])
        assert raw_stop_during == raw_stop_before
        assert json.loads(raw_stop_during)['trial'].get('stopped') in (None, False)
        page.evaluate('window.__writeProbe.blocked = false')
        activate(page, '#trial-save')
        wait_stored(page, spec['prefix'], 'trial.stopped === true')
        _, stopped = stored(page, spec['prefix'])
        assert len(stopped['trial']['attempts']) == 1
        assert stopped['trial']['accepted_responses'] == 1
        if page.evaluate('!!document.fullscreenElement'):
            activate(page, '#trial-history')
            page.wait_for_function('!document.fullscreenElement')
        mode_dir = dest / 'storage-write-failure'
        files = {
            'json': download(page, mode_dir, spec, 'json'),
            'csv': download(page, mode_dir, spec, 'csv'),
        }
        summary = verify_download(
            spec, files['json'], files['csv'], stamp=stamp,
            allowed_calibrations=[(401, 500)])
        assert summary['valid'] == 1 and summary['invalid'] == 0
        assert not errors, errors
        return {'outcome': 'write failures at start/answer/stop recovered',
                'valid': 1, 'invalid': 0}
    finally:
        context.close()


def scenario_reload_full(browser, origin, dest, spec, stamp):
    errors = []
    context, page = new_page(browser, origin, errors)
    try:
        page.goto(origin + spec['url'])
        calibrate(page, dpr=1)
        practice(page, spec)
        activate(page, '#trial-start')
        wait_presentation(page, spec['kind'])
        prompt_ready(page, spec['kind'])
        _, opening = stored(page, spec['prefix'])
        plan = opening['trial']['plan']
        staircase = opening['trial']['staircase']
        page.reload()
        assert not page.evaluate('!!document.fullscreenElement')
        page.wait_for_function(
            """prefix => {
                for (const key of Object.keys(localStorage)) {
                    if (!key.startsWith(prefix)) continue;
                    const t = JSON.parse(localStorage.getItem(key)).trial;
                    return t.attempts.length === 1 &&
                        t.attempts[0].outcome[0] === 'Invalid';
                }
                return false;
            }""", arg=spec['prefix'])
        _, reloaded = stored(page, spec['prefix'])
        attempt = reloaded['trial']['attempts'][0]
        reason = attempt['outcome'][1]
        assert reason in ('FocusLost', 'PageRestart'), reason
        expect(page.locator('#session-phase-status')).to_have_text(
            '已中断' if reason == 'FocusLost' else '等待恢复')
        assert attempt['id'] == 1 and attempt['calibration_epoch'] == 1
        assert attempt['plan_snapshot'] == plan
        assert attempt['staircase_before'] == staircase
        assert reloaded['trial']['staircase'] == staircase
        assert reloaded['trial']['accepted_responses'] == 0
        assert reloaded['trial'].get('active') is None
        assert reloaded['trial']['required_calibration_epoch'] == 2
        calibrate(page, dpr=1, distance=575)
        expect(page.locator('#trial-start')).to_have_text('重试同一计划')
        activate(page, '#trial-start')
        wait_presentation(page, spec['kind'])
        wait_stored(page, spec['prefix'],
                    'trial.active && trial.active.id === 2')
        _, retried = stored(page, spec['prefix'])
        active = retried['trial']['active']
        assert active['plan_snapshot'] == plan
        assert active['staircase_before'] == staircase
        assert active['calibration_epoch'] == 2
        assert active['calibration']['distance_mm'] == 575
        prompt_ready(page, spec['kind'])
        page.keyboard.press(answer_key_for(spec['kind'], plan, True))
        wait_stored(page, spec['prefix'],
                    'trial.accepted_responses === 1 && '
                    'trial.attempts.length === 2')
        activate(page, '#trial-stop')
        wait_stored(page, spec['prefix'], 'trial.stopped === true')
        if page.evaluate('!!document.fullscreenElement'):
            activate(page, '#trial-history')
            page.wait_for_function('!document.fullscreenElement')
        mode_dir = dest / 'reload-full'
        files = {
            'json': download(page, mode_dir, spec, 'json'),
            'csv': download(page, mode_dir, spec, 'csv'),
        }
        summary = verify_download(
            spec, files['json'], files['csv'], stamp=stamp,
            expected_invalid={reason},
            allowed_calibrations=[(401, 500), (401, 575)])
        assert summary['valid'] == 1 and summary['invalid'] == 1
        assert not errors, errors
        return {'outcome': f'reload ({reason}) retry same plan', 'valid': 1,
                'invalid': 1}
    finally:
        context.close()


def scenario_runtime_mismatch(browser, origin, dest, spec, raw_a, raw_b):
    errors = []
    context, page = new_page(browser, origin, errors)
    try:
        # Derive the full registry key from the record artifact.
        doc_a = json.loads(raw_a)
        suffix = doc_a['trial']['plan']['source']['science_package']
        key = spec['prefix'] + suffix['kind'] + ':' + suffix['sha256']
        page.goto(origin + '/')
        page.evaluate('([key, value]) => localStorage.setItem(key, value)',
                      [key, raw_a])
        page.goto(origin + spec['url'])
        expect(page.locator('#session-phase-status')).to_have_text('已结束')
        expect(page.locator('#session-result')).to_be_visible()
        selected_a = doc_a['trial']['attempts'][0]['selected']
        expect(page.locator('#session-history')).to_contain_text(
            '作答时段 ' + ('1' if selected_a == 'First' else '2'))
        # External write (another tab) replaces the stored record while this
        # page still renders its in-memory history.
        page.evaluate('([key, value]) => localStorage.setItem(key, value)',
                      [key, raw_b])
        expect(page.locator('#session-history')).to_contain_text(
            '作答时段 ' + ('1' if selected_a == 'First' else '2'))
        mode_dir = dest / 'runtime-mismatch'
        mode_dir.mkdir(parents=True, exist_ok=True)
        first_path = download(page, mode_dir, spec, 'json')
        exported = json.loads(first_path.read_text())

        def historical(trial):
            return {k: v for k, v in trial.items()
                    if k != 'required_calibration_epoch'}

        assert historical(exported['checkpoint']['trial']) == historical(
            doc_a['trial'])
        doc_b = json.loads(raw_b)
        assert historical(exported['checkpoint']['trial']) != historical(
            doc_b['trial'])
        assert page.evaluate('key => localStorage.getItem(key)', key) == raw_b
        # Reloading silently adopts the newer storage snapshot.
        page.reload()
        expect(page.locator('#session-phase-status')).to_have_text('已结束')
        selected_b = doc_b['trial']['attempts'][0]['selected']
        expect(page.locator('#session-history')).to_contain_text(
            '作答时段 ' + ('1' if selected_b == 'First' else '2'))
        second_path = download(page, mode_dir, spec, 'json')
        exported_b = json.loads(second_path.read_text())
        assert historical(exported_b['checkpoint']['trial']) == historical(
            doc_b['trial'])
        assert selected_a != selected_b
        (mode_dir / 'a-stored.json').write_text(raw_a)
        (mode_dir / 'b-stored.json').write_text(raw_b)
        assert not errors, errors
        return {'outcome': 'open page exported old state vs newer storage; '
                           'reload switched to newer state'}
    finally:
        context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--stamp', type=Path, required=True)
    args = parser.parse_args()
    stamp = json.loads(args.stamp.read_text())
    args.destination.mkdir(parents=True, exist_ok=True)
    report = {}
    with serve(args.root) as origin, headless_browser() as browser:
        single = SPECS['single-a']
        _, raw_a, obj_a = make_stopped_record(browser, origin, single, True)
        _, raw_b, obj_b = make_stopped_record(browser, origin, single, False)
        assert raw_a != raw_b
        report['storage_integrity'] = scenario_storage_integrity(
            browser, origin, args.destination, raw_a, obj_a, single)
        print('storage integrity: ok', flush=True)
        report['viewport_dpr'] = scenario_viewport_dpr(
            browser, origin, args.destination, single, stamp)
        print('viewport/DPR/mid-recalibration: ok', flush=True)
        report['focus_lost_full'] = scenario_focus_lost_full(
            browser, origin, args.destination,
            SPECS['triplet-contrast-full'], stamp)
        print('focus loss full mode: ok', flush=True)
        report['timeout_duplicates'] = scenario_timeout_duplicates(
            browser, origin, args.destination, SPECS['clear-full'], stamp)
        print('timeout/duplicate/rapid keys: ok', flush=True)
        report['storage_write_failure'] = scenario_storage_write_failure(
            browser, origin, args.destination, SPECS['triplet-spacing-full'],
            stamp)
        print('storage write failure: ok', flush=True)
        report['reload_full'] = scenario_reload_full(
            browser, origin, args.destination, SPECS['triplet-control-full'],
            stamp)
        print('reload full mode: ok', flush=True)
        report['runtime_mismatch'] = scenario_runtime_mismatch(
            browser, origin, args.destination, single, raw_a, raw_b)
        print('runtime/history mismatch: ok', flush=True)
    output = args.destination / 'resilience-report.json'
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(f'resilience report: {output}')


if __name__ == '__main__':
    main()
