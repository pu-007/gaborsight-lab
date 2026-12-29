"""Headless browser regression for the full adaptive clear-image and triplet modes."""
import argparse
import csv
import io
import json
import math
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from browser import headless_browser
from playwright.sync_api import expect

RESPONSES = [True, True, True, False, True, True, True]

MODES = {
    'clear-full': {
        'prefix': 'gabor-sight:clear:full:v1:a:',
        'protocol': 'clear_image_2ifc_full_v1',
        'download': 'gabor-sight-clear-full-session-a',
        'result_text': '清晰图像实验结果',
        'config': {
            'start_level': 0.4, 'min_level': 0.02, 'max_level': 1.0,
            'step_domain': 'geometric', 'decrease_ratio': 0.8,
            'increase_ratio': 1.25, 'target_reversals': 2,
            'max_valid_trials': 12, 'discard_initial_reversals': 0,
            'min_used_reversals': 2,
        },
        'unit': 'relative_increment',
        'threshold': math.sqrt(0.32 * 0.4),
    },
    'spacing-full': {
        'prefix': 'gabor-sight:triplet_flanker_spacing_2ifc_full_v1:v1:a:',
        'protocol': 'triplet_flanker_spacing_2ifc_full_v1',
        'download': 'gabor-sight-triplet_flanker_spacing_2ifc_full_v1-session-a',
        'result_text': '三图实验 · 固定对比度调间距结果',
        'config': {
            'start_level': 3.0, 'min_level': 2.0, 'max_level': 8.0,
            'step_domain': 'linear', 'decrease_step': 0.5,
            'increase_step': 0.5, 'target_reversals': 2,
            'max_valid_trials': 12, 'discard_initial_reversals': 0,
            'min_used_reversals': 2,
        },
        'unit': 'lambda',
        'threshold': math.sqrt(2.5 * 3.0),
    },
}


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def shot(page, dest, name):
    page.screenshot(path=dest / name, full_page=True)


def tab_to(page, target):
    for _ in range(40):
        if target.evaluate('node => node === document.activeElement'):
            return
        page.keyboard.press('Tab')
    expect(target).to_be_focused()


def activate(page, selector):
    target = page.locator(selector)
    tab_to(page, target)
    page.keyboard.press('Enter')


def calibrate(page, buffer_px):
    activate(page, '#enter')
    expect(page.locator('#card-width')).to_be_focused()
    page.wait_for_function('document.hasFocus() && !!document.fullscreenElement')
    slider = page.locator('#card-width')
    current = int(slider.input_value())
    for _ in range(abs(401 - current)):
        page.keyboard.press('ArrowRight' if 401 > current else 'ArrowLeft')
    page.keyboard.press('Tab')
    expect(page.locator('#distance')).to_be_focused()
    page.keyboard.type('500')
    page.keyboard.press('Tab')
    expect(page.locator('#confirm')).to_be_focused()
    page.keyboard.press('Enter')
    expect(page.locator('#result')).to_contain_text(
        f'{buffer_px} 缓冲像素，视距 500 mm')


def phase(page, name):
    page.wait_for_function(
        "name => document.querySelector('#surface')?.dataset.trialPhase === name",
        arg=name, timeout=4000)


def stored(page, prefix):
    value = page.evaluate(
        "prefix => { for (const k of Object.keys(localStorage)) if (k.startsWith(prefix)) "
        "return [k, localStorage.getItem(k)]; return null }", prefix)
    return None if value is None else (value[0], json.loads(value[1]))


def answer_prompt(page, mode):
    if mode == 'clear-full':
        expect(page.locator('.clear-answer')).to_contain_text(
            '哪段对比度更高？', timeout=3500)
    else:
        expect(page.locator('#trial-status')).to_contain_text(
            '按 1 选择时段 01，按 2 选择时段 02。', timeout=3500)


def answer_key(mode, target, correct):
    if mode == 'clear-full':
        good, bad = ('ArrowLeft', 'ArrowRight') if target == 'First' else (
            'ArrowRight', 'ArrowLeft')
    else:
        good, bad = ('1', '2') if target == 'First' else ('2', '1')
    return good if correct else bad


