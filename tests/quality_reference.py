"""Independent Python replay of Lab JSON/CSV downloads across all protocols.

Only documented protocol constants, the deterministic LCG draw, staircase
rules and the supplied Science identity stamp are used. Nothing is imported
from Lab or Science.
"""
import csv
import io
import json
import math

from contrast_reference import CONTRAST_COLUMNS, assert_csv_row, assert_result

MOD = 2147483647
TWO_INTERVAL = 'minstd-rand-2ifc-v1'
SESSION = 'staircase-session-v1'

SINGLE_CONFIG = {
    'start_level': 0.4, 'min_level': 0.1, 'max_level': 0.9,
    'step_domain': 'geometric', 'decrease_ratio': 0.5,
    'increase_ratio': 2.0, 'target_reversals': 2,
    'max_valid_trials': 12, 'discard_initial_reversals': 0,
    'min_used_reversals': 2,
}
CLEAR_FULL_CONFIG = {
    'start_level': 0.4, 'min_level': 0.02, 'max_level': 1.0,
    'step_domain': 'geometric', 'decrease_ratio': 0.8,
    'increase_ratio': 1.25, 'target_reversals': 2,
    'max_valid_trials': 12, 'discard_initial_reversals': 0,
    'min_used_reversals': 2,
}
TRIPLET_CONTRAST_CONFIG = {
    'start_level': 0.4, 'min_level': 0.1, 'max_level': 0.9,
    'step_domain': 'linear', 'decrease_step': 0.1, 'increase_step': 0.1,
    'target_reversals': 2, 'max_valid_trials': 12,
    'discard_initial_reversals': 0, 'min_used_reversals': 2,
}
TRIPLET_SPACING_CONFIG = {
    'start_level': 3.0, 'min_level': 2.0, 'max_level': 8.0,
    'step_domain': 'linear', 'decrease_step': 0.5, 'increase_step': 0.5,
    'target_reversals': 2, 'max_valid_trials': 12,
    'discard_initial_reversals': 0, 'min_used_reversals': 2,
}
MOVING_CONFIG = {
    'start_level': 1.0, 'min_level': 0.2, 'max_level': 1.5,
    'step_domain': 'linear', 'decrease_step': 0.1, 'increase_step': 0.1,
    'target_reversals': 2, 'max_valid_trials': 12,
    'discard_initial_reversals': 0, 'min_used_reversals': 2,
}
CROWDING_CONFIG = {
    'start_level': 0.5, 'min_level': 0.1, 'max_level': 0.9,
    'step_domain': 'linear', 'decrease_step': 0.1, 'increase_step': 0.1,
    'target_reversals': 2, 'max_valid_trials': 12,
    'discard_initial_reversals': 0, 'min_used_reversals': 2,
}

BASE_HEADER = [
    'session', 'plan', 'attempt', 'status', 'invalid_reason', 'target',
    'selected', 'science_revision', 'algorithm_version', 'draw_before',
    'draw_after', 'cursor_before', 'streak_before', 'contrast_before',
    'cursor_after', 'streak_after', 'contrast_after', 'requested_step',
    'stimulus_contrast', 'card_mm', 'card_buffer_px', 'distance_mm',
    'width_css_px', 'height_css_px', 'width_buffer_px', 'height_buffer_px',
    'response_ms', 'stop_reason', 'threshold_reason', 'calibration_epoch',
]
PACKAGE_COLUMNS = ['science_version', 'science_source_kind',
                   'science_package_sha256']
TRIPLET_COLUMNS = [
    'protocol', 'protocol_version', 'adjustment_unit', 'spacing_unit',
    'spacing_input', 'center_to_flanker_deg', 'flanker_span_deg',
    'spacing_before_lambda', 'spacing_after_lambda', 'first_has_center',
    'second_has_center', 'condition_json', 'layout_json', 'plan_json',
    'timing_json',
]
CLEAR_DEMO_COLUMNS = [
    'protocol', 'reference_source', 'reference_contrast', 'first_contrast',
    'second_contrast', 'relative_increment_definition',
    'linear_increment_step', 'max_valid_trials',
]
CLEAR_FULL_COLUMNS = [
    'protocol', 'reference_source', 'reference_contrast', 'first_contrast',
    'second_contrast', 'relative_increment_definition', 'max_valid_trials',
]
MOVING_COLUMNS = [
    'protocol', 'moving_direction', 'shift_axis', 'flank_arrangement',
    'carrier_direction_deg', 'gap_deg', 'key_mapping',
]
CROWDING_COLUMNS = [
    'protocol', 'crowding_opening', 'letter_size_deg', 'gap_ratio',
    'center_spacing_deg', 'edge_gap_deg', 'grid_n', 'contrast_definition',
]
DIRECTION_COLUMNS = ['response_opening', 'opening_key_mapping']
SESSION_COLUMNS = [
    'staircase_algorithm_version', 'session_step', 'transition_moved',
    'transition_reversal', 'session_valid_count', 'session_reversal_count',
    'session_bound_hit_count', 'session_stop_reason', 'estimate_reason',
    'threshold', 'log10_sd', 'used_reversal_count', 'staircase_config_json',
]

