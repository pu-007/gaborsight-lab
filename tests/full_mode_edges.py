"""Browser fault/recovery and max-valid regression for all four full modes."""
import argparse
import json
import threading
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

from browser import headless_browser
from playwright.sync_api import expect

from full_mode_reference import (
    validate_insufficient_json,
    validate_zero_valid_json,
)
from full_modes import (
    MODES,
    Handler,
    activate,
    answer_key,
    answer_prompt,
    calibrate,
    download,
    phase,
    practice,
    shot,
    stored,
)

RESPONSES = [True] * 12


def wait_stored(page, prefix, predicate, timeout=4000):
    page.wait_for_function(
        """args => {
            const [prefix, expr] = args;
            for (const key of Object.keys(localStorage)) {
                if (!key.startsWith(prefix)) continue;
                const trial = JSON.parse(localStorage.getItem(key)).trial;
                return Function('trial', 'return ' + expr)(trial);
            }
            return false;
        }""",
        arg=[prefix, predicate], timeout=timeout)


def exit_fullscreen(page):
    page.keyboard.press('Escape')
    page.wait_for_function('!document.fullscreenElement')


def run_zero_valid(browser, origin, dest, mode, width, height, dpr):
    spec = MODES[mode]
    buffer_px = 401 * dpr
    dest.mkdir(parents=True)
    context = browser.new_context(viewport={'width': width, 'height': height},
                                  device_scale_factor=dpr)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
    try:
        page.goto(origin + '/' + spec['url'])
        calibrate(page, buffer_px)
        practice(page, mode)
        activate(page, '#trial-start')
        phase(page, 'first')
        exit_fullscreen(page)
        wait_stored(page, spec['prefix'],
                    'trial.attempts.length === 1 && trial.attempts[0].outcome[0] === "Invalid"')
        _, record = stored(page, spec['prefix'])
        attempt = record['trial']['attempts'][0]
        assert attempt['outcome'] == ['Invalid', 'FullscreenExit']
        assert attempt['calibration_epoch'] == 1
        assert record['trial']['accepted_responses'] == 0
        original_plan = attempt['plan_snapshot']
        shot(page, dest, '00-interrupted.png')

        page.goto(origin + '/' + spec['url'])
        expect(page.locator('#session-phase-status')).to_have_text('已中断')
        assert stored(page, spec['prefix'])[1]['trial']['attempts'][0] == attempt
        calibrate(page, buffer_px, distance=550)
        expect(page.locator('#trial-phase')).to_have_text('已中断')
        expect(page.locator('#trial-start')).to_have_text('重试同一计划')
        activate(page, '#trial-start')
        phase(page, 'first')
        wait_stored(page, spec['prefix'], 'trial.active && trial.active.id === 2')
        _, second = stored(page, spec['prefix'])
        retry = second['trial']['active']
        assert retry['plan_snapshot'] == original_plan
        assert retry['calibration_epoch'] == 2
        assert retry['calibration']['distance_mm'] == 550
        exit_fullscreen(page)
        wait_stored(page, spec['prefix'],
                    'trial.attempts.length === 2 && trial.attempts[1].outcome[0] === "Invalid"')
        _, after = stored(page, spec['prefix'])
        assert after['trial']['accepted_responses'] == 0
        assert len(after['trial']['attempts']) == 2
        # The zero-valid session is ended explicitly and exported.
        activate(page, '#trial-stop')
        wait_stored(page, spec['prefix'], 'trial.stopped === true')
        expect(page.locator('#session-phase-status')).to_have_text('已结束')
        key, _ = stored(page, spec['prefix'])
        json_path = download(page, dest, spec, 'json')
        csv_path = download(page, dest, spec, 'csv')
        obj = json.loads(json_path.read_text())
        validate_zero_valid_json(spec, obj, key, width, height, dpr)
        csv_text = csv_path.read_text()
        assert len(csv_text.splitlines()) == 3, csv_text
        assert 'no_valid_responses' in csv_text
        assert 'user_stopped' in csv_text
        shot(page, dest, '10-stopped.png')
        assert not errors, errors
    finally:
        context.close()


def run_insufficient(browser, origin, dest, mode, width, height, dpr):
    spec = MODES[mode]
    buffer_px = 401 * dpr
    dest.mkdir(parents=True)
    context = browser.new_context(viewport={'width': width, 'height': height},
                                  device_scale_factor=dpr)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
    try:
        page.goto(origin + '/' + spec['url'])
        calibrate(page, buffer_px)
        practice(page, mode)
        targets = []
        for index in range(len(RESPONSES)):
            activate(page, '#trial-start')
            phase(page, 'first')
            phase(page, 'second')
            _, record = stored(page, spec['prefix'])
            trial = record['trial']
            target = trial['plan']['target']
            targets.append(target)
            key = answer_key(mode, target, True)
            answer_prompt(page, mode)
            if index == 0:
                # Double-submit the same response; only one attempt may commit.
                page.keyboard.press(key)
                page.keyboard.press(key)
            else:
                page.keyboard.press(key)
            wait_stored(
                page, spec['prefix'],
                f'trial.accepted_responses === {index + 1} && trial.attempts.length === {index + 1}',
                timeout=3500)
            if index == 0:
                _, first = stored(page, spec['prefix'])
                assert len(first['trial']['attempts']) == 1
                assert first['trial']['accepted_responses'] == 1
        _, record = stored(page, spec['prefix'])
        trial = record['trial']
        assert trial['staircase']['session']['stop_reason'] == 'ValidTrialLimit'
        assert trial['staircase']['session']['reversal_count'] == 0
        assert trial['accepted_responses'] == 12
        assert trial['attempts'][-1]['outcome'][0] == 'Valid'
        expect(page.locator('#trial-phase')).to_have_text('已结束')
        activate(page, '#trial-history')
        page.wait_for_function('!document.fullscreenElement')
        expect(page.locator('#session-phase-status')).to_have_text('已结束')
        expect(page.locator('#session-result')).to_contain_text('阈值缺失：可用的反转次数不足')
        key, _ = stored(page, spec['prefix'])
        json_path = download(page, dest, spec, 'json')
        csv_path = download(page, dest, spec, 'csv')
        obj = json.loads(json_path.read_text())
        validate_insufficient_json(spec, obj, key, targets, width, height, dpr)
        csv_text = csv_path.read_text()
        assert len(csv_text.splitlines()) == 13, csv_text
        assert 'insufficient_reversals' in csv_text
        assert 'InsufficientReversals' in csv_text
        assert 'ValidTrialLimit' in csv_text
        assert 'threshold_deg' not in csv_text
        shot(page, dest, '10-insufficient.png')
        assert not errors, errors
    finally:
        context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--stamp', type=Path)
    args = parser.parse_args()
    stamp = json.loads(args.stamp.read_text()) if args.stamp else None
    args.destination.mkdir(parents=True)
    server = ThreadingHTTPServer(
        ('127.0.0.1', 0), partial(Handler, directory=str(args.root)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    origin = f'http://127.0.0.1:{server.server_port}'
    try:
        with headless_browser() as browser:
            for mode in MODES:
                zero_dest = args.destination / mode / '1440x900-dpr1-zero-valid'
                run_zero_valid(browser, origin, zero_dest, mode, 1440, 900, 1)
                print(f'{mode} zero-valid/interrupt: ok', flush=True)
                insuff_dest = args.destination / mode / '1440x900-dpr1-insufficient'
                run_insufficient(browser, origin, insuff_dest, mode, 1440, 900, 1)
                print(f'{mode} max-valid/insufficient: ok', flush=True)
    finally:
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    main()