def practice(page, mode):
    activate(page, '#trial-practice')
    phase(page, 'first')
    phase(page, 'second')
    answer_prompt(page, mode)
    page.keyboard.press('1')
    expect(page.locator('#trial-status')).to_contain_text('练习完成', timeout=3500)
    assert stored(page, MODES[mode]['prefix']) is None


def formal(page, mode, dest):
    spec = MODES[mode]
    plan_ids = []
    for index, correct in enumerate(RESPONSES):
        activate(page, '#trial-start')
        phase(page, 'first')
        phase(page, 'second')
        current = stored(page, spec['prefix'])
        assert current is not None, 'checkpoint missing during formal attempt'
        key, record = current
        trial = record['trial']
        assert trial['plan']['id'] == index + 1, trial['plan']['id']
        target = trial['plan']['target']
        plan_ids.append(target)
        if mode == 'spacing-full':
            condition = trial['plan']['triplet']
            assert condition['protocol'] == 'FlankerSpacingFull'
            assert condition['spacing']['unit'] == 'lambda'
            assert trial['plan']['contrast'] == 0.4
        else:
            assert trial['plan']['clear_stimulus'] is not None
        answer_prompt(page, mode)
        page.keyboard.press(answer_key(mode, target, correct))
        page.wait_for_function(
            "args => { const [prefix, count] = args; for (const k of Object.keys(localStorage)) "
            "if (k.startsWith(prefix)) { const t = JSON.parse(localStorage.getItem(k)).trial; "
            "return t.accepted_responses === count && t.attempts.length === count; } return false }",
            arg=[spec['prefix'], index + 1], timeout=3500)
    current = stored(page, spec['prefix'])
    assert current is not None
    key, record = current
    trial = record['trial']
    assert trial.get('next_plan') is None
    assert trial['staircase']['session']['stop_reason'] == 'ReversalTarget'
    assert trial['accepted_responses'] == len(RESPONSES)
    assert ':registry:' in key, key
    activate(page, '#trial-history')
    page.wait_for_function('!document.fullscreenElement')
    expect(page.locator('#session-result')).to_contain_text(spec['result_text'])
    expect(page.locator('#session-result')).to_contain_text('阈值估计')
    return plan_ids, key


def download(page, dest, spec, extension):
    button = page.get_by_role('button', name=f'导出 {extension.upper()}')
    tab_to(page, button)
    with page.expect_download() as pending:
        page.keyboard.press('Enter')
    item = pending.value
    assert item.suggested_filename == f"{spec['download']}.{extension}"
    path = dest / f"{spec['download']}.{extension}"
    item.save_as(path)
    return path


def simulate(config, responses):
    level = config['start_level']
    streak = 0
    last_direction = None
    reversals = []
    bound_hits = 0
    stop = None
    states = []
    for correct in responses:
        if stop is not None:
            break
        before = level
        if correct:
            if streak == 2:
                streak = 0
                step = 'Decrease'
            else:
                streak += 1
                step = 'Hold'
        else:
            streak = 0
            step = 'Increase'
        moved = False
        reversal = False
        if step == 'Decrease':
            raw = (level * config['decrease_ratio'] if config['step_domain'] == 'geometric'
                   else level - config['decrease_step'])
        elif step == 'Increase':
            raw = (level * config['increase_ratio'] if config['step_domain'] == 'geometric'
                   else level + config['increase_step'])
        else:
            raw = level
        if step != 'Hold':
            if raw <= config['min_level'] or raw >= config['max_level']:
                bound_hits += 1
            level = min(max(raw, config['min_level']), config['max_level'])
            moved = level != before
            if moved:
                if last_direction is not None and step != last_direction:
                    reversals.append(before)
                    reversal = True
                last_direction = step
        states.append((before, level, step, moved, reversal))
        if len(reversals) >= config['target_reversals']:
            stop = 'ReversalTarget'
        elif len(states) >= config['max_valid_trials']:
            stop = 'ValidTrialLimit'
    used = reversals[config['discard_initial_reversals']:]
    if not responses:
        return states, reversals, stop, None, None, 'NoValidResponses'
    if stop is None:
        return states, reversals, stop, None, None, 'NotStopped'
    if bound_hits >= len(states) - len(states) // 2:
        return states, reversals, stop, None, None, 'BoundDominated'
    if len(used) < config['min_used_reversals']:
        return states, reversals, stop, None, None, 'InsufficientReversals'
    logs = [math.log10(value) for value in used]
    mean = sum(logs) / len(logs)
    threshold = 10 ** mean
    sd = None if len(logs) < 2 else math.sqrt(
        sum((x - mean) ** 2 for x in logs) / (len(logs) - 1))
    return states, reversals, stop, threshold, sd, 'Estimated'


