"""Independent reference checks for the Lab full adaptive modes.

The app restore check can reject malformed checkpoints before rendering the
page. This module verifies an exported JSON/CSV pair instead: it replays the
public two-interval draw and staircase rules from the declared protocol
config, derives every replayable field, and rejects contradictions. It cannot
prove that a Science package really produced the image bytes or that the
declared protocol provenance was not forged; those remain external facts.
"""
import csv
import io
import json
import math

from contrast_reference import (
    CONTRAST_COLUMNS, assert_csv_row, assert_result,
)

ALGORITHM = 'minstd-rand-2ifc-v1'
STAIRCASE_ALGORITHM = 'staircase-session-v1'
CLEAR_REFERENCE = 0.4
CLEAR_DEFINITION = 'high = reference * (1 + delta); low = reference / (1 + delta)'
TIMING = {
    'stimulus_ms': 500.0,
    'gap_ms': 200.0,
    'response_ms': 1500.0,
    'max_frame_ms': 80.0,
    'max_lateness_ms': 80.0,
}
TRIPLET_TIMING_KEYS = (
    'first_requested_at', 'first_presented_at', 'first_due_at',
    'gap_started_at', 'gap_due_at', 'second_requested_at',
    'second_presented_at', 'second_due_at', 'response_started_at',
    'response_deadline_at', 'interrupted_at', 'responded_at',
)


def close(actual, expected, tol=1e-9):
    return (
        isinstance(actual, (int, float))
        and not isinstance(actual, bool)
        and math.isfinite(actual)
        and abs(actual - expected) <= tol * max(1.0, abs(expected))
    )


def assert_close(actual, expected, label, tol=1e-9):
    assert close(actual, expected, tol), (
        f'{label}: {actual!r} != {expected!r}'
    )


def assert_equal(actual, expected, label):
    assert actual == expected, f'{label}: {actual!r} != {expected!r}'


def int_value(value, label):
    assert not isinstance(value, bool), f'{label}: boolean is not an integer'
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            pass
    raise AssertionError(f'{label}: {value!r} is not an integer')


def assert_json_close(actual, expected, label):
    if isinstance(expected, dict):
        assert isinstance(actual, dict), f'{label}: expected object'
        assert set(actual.keys()) == set(expected.keys()), (
            f'{label}: keys differ: {sorted(actual.keys())} vs {sorted(expected.keys())}'
        )
        for key in expected:
            assert_json_close(actual[key], expected[key], f'{label}.{key}')
    elif isinstance(expected, list):
        assert isinstance(actual, list), f'{label}: expected array'
        assert len(actual) == len(expected), (
            f'{label}: length {len(actual)} != {len(expected)}'
        )
        for index, (left, right) in enumerate(zip(actual, expected)):
            assert_json_close(left, right, f'{label}[{index}]')
    elif isinstance(expected, bool) or expected is None or isinstance(expected, str):
        assert actual == expected, f'{label}: {actual!r} != {expected!r}'
    elif isinstance(expected, (int, float)):
        assert_close(actual, expected, label)
    else:
        raise AssertionError(f'{label}: unsupported expected type')


def config_matches(actual, expected):
    assert isinstance(actual, dict), 'staircase config must be an object'
    assert set(actual.keys()) == set(expected.keys()), (
        f'staircase config keys: {sorted(actual)} vs {sorted(expected)}'
    )
    for key, value in expected.items():
        if value is None:
            assert actual.get(key) is None, (key, actual.get(key))
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            assert_close(actual.get(key), value, f'staircase_config.{key}')
        else:
            assert_equal(actual.get(key), value, f'staircase_config.{key}')


def simulate(config, responses):
    """Replay the documented 3-down/1-up staircase and estimation rule."""
    level = config['start_level']
    streak = 0
    last_direction = None
    reversals = []
    bound_hits = 0
    steps = []
    stop = None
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
        bound = False
        if step == 'Hold':
            raw = before
        else:
            if config['step_domain'] == 'geometric':
                factor = (config['decrease_ratio'] if step == 'Decrease'
                          else config['increase_ratio'])
                raw = before * factor
            else:
                delta = (config['decrease_step'] if step == 'Decrease'
                         else config['increase_step'])
                raw = before - delta if step == 'Decrease' else before + delta
            if raw <= config['min_level'] or raw >= config['max_level']:
                bound_hits += 1
                bound = True
            level = min(max(raw, config['min_level']), config['max_level'])
            moved = level != before
            if moved:
                if last_direction is not None and step != last_direction:
                    reversals.append(before)
                    reversal = True
                last_direction = step
        steps.append({
            'before': before,
            'after': level,
            'before_streak': steps[-1]['after_streak'] if steps else 0,
            'after_streak': streak,
            'step': step,
            'moved': moved,
            'reversal': reversal,
            'bound': bound,
        })
        if len(reversals) >= config['target_reversals']:
            stop = 'ReversalTarget'
        elif len(steps) >= config['max_valid_trials']:
            stop = 'ValidTrialLimit'
        steps[-1]['stop'] = stop
    return {
        'steps': steps,
        'reversals': reversals,
        'bound_hits': bound_hits,
        'stop': stop,
    }


def estimate_from_sim(config, responses, sim):
    if not responses:
        return {
            'reason': 'NoValidResponses', 'threshold': None, 'sd': None,
            'used': 0,
        }
    if sim['stop'] is None:
        return {
            'reason': 'NotStopped', 'threshold': None, 'sd': None,
            'used': 0,
        }
    used = sim['reversals'][config['discard_initial_reversals']:]
    if sim['bound_hits'] >= len(responses) - len(responses) // 2:
        return {
            'reason': 'BoundDominated', 'threshold': None, 'sd': None,
            'used': len(used),
        }
    if len(used) < config['min_used_reversals']:
        return {
            'reason': 'InsufficientReversals', 'threshold': None, 'sd': None,
            'used': len(used),
        }
    logs = [math.log10(value) for value in used]
    mean = sum(logs) / len(logs)
    threshold = 10 ** mean
    sd = None if len(logs) < 2 else math.sqrt(
        sum((value - mean) ** 2 for value in logs) / (len(logs) - 1)
    )
    return {
        'reason': 'Estimated', 'threshold': threshold, 'sd': sd,
        'used': len(used),
    }