CROWDING_DEFINITION = (
    'Lmin = L0 * (1 - contrast) / (1 + contrast); L0 = 0.5 linear'
)
DIRECTION_KEY_MAPPING = (
    'right:ArrowRight_or_1;down:ArrowDown_or_2;'
    'left:ArrowLeft_or_3;up:ArrowUp_or_4'
)
CLEAR_DEFINITION = (
    'high = reference * (1 + delta); low = reference / (1 + delta)'
)
MOVING_KEY_MAPPING = 'left_down_to_left_key;right_up_to_right_key'


def near(actual, expected, label, tol=2e-9):
    actual = float(actual)
    expected = float(expected)
    assert math.isfinite(actual), (label, actual)
    assert abs(actual - expected) <= tol * max(1.0, abs(expected)), (
        label, actual, expected)


def next_state(cursor):
    return (48271 * cursor) % MOD


def target_for(state):
    return 'First' if state <= 1073741823 else 'Second'


def moving_direction(trial_id):
    return {1: 'Left', 2: 'Right', 3: 'Up', 0: 'Down'}[trial_id % 4]


def moving_interval(direction):
    return 'First' if direction in ('Left', 'Down') else 'Second'


def crowding_opening(trial_id):
    return {1: 'Right', 2: 'Down', 3: 'Left', 0: 'Up'}[trial_id % 4]


def triplet_protocol(spec):
    mapping = {
        'triplet_center_contrast_2ifc': 'CenterContrast',
        'triplet_flanker_spacing_2ifc': 'FlankerSpacing',
        'triplet_unflanked_control_2ifc': 'UnflankedControl',
        'triplet_center_contrast_2ifc_full_v1': 'CenterContrastFull',
        'triplet_flanker_spacing_2ifc_full_v1': 'FlankerSpacingFull',
        'triplet_unflanked_control_2ifc_full_v1': 'UnflankedControlFull',
    }
    return mapping[spec['protocol']]


def spacing_protocol(spec):
    return spec['kind'] == 'triplet' and triplet_protocol(spec) in (
        'FlankerSpacing', 'FlankerSpacingFull')


def config_for(spec):
    protocol = spec['protocol']
    if protocol == 'clear_image_2ifc_full_v1':
        return CLEAR_FULL_CONFIG
    if spec['kind'] == 'single':
        return SINGLE_CONFIG
    if spec['kind'] == 'triplet':
        if spacing_protocol(spec):
            return TRIPLET_SPACING_CONFIG
        return TRIPLET_CONTRAST_CONFIG
    if spec['kind'] == 'moving':
        return MOVING_CONFIG
    if spec['kind'] in ('crowding', 'direction'):
        return CROWDING_CONFIG
    return None