def close(a, b, tol=1e-9):
    return a is not None and b is not None and abs(a - b) <= tol * max(1.0, abs(b))


def config_matches(actual, expected):
    for key, value in expected.items():
        if value is None:
            assert actual.get(key) is None, (key, actual.get(key))
        else:
            assert actual.get(key) == value, (key, actual.get(key), value)
    return True


def verify_clear_json(obj, plan_targets):
    assert obj['protocol'] == MODES['clear-full']['protocol']
    trial = obj['checkpoint']['trial']
    result = obj['result']
    config = trial['staircase']['session']['config']
    expected = MODES['clear-full']['config']
    config_matches(config, expected)
    responses = [a['selected'] == a['target'] for a in trial['attempts']]
    assert responses == RESPONSES, responses
    assert [a['target'] for a in trial['attempts']] == plan_targets
    states, reversals, stop, threshold, sd, reason = simulate(expected, RESPONSES)
    assert stop == 'ReversalTarget' and reason == 'Estimated'
    for attempt, (before, after, step, moved, reversal) in zip(
            trial['attempts'], states):
        assert attempt['outcome'] == ['Valid', attempt['selected']]
        assert close(attempt['staircase_before']['contrast'], before)
        assert close(attempt['staircase_after']['contrast'], after)
        assert attempt['session_step'] == step
        assert attempt['session_moved'] == moved
        assert attempt['session_reversal'] == reversal
        assert close(attempt['step'], after - before)
    assert result['threshold_reason'] == 'estimated'
    assert result['threshold_unit'] == 'relative_increment'
    assert result['estimate_reason'] == 'Estimated'
    assert result['max_valid_trials'] == 12
    assert result['step_domain'] == 'geometric'
    assert close(result['threshold'], threshold)
    assert close(result['log10_sd'], sd)
    assert result['reversal_count'] == len(reversals)
    assert result['used_reversal_count'] == 2
    assert result['bound_hit_count'] == 0
    assert result['staircase_stop_reason'] == 'ReversalTarget'
    config_matches(result['staircase_config'], expected)
    assert obj['checkpoint'].get('protocol_version') is None


def verify_spacing_json(obj, plan_targets):
    assert obj['protocol'] == MODES['spacing-full']['protocol']
    trial = obj['checkpoint']['trial']
    result = obj['result']
    config = trial['staircase']['session']['config']
    expected = MODES['spacing-full']['config']
    config_matches(config, expected)
    responses = [a['selected'] == a['target'] for a in trial['attempts']]
    assert responses == RESPONSES, responses
    assert [a['target'] for a in trial['attempts']] == plan_targets
    states, reversals, stop, threshold, sd, reason = simulate(expected, RESPONSES)
    assert stop == 'ReversalTarget' and reason == 'Estimated'
    for attempt, (before, after, step, moved, reversal) in zip(
            trial['attempts'], states):
        assert close(attempt['staircase_before']['contrast'], 0.4)
        assert close(attempt['staircase_after']['contrast'], 0.4)
        assert close(attempt['staircase_before']['spacing_lambda'], before)
        assert close(attempt['staircase_after']['spacing_lambda'], after)
        assert attempt['session_step'] == step
        assert attempt['session_moved'] == moved
        assert attempt['session_reversal'] == reversal
        assert close(attempt['step'], after - before)
        condition = attempt['plan_snapshot']['triplet']
        assert condition['protocol'] == 'FlankerSpacingFull'
        assert close(condition['spacing']['value'], before)
        assert close(condition['spacing']['center_to_flanker_deg'], before / 6.0)
        assert attempt['plan_snapshot']['contrast'] == 0.4
    assert result['threshold_reason'] == 'estimated'
    assert result['threshold_unit'] == 'lambda'
    assert result['estimate_reason'] == 'Estimated'
    assert close(result['threshold'], threshold)
    assert close(result['threshold_deg'], threshold / 6.0)
    assert close(result['log10_sd'], sd)
    assert result['reversal_count'] == len(reversals)
    assert result['used_reversal_count'] == 2
    assert result['bound_hit_count'] == 0
    assert result['staircase_stop_reason'] == 'ReversalTarget'
    config_matches(result['staircase_config'], expected)
    assert obj['checkpoint']['protocol_version'] == 1