def expected_targets(seed, count):
    cursor = seed
    targets = []
    for _ in range(count):
        drawn = 48271 * cursor % 2147483647
        target = 'First' if drawn <= 1073741823 else 'Second'
        targets.append((cursor, drawn, target))
        cursor = drawn
    return targets


def prefix_info(config, sim, count):
    if count == 0:
        return {
            'level': config['start_level'],
            'streak': 0,
            'valid_count': 0,
            'reversal_count': 0,
            'bound_hit_count': 0,
            'stop_reason': None,
        }
    steps = sim['steps'][:count]
    assert len(steps) == count
    return {
        'level': steps[-1]['after'],
        'streak': steps[-1]['after_streak'],
        'valid_count': count,
        'reversal_count': sum(1 for step in steps if step['reversal']),
        'bound_hit_count': sum(1 for step in steps if step['bound']),
        'stop_reason': steps[-1]['stop'],
    }


def expected_package(stamp, key):
    suffix = key.rsplit(':registry:', 1)[1] if ':registry:' in key else None
    if stamp is not None:
        package = {
            'version': stamp['version'],
            'kind': stamp['kind'],
            'sha256': stamp['sha256'],
        }
    else:
        assert suffix is not None, f'missing registry suffix in {key}'
        package = {'version': '0.6.1', 'kind': 'registry', 'sha256': suffix}
    if suffix is not None:
        assert package['sha256'] == suffix, (
            f'package sha {package["sha256"]} != key suffix {suffix}'
        )
    return package


def verify_source(source, package, before, after, label):
    assert isinstance(source, dict), f'{label}: source must be an object'
    assert source.get('science_revision') is None, f'{label}: unexpected revision'
    actual_package = source.get('science_package')
    assert isinstance(actual_package, dict), f'{label}: missing package identity'
    assert set(actual_package.keys()) == {'version', 'kind', 'sha256'}, (
        f'{label}: package fields {sorted(actual_package)}'
    )
    for field in ('version', 'kind', 'sha256'):
        assert_equal(actual_package.get(field), package[field],
                     f'{label}.science_package.{field}')
    assert_equal(source.get('algorithm_version'), ALGORITHM,
                 f'{label}.algorithm_version')
    states = source.get('random_states')
    assert isinstance(states, list) and len(states) == 2, (
        f'{label}: random_states must have two values'
    )
    assert int_value(states[0], f'{label}.random_states[0]') == before
    assert int_value(states[1], f'{label}.random_states[1]') == after


def expected_condition(spec, level):
    if spec['kind'] != 'triplet':
        return None
    condition_protocol = spec['condition_protocol']
    if condition_protocol == 'UnflankedControlFull':
        spacing = None
        flank_contrast = None
    else:
        if condition_protocol == 'FlankerSpacingFull':
            value = level
            unit = 'lambda'
            center = value / spec['frequency']
        else:
            value = 3.0
            unit = 'sigma'
            center = 0.6
        spacing = {
            'value': value,
            'unit': unit,
            'center_to_flanker_deg': center,
            'flanker_span_deg': 2 * center,
        }
        flank_contrast = 0.2
    return {
        'protocol': condition_protocol,
        'spacing': spacing,
        'frequency_cpd': spec['frequency'],
        'sigma_u_deg': 0.2,
        'sigma_v_deg': 0.2,
        'direction_deg': 0.0,
        'phase_deg': 0.0,
        'support_radius_deg': 0.75,
        'axis': 'horizontal',
        'flank_contrast': flank_contrast,
        'background_linear': 0.5,
        'quantization': 'nearest',
    }


def omit_none_fields(value):
    if isinstance(value, dict):
        return {
            key: omit_none_fields(item) for key, item in value.items()
            if item is not None
        }
    if isinstance(value, list):
        return [omit_none_fields(item) for item in value]
    return value


def expected_clear_stimulus(level, target):
    high = CLEAR_REFERENCE * (1.0 + level)
    low = CLEAR_REFERENCE / (1.0 + level)
    first, second = (high, low) if target == 'First' else (low, high)
    return {
        'reference_contrast': CLEAR_REFERENCE,
        'first_contrast': first,
        'second_contrast': second,
    }


def expected_plan_contrast(spec, level):
    if spec['kind'] == 'triplet' and spec['condition_protocol'] == 'FlankerSpacingFull':
        return 0.4
    return level


def verify_plan_snapshot(plan, spec, level, target, index, package,
                         cursor_before, cursor_after, label):
    assert isinstance(plan, dict), f'{label}: plan must be an object'
    assert_equal(plan.get('id'), index + 1, f'{label}.id')
    assert_equal(plan.get('target'), target, f'{label}.target')
    assert_close(plan.get('contrast'), expected_plan_contrast(spec, level),
                 f'{label}.contrast')
    verify_source(plan.get('source'), package, cursor_before, cursor_after,
                  f'{label}.source')
    for field in ('moving', 'crowding', 'crowding_direction'):
        assert plan.get(field) is None, f'{label}.{field} must be null'
    for field, value in TIMING.items():
        assert_close(plan.get(field), value, f'{label}.{field}')
    if spec['kind'] == 'clear':
        assert plan.get('triplet') is None, f'{label}: clear plan has triplet'
        expected = expected_clear_stimulus(level, target)
        assert_json_close(plan.get('clear_stimulus'), expected,
                          f'{label}.clear_stimulus')
    else:
        assert plan.get('clear_stimulus') is None, f'{label}: triplet has clear'
        expected = omit_none_fields(expected_condition(spec, level))
        assert_json_close(plan.get('triplet'), expected, f'{label}.triplet')


def verify_session_record(record, spec, responses, prefix, label):
    assert isinstance(record, dict), f'{label}: session record must be an object'
    assert_equal(record.get('algorithm_version'), STAIRCASE_ALGORITHM,
                 f'{label}.algorithm_version')
    config_matches(record.get('config'), spec['config'])
    assert_equal(record.get('responses'), responses, f'{label}.responses')
    assert_equal(record.get('valid_count'), prefix['valid_count'],
                 f'{label}.valid_count')
    assert_equal(record.get('reversal_count'), prefix['reversal_count'],
                 f'{label}.reversal_count')
    assert_equal(record.get('bound_hit_count'), prefix['bound_hit_count'],
                 f'{label}.bound_hit_count')
    assert_equal(record.get('stop_reason'), prefix['stop_reason'],
                 f'{label}.stop_reason')


