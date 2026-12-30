"""Headless browser regression for the four full adaptive Lab modes."""
import argparse
import copy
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

from full_mode_reference import (
    config_matches,
    expected_csv_header,
    flip_bool_text,
    mutate_csv,
    verify_csv,
    verify_json,
)

RESPONSES = [True, True, True, False, True, True, True]


def full_config(start, minimum, maximum, domain):
    if domain == 'geometric':
        return {
            'start_level': start, 'min_level': minimum, 'max_level': maximum,
            'step_domain': 'geometric', 'decrease_ratio': 0.8,
            'increase_ratio': 1.25, 'target_reversals': 2,
            'max_valid_trials': 12, 'discard_initial_reversals': 0,
            'min_used_reversals': 2,
        }
    return {
        'start_level': start, 'min_level': minimum, 'max_level': maximum,
        'step_domain': 'linear', 'decrease_step': 0.1, 'increase_step': 0.1,
        'target_reversals': 2, 'max_valid_trials': 12,
        'discard_initial_reversals': 0, 'min_used_reversals': 2,
    }


def linear_config(start, minimum, maximum, step):
    return {
        'start_level': start, 'min_level': minimum, 'max_level': maximum,
        'step_domain': 'linear', 'decrease_step': step,
        'increase_step': step, 'target_reversals': 2,
        'max_valid_trials': 12, 'discard_initial_reversals': 0,
        'min_used_reversals': 2,
    }