def verify_csv(text, mode, attempts, buffer_px):
    spec = MODES[mode]
    rows = list(csv.DictReader(io.StringIO(text)))
    assert len(rows) == len(attempts), (len(rows), len(attempts))
    for row, attempt in zip(rows, attempts):
        assert row['protocol'] == spec['protocol'], row['protocol']
        assert row['status'] == 'valid'
        assert row['session'] == 'a'
        assert row['distance_mm'] == '500'
        assert row['card_buffer_px'] == str(buffer_px)
        assert row['session_step'] == attempt['session_step']
        assert row['transition_moved'] == ('true' if attempt['session_moved'] else 'false')
        assert row['transition_reversal'] == (
            'true' if attempt['session_reversal'] else 'false')
        assert row['estimate_reason'] == 'Estimated'
        assert row['session_stop_reason'] == 'ReversalTarget'
        config_matches(json.loads(row['staircase_config_json']), spec['config'])
        if mode == 'clear-full':
            assert row['reference_source'] == 'fixed_protocol_reference'
            assert row['max_valid_trials'] == '12'
            assert 'linear_increment_step' not in row
        else:
            assert row['adjustment_unit'] == 'lambda'
            assert row['spacing_unit'] == 'lambda'
            assert row['spacing_before_lambda'] != ''
            assert row['spacing_after_lambda'] != ''
            assert row['first_has_center'] == (
                'true' if attempt['target'] == 'First' else 'false')
            assert row['second_has_center'] == (
                'true' if attempt['target'] == 'Second' else 'false')


def rejected(action):
    try:
        action()
    except AssertionError:
        return
    raise AssertionError('tampered download was accepted')


def run_mode(browser, origin, dest, mode, stamp, width, height, dpr):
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
        url = ('?mode=clear-full&session=a' if mode == 'clear-full'
               else '?mode=triplet&protocol=spacing-full&session=a')
        page.goto(origin + '/' + url)
        expect(page.locator('p').first).to_contain_text('12 次有效作答或达到 2 次反转')
        shot(page, dest, '00-entry.png')
        calibrate(page, buffer_px)
        practice(page, mode)
        plan_targets, key = formal(page, mode, dest)
        if stamp:
            assert key.endswith(f":registry:{stamp['sha256']}"), key
        shot(page, dest, '10-result.png')
        json_path = download(page, dest, spec, 'json')
        csv_path = download(page, dest, spec, 'csv')
        obj = json.loads(json_path.read_text())
        if mode == 'clear-full':
            verify_clear_json(obj, plan_targets)
        else:
            verify_spacing_json(obj, plan_targets)
        verify_csv(csv_path.read_text(), mode, obj['checkpoint']['trial']['attempts'],
                   buffer_px)
        # Tampering with a recorded threshold or protocol must be rejected.
        bad = json.loads(json_path.read_text())
        bad['result']['threshold'] = bad['result']['threshold'] + 0.0001
        if mode == 'clear-full':
            rejected(lambda: verify_clear_json(bad, plan_targets))
        else:
            rejected(lambda: verify_spacing_json(bad, plan_targets))
        bad_csv = csv_path.read_text().replace(',Estimated,', ',NoValidResponses,', 1)
        rejected(lambda: verify_csv(
            bad_csv, mode, obj['checkpoint']['trial']['attempts'], buffer_px))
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
            for width, height, dpr in [(1440, 900, 1), (1920, 1080, 2)]:
                for mode in MODES:
                    label = f'{width}x{height}-dpr{dpr}'
                    case = args.destination / mode / label
                    run_mode(browser, origin, case, mode, stamp, width, height, dpr)
                    print(f'{mode} {label}: ok', flush=True)
    finally:
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    main()