def verify_staircase_state(state, spec, responses, prefix, cursor, label):
    assert isinstance(state, dict), f'{label}: staircase state must be an object'
    assert int_value(state.get('cursor'), f'{label}.cursor') == cursor
    assert_equal(state.get('streak'), prefix['streak'], f'{label}.streak')
    if spec['kind'] == 'clear':
        assert_close(state.get('contrast'), prefix['level'], f'{label}.contrast')
        assert state.get('spacing_lambda') is None, f'{label}.spacing_lambda'
    elif spec['condition_protocol'] == 'FlankerSpacingFull':
        assert_close(state.get('contrast'), 0.4, f'{label}.contrast')
        assert_close(state.get('spacing_lambda'), prefix['level'],
                     f'{label}.spacing_lambda')
    else:
        assert_close(state.get('contrast'), prefix['level'], f'{label}.contrast')
        assert state.get('spacing_lambda') is None, f'{label}.spacing_lambda'
    verify_session_record(state.get('session'), spec, responses, prefix,
                          f'{label}.session')


def verify_calibration(calibration, width, height, dpr, distance=500.0):
    assert isinstance(calibration, dict), 'attempt calibration missing'
    assert_close(calibration.get('card_mm'), 85.6, 'calibration.card_mm')
    assert_close(calibration.get('card_buffer_px'), 401 * dpr,
                 'calibration.card_buffer_px')
    assert_close(calibration.get('distance_mm'), distance,
                 'calibration.distance_mm')
    assert_close(calibration.get('width_css_px'), width,
                 'calibration.width_css_px')
    assert_close(calibration.get('height_css_px'), height,
                 'calibration.height_css_px')
    assert_equal(calibration.get('width_buffer_px'), width * dpr,
                 'calibration.width_buffer_px')
    assert_equal(calibration.get('height_buffer_px'), height * dpr,
                 'calibration.height_buffer_px')


def verify_layout(layout, spec, condition, calibration, width, height, dpr):
    if spec['kind'] == 'clear':
        assert layout is None, 'clear attempt must not record a triplet layout'
        return
    assert isinstance(layout, dict), 'triplet attempt layout missing'
    center = layout.get('center')
    assert isinstance(center, dict), 'layout.center missing'
    assert_close(center.get('x_deg'), 0.0, 'layout.center.x_deg')
    assert_close(center.get('y_deg'), 0.0, 'layout.center.y_deg')
    output = layout.get('output')
    assert isinstance(output, dict), 'layout.output missing'
    if condition['spacing'] is None:
        assert layout.get('left') is None and layout.get('right') is None, (
            'unflanked layout has flankers'
        )
        assert_json_close(output, center.get('support'), 'layout.output')
        placements = [center]
    else:
        spacing = condition['spacing']
        left = layout.get('left')
        right = layout.get('right')
        assert isinstance(left, dict) and isinstance(right, dict), (
            'flanked layout missing a flanker'
        )
        assert_close(left.get('x_deg'), -spacing['center_to_flanker_deg'],
                     'layout.left.x_deg')
        assert_close(right.get('x_deg'), spacing['center_to_flanker_deg'],
                     'layout.right.x_deg')
        assert_close(left.get('y_deg'), 0.0, 'layout.left.y_deg')
        assert_close(right.get('y_deg'), 0.0, 'layout.right.y_deg')
        placements = [left, center, right]
        left_support = left['support']
        right_support = right['support']
        assert_equal(output.get('left_px'), left_support.get('left_px'),
                     'layout.output.left_px')
        assert_equal(
            output.get('width_px'),
            right_support['left_px'] + right_support['width_px']
            - left_support['left_px'],
            'layout.output.width_px',
        )
    top = min(placement['support']['top_px'] for placement in placements)
    bottom = max(
        placement['support']['top_px'] + placement['support']['height_px']
        for placement in placements
    )
    assert_equal(output.get('top_px'), top, 'layout.output.top_px')
    assert_equal(output.get('height_px'), bottom - top,
                 'layout.output.height_px')
    assert output['left_px'] >= 0 and output['top_px'] >= 0
    assert output['left_px'] + output['width_px'] <= calibration['width_buffer_px']
    assert output['top_px'] + output['height_px'] <= calibration['height_buffer_px']
    for placement in placements:
        support = placement['support']
        assert support['width_px'] > 0 and support['height_px'] > 0
        assert support['left_px'] >= output['left_px']
        assert support['top_px'] >= output['top_px']


def verify_timing(attempt, label):
    first_requested = attempt.get('first_requested_at')
    first_presented = attempt.get('first_presented_at')
    first_due = attempt.get('first_due_at')
    gap_started = attempt.get('gap_started_at')
    gap_due = attempt.get('gap_due_at')
    second_requested = attempt.get('second_requested_at')
    second_presented = attempt.get('second_presented_at')
    second_due = attempt.get('second_due_at')
    response_started = attempt.get('response_started_at')
    response_deadline = attempt.get('response_deadline_at')
    responded = attempt.get('responded_at')
    for name, value in (
        ('first_requested_at', first_requested),
        ('first_presented_at', first_presented),
        ('first_due_at', first_due),
        ('gap_started_at', gap_started),
        ('gap_due_at', gap_due),
        ('second_requested_at', second_requested),
        ('second_presented_at', second_presented),
        ('second_due_at', second_due),
        ('response_started_at', response_started),
        ('response_deadline_at', response_deadline),
        ('responded_at', responded),
    ):
        assert isinstance(value, (int, float)) and not isinstance(value, bool), (
            f'{label}.{name} missing'
        )
    assert first_presented >= first_requested
    assert_close(first_due, first_presented + TIMING['stimulus_ms'],
                 f'{label}.first_due_at')
    assert gap_started >= first_due
    assert_close(gap_due, gap_started + TIMING['gap_ms'], f'{label}.gap_due_at')
    assert second_requested >= gap_due
    assert second_presented >= second_requested
    assert_close(second_due, second_presented + TIMING['stimulus_ms'],
                 f'{label}.second_due_at')
    assert response_started >= second_due
    assert_close(response_deadline,
                 response_started + TIMING['response_ms'],
                 f'{label}.response_deadline_at')
    assert response_started <= responded < response_deadline
    assert attempt.get('interrupted_at') is None