MODES = {
    'clear-full': {
        'url': '?mode=clear-full&session=a',
        'prefix': 'gabor-sight:clear:full:v1:a:',
        'protocol': 'clear_image_2ifc_full_v1',
        'protocol_version': None,
        'download': 'gabor-sight-clear-full-session-a',
        'result_text': '清晰图像实验结果',
        'kind': 'clear',
        'condition_protocol': None,
        'config': full_config(0.4, 0.02, 1.0, 'geometric'),
        'unit': 'relative_increment',
        'frequency': 2.0,
        'seed': 1,
        'threshold': math.sqrt(0.32 * 0.4),
    },
    'center-contrast-full': {
        'url': '?mode=triplet&protocol=contrast-full&session=a',
        'prefix': 'gabor-sight:triplet_center_contrast_2ifc_full_v1:v1:a:',
        'protocol': 'triplet_center_contrast_2ifc_full_v1',
        'protocol_version': 1,
        'download': 'gabor-sight-triplet_center_contrast_2ifc_full_v1-session-a',
        'result_text': '三图实验 · 固定间距测中心对比度结果',
        'kind': 'triplet',
        'condition_protocol': 'CenterContrastFull',
        'config': linear_config(0.4, 0.1, 0.9, 0.1),
        'unit': 'michelson_ratio',
        'frequency': 6.0,
        'seed': 2147483646,
        'threshold': math.sqrt(0.3 * 0.4),
    },
    'spacing-full': {
        'url': '?mode=triplet&protocol=spacing-full&session=a',
        'prefix': 'gabor-sight:triplet_flanker_spacing_2ifc_full_v1:v1:a:',
        'protocol': 'triplet_flanker_spacing_2ifc_full_v1',
        'protocol_version': 1,
        'download': 'gabor-sight-triplet_flanker_spacing_2ifc_full_v1-session-a',
        'result_text': '三图实验 · 固定对比度调间距结果',
        'kind': 'triplet',
        'condition_protocol': 'FlankerSpacingFull',
        'config': linear_config(3.0, 2.0, 8.0, 0.5),
        'unit': 'lambda',
        'frequency': 6.0,
        'seed': 2147483646,
        'threshold': math.sqrt(2.5 * 3.0),
    },
    'control-full': {
        'url': '?mode=triplet&protocol=control-full&session=a',
        'prefix': 'gabor-sight:triplet_unflanked_control_2ifc_full_v1:v1:a:',
        'protocol': 'triplet_unflanked_control_2ifc_full_v1',
        'protocol_version': 1,
        'download': 'gabor-sight-triplet_unflanked_control_2ifc_full_v1-session-a',
        'result_text': '单图实验 · 三图匹配对照结果',
        'kind': 'triplet',
        'condition_protocol': 'UnflankedControlFull',
        'config': linear_config(0.4, 0.1, 0.9, 0.1),
        'unit': 'michelson_ratio',
        'frequency': 6.0,
        'seed': 2147483646,
        'threshold': math.sqrt(0.3 * 0.4),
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


def calibrate(page, buffer_px, distance=500):
    activate(page, '#enter')
    expect(page.locator('#card-width')).to_be_focused()
    page.wait_for_function('document.hasFocus() && !!document.fullscreenElement')
    slider = page.locator('#card-width')
    current = int(slider.input_value())
    for _ in range(abs(401 - current)):
        page.keyboard.press('ArrowRight' if 401 > current else 'ArrowLeft')
    page.keyboard.press('Tab')
    expect(page.locator('#distance')).to_be_focused()
    page.keyboard.type(str(distance))
    page.keyboard.press('Tab')
    expect(page.locator('#confirm')).to_be_focused()
    page.keyboard.press('Enter')
    expect(page.locator('#result')).to_contain_text(
        f'{buffer_px} 缓冲像素，视距 {distance} mm')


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
    if MODES[mode]['kind'] == 'clear':
        expect(page.locator('.clear-answer')).to_contain_text(
            '哪段对比度更高？', timeout=3500)
    else:
        expect(page.locator('#trial-status')).to_contain_text(
            '按 1 选择时段 01，按 2 选择时段 02。', timeout=3500)


def answer_key(mode, target, correct):
    if MODES[mode]['kind'] == 'clear':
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
    expect(page.locator('#trial-phase')).to_have_text('尚未开始')


def formal(page, mode, dest):
    spec = MODES[mode]
    plan_ids = []
    for index, correct in enumerate(RESPONSES):
        activate(page, '#trial-start')
        phase(page, 'first')
        phase(page, 'second')
        if index == 0:
            expect(page.locator('#trial-phase')).to_have_text('正式训练中')
        current = stored(page, spec['prefix'])
        assert current is not None, 'checkpoint missing during formal attempt'
        key, record = current
        trial = record['trial']
        assert trial['plan']['id'] == index + 1, trial['plan']['id']
        target = trial['plan']['target']
        plan_ids.append(target)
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
    expect(page.locator('#trial-phase')).to_have_text('已结束')
    activate(page, '#trial-history')
    page.wait_for_function('!document.fullscreenElement')
    expect(page.locator('#session-phase-status')).to_have_text('已结束')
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


def verify_csv_row_consistency(spec, csv_text, obj, buffer_px):
    """The detailed CSV/JSON cross-check lives in full_mode_reference."""
    rows_header = csv_text.splitlines()[0].split(',')
    assert rows_header == expected_csv_header(spec), rows_header
    # CSV is parsed strictly by verify_csv; here only assert the expected
    # calibration value appears in every row.
    assert csv_text.count(',500,') >= len(RESPONSES)


def json_rejections(spec, obj, plan_targets, key, stamp, width, height, dpr):
    def rejects(label, mutate):
        bad = copy.deepcopy(obj)
        mutate(bad)
        try:
            verify_json(spec, bad, plan_targets, key, stamp, width, height, dpr)
        except AssertionError:
            return
        raise AssertionError(f'JSON mutation accepted: {label}')

    result = 'result'
    trial = 'checkpoint.trial'
    attempt0 = 'checkpoint.trial.attempts.0'

    def set_path(path, value):
        def mutate(target):
            node = target
            parts = path.split('.')
            for part in parts[:-1]:
                node = node[int(part)] if isinstance(node, list) else node[part]
            last = parts[-1]
            if isinstance(node, list):
                node[int(last)] = value
            else:
                node[last] = value
        return mutate

    def bump(path, delta):
        def mutate(target):
            node = target
            parts = path.split('.')
            for part in parts[:-1]:
                node = node[int(part)] if isinstance(node, list) else node[part]
            last = parts[-1]
            key_name = int(last) if isinstance(node, list) else last
            node[key_name] = node[key_name] + delta
        return mutate

    def flip(path):
        def mutate(target):
            node = target
            parts = path.split('.')
            for part in parts[:-1]:
                node = node[int(part)] if isinstance(node, list) else node[part]
            last = parts[-1]
            key_name = int(last) if isinstance(node, list) else last
            node[key_name] = not node[key_name]
        return mutate

    for path in ('export_version', 'checkpoint.version', 'checkpoint.slot',
                 'checkpoint.protocol_version'):
        if path == 'checkpoint.slot':
            rejects(path, set_path(path, 'b'))
        elif path == 'checkpoint.protocol_version':
            value = 1 if spec['protocol_version'] is None else None
            rejects(path, set_path(path, value))
        else:
            rejects(path, set_path(path, 2))
    rejects('protocol', set_path('protocol', 'wrong_protocol'))

    for field, value in (
        ('valid_count', 6), ('invalid_count', 1), ('frequency_cpd', 3.0),
        ('stop_reason', 'user_stopped'),
        ('threshold_reason', 'insufficient_reversals'),
        ('estimate_reason', 'InsufficientReversals'),
        ('threshold_unit', 'deg'),
        ('staircase_algorithm_version', 'wrong'),
        ('staircase_stop_reason', 'ValidTrialLimit'),
        ('reversal_count', 3), ('used_reversal_count', 1),
        ('bound_hit_count', 1),
    ):
        rejects(f'result.{field}', set_path(f'{result}.{field}', value))
    rejects('result.threshold', bump(f'{result}.threshold', 0.0001))
    rejects('result.log10_sd', bump(f'{result}.log10_sd', 0.001))
    for field, value in (
        ('contrast_sensitivity_unit', 'wrong'),
        ('contrast_sensitivity_source',
         f'pu-007/gaborsight-science@0.5.0/photometry.contrast_sensitivity'),
        ('contrast_sensitivity_reason',
         'threshold_missing'
         if obj['result'].get('contrast_sensitivity_reason') != 'threshold_missing'
         else 'estimated'),
    ):
        rejects(f'result.{field}', set_path(f'{result}.{field}', value))
    if obj['result'].get('contrast_sensitivity') is None:
        rejects('result.contrast_sensitivity added',
                set_path(f'{result}.contrast_sensitivity', 1.0))
    else:
        rejects('result.contrast_sensitivity',
                bump(f'{result}.contrast_sensitivity', 0.01))

    for field in ('start_level', 'min_level', 'max_level'):
        rejects(f'config.{field}', bump(f'{result}.staircase_config.{field}', 0.01))
    for field in ('target_reversals', 'max_valid_trials',
                  'discard_initial_reversals', 'min_used_reversals'):
        rejects(f'config.{field}', bump(f'{result}.staircase_config.{field}', 1))
    rejects('config.step_domain',
            set_path(f'{result}.staircase_config.step_domain',
                     'linear' if spec['config']['step_domain'] == 'geometric'
                     else 'geometric'))
    for field in ('decrease_ratio', 'increase_ratio',
                  'decrease_step', 'increase_step'):
        if field not in spec['config']:
            continue
        if spec['config'][field] is None:
            rejects(f'config.{field}',
                    set_path(f'{result}.staircase_config.{field}', 0.5))
        else:
            rejects(f'config.{field}',
                    bump(f'{result}.staircase_config.{field}', 0.01))

    for field, value in (
        ('version', '0.0.0'), ('kind', 'workspace'), ('sha256', '0' * 64),
    ):
        rejects(f'science_package.{field}',
                set_path(f'{trial}.plan.source.science_package.{field}', value))
    rejects('source.algorithm_version',
            set_path(f'{trial}.plan.source.algorithm_version', 'wrong'))
    rejects('source.random_states[0]',
            set_path(f'{trial}.plan.source.random_states.0', '999'))
    for field in ('version', 'kind', 'sha256'):
        value = {'version': '0.0.0', 'kind': 'workspace',
                 'sha256': '0' * 64}[field]
        rejects(f'attempt0.source.{field}',
                set_path(f'{attempt0}.source.science_package.{field}', value))

    rejects('plan_snapshot.id', bump(f'{attempt0}.plan_snapshot.id', 1))
    rejects('plan_snapshot.target',
            set_path(f'{attempt0}.plan_snapshot.target', 'Second'
                     if obj['checkpoint']['trial']['attempts'][0]['target'] == 'First'
                     else 'First'))
    rejects('plan_snapshot.contrast',
            bump(f'{attempt0}.plan_snapshot.contrast', 0.01))
    rejects('plan_snapshot.stimulus_ms',
            bump(f'{attempt0}.plan_snapshot.stimulus_ms', 1))
    if spec['kind'] == 'clear':
        for field, delta in (
            ('reference_contrast', 0.01), ('first_contrast', 0.01),
            ('second_contrast', 0.01),
        ):
            rejects(f'clear_stimulus.{field}',
                    bump(f'{attempt0}.plan_snapshot.clear_stimulus.{field}',
                         delta))
        rejects('result.reference_source',
                set_path(f'{result}.reference_source', 'fixed_demo_reference'))
        rejects('result.max_valid_trials',
                set_path(f'{result}.max_valid_trials', 4))
        rejects('result.step_domain',
                set_path(f'{result}.step_domain', 'linear'))
        rejects('result.stimulus_geometry',
                bump(f'{result}.stimulus_geometry.sigma_u_deg', 0.01))
        rejects('result.threshold_deg added',
                set_path(f'{result}.threshold_deg', 1.0))
    else:
        condition0 = obj['checkpoint']['trial']['attempts'][0]['plan_snapshot']['triplet']
        for field, value in (
            ('protocol', 'CenterContrast'),
            ('frequency_cpd', 5.0), ('sigma_u_deg', 0.3),
            ('sigma_v_deg', 0.3), ('direction_deg', 10.0),
            ('phase_deg', 10.0), ('support_radius_deg', 0.7),
            ('axis', 'vertical'), ('background_linear', 0.4),
            ('quantization', 'bayer4'),
        ):
            rejects(f'condition.{field}',
                    set_path(f'{attempt0}.plan_snapshot.triplet.{field}', value))
        if condition0.get('flank_contrast') is None:
            rejects('condition.flank_contrast',
                    set_path(f'{attempt0}.plan_snapshot.triplet.flank_contrast',
                             0.2))
        else:
            rejects('condition.flank_contrast',
                    set_path(f'{attempt0}.plan_snapshot.triplet.flank_contrast',
                             condition0['flank_contrast'] + 0.1))
        spacing = condition0.get('spacing')
        if spacing is None:
            rejects('condition.spacing',
                    set_path(f'{attempt0}.plan_snapshot.triplet.spacing',
                             {'value': 3.0, 'unit': 'sigma',
                              'center_to_flanker_deg': 0.6,
                              'flanker_span_deg': 1.2}))
        else:
            for field, value in (
                ('value', spacing['value'] + 0.1),
                ('unit', 'sigma' if spacing['unit'] == 'lambda' else 'lambda'),
                ('center_to_flanker_deg',
                 spacing['center_to_flanker_deg'] + 0.01),
                ('flanker_span_deg', spacing['flanker_span_deg'] + 0.01),
            ):
                rejects(f'spacing.{field}',
                        set_path(f'{attempt0}.plan_snapshot.triplet.spacing.{field}',
                                 value))
        rejects('layout.center.x_deg',
                bump(f'{attempt0}.layout.center.x_deg', 0.1))
        rejects('layout.output.width_px',
                bump(f'{attempt0}.layout.output.width_px', 1))
        if obj['checkpoint']['trial']['attempts'][0]['layout'].get('left') is not None:
            rejects('layout.left.x_deg',
                    bump(f'{attempt0}.layout.left.x_deg', 0.1))
        rejects('result.reference_source added',
                set_path(f'{result}.reference_source', 'fixed_protocol_reference'))
        if spec['condition_protocol'] == 'FlankerSpacingFull':
            rejects('result.threshold_deg',
                    bump(f'{result}.threshold_deg', 0.01))
        else:
            rejects('result.threshold_deg added',
                    set_path(f'{result}.threshold_deg', 1.0))

    cursor_before = int(
        obj['checkpoint']['trial']['attempts'][0]['staircase_before']['cursor'])
    for field, value in (
        ('cursor', str(cursor_before + 1)),
        ('streak', 1), ('contrast', 0.8),
    ):
        rejects(f'staircase_before.{field}',
                set_path(f'{attempt0}.staircase_before.{field}', value))
    if obj['checkpoint']['trial']['attempts'][0]['staircase_before'].get('spacing_lambda') is None:
        rejects('staircase_before.spacing_lambda',
                set_path(f'{attempt0}.staircase_before.spacing_lambda', 2.5))
    else:
        rejects('staircase_before.spacing_lambda',
                bump(f'{attempt0}.staircase_before.spacing_lambda', 0.1))
    rejects('staircase_before.session.valid_count',
            bump(f'{attempt0}.staircase_before.session.valid_count', 1))
    rejects('staircase_before.session.reversal_count',
            bump(f'{attempt0}.staircase_before.session.reversal_count', 1))
    rejects('staircase_before.session.bound_hit_count',
            bump(f'{attempt0}.staircase_before.session.bound_hit_count', 1))
    rejects('staircase_before.session.responses',
            set_path(f'{attempt0}.staircase_before.session.responses', [False]))
    rejects('staircase_before.session.stop_reason',
            set_path(f'{attempt0}.staircase_before.session.stop_reason',
                     'ValidTrialLimit'))
    rejects('staircase_after.session.config.start_level',
            bump(f'{attempt0}.staircase_after.session.config.start_level', 0.01))
    rejects('staircase_after.session.stop_reason',
            set_path(f'{attempt0}.staircase_after.session.stop_reason',
                     'ValidTrialLimit'))
    rejects('attempt.step', bump(f'{attempt0}.step', 0.01))
    rejects('attempt.session_step',
            set_path(f'{attempt0}.session_step',
                     'Hold' if obj['checkpoint']['trial']['attempts'][0]['session_step'] != 'Hold'
                     else 'Increase'))
    rejects('attempt.session_moved', flip(f'{attempt0}.session_moved'))
    rejects('attempt.session_reversal', flip(f'{attempt0}.session_reversal'))
    rejects('attempt.outcome',
            set_path(f'{attempt0}.outcome',
                     ['Valid', 'Second'
                      if obj['checkpoint']['trial']['attempts'][0]['selected'] == 'First'
                      else 'First']))
    rejects('attempt.selected',
            set_path(f'{attempt0}.selected',
                     'Second' if obj['checkpoint']['trial']['attempts'][0]['selected'] == 'First'
                     else 'First'))
    rejects('attempt.calibration.card_buffer_px',
            bump(f'{attempt0}.calibration.card_buffer_px', 1))
    rejects('attempt.calibration.distance_mm',
            bump(f'{attempt0}.calibration.distance_mm', 1))
    rejects('attempt.calibration.width_css_px',
            bump(f'{attempt0}.calibration.width_css_px', 1))
    if spec['kind'] == 'clear':
        rejects('attempt.layout added',
                set_path(f'{attempt0}.layout', {}))
    rejects('attempt.artifact source sha',
            set_path(f'{attempt0}.source.science_package.sha256', '0' * 64))


def csv_rejections(spec, csv_text, obj, key, stamp, width, height, dpr):
    header = expected_csv_header(spec)
    json_columns = {
        'condition_json', 'layout_json', 'plan_json', 'timing_json',
        'staircase_config_json',
    }
    numeric_columns = {
        'plan', 'attempt', 'draw_before', 'draw_after', 'cursor_before',
        'streak_before', 'contrast_before', 'cursor_after', 'streak_after',
        'contrast_after', 'relative_increment_before',
        'relative_increment_after', 'relative_increment',
        'applied_level_step', 'stimulus_contrast',
        'card_mm', 'card_buffer_px', 'distance_mm', 'width_css_px',
        'height_css_px', 'width_buffer_px', 'height_buffer_px', 'response_ms',
        'calibration_epoch', 'frequency_cpd', 'session_valid_count',
        'session_reversal_count', 'session_bound_hit_count',
        'used_reversal_count', 'threshold', 'log10_sd', 'spacing_input',
        'center_to_flanker_deg', 'flanker_span_deg',
        'spacing_before_lambda', 'spacing_after_lambda',
        'reference_contrast', 'first_contrast', 'second_contrast',
        'max_valid_trials', 'protocol_version',
    }
    bool_columns = {
        'first_has_center', 'second_has_center', 'transition_moved',
        'transition_reversal',
    }
    rows = csv_rows(csv_text)
    for row_index in (0, len(RESPONSES) - 1):
        for column in header:
            current = rows[row_index][column]
            if column in json_columns:
                bad_value = '{}'
            elif column in bool_columns:
                bad_value = flip_bool_text(current)
            elif column in numeric_columns:
                if not current:
                    bad_value = '1'
                elif '.' in current or 'e' in current.lower():
                    bad_value = repr(float(current) + 0.01)
                else:
                    bad_value = str(int(current) + 1)
            else:
                bad_value = current + 'x'
            bad_csv = mutate_csv(csv_text, row_index, column, bad_value)
            try:
                verify_csv(spec, bad_csv, obj, key, stamp, width, height, dpr)
            except AssertionError:
                continue
            raise AssertionError(
                f'CSV mutation accepted: row {row_index} column {column}'
            )


def csv_rows(text):
    return list(csv.DictReader(io.StringIO(text)))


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
        page.goto(origin + '/' + spec['url'])
        card = page.locator('.training-task-card')
        expect(card).to_be_visible()
        expect(card).to_contain_text('当前任务')
        expect(card).to_contain_text('如何回答')
        assert card.locator('.training-howto p').inner_text().strip()
        expect(page.locator('#session-phase-status')).to_have_text(
            '尚未开始 · 请先全屏校准')
        expect(page.locator('#session-result')).to_have_count(0)
        assert page.get_by_role('button', name='导出 JSON').count() == 0
        assert page.locator('#export-unavailable').count() == 0
        assert stored(page, spec['prefix']) is None
        shot(page, dest, '00-entry.png')
        calibrate(page, buffer_px)
        expect(page.locator('#trial-phase')).to_have_text('等待练习')
        practice(page, mode)
        plan_targets, key = formal(page, mode, dest)
        if stamp:
            assert key.endswith(f":registry:{stamp['sha256']}"), key
        shot(page, dest, '10-result.png')
        json_path = download(page, dest, spec, 'json')
        csv_path = download(page, dest, spec, 'csv')
        obj = json.loads(json_path.read_text())
        verify_json(spec, obj, plan_targets, key, stamp, width, height, dpr)
        csv_text = csv_path.read_text()
        verify_csv(spec, csv_text, obj, key, stamp, width, height, dpr)
        verify_csv_row_consistency(spec, csv_text, obj, buffer_px)
        json_rejections(spec, obj, plan_targets, key, stamp, width, height, dpr)
        csv_rejections(spec, csv_text, obj, key, stamp, width, height, dpr)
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