def expected_condition(spec, level):
    if spec['kind'] != 'triplet':
        return None
    protocol = triplet_protocol(spec)
    if protocol in ('UnflankedControl', 'UnflankedControlFull'):
        spacing = None
        flank_contrast = None
    else:
        if protocol in ('FlankerSpacing', 'FlankerSpacingFull'):
            value = level
            unit = 'lambda'
            center = value / 6.0
        else:
            value = 3.0
            unit = 'sigma'
            center = value * 0.2
        spacing = {
            'value': value,
            'unit': unit,
            'center_to_flanker_deg': center,
            'flanker_span_deg': 2.0 * center,
        }
        flank_contrast = 0.2
    return {
        'protocol': protocol,
        'spacing': spacing,
        'frequency_cpd': 6.0,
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


def clear_stimulus(level, target):
    high = 0.4 * (1.0 + level)
    low = 0.4 / (1.0 + level)
    first, second = (high, low) if target == 'First' else (low, high)
    return {
        'reference_contrast': 0.4,
        'first_contrast': first,
        'second_contrast': second,
    }


def crowding_condition(opening, contrast):
    center = 0.75 * 1.7
    return {
        'opening': opening,
        'letter_size_deg': 0.75,
        'gap_ratio': 1.7,
        'center_spacing_deg': center,
        'edge_gap_deg': center - 0.75,
        'grid_n': 5,
        'contrast': contrast,
        'background_linear': 0.5,
        'quantization': 'nearest',
    }


def moving_condition(direction, shift):
    horizontal = direction in ('Left', 'Right')
    return {
        'direction': direction,
        'shift_deg': shift,
        'gap_deg': 0.6,
        'frequency_cpd': 6.0,
        'sigma_u_deg': 0.2,
        'sigma_v_deg': 0.2,
        'contrast': 0.4,
        'phase_deg': 0.0,
        'support_radius_deg': 0.75,
        'axis': 'horizontal' if horizontal else 'vertical',
        'flank_arrangement': 'vertical' if horizontal else 'horizontal',
        'carrier_direction_deg': 0.0 if horizontal else 90.0,
        'key_mapping': MOVING_KEY_MAPPING,
        'background_linear': 0.5,
        'quantization': 'nearest',
    }


def expected_plan(spec, stamp, plan_id, cursor, level):
    after = next_state(cursor)
    source = {
        'science_revision': None,
        'science_package': dict(stamp) if stamp else None,
        'algorithm_version': TWO_INTERVAL,
        'random_states': [str(cursor), str(after)],
    }
    if spec['kind'] == 'moving':
        direction = moving_direction(plan_id)
        return {
            'id': plan_id,
            'target': moving_interval(direction),
            'source': source,
            'contrast': level,
            'moving': moving_condition(direction, level),
            'stimulus_ms': 500.0,
            'gap_ms': 0.0,
            'response_ms': 1500.0,
            'max_frame_ms': 80.0,
            'max_lateness_ms': 80.0,
        }, after
    target = target_for(after)
    if spec['kind'] in ('crowding', 'direction'):
        plan = {
            'id': plan_id,
            'target': target,
            'source': source,
            'contrast': level,
            'crowding': crowding_condition(crowding_opening(plan_id), level),
            'stimulus_ms': 500.0,
            'gap_ms': 200.0 if spec['kind'] == 'crowding' else 0.0,
            'response_ms': 1500.0,
            'max_frame_ms': 80.0,
            'max_lateness_ms': 80.0,
        }
        if spec['kind'] == 'direction':
            plan['crowding_direction'] = True
        return plan, after
    if spec['kind'] == 'triplet':
        return {
            'id': plan_id,
            'target': target,
            'source': source,
            'contrast': 0.4 if spacing_protocol(spec) else level,
            'triplet': expected_condition(spec, level),
            'stimulus_ms': 500.0,
            'gap_ms': 200.0,
            'response_ms': 1500.0,
            'max_frame_ms': 80.0,
            'max_lateness_ms': 80.0,
        }, after
    if spec['kind'] == 'clear':
        return {
            'id': plan_id,
            'target': target,
            'source': source,
            'contrast': level,
            'clear_stimulus': clear_stimulus(level, target),
            'stimulus_ms': 500.0,
            'gap_ms': 200.0,
            'response_ms': 1500.0,
            'max_frame_ms': 80.0,
            'max_lateness_ms': 80.0,
        }, after
    return {
        'id': plan_id,
        'target': target,
        'source': source,
        'contrast': level,
        'stimulus_ms': 500.0,
        'gap_ms': 200.0,
        'response_ms': 1500.0,
        'max_frame_ms': 80.0,
        'max_lateness_ms': 80.0,
    }, after


def new_session(config):
    return {
        'config': config,
        'level': config['start_level'],
        'streak': 0,
        'last_direction': None,
        'valid_count': 0,
        'reversal_count': 0,
        'bound_hit_count': 0,
        'reversal_levels': [],
        'responses': [],
        'stop_reason': None,
    }


def session_record(state):
    record = {
        'algorithm_version': SESSION,
        'config': state['config'],
        'responses': list(state['responses']),
        'valid_count': state['valid_count'],
        'reversal_count': state['reversal_count'],
        'bound_hit_count': state['bound_hit_count'],
    }
    if state['stop_reason'] is not None:
        record['stop_reason'] = state['stop_reason']
    return record


def session_respond(state, correct):
    config = state['config']
    if not correct:
        next_streak, step = 0, 'Increase'
    elif state['streak'] == 0:
        next_streak, step = 1, 'Hold'
    elif state['streak'] == 1:
        next_streak, step = 2, 'Hold'
    else:
        next_streak, step = 0, 'Decrease'
    before = state['level']
    after = before
    moved = False
    reversal = False
    bound_hits = state['bound_hit_count']
    reversal_count = state['reversal_count']
    last_direction = state['last_direction']
    reversal_levels = list(state['reversal_levels'])
    if step != 'Hold':
        if config['step_domain'] == 'linear':
            raw = (before - config['decrease_step'] if step == 'Decrease'
                   else before + config['increase_step'])
        else:
            ratio = (config['decrease_ratio'] if step == 'Decrease'
                     else config['increase_ratio'])
            raw = before * ratio
        if raw <= config['min_level']:
            after = config['min_level']
        elif raw >= config['max_level']:
            after = config['max_level']
        else:
            after = raw
        if raw <= config['min_level'] or raw >= config['max_level']:
            bound_hits += 1
        moved = after != before
        if moved:
            if last_direction is not None and last_direction != step:
                reversal = True
                reversal_count += 1
                reversal_levels.append(before)
            last_direction = step
    valid_count = state['valid_count'] + 1
    stop_reason = None
    if reversal_count >= config['target_reversals']:
        stop_reason = 'ReversalTarget'
    elif valid_count >= config['max_valid_trials']:
        stop_reason = 'ValidTrialLimit'
    next_state_dict = {
        **state,
        'level': after, 'streak': next_streak,
        'last_direction': last_direction, 'valid_count': valid_count,
        'reversal_count': reversal_count, 'bound_hit_count': bound_hits,
        'reversal_levels': reversal_levels,
        'responses': state['responses'] + [correct],
        'stop_reason': stop_reason,
    }
    return next_state_dict, {
        'step': step, 'level_before': before, 'level_after': after,
        'moved': moved, 'reversal': reversal,
    }


def session_estimate(state):
    config = state['config']
    valid = state['valid_count']
    used = max(0, len(state['reversal_levels']) -
               config['discard_initial_reversals'])
    threshold = spread = None
    if valid == 0:
        reason = 'NoValidResponses'
    elif state['stop_reason'] is None:
        reason = 'NotStopped'
    elif state['bound_hit_count'] >= valid - valid // 2:
        reason = 'BoundDominated'
    elif used < config['min_used_reversals']:
        reason = 'InsufficientReversals'
    else:
        logs = [math.log10(value) for value in
                state['reversal_levels'][config['discard_initial_reversals']:]]
        mean = sum(logs) / len(logs)
        threshold = 10 ** mean
        if not math.isfinite(threshold) or threshold <= 0:
            reason = 'UnrepresentableThreshold'
            threshold = None
        else:
            if len(logs) >= 2:
                spread = math.sqrt(
                    sum((value - mean) ** 2 for value in logs) /
                    (len(logs) - 1))
            reason = 'Estimated'
    return {
        'reason': reason, 'threshold': threshold, 'log10_sd': spread,
        'valid_count': valid, 'reversal_count': state['reversal_count'],
        'used_reversal_count': used, 'bound_hit_count': state['bound_hit_count'],
    }


def reason_text(reason):
    return {
        'Estimated': 'estimated', 'NoValidResponses': 'no_valid_responses',
        'NotStopped': 'not_stopped', 'InsufficientReversals':
            'insufficient_reversals', 'BoundDominated': 'bound_dominated',
        'UnrepresentableThreshold': 'unrepresentable_threshold',
    }[reason]


def fixed_advance(spec, level, streak, correct):
    if not correct:
        next_streak, direction = 0, 1
    elif streak == 2:
        next_streak, direction = 0, -1
    else:
        next_streak, direction = streak + 1, 0
    if spec['kind'] == 'triplet':
        if spacing_protocol(spec):
            value = min(max(level + direction * 0.5, 2.0), 6.0)
            return value, next_streak, direction * 0.5
        tenths = round(level * 10) + direction
        tenths = min(max(tenths, 1), 6)
        return tenths / 10.0, next_streak, direction * 0.1
    if spec['kind'] == 'clear':
        value = round((level + direction * 0.1) * 100) / 100
        value = min(max(value, 0.04), 1.0)
        return value, next_streak, direction * 0.1
    raise AssertionError(spec['kind'])


def strip_none(value):
    if isinstance(value, dict):
        return {k: strip_none(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [strip_none(v) for v in value]
    return value


def expected_header(spec, packaged=True):
    header = list(BASE_HEADER)
    if spec['kind'] == 'clear':
        header[13] = 'relative_increment_before'
        header[16] = 'relative_increment_after'
        header[17] = 'requested_increment_step'
        header[18] = 'relative_increment'
    if spec['frequency'] is not None:
        header.append('frequency_cpd')
    if packaged:
        header += PACKAGE_COLUMNS
    if spec['kind'] == 'triplet':
        header += TRIPLET_COLUMNS
    if spec['kind'] == 'clear':
        header += CLEAR_FULL_COLUMNS if spec['session'] else CLEAR_DEMO_COLUMNS
    if spec['kind'] == 'moving':
        header += MOVING_COLUMNS
    if spec['kind'] in ('crowding', 'direction'):
        header += CROWDING_COLUMNS
    if spec['kind'] == 'direction':
        header += DIRECTION_COLUMNS
    if spec['session']:
        header[17] = 'applied_level_step'
        header += SESSION_COLUMNS
    header += CONTRAST_COLUMNS
    return header


def staircase_snapshot(spec, cursor, streak, level, state):
    snapshot = {
        'cursor': str(cursor),
        'streak': streak,
        'contrast': 0.4 if spacing_protocol(spec) else level,
    }
    if spacing_protocol(spec):
        snapshot['spacing_lambda'] = level
    if state is not None:
        snapshot['session'] = session_record(state)
    return snapshot


def verify_download(spec, json_path, csv_path, stamp=None, width=1440,
                    height=900, dpr=1, allowed_calibrations=None,
                    expected_invalid=None, first_epoch=1):
    """Verify real downloaded JSON and CSV against the independent replay."""
    if allowed_calibrations is None:
        allowed_calibrations = [(401, 500)]
    document = json.loads(json_path.read_text())
    csv_text = csv_path.read_text()
    assert set(document) == {
        'export_version', 'protocol', 'checkpoint', 'result'}, set(document)
    assert (document['export_version'], document['protocol']) == (
        1, spec['protocol'])
    saved = document['checkpoint']
    assert saved['version'] == 1
    assert saved['slot'] == 'Session' + spec['slot'].upper()
    trial = saved['trial']
    result = document['result']
    expected_trial_keys = {
        'plan', 'staircase', 'stage', 'required_calibration_epoch',
        'attempts', 'next_attempt_id', 'accepted_responses', 'notice',
    }
    if spec['frequency'] is not None:
        expected_trial_keys.add('frequency_cpd')
        assert trial['frequency_cpd'] == spec['frequency']
    allowed_trial_keys = expected_trial_keys | {'stopped', 'next_plan'}
    assert expected_trial_keys <= set(trial) <= allowed_trial_keys, (
        spec['protocol'], set(trial) ^ expected_trial_keys)

    config = config_for(spec)
    is_session = spec['session']
    session_state = new_session(config) if is_session else None
    level = config['start_level'] if is_session else (
        0.6 if spec['kind'] == 'clear' else
        (3.0 if spacing_protocol(spec) else 0.4))
    cursor = spec['seed']
    streak = 0
    plan_id = 1
    accepted = 0
    last_plan = None
    calibration_prev = None
    epoch_prev = 0
    attempts = trial['attempts']
    rows = list(csv.DictReader(io.StringIO(csv_text)))
    header = csv_text.splitlines()[0].split(',')
    assert header == expected_header(spec, packaged=bool(stamp)), (
        spec['protocol'], header)
    assert len(rows) == len(attempts)
    for index, (attempt, row) in enumerate(zip(attempts, rows), 1):
        assert attempt['id'] == index
        assert attempt['plan_id'] == plan_id
        expected, after = expected_plan(spec, stamp, plan_id, cursor, level)
        last_plan = expected
        assert strip_none(attempt['plan_snapshot']) == strip_none(expected), (
            spec['protocol'], index, strip_none(attempt['plan_snapshot']),
            strip_none(expected))
        assert strip_none(attempt['source']) == strip_none(expected['source'])
        assert attempt['target'] == expected['target']
        near(attempt['contrast'], expected['contrast'],
             f'{spec["protocol"]} attempt {index} contrast')
        expected_before = staircase_snapshot(
            spec, cursor, streak, level, session_state)
        assert strip_none(attempt['staircase_before']) == strip_none(
            expected_before), (
            spec['protocol'], index, attempt['staircase_before'],
            expected_before)
        # Calibration sequence and allowed synthetic inputs.
        cal = attempt['calibration']
        assert cal is not None, (spec['protocol'], index)
        card_css = None
        for candidate_card, candidate_distance in allowed_calibrations:
            if (abs(cal['card_buffer_px'] - candidate_card * dpr) < 1e-9 and
                    abs(cal['distance_mm'] - candidate_distance) < 1e-9):
                card_css = candidate_card
                break
        assert card_css is not None, (
            spec['protocol'], index, cal, allowed_calibrations)
        assert cal['card_mm'] == 85.6
        assert cal['width_css_px'] == width
        assert cal['height_css_px'] == height
        assert cal['width_buffer_px'] == width * dpr
        assert cal['height_buffer_px'] == height * dpr
        if calibration_prev is None:
            assert attempt['calibration_epoch'] == first_epoch
        elif cal == calibration_prev:
            assert attempt['calibration_epoch'] == epoch_prev
        else:
            assert attempt['calibration_epoch'] == epoch_prev + 1
        calibration_prev = cal
        epoch_prev = attempt['calibration_epoch']

        outcome = attempt['outcome']
        if outcome[0] == 'Invalid':
            reason = outcome[1]
            assert attempt.get('selected') is None
            assert attempt.get('selected_opening') is None
            assert attempt.get('staircase_after') is None
            assert attempt.get('step') is None
            assert attempt.get('session_step') is None
            assert expected_invalid is None or reason in expected_invalid, (
                spec['protocol'], index, reason, expected_invalid)
            chosen = None
            correct = None
        else:
            assert outcome[0] in ('Valid', 'ValidOpening'), outcome
            accepted += 1
            if spec['kind'] == 'direction':
                assert outcome[0] == 'ValidOpening'
                chosen = attempt['selected_opening']
                assert outcome[1] == chosen
                assert attempt.get('selected') is None
                correct = chosen == expected['crowding']['opening']
            else:
                assert outcome[0] == 'Valid'
                chosen = attempt['selected']
                assert outcome[1] == chosen
                correct = chosen == expected['target']
            if is_session:
                session_state, transition = session_respond(
                    session_state, correct)
                level = session_state['level']
                streak = session_state['streak']
                assert attempt.get('step') is not None
                near(attempt['step'],
                     transition['level_after'] - transition['level_before'],
                     f'{spec["protocol"]} attempt {index} step')
                assert attempt['session_step'] == transition['step']
                assert attempt['session_moved'] is transition['moved']
                assert attempt['session_reversal'] is transition['reversal']
            else:
                level, streak, step = fixed_advance(
                    spec, level, streak, correct)
                near(attempt['step'], step,
                     f'{spec["protocol"]} attempt {index} fixed step')
                assert attempt.get('session_step') is None
            cursor = after
            expected_after = staircase_snapshot(
                spec, cursor, streak, level, session_state)
            assert strip_none(attempt['staircase_after']) == strip_none(
                expected_after), (
                spec['protocol'], index, attempt['staircase_after'],
                expected_after)
            plan_id += 1

        # CSV row mirrors the JSON attempt and result.
        assert row['session'] == spec['slot']
        assert row['plan'] == str(attempt['plan_id'])
        assert row['attempt'] == str(attempt['id'])
        assert row['status'] == (
            'valid' if outcome[0] != 'Invalid' else 'invalid')
        assert row['invalid_reason'] == (
            outcome[1] if outcome[0] == 'Invalid' else '')
        assert row['target'] == (
            '1' if attempt['target'] == 'First' else '2')
        if spec['kind'] == 'direction':
            assert row['selected'] == ''
            if outcome[0] == 'Invalid':
                assert row['response_opening'] == ''
            else:
                assert row['response_opening'] == outcome[1].lower()
            assert row['opening_key_mapping'] == DIRECTION_KEY_MAPPING
        else:
            assert row['selected'] == (
                '' if outcome[0] == 'Invalid'
                else ('1' if outcome[1] == 'First' else '2'))
        assert row['science_revision'] == ''
        assert row['algorithm_version'] == TWO_INTERVAL
        assert row['draw_before'] == expected['source']['random_states'][0]
        assert row['draw_after'] == expected['source']['random_states'][1]
        assert row['cursor_before'] == row['draw_before']
        assert row['cursor_after'] == (
            '' if outcome[0] == 'Invalid' else row['draw_after'])
        assert row['streak_before'] == str(
            attempt['staircase_before']['streak'])
        assert row['calibration_epoch'] == str(attempt['calibration_epoch'])
        assert row['card_mm'] == '85.6'
        near(row['card_buffer_px'], cal['card_buffer_px'], 'csv card')
        near(row['distance_mm'], cal['distance_mm'], 'csv distance')
        assert row['width_css_px'] == str(width)
        assert row['height_css_px'] == str(height)
        assert row['width_buffer_px'] == str(width * dpr)
        assert row['height_buffer_px'] == str(height * dpr)
        assert row['stop_reason'] == result['stop_reason']
        assert row['threshold_reason'] == result['threshold_reason']
        if outcome[0] != 'Invalid':
            assert float(row['response_ms']) >= 0
        if spec['frequency'] is not None:
            near(row['frequency_cpd'], spec['frequency'], 'csv frequency')
        if stamp:
            assert row['science_version'] == stamp['version']
            assert row['science_source_kind'] == stamp['kind']
            assert row['science_package_sha256'] == stamp['sha256']
        if spec['kind'] == 'triplet':
            assert row['protocol'] == spec['protocol']
            assert row['protocol_version'] == '1'
            assert row['adjustment_unit'] == (
                'lambda' if spacing_protocol(spec) else 'michelson_ratio')
        if spec['kind'] == 'clear':
            assert row['protocol'] == spec['protocol']
            assert row['relative_increment_definition'] == CLEAR_DEFINITION
            near(row['reference_contrast'], 0.4, 'csv clear reference')
            if outcome[0] != 'Invalid':
                near(row['relative_increment_before'],
                     attempt['staircase_before']['contrast'],
                     'csv clear before')
        if spec['kind'] == 'moving':
            condition = expected['moving']
            assert row['protocol'] == spec['protocol']
            assert row['moving_direction'] == condition['direction'].lower()
            assert row['shift_axis'] == condition['axis']
            assert row['flank_arrangement'] == condition['flank_arrangement']
            near(row['carrier_direction_deg'],
                 condition['carrier_direction_deg'], 'csv carrier')
            near(row['gap_deg'], condition['gap_deg'], 'csv gap')
            assert row['key_mapping'] == MOVING_KEY_MAPPING
        if spec['kind'] in ('crowding', 'direction'):
            condition = expected['crowding']
            assert row['protocol'] == spec['protocol']
            assert row['crowding_opening'] == condition['opening'].lower()
            near(row['letter_size_deg'], 0.75, 'csv letter')
            near(row['gap_ratio'], 1.7, 'csv gap ratio')
            near(row['center_spacing_deg'],
                 condition['center_spacing_deg'], 'csv center spacing')
            near(row['edge_gap_deg'], condition['edge_gap_deg'],
                 'csv edge gap')
            assert row['grid_n'] == '5'
            assert row['contrast_definition'] == CROWDING_DEFINITION
        if is_session:
            assert row['staircase_algorithm_version'] == SESSION
            assert json.loads(row['staircase_config_json']) == config
            assert json.loads(row['staircase_config_json']) == config, (
                row['staircase_config_json'], config)

    # Summary and result checks.
    valid_count = accepted
    invalid_count = len(attempts) - accepted
    assert trial['accepted_responses'] == valid_count
    assert trial['next_attempt_id'] == len(attempts)
    auto_finished = (
        trial.get('stopped') in (None, False) and
        (is_session and session_state['stop_reason'] is not None or
         not is_session and plan_id > 4))
    if auto_finished:
        assert trial['stage'] == 'Complete'
        assert trial.get('next_plan') is None
        assert trial.get('stopped') in (None, False)
    if is_session:
        estimate = session_estimate(session_state)
        if auto_finished:
            stop_reason = {
                'ReversalTarget': 'reversal_target',
                'ValidTrialLimit': 'valid_trial_limit',
            }[session_state['stop_reason']]
            assert trial['staircase'] == strip_none(
                staircase_snapshot(
                    spec, cursor, streak, level, session_state))
            assert result['staircase_stop_reason'] == (
                session_state['stop_reason'])
        else:
            stop_reason = 'user_stopped'
        assert result['stop_reason'] == stop_reason
        assert result['threshold_reason'] == reason_text(estimate['reason'])
        assert result.get('estimate_reason') == estimate['reason']
        if estimate['threshold'] is None:
            assert result['threshold'] is None
        else:
            near(result['threshold'], estimate['threshold'],
                 f'{spec["protocol"]} threshold')
        if estimate['log10_sd'] is None:
            assert result.get('log10_sd') is None
        else:
            near(result['log10_sd'], estimate['log10_sd'],
                 f'{spec["protocol"]} log10_sd', tol=1e-8)
        assert result['valid_count'] == valid_count
        assert result['invalid_count'] == invalid_count
        assert result['staircase_algorithm_version'] == SESSION
        assert result['reversal_count'] == estimate['reversal_count']
        assert result['used_reversal_count'] == estimate['used_reversal_count']
        assert result['bound_hit_count'] == estimate['bound_hit_count']
        assert result['staircase_config'] == config
        if spec['kind'] == 'moving':
            unit = 'deg'
        elif spec['kind'] in ('crowding', 'direction'):
            unit = 'michelson_ratio'
        elif spec['kind'] == 'clear':
            unit = 'relative_increment'
        elif spec['protocol'].endswith('spacing_2ifc_full_v1'):
            unit = 'lambda'
        else:
            unit = 'michelson_ratio'
        assert result['threshold_unit'] == unit
        if unit == 'lambda' and estimate['threshold'] is not None:
            near(result['threshold_deg'], estimate['threshold'] / 6.0,
                 'threshold_deg')
        for row in rows:
            assert row['session_valid_count'] == str(estimate['valid_count'])
            assert row['session_reversal_count'] == str(
                estimate['reversal_count'])
            assert row['session_bound_hit_count'] == str(
                estimate['bound_hit_count'])
            assert row['estimate_reason'] == estimate['reason']
            if auto_finished:
                assert row['session_stop_reason'] == (
                    session_state['stop_reason'])
            if estimate['threshold'] is None:
                assert row['threshold'] == ''
            else:
                near(row['threshold'], estimate['threshold'], 'csv threshold')
            if estimate['log10_sd'] is None:
                assert row['log10_sd'] == ''
            else:
                near(row['log10_sd'], estimate['log10_sd'], 'csv log10_sd')
    else:
        assert 'session' not in strip_none(trial['staircase'])
        assert result['stop_reason'] == (
            'plan_exhausted' if auto_finished else 'user_stopped')
        assert result['threshold'] is None
        expected_reason = ('no_valid_attempts' if valid_count == 0 else
                           'estimator_unavailable')
        assert result['threshold_reason'] == expected_reason
        assert result['valid_count'] == valid_count
        assert result['invalid_count'] == invalid_count
        assert 'staircase_algorithm_version' not in result
        estimate = {'reason': 'NoValidResponses' if valid_count == 0
                    else 'NotStopped', 'threshold': None, 'log10_sd': None}
        if spec['kind'] == 'clear':
            assert result['relative_increment_definition'] == CLEAR_DEFINITION
        if spec['kind'] == 'triplet':
            for row in rows:
                assert row['protocol'] == spec['protocol']
    if last_plan is not None and auto_finished:
        assert strip_none(trial['plan']) == strip_none(last_plan), (
            spec['protocol'], strip_none(trial['plan']), strip_none(last_plan))
    version = stamp['version'] if stamp else '0.6.0'
    assert_result(result, spec['kind'], spec['protocol'], version)
    for row in rows:
        assert_csv_row(row, spec['kind'], spec['protocol'],
                        result.get('threshold'), version)
    return {
        'estimate': estimate if is_session else None,
        'valid': valid_count,
        'invalid': invalid_count,
        'state': session_state,
    }