def verify_attempt(attempt, index, spec, responses, sim, targets, package,
                   width, height, dpr):
    label = f'attempt[{index}]'
    assert is_attempt_ready(attempt, index, spec, responses, sim, targets,
                            package, width, height, dpr)


def is_attempt_ready(attempt, index, spec, responses, sim, targets, package,
                     width, height, dpr):
    label = f'attempt[{index}]'
    cursor_before, cursor_after, target = targets[index]
    before = prefix_info(spec['config'], sim, index)
    after = prefix_info(spec['config'], sim, index + 1)
    assert_equal(attempt.get('id'), index + 1, f'{label}.id')
    assert_equal(attempt.get('plan_id'), index + 1, f'{label}.plan_id')
    assert_equal(attempt.get('target'), target, f'{label}.target')
    selected = target if responses[index] else (
        'Second' if target == 'First' else 'First'
    )
    assert_equal(attempt.get('selected'), selected, f'{label}.selected')
    assert attempt.get('selected_opening') is None
    assert_equal(attempt.get('outcome'), ['Valid', selected], f'{label}.outcome')
    assert_close(attempt.get('contrast'),
                 expected_plan_contrast(spec, before['level']),
                 f'{label}.contrast')
    verify_source(attempt.get('source'), package, cursor_before, cursor_after,
                  f'{label}.source')
    plan = attempt.get('plan_snapshot')
    verify_plan_snapshot(plan, spec, before['level'], target, index, package,
                         cursor_before, cursor_after, f'{label}.plan_snapshot')
    verify_source(plan.get('source'), package, cursor_before, cursor_after,
                  f'{label}.plan_snapshot.source')
    verify_staircase_state(attempt.get('staircase_before'), spec,
                           responses[:index], before, cursor_before,
                           f'{label}.staircase_before')
    verify_staircase_state(attempt.get('staircase_after'), spec,
                           responses[:index + 1], after, cursor_after,
                           f'{label}.staircase_after')
    step = sim['steps'][index]
    assert_close(attempt.get('step'), after['level'] - before['level'],
                 f'{label}.step')
    assert_equal(attempt.get('session_step'), step['step'],
                 f'{label}.session_step')
    assert_equal(attempt.get('session_moved'), step['moved'],
                 f'{label}.session_moved')
    assert_equal(attempt.get('session_reversal'), step['reversal'],
                 f'{label}.session_reversal')
    verify_calibration(attempt.get('calibration'), width, height, dpr)
    condition = expected_condition(spec, before['level'])
    verify_layout(attempt.get('layout'), spec, condition,
                  attempt['calibration'], width, height, dpr)
    verify_timing(attempt, label)
    return True


def verify_json(spec, obj, plan_targets, key, stamp, width, height, dpr,
                package=None):
    assert isinstance(obj, dict), 'export must be an object'
    assert_equal(obj.get('export_version'), 1, 'export_version')
    assert_equal(obj.get('protocol'), spec['protocol'], 'protocol')
    checkpoint = obj.get('checkpoint')
    result = obj.get('result')
    assert isinstance(checkpoint, dict), 'checkpoint missing'
    assert isinstance(result, dict), 'result missing'
    assert_equal(checkpoint.get('version'), 1, 'checkpoint.version')
    assert_equal(checkpoint.get('slot'), 'SessionA', 'checkpoint.slot')
    assert_equal(checkpoint.get('protocol_version'), spec['protocol_version'],
                 'checkpoint.protocol_version')
    trial = checkpoint.get('trial')
    assert isinstance(trial, dict), 'trial missing'
    if package is None:
        package = expected_package(stamp, key)
    else:
        package = dict(package)
        assert set(package.keys()) == {'version', 'kind', 'sha256'}, (
            f'unexpected package fields: {sorted(package)}'
        )
        if ':registry:' in key:
            suffix = key.rsplit(':registry:', 1)[1]
            assert_equal(package['sha256'], suffix,
                         'package sha vs key suffix')
    result_version = stamp['version'] if stamp is not None else '0.6.1'
    assert_close(trial.get('frequency_cpd'), spec['frequency'],
                 'trial.frequency_cpd')
    assert_equal(trial.get('stopped'), None, 'trial.stopped')
    assert trial.get('active') is None, 'trial.active must be null'
    assert trial.get('next_plan') is None, 'trial.next_plan must be null'
    assert_equal(trial.get('stage'), 'Complete', 'trial.stage')
    assert_equal(trial.get('accepted_responses'), len(plan_targets),
                 'trial.accepted_responses')
    assert_equal(trial.get('next_attempt_id'), len(plan_targets),
                 'trial.next_attempt_id')
    attempts = trial.get('attempts')
    assert isinstance(attempts, list), 'trial.attempts missing'
    assert_equal(len(attempts), len(plan_targets), 'trial.attempts length')

    responses = [
        attempt['selected'] == attempt['target'] for attempt in attempts
    ]
    assert_equal(responses, [True, True, True, False, True, True, True],
                 'responses')
    targets = expected_targets(spec['seed'], len(plan_targets))
    assert_equal([target[2] for target in targets], plan_targets,
                 'independent two-interval targets')
    assert_equal([attempt['target'] for attempt in attempts],
                 [target[2] for target in targets], 'attempt targets')
    sim = simulate(spec['config'], responses)
    estimate = estimate_from_sim(spec['config'], responses, sim)
    assert_equal(sim['stop'], 'ReversalTarget', 'replay stop')
    assert_equal(estimate['reason'], 'Estimated', 'replay estimate')
    assert_close(spec['threshold'], estimate['threshold'], 'fixture threshold')
    assert_close(spec['threshold'], spec['threshold'], 'fixture threshold')
    for index, attempt in enumerate(attempts):
        verify_attempt(attempt, index, spec, responses, sim, targets, package,
                       width, height, dpr)

    last_plan = attempts[-1].get('plan_snapshot')
    assert_json_close(trial.get('plan'), last_plan, 'trial.plan')
    assert_json_close(trial.get('staircase'), attempts[-1].get('staircase_after'),
                      'trial.staircase')

    assert_equal(result.get('valid_count'), len(responses), 'result.valid_count')
    assert_equal(result.get('invalid_count'), 0, 'result.invalid_count')
    assert_close(result.get('frequency_cpd'), spec['frequency'],
                 'result.frequency_cpd')
    assert_equal(result.get('stop_reason'), 'reversal_target',
                 'result.stop_reason')
    assert_equal(result.get('threshold_reason'), 'estimated',
                 'result.threshold_reason')
    assert_equal(result.get('estimate_reason'), 'Estimated',
                 'result.estimate_reason')
    assert_equal(result.get('threshold_unit'), spec['unit'],
                 'result.threshold_unit')
    assert_close(result.get('threshold'), estimate['threshold'],
                 'result.threshold')
    assert_close(result.get('log10_sd'), estimate['sd'], 'result.log10_sd')
    assert_equal(result.get('reversal_count'), len(sim['reversals']),
                 'result.reversal_count')
    assert_equal(result.get('used_reversal_count'), estimate['used'],
                 'result.used_reversal_count')
    assert_equal(result.get('bound_hit_count'), sim['bound_hits'],
                 'result.bound_hit_count')
    assert_equal(result.get('staircase_algorithm_version'), STAIRCASE_ALGORITHM,
                 'result.staircase_algorithm_version')
    assert_equal(result.get('staircase_stop_reason'), 'ReversalTarget',
                 'result.staircase_stop_reason')
    config_matches(result.get('staircase_config'), spec['config'])

    if spec['kind'] == 'clear':
        assert_equal(result.get('reference_source'), 'fixed_protocol_reference',
                     'result.reference_source')
        assert_equal(result.get('staircase_variable'), 'relative_increment',
                     'result.staircase_variable')
        assert_equal(result.get('relative_increment_definition'),
                     CLEAR_DEFINITION,
                     'result.relative_increment_definition')
        assert_equal(result.get('max_valid_trials'), 12,
                     'result.max_valid_trials')
        assert_equal(result.get('step_domain'), 'geometric',
                     'result.step_domain')
        assert_json_close(result.get('stimulus_geometry'), {
            'sigma_u_deg': 0.25,
            'sigma_v_deg': 0.5,
            'direction_deg': 0,
            'phase_deg': 0,
            'background_linear': 0.5,
            'quantization': 'Nearest',
            'window_width_buffer_px': 512,
            'window_height_buffer_px': 512,
        }, 'result.stimulus_geometry')
        assert 'threshold_deg' not in result, 'clear result has threshold_deg'
    else:
        assert 'reference_source' not in result, 'triplet result has reference_source'
        if spec['condition_protocol'] == 'FlankerSpacingFull':
            assert_close(result.get('threshold_deg'),
                         estimate['threshold'] / spec['frequency'],
                         'result.threshold_deg')
        else:
            assert 'threshold_deg' not in result, (
                'non-spacing triplet result has threshold_deg'
            )
    assert_result(result, spec['kind'], spec['protocol'], result_version)
    return sim, estimate, package


def expected_csv_header(spec):
    header = [
        'session', 'plan', 'attempt', 'status', 'invalid_reason', 'target',
        'selected', 'science_revision', 'algorithm_version', 'draw_before',
        'draw_after', 'cursor_before', 'streak_before', 'contrast_before',
        'cursor_after', 'streak_after', 'contrast_after', 'requested_step',
        'stimulus_contrast', 'card_mm', 'card_buffer_px', 'distance_mm',
        'width_css_px', 'height_css_px', 'width_buffer_px',
        'height_buffer_px', 'response_ms', 'stop_reason', 'threshold_reason',
        'calibration_epoch',
    ]
    header.append('frequency_cpd')
    header += ['science_version', 'science_source_kind', 'science_package_sha256']
    if spec['kind'] == 'triplet':
        header += [
            'protocol', 'protocol_version', 'adjustment_unit', 'spacing_unit',
            'spacing_input', 'center_to_flanker_deg', 'flanker_span_deg',
            'spacing_before_lambda', 'spacing_after_lambda',
            'first_has_center', 'second_has_center', 'condition_json',
            'layout_json', 'plan_json', 'timing_json',
        ]
    if spec['kind'] == 'clear':
        header[13] = 'relative_increment_before'
        header[16] = 'relative_increment_after'
        header[17] = 'requested_increment_step'
        header[18] = 'relative_increment'
        header += [
            'protocol', 'reference_source', 'reference_contrast',
            'first_contrast', 'second_contrast',
            'relative_increment_definition', 'max_valid_trials',
        ]
    header[17] = 'applied_level_step'
    header += [
        'staircase_algorithm_version', 'session_step', 'transition_moved',
        'transition_reversal', 'session_valid_count', 'session_reversal_count',
        'session_bound_hit_count', 'session_stop_reason', 'estimate_reason',
        'threshold', 'log10_sd', 'used_reversal_count',
        'staircase_config_json',
    ] + CONTRAST_COLUMNS
    return header


def _expect_bool(row, column, expected, label):
    assert_equal(row.get(column), 'true' if expected else 'false', f'{label}.{column}')


def verify_csv(spec, text, obj, key, stamp, width, height, dpr):
    reader = csv.DictReader(io.StringIO(text))
    assert_equal(reader.fieldnames, expected_csv_header(spec), 'csv header')
    rows = list(reader)
    trial = obj['checkpoint']['trial']
    result = obj['result']
    attempts = trial['attempts']
    assert_equal(len(rows), len(attempts), 'csv row count')
    package = expected_package(stamp, key)
    responses = [
        attempt['selected'] == attempt['target'] for attempt in attempts
    ]
    targets = expected_targets(spec['seed'], len(attempts))
    sim = simulate(spec['config'], responses)
    for index, (row, attempt) in enumerate(zip(rows, attempts)):
        label = f'csv[{index}]'
        cursor_before, cursor_after, target = targets[index]
        before = prefix_info(spec['config'], sim, index)
        after = prefix_info(spec['config'], sim, index + 1)
        assert_equal(row['session'], 'a', f'{label}.session')
        assert_equal(row['plan'], str(attempt['plan_id']), f'{label}.plan')
        assert_equal(row['attempt'], str(attempt['id']), f'{label}.attempt')
        assert_equal(row['status'], 'valid', f'{label}.status')
        assert_equal(row['invalid_reason'], '', f'{label}.invalid_reason')
        assert_equal(row['target'], '1' if target == 'First' else '2',
                     f'{label}.target')
        assert_equal(row['selected'], '1' if attempt['selected'] == 'First' else '2',
                     f'{label}.selected')
        assert_equal(row['science_revision'], '', f'{label}.science_revision')
        assert_equal(row['algorithm_version'], ALGORITHM,
                     f'{label}.algorithm_version')
        assert_equal(int_value(row['draw_before'], f'{label}.draw_before'),
                     cursor_before, f'{label}.draw_before')
        assert_equal(int_value(row['draw_after'], f'{label}.draw_after'),
                     cursor_after, f'{label}.draw_after')
        assert_equal(int_value(row['cursor_before'], f'{label}.cursor_before'),
                     int_value(attempt['staircase_before']['cursor'],
                               f'{label}.cursor_before.json'),
                     f'{label}.cursor_before')
        assert_equal(row['streak_before'], str(attempt['staircase_before']['streak']),
                     f'{label}.streak_before')
        contrast_prefix = ('relative_increment' if spec['kind'] == 'clear'
                           else 'contrast')
        assert_close(float(row[f'{contrast_prefix}_before']),
                     attempt['staircase_before']['contrast'],
                     f'{label}.{contrast_prefix}_before')
        assert_equal(int_value(row['cursor_after'], f'{label}.cursor_after'),
                     int_value(attempt['staircase_after']['cursor'],
                               f'{label}.cursor_after.json'),
                     f'{label}.cursor_after')
        assert_equal(row['streak_after'], str(attempt['staircase_after']['streak']),
                     f'{label}.streak_after')
        assert_close(float(row[f'{contrast_prefix}_after']),
                     attempt['staircase_after']['contrast'],
                     f'{label}.{contrast_prefix}_after')
        assert_close(float(row['applied_level_step']), attempt['step'],
                     f'{label}.applied_level_step')
        stimulus_col = ('relative_increment' if spec['kind'] == 'clear'
                        else 'stimulus_contrast')
        assert_close(float(row[stimulus_col]), attempt['contrast'],
                     f'{label}.{stimulus_col}')
        calibration = attempt['calibration']
        assert_close(float(row['card_mm']), calibration['card_mm'],
                     f'{label}.card_mm')
        assert_close(float(row['card_buffer_px']),
                     calibration['card_buffer_px'], f'{label}.card_buffer_px')
        assert_close(float(row['distance_mm']), calibration['distance_mm'],
                     f'{label}.distance_mm')
        assert_close(float(row['width_css_px']), calibration['width_css_px'],
                     f'{label}.width_css_px')
        assert_close(float(row['height_css_px']), calibration['height_css_px'],
                     f'{label}.height_css_px')
        assert_equal(int_value(row['width_buffer_px'], f'{label}.width_buffer_px'),
                     calibration['width_buffer_px'], f'{label}.width_buffer_px')
        assert_equal(int_value(row['height_buffer_px'], f'{label}.height_buffer_px'),
                     calibration['height_buffer_px'], f'{label}.height_buffer_px')
        assert_close(
            float(row['response_ms']),
            attempt['responded_at'] - attempt['response_started_at'],
            f'{label}.response_ms',
        )
        assert_equal(row['stop_reason'], result['stop_reason'],
                     f'{label}.stop_reason')
        assert_equal(row['threshold_reason'], result['threshold_reason'],
                     f'{label}.threshold_reason')
        assert_equal(int_value(row['calibration_epoch'], f'{label}.calibration_epoch'),
                     attempt['calibration_epoch'], f'{label}.calibration_epoch')
        assert_close(float(row['frequency_cpd']), spec['frequency'],
                     f'{label}.frequency_cpd')
        assert_equal(row['science_version'], package['version'],
                     f'{label}.science_version')
        assert_equal(row['science_source_kind'], package['kind'],
                     f'{label}.science_source_kind')
        assert_equal(row['science_package_sha256'], package['sha256'],
                     f'{label}.science_package_sha256')
        if spec['kind'] == 'triplet':
            condition = attempt['plan_snapshot']['triplet']
            assert_equal(row['protocol'], spec['protocol'], f'{label}.protocol')
            assert_equal(row['protocol_version'], '1', f'{label}.protocol_version')
            assert_equal(row['adjustment_unit'], spec['unit'],
                         f'{label}.adjustment_unit')
            spacing = condition.get('spacing')
            if spacing is None:
                assert_equal(row['spacing_unit'], '', f'{label}.spacing_unit')
                assert_equal(row['spacing_input'], '', f'{label}.spacing_input')
                assert_equal(row['center_to_flanker_deg'], '',
                             f'{label}.center_to_flanker_deg')
                assert_equal(row['flanker_span_deg'], '',
                             f'{label}.flanker_span_deg')
                assert_equal(row['spacing_before_lambda'], '',
                             f'{label}.spacing_before_lambda')
                assert_equal(row['spacing_after_lambda'], '',
                             f'{label}.spacing_after_lambda')
            else:
                assert_equal(row['spacing_unit'], spacing['unit'],
                             f'{label}.spacing_unit')
                assert_close(float(row['spacing_input']), spacing['value'],
                             f'{label}.spacing_input')
                assert_close(float(row['center_to_flanker_deg']),
                             spacing['center_to_flanker_deg'],
                             f'{label}.center_to_flanker_deg')
                assert_close(float(row['flanker_span_deg']),
                             spacing['flanker_span_deg'],
                             f'{label}.flanker_span_deg')
                if spec['condition_protocol'] == 'FlankerSpacingFull':
                    assert_close(float(row['spacing_before_lambda']),
                                 before['level'],
                                 f'{label}.spacing_before_lambda')
                    assert_close(float(row['spacing_after_lambda']),
                                 after['level'],
                                 f'{label}.spacing_after_lambda')
                else:
                    assert_equal(row['spacing_before_lambda'], '',
                                 f'{label}.spacing_before_lambda')
                    assert_equal(row['spacing_after_lambda'], '',
                                 f'{label}.spacing_after_lambda')
            _expect_bool(row, 'first_has_center', target == 'First', label)
            _expect_bool(row, 'second_has_center', target == 'Second', label)
            assert_json_close(json.loads(row['condition_json']), condition,
                              f'{label}.condition_json')
            assert_json_close(json.loads(row['layout_json']),
                              attempt['layout'], f'{label}.layout_json')
            assert_json_close(json.loads(row['plan_json']),
                              attempt['plan_snapshot'], f'{label}.plan_json')
            timing = {
                name: attempt.get(name) for name in TRIPLET_TIMING_KEYS
            }
            assert_json_close(json.loads(row['timing_json']), timing,
                              f'{label}.timing_json')
        else:
            stimulus = attempt['plan_snapshot']['clear_stimulus']
            assert_equal(row['protocol'], spec['protocol'], f'{label}.protocol')
            assert_equal(row['reference_source'], 'fixed_protocol_reference',
                         f'{label}.reference_source')
            assert_close(float(row['reference_contrast']),
                         stimulus['reference_contrast'],
                         f'{label}.reference_contrast')
            assert_close(float(row['first_contrast']),
                         stimulus['first_contrast'],
                         f'{label}.first_contrast')
            assert_close(float(row['second_contrast']),
                         stimulus['second_contrast'],
                         f'{label}.second_contrast')
            assert_equal(row['relative_increment_definition'], CLEAR_DEFINITION,
                         f'{label}.relative_increment_definition')
            assert_equal(row['max_valid_trials'], '12',
                         f'{label}.max_valid_trials')
        assert_equal(row['staircase_algorithm_version'], STAIRCASE_ALGORITHM,
                     f'{label}.staircase_algorithm_version')
        assert_equal(row['session_step'], attempt['session_step'],
                     f'{label}.session_step')
        _expect_bool(row, 'transition_moved', attempt['session_moved'], label)
        _expect_bool(row, 'transition_reversal', attempt['session_reversal'],
                     label)
        assert_equal(row['session_valid_count'], str(result['valid_count']),
                     f'{label}.session_valid_count')
        assert_equal(row['session_reversal_count'],
                     str(result['reversal_count']),
                     f'{label}.session_reversal_count')
        assert_equal(row['session_bound_hit_count'],
                     str(result['bound_hit_count']),
                     f'{label}.session_bound_hit_count')
        assert_equal(row['session_stop_reason'],
                     result['staircase_stop_reason'],
                     f'{label}.session_stop_reason')
        assert_equal(row['estimate_reason'], result['estimate_reason'],
                     f'{label}.estimate_reason')
        assert_close(float(row['threshold']), result['threshold'],
                     f'{label}.threshold')
        assert_close(float(row['log10_sd']), result['log10_sd'],
                     f'{label}.log10_sd')
        assert_equal(row['used_reversal_count'],
                     str(result['used_reversal_count']),
                     f'{label}.used_reversal_count')
        assert_json_close(json.loads(row['staircase_config_json']),
                          result['staircase_config'],
                          f'{label}.staircase_config_json')
        assert_csv_row(row, spec['kind'], spec['protocol'],
                       result.get('threshold'), package['version'])


def mutate_csv(text, row_index, column, value):
    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    rows[row_index][column] = value
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=reader.fieldnames)
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def flip_bool_text(value):
    return 'false' if value == 'true' else 'true'

def validate_zero_valid_json(spec, obj, key, width, height, dpr):
    package = expected_package(None, key)
    assert_equal(obj.get('export_version'), 1, 'export_version')
    assert_equal(obj.get('protocol'), spec['protocol'], 'protocol')
    checkpoint = obj['checkpoint']
    trial = checkpoint['trial']
    assert_equal(checkpoint.get('slot'), 'SessionA', 'checkpoint.slot')
    assert_equal(checkpoint.get('protocol_version'), spec['protocol_version'],
                 'checkpoint.protocol_version')
    attempts = trial['attempts']
    assert_equal(len(attempts), 2, 'attempts length')
    assert_equal(trial.get('accepted_responses'), 0, 'accepted_responses')
    assert trial.get('active') is None and trial.get('next_plan') is None
    targets = expected_targets(spec['seed'], 1)
    cursor_before, cursor_after, target = targets[0]
    config = spec['config']
    initial = prefix_info(config, simulate(config, []), 0)
    for index, attempt in enumerate(attempts):
        assert_equal(attempt.get('id'), index + 1, 'attempt id')
        assert_equal(attempt.get('plan_id'), 1, 'attempt plan_id')
        assert_equal(attempt.get('target'), target, 'attempt target')
        assert_equal(attempt.get('contrast'),
                     expected_plan_contrast(spec, initial['level']),
                     'attempt contrast')
        assert_equal(attempt.get('outcome'), ['Invalid', 'FullscreenExit'],
                     'attempt outcome')
        verify_source(attempt.get('source'), package, cursor_before,
                      cursor_after, f'attempt[{index}].source')
        verify_plan_snapshot(attempt.get('plan_snapshot'), spec,
                             initial['level'], target, 0, package,
                             cursor_before, cursor_after,
                             f'attempt[{index}].plan_snapshot')
        verify_staircase_state(attempt.get('staircase_before'), spec, [],
                               initial, cursor_before,
                               f'attempt[{index}].staircase_before')
        assert attempt.get('staircase_after') is None, 'invalid uncommitted state'
        assert attempt.get('step') is None, 'invalid step recorded'
        verify_calibration(attempt.get('calibration'), width, height, dpr,
                           distance=500.0 if index == 0 else 550.0)
        assert_equal(attempt.get('calibration_epoch'), index + 1,
                     'calibration_epoch')
        condition = expected_condition(spec, initial['level'])
        verify_layout(attempt.get('layout'), spec, condition,
                      attempt['calibration'], width, height, dpr)
    assert_json_close(trial.get('plan'), attempts[-1]['plan_snapshot'],
                      'trial.plan')
    assert_json_close(trial.get('staircase'), attempts[-1]['staircase_before'],
                      'trial.staircase')
    result = obj['result']
    assert_equal(result.get('stop_reason'), 'user_stopped', 'stop_reason')
    assert_equal(result.get('threshold_reason'), 'no_valid_responses',
                 'threshold_reason')
    assert_equal(result.get('estimate_reason'), 'NoValidResponses',
                 'estimate_reason')
    assert result.get('threshold') is None, 'zero-valid threshold must be null'
    assert result.get('log10_sd') is None, 'zero-valid sd must be null'
    assert_equal(result.get('valid_count'), 0, 'valid_count')
    assert_equal(result.get('invalid_count'), 2, 'invalid_count')
    assert_equal(result.get('threshold_unit'), spec['unit'], 'threshold_unit')
    assert_equal(result.get('reversal_count'), 0, 'reversal_count')
    assert_equal(result.get('used_reversal_count'), 0, 'used_reversal_count')
    assert_equal(result.get('bound_hit_count'), 0, 'bound_hit_count')
    assert result.get('staircase_stop_reason') is None, (
        'user-stopped session has no staircase stop reason'
    )
    config_matches(result.get('staircase_config'), config)
    if spec['kind'] == 'clear':
        assert_equal(result.get('reference_source'), 'fixed_protocol_reference',
                     'reference_source')
    else:
        assert 'reference_source' not in result
    assert 'threshold_deg' not in result
    assert_result(result, spec['kind'], spec['protocol'], package['version'])
    return package


def validate_insufficient_json(spec, obj, key, targets, width, height, dpr):
    package = expected_package(None, key)
    assert_equal(obj.get('export_version'), 1, 'export_version')
    assert_equal(obj.get('protocol'), spec['protocol'], 'protocol')
    checkpoint = obj['checkpoint']
    trial = checkpoint['trial']
    assert_equal(checkpoint.get('slot'), 'SessionA', 'checkpoint.slot')
    assert_equal(checkpoint.get('protocol_version'), spec['protocol_version'],
                 'checkpoint.protocol_version')
    attempts = trial['attempts']
    assert_equal(len(attempts), len(RESPONSES), 'attempts length')
    expected = expected_targets(spec['seed'], len(RESPONSES))
    assert_equal([item[2] for item in expected], targets, 'targets')
    responses = [True] * len(RESPONSES)
    config = spec['config']
    sim = simulate(config, responses)
    estimate = estimate_from_sim(config, responses, sim)
    assert_equal(sim['stop'], 'ValidTrialLimit', 'replay stop')
    assert_equal(estimate['reason'], 'InsufficientReversals', 'replay reason')
    assert estimate['threshold'] is None
    for index, attempt in enumerate(attempts):
        cursor_before, cursor_after, target = expected[index]
        before = prefix_info(config, sim, index)
        after = prefix_info(config, sim, index + 1)
        assert_equal(attempt.get('id'), index + 1, 'attempt id')
        assert_equal(attempt.get('target'), target, 'attempt target')
        assert_equal(attempt.get('selected'), target, 'attempt selected')
        assert_equal(attempt.get('outcome'), ['Valid', target],
                     'attempt outcome')
        verify_source(attempt.get('source'), package, cursor_before,
                      cursor_after, f'attempt[{index}].source')
        verify_plan_snapshot(attempt.get('plan_snapshot'), spec,
                             before['level'], target, index, package,
                             cursor_before, cursor_after,
                             f'attempt[{index}].plan_snapshot')
        verify_staircase_state(attempt.get('staircase_before'), spec,
                               responses[:index], before, cursor_before,
                               f'attempt[{index}].staircase_before')
        verify_staircase_state(attempt.get('staircase_after'), spec,
                               responses[:index + 1], after, cursor_after,
                               f'attempt[{index}].staircase_after')
        step = sim['steps'][index]
        assert_close(attempt.get('step'),
                     after['level'] - before['level'], 'step')
        assert_equal(attempt.get('session_step'), step['step'], 'session_step')
        assert_equal(attempt.get('session_moved'), step['moved'], 'moved')
        assert_equal(attempt.get('session_reversal'), step['reversal'],
                     'reversal')
        verify_calibration(attempt.get('calibration'), width, height, dpr)
        verify_layout(attempt.get('layout'), spec,
                      expected_condition(spec, before['level']),
                      attempt['calibration'], width, height, dpr)
        verify_timing(attempt, f'attempt[{index}]')
    assert_equal(trial.get('accepted_responses'), len(RESPONSES),
                 'accepted_responses')
    assert_equal(trial.get('stage'), 'Complete', 'trial.stage')
    assert trial.get('active') is None and trial.get('next_plan') is None
    assert_json_close(trial.get('plan'), attempts[-1]['plan_snapshot'],
                      'trial.plan')
    assert_json_close(trial.get('staircase'),
                      attempts[-1]['staircase_after'], 'trial.staircase')
    result = obj['result']
    assert_equal(result.get('stop_reason'), 'valid_trial_limit', 'stop_reason')
    assert_equal(result.get('threshold_reason'), 'insufficient_reversals',
                 'threshold_reason')
    assert_equal(result.get('estimate_reason'), 'InsufficientReversals',
                 'estimate_reason')
    assert result.get('threshold') is None
    assert result.get('log10_sd') is None
    assert_equal(result.get('valid_count'), len(RESPONSES), 'valid_count')
    assert_equal(result.get('invalid_count'), 0, 'invalid_count')
    assert_equal(result.get('threshold_unit'), spec['unit'], 'threshold_unit')
    assert_equal(result.get('reversal_count'), len(sim['reversals']),
                 'reversal_count')
    assert_equal(result.get('used_reversal_count'), estimate['used'],
                 'used_reversal_count')
    assert_equal(result.get('bound_hit_count'), sim['bound_hits'],
                 'bound_hit_count')
    assert_equal(result.get('staircase_stop_reason'), 'ValidTrialLimit',
                 'staircase_stop_reason')
    config_matches(result.get('staircase_config'), config)
    if spec['kind'] == 'clear':
        assert_equal(result.get('reference_source'), 'fixed_protocol_reference',
                     'reference_source')
    else:
        assert 'reference_source' not in result
    assert 'threshold_deg' not in result
    assert_result(result, spec['kind'], spec['protocol'], package['version'])
    return package


RESPONSES = [True] * 12
