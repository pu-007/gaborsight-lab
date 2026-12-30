"""Independently replay Lab moving-Gabor, crowding and direction downloads.

No Lab or Science imports are used. Each protocol is regenerated from the
documented constants, deterministic random seeds, session transitions and the
supplied Science identity stamp, then compared with both JSON and CSV.
"""

import argparse
import copy
import csv
import json
import math
import tempfile
from pathlib import Path

from contrast_reference import (
    CONTRAST_COLUMNS, assert_csv_row, expected as expected_contrast,
)


ALGORITHM = 'minstd-rand-2ifc-v1'
SESSION_ALGORITHM = 'staircase-session-v1'
MOD = 2147483647
MOVING_PROTOCOL = 'moving_gabor_direction_1afc_v1'
CROWDING_PROTOCOL = 'crowding_letter_array_2ifc_v1'
DIRECTION_PROTOCOL = 'crowding_opening_direction_4afc_v1'
DIRECTION_KEY_MAPPING = (
    'right:ArrowRight_or_1;down:ArrowDown_or_2;'
    'left:ArrowLeft_or_3;up:ArrowUp_or_4'
)
RESPONSE_DEFINITION = 'selected_opening records the answered centre-letter opening'
CROWDING_DEFINITION = (
    'Lmin = L0 * (1 - contrast) / (1 + contrast); L0 = 0.5 linear'
)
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
CALIBRATION = ('card_mm', 'card_buffer_px', 'distance_mm', 'width_css_px',
               'height_css_px', 'width_buffer_px', 'height_buffer_px')
BASE_CSV = [
    'session', 'plan', 'attempt', 'status', 'invalid_reason', 'target',
    'selected', 'science_revision', 'algorithm_version', 'draw_before',
    'draw_after', 'cursor_before', 'streak_before', 'contrast_before',
    'cursor_after', 'streak_after', 'contrast_after', 'requested_step',
    'stimulus_contrast', 'card_mm', 'card_buffer_px', 'distance_mm',
    'width_css_px', 'height_css_px', 'width_buffer_px', 'height_buffer_px',
    'response_ms', 'stop_reason', 'threshold_reason', 'calibration_epoch',
]
SESSION_CSV = [
    'staircase_algorithm_version', 'session_step', 'transition_moved',
    'transition_reversal', 'session_valid_count', 'session_reversal_count',
    'session_bound_hit_count', 'session_stop_reason', 'estimate_reason',
    'threshold', 'log10_sd', 'used_reversal_count', 'staircase_config_json',
]
STAMP = None


def near(value, expected, tolerance=2e-12):
    assert math.isfinite(float(value)), value
    assert abs(float(value) - expected) <= tolerance, (value, expected)


def next_state(state):
    return (48271 * state) % MOD


def target_for(state):
    return 'First' if state <= 1073741823 else 'Second'


def source_for(before, after):
    return {
        'science_package': dict(STAMP),
        'algorithm_version': ALGORITHM,
        'random_states': [str(before), str(after)],
    }


def calibration_for(width, height, dpr):
    return dict(zip(CALIBRATION, (
        85.6, 401 * dpr, 500, width, height, width * dpr, height * dpr,
    ), strict=True))


def moving_direction(trial_id):
    return {1: 'Left', 2: 'Right', 3: 'Up', 0: 'Down'}[trial_id % 4]


def moving_direction_name(direction):
    return direction.lower()


def moving_interval(direction):
    return 'First' if direction in ('Left', 'Down') else 'Second'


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
        'key_mapping': 'left_down_to_left_key;right_up_to_right_key',
        'background_linear': 0.5,
        'quantization': 'nearest',
    }


def moving_plan(trial_id, state, shift):
    after = next_state(state)
    direction = moving_direction(trial_id)
    return {
        'id': trial_id,
        'target': moving_interval(direction),
        'source': source_for(state, after),
        'contrast': shift,
        'moving': moving_condition(direction, shift),
        'stimulus_ms': 500,
        'gap_ms': 0,
        'response_ms': 1500,
        'max_frame_ms': 80,
        'max_lateness_ms': 80,
    }, after


def crowding_opening(trial_id):
    return {1: 'Right', 2: 'Down', 3: 'Left', 0: 'Up'}[trial_id % 4]


def crowding_condition(opening, contrast):
    letter, ratio = 0.75, 1.7
    center = letter * ratio
    return {
        'opening': opening,
        'letter_size_deg': letter,
        'gap_ratio': ratio,
        'center_spacing_deg': center,
        'edge_gap_deg': center - letter,
        'grid_n': 5,
        'contrast': contrast,
        'background_linear': 0.5,
        'quantization': 'nearest',
    }


def crowding_plan(trial_id, state, contrast):
    after = next_state(state)
    return {
        'id': trial_id,
        'target': target_for(after),
        'source': source_for(state, after),
        'contrast': contrast,
        'crowding': crowding_condition(crowding_opening(trial_id), contrast),
        'stimulus_ms': 500,
        'gap_ms': 200,
        'response_ms': 1500,
        'max_frame_ms': 80,
        'max_lateness_ms': 80,
    }, after


def direction_plan(trial_id, state, contrast):
    after = next_state(state)
    return {
        'id': trial_id,
        'target': target_for(after),
        'source': source_for(state, after),
        'contrast': contrast,
        'crowding': crowding_condition(crowding_opening(trial_id), contrast),
        'crowding_direction': True,
        'stimulus_ms': 500,
        'gap_ms': 0,
        'response_ms': 1500,
        'max_frame_ms': 80,
        'max_lateness_ms': 80,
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


def session_respond(state, correct):
    config = state['config']
    next_state_dict = copy.deepcopy(state)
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
            if step == 'Decrease':
                raw = before - config['decrease_step']
            else:
                raw = before + config['increase_step']
        else:
            ratio = (config['decrease_ratio'] if step == 'Decrease'
                     else config['increase_ratio'])
            raw = before * ratio
        hits_bound = raw <= config['min_level'] or raw >= config['max_level']
        if raw <= config['min_level']:
            after = config['min_level']
        elif raw >= config['max_level']:
            after = config['max_level']
        else:
            after = raw
        moved = after != before
        if hits_bound:
            bound_hits += 1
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
    next_state_dict.update(
        level=after, streak=next_streak, last_direction=last_direction,
        valid_count=valid_count, reversal_count=reversal_count,
        bound_hit_count=bound_hits, reversal_levels=reversal_levels,
        responses=state['responses'] + [correct], stop_reason=stop_reason,
    )
    return next_state_dict, {
        'step': step, 'level_before': before, 'level_after': after,
        'moved': moved, 'reversal': reversal,
    }


def session_estimate(state):
    config = state['config']
    valid = state['valid_count']
    used = max(0, len(state['reversal_levels']) - config['discard_initial_reversals'])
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
        logs = [math.log10(value)
                for value in state['reversal_levels'][config['discard_initial_reversals']:]]
        mean = sum(logs) / len(logs)
        threshold = 10 ** mean
        if not math.isfinite(threshold) or threshold <= 0:
            reason = 'UnrepresentableThreshold'
            threshold = None
        else:
            if len(logs) >= 2:
                spread = math.sqrt(
                    sum((value - mean) ** 2 for value in logs) / (len(logs) - 1))
            reason = 'Estimated'
    return {
        'reason': reason, 'threshold': threshold, 'log10_sd': spread,
        'valid_count': valid, 'reversal_count': state['reversal_count'],
        'used_reversal_count': used, 'bound_hit_count': state['bound_hit_count'],
    }


def estimate_reason_text(reason):
    return {
        'Estimated': 'estimated', 'NoValidResponses': 'no_valid_responses',
        'NotStopped': 'not_stopped', 'InsufficientReversals': 'insufficient_reversals',
        'BoundDominated': 'bound_dominated',
        'UnrepresentableThreshold': 'unrepresentable_threshold',
    }[reason]


def session_record(state):
    record = {
        'algorithm_version': SESSION_ALGORITHM,
        'config': state['config'],
        'responses': state['responses'],
        'valid_count': state['valid_count'],
        'reversal_count': state['reversal_count'],
        'bound_hit_count': state['bound_hit_count'],
    }
    if state['stop_reason'] is not None:
        record['stop_reason'] = state['stop_reason']
    return record


def staircase_record(state, cursor, streak):
    return {
        'cursor': str(cursor), 'streak': streak, 'contrast': state['level'],
        'session': session_record(state),
    }


def single_timing(attempt, row):
    edges = (
        'first_requested_at', 'first_presented_at', 'first_due_at',
        'response_started_at', 'response_deadline_at',
    )
    values = [attempt[key] for key in edges]
    assert all(math.isfinite(value) and value >= 0 for value in values)
    assert values == sorted(values), values
    assert 'gap_started_at' not in attempt and 'second_requested_at' not in attempt
    first_req, first, first_due, response, deadline = values
    assert 0 <= first - first_req <= 80
    near(first_due - first, 500.0, 1e-6)
    assert 0 <= response - first_due <= 80
    near(deadline - response, 1500.0, 1e-6)
    assert response <= attempt['responded_at'] <= deadline
    near(row['response_ms'], attempt['responded_at'] - response, 1e-6)


def two_interval_timing(attempt, row):
    edges = (
        'first_requested_at', 'first_presented_at', 'first_due_at',
        'gap_started_at', 'gap_due_at', 'second_requested_at',
        'second_presented_at', 'second_due_at', 'response_started_at',
        'response_deadline_at',
    )
    values = [attempt[key] for key in edges]
    assert all(math.isfinite(value) and value >= 0 for value in values)
    assert values == sorted(values), values
    (first_req, first, first_due, gap, gap_due, second_req, second,
     second_due, response, deadline) = values
    for start, end, duration in (
        (first, first_due, 500.0), (gap, gap_due, 200.0),
        (second, second_due, 500.0), (response, deadline, 1500.0),
    ):
        near(end - start, duration, 1e-6)
    for delta in (
        first - first_req, gap - first_due, second_req - gap_due,
        second - second_req, response - second_due,
    ):
        assert 0 <= delta <= 80, delta
    assert response <= attempt['responded_at'] <= deadline
    near(row['response_ms'], attempt['responded_at'] - response, 1e-6)


def source_csv_columns():
    return dict(
        science_revision='',
        science_version=STAMP['version'],
        science_source_kind=STAMP['kind'],
        science_package_sha256=STAMP['sha256'],
    )


def check_common_cells(mode, plan, attempt, row, state_before, state_after,
                       transition, config, estimate, trial_stop, width, height, dpr):
    assert row['session'] == 'a'
    assert row['plan'] == row['attempt'] == str(attempt['id'])
    assert row['status'] == 'valid' and row['invalid_reason'] == ''
    target = plan['target']
    assert row['target'] == ('1' if target == 'First' else '2')
    if mode == 'direction':
        assert row['selected'] == ''
    else:
        chosen = attempt['selected']
        assert row['selected'] == ('1' if chosen == 'First' else '2')
    assert row['algorithm_version'] == ALGORITHM
    draw = plan['source']['random_states']
    assert row['draw_before'] == draw[0] and row['draw_after'] == draw[1]
    assert row['cursor_before'] == str(plan['source']['random_states'][0])
    near(row['contrast_before'], state_before['level'])
    assert row['cursor_after'] == draw[1]
    assert row['streak_after'] == str(state_after['streak'])
    near(row['contrast_after'], state_after['level'])
    near(row['applied_level_step'], transition['level_after'] - transition['level_before'])
    near(row['stimulus_contrast'], plan['contrast'])
    assert row['stop_reason'] == trial_stop
    assert row['threshold_reason'] == estimate_reason_text(estimate['reason'])
    assert row['calibration_epoch'] == str(attempt['calibration_epoch'])
    calibration = calibration_for(width, height, dpr)
    for key in CALIBRATION:
        near(row[key], calibration[key])
    for key, value in source_csv_columns().items():
        assert row[key] == value, (key, row[key], value)
    assert row['staircase_algorithm_version'] == SESSION_ALGORITHM
    assert row['session_step'] == transition['step']
    assert row['transition_moved'] == ('true' if transition['moved'] else 'false')
    assert row['transition_reversal'] == ('true' if transition['reversal'] else 'false')
    assert row['session_valid_count'] == str(estimate['valid_count'])
    assert row['session_reversal_count'] == str(estimate['reversal_count'])
    assert row['session_bound_hit_count'] == str(estimate['bound_hit_count'])
    assert row['session_stop_reason'] == 'ReversalTarget'
    assert row['estimate_reason'] == estimate['reason']
    assert row['used_reversal_count'] == str(estimate['used_reversal_count'])
    if estimate['threshold'] is None:
        assert row['threshold'] == ''
    else:
        near(row['threshold'], estimate['threshold'])
    if estimate['log10_sd'] is None:
        assert row['log10_sd'] == ''
    else:
        near(row['log10_sd'], estimate['log10_sd'])
    assert json.loads(row['staircase_config_json']) == config
    assert_csv_row(row, mode, '', estimate['threshold'], STAMP['version'])


def expected_result(mode, plan, attempts, estimate, state, final_plan_condition):
    result = {
        'stop_reason': 'reversal_target',
        'threshold': estimate['threshold'],
        'threshold_reason': estimate_reason_text(estimate['reason']),
        'valid_count': len(attempts),
        'invalid_count': 0,
        'estimate_reason': estimate['reason'],
        'log10_sd': estimate['log10_sd'],
        'reversal_count': estimate['reversal_count'],
        'used_reversal_count': estimate['used_reversal_count'],
        'bound_hit_count': estimate['bound_hit_count'],
        'staircase_algorithm_version': SESSION_ALGORITHM,
        'staircase_stop_reason': 'ReversalTarget',
        'staircase_config': state['config'],
        'threshold_unit': 'deg' if mode == 'moving' else 'michelson_ratio',
    }
    if mode == 'moving':
        result.update(
            frequency_cpd=6,
            moving_condition=final_plan_condition,
            adjustment_unit='deg',
        )
    else:
        result.update(
            crowding_condition=final_plan_condition,
            adjustment_unit='michelson_ratio',
            contrast_definition=CROWDING_DEFINITION,
        )
    if mode == 'direction':
        result.update(
            opening_key_mapping=DIRECTION_KEY_MAPPING,
            response_definition=RESPONSE_DEFINITION,
        )
    result.update(expected_contrast(mode, '', estimate['threshold'], STAMP['version']))
    return result


def check_attempt_fields(mode, attempt, plan, state_before, state_after, transition,
                         response, width, height, dpr):
    assert attempt['plan_snapshot'] == plan, attempt['plan_snapshot']
    assert attempt['target'] == plan['target']
    near(attempt['contrast'], plan['contrast'])
    assert attempt['source'] == plan['source']
    assert attempt['calibration'] == calibration_for(width, height, dpr)
    assert attempt['staircase_before'] == staircase_record(
        state_before, int(plan['source']['random_states'][0]), state_before['streak'])
    assert attempt['staircase_after'] == staircase_record(
        state_after, int(plan['source']['random_states'][1]), state_after['streak'])
    near(attempt['step'], transition['level_after'] - transition['level_before'])
    assert attempt['session_step'] == transition['step']
    assert attempt['session_moved'] is transition['moved']
    assert attempt['session_reversal'] is transition['reversal']
    assert attempt['calibration_epoch'] == 1
    fields = {
        'id', 'plan_id', 'calibration_epoch', 'target', 'contrast', 'source',
        'plan_snapshot', 'calibration', 'staircase_before', 'staircase_after',
        'step', 'session_step', 'session_moved', 'session_reversal', 'outcome',
        'first_requested_at', 'first_presented_at', 'first_due_at',
        'response_started_at', 'response_deadline_at', 'responded_at',
    }
    if mode == 'crowding':
        fields |= {
            'gap_started_at', 'gap_due_at', 'second_requested_at',
            'second_presented_at', 'second_due_at',
        }
    if mode == 'direction':
        fields.add('selected_opening')
    else:
        fields.add('selected')
    assert set(attempt) == fields, set(attempt) ^ fields


def replay_protocol(mode, directory, width, height, dpr):
    filename = {'moving': 'moving', 'crowding': 'crowding', 'direction': 'direction'}[mode]
    document = json.loads((directory / f'{filename}.json').read_text())
    with (directory / f'{filename}.csv').open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    config = {'moving': MOVING_CONFIG, 'crowding': CROWDING_CONFIG,
              'direction': CROWDING_CONFIG}[mode]
    protocol = {'moving': MOVING_PROTOCOL, 'crowding': CROWDING_PROTOCOL,
                'direction': DIRECTION_PROTOCOL}[mode]
    plan_fn = {'moving': moving_plan, 'crowding': crowding_plan,
               'direction': direction_plan}[mode]
    assert set(document) == {'export_version', 'protocol', 'checkpoint', 'result'}
    assert (document['export_version'], document['protocol']) == (1, protocol)
    saved = document['checkpoint']
    assert set(saved) == {'version', 'slot', 'trial'}
    assert (saved['version'], saved['slot']) == (1, 'SessionA')
    trial = saved['trial']
    expected_trial_keys = {
        'plan', 'staircase', 'stage', 'required_calibration_epoch', 'attempts',
        'next_attempt_id', 'accepted_responses', 'notice',
    }
    if mode == 'moving':
        expected_trial_keys.add('frequency_cpd')
    assert set(trial) == expected_trial_keys, set(trial)
    if mode == 'moving':
        assert trial['frequency_cpd'] == 6
    attempts_data = trial['attempts']
    assert (trial['stage'], trial['required_calibration_epoch'],
            trial['next_attempt_id'], trial['accepted_responses'],
            trial['notice']) == ('Complete', 0, len(attempts_data),
                                 len(attempts_data), ''), trial
    assert len(attempts_data) == len(rows) == 7
    cursor, state = 2147483646, new_session(config)
    expected_plan = None
    responses = [True, True, True, False, True, True, True]
    preview_cursor, preview_state = cursor, new_session(config)
    for index, response in enumerate(responses, 1):
        preview_plan, preview_cursor_next = plan_fn(
            index, preview_cursor, preview_state['level'])
        if mode == 'direction':
            opening = preview_plan['crowding']['opening']
            chosen = opening if response else (
                'Down' if opening == 'Right' else 'Right')
            preview_correct = chosen == opening
        else:
            target = preview_plan['target']
            chosen = target if response else (
                'Second' if target == 'First' else 'First')
            preview_correct = chosen == target
        preview_state, _ = session_respond(preview_state, preview_correct)
        preview_cursor = preview_cursor_next
    final_estimate = session_estimate(preview_state)
    for index, (attempt, row, response) in enumerate(
            zip(attempts_data, rows, responses, strict=True), 1):
        plan, next_cursor = plan_fn(index, cursor, state['level'])
        expected_plan = plan
        before_state = copy.deepcopy(state)
        if mode == 'direction':
            expected_outcome = ['ValidOpening', plan['crowding']['opening']]
            chosen_opening = plan['crowding']['opening'] if response else (
                'Down' if plan['crowding']['opening'] == 'Right' else 'Right')
            expected_outcome = ['ValidOpening', chosen_opening]
            assert attempt['outcome'] == expected_outcome
            assert attempt['selected_opening'] == chosen_opening
            assert row['response_opening'] == chosen_opening.lower()
            assert row['opening_key_mapping'] == DIRECTION_KEY_MAPPING
            correct = chosen_opening == plan['crowding']['opening']
        else:
            chosen = plan['target'] if response else (
                'Second' if plan['target'] == 'First' else 'First')
            assert attempt['outcome'] == ['Valid', chosen]
            assert attempt['selected'] == chosen
            correct = chosen == plan['target']
        assert correct is response
        state, transition = session_respond(state, correct)
        check_attempt_fields(mode, attempt, plan, before_state, state, transition,
                             response, width, height, dpr)
        if mode == 'crowding':
            two_interval_timing(attempt, row)
        else:
            single_timing(attempt, row)
        check_common_cells(mode, plan, attempt, row, before_state, state,
                           transition, config, final_estimate, 'reversal_target',
                           width, height, dpr)
        if mode == 'moving':
            condition = plan['moving']
            assert row['protocol'] == MOVING_PROTOCOL
            assert row['frequency_cpd'] == '6'
            assert row['moving_direction'] == moving_direction_name(condition['direction'])
            assert row['shift_axis'] == condition['axis']
            assert row['flank_arrangement'] == condition['flank_arrangement']
            near(row['carrier_direction_deg'], condition['carrier_direction_deg'])
            near(row['gap_deg'], condition['gap_deg'])
            assert row['key_mapping'] == condition['key_mapping']
        else:
            condition = plan['crowding']
            assert row['protocol'] == protocol
            assert row['crowding_opening'] == condition['opening'].lower()
            near(row['letter_size_deg'], condition['letter_size_deg'])
            near(row['gap_ratio'], condition['gap_ratio'])
            near(row['center_spacing_deg'], condition['center_spacing_deg'])
            near(row['edge_gap_deg'], condition['edge_gap_deg'])
            assert row['grid_n'] == str(condition['grid_n'])
            assert row['contrast_definition'] == CROWDING_DEFINITION
        if mode == 'moving':
            expected_header = BASE_CSV.copy()
            expected_header[17] = 'applied_level_step'
            expected_header += ['frequency_cpd', 'science_version',
                                'science_source_kind', 'science_package_sha256',
                                'protocol', 'moving_direction', 'shift_axis',
                                'flank_arrangement', 'carrier_direction_deg',
                                'gap_deg', 'key_mapping'] + SESSION_CSV + CONTRAST_COLUMNS
        elif mode == 'crowding':
            expected_header = BASE_CSV.copy()
            expected_header[17] = 'applied_level_step'
            expected_header += ['science_version', 'science_source_kind',
                                'science_package_sha256', 'protocol',
                                'crowding_opening', 'letter_size_deg', 'gap_ratio',
                                'center_spacing_deg', 'edge_gap_deg', 'grid_n',
                                'contrast_definition'] + SESSION_CSV + CONTRAST_COLUMNS
        else:
            expected_header = BASE_CSV.copy()
            expected_header[17] = 'applied_level_step'
            expected_header += ['science_version', 'science_source_kind',
                                'science_package_sha256', 'protocol',
                                'crowding_opening', 'letter_size_deg', 'gap_ratio',
                                'center_spacing_deg', 'edge_gap_deg', 'grid_n',
                                'contrast_definition', 'response_opening',
                                'opening_key_mapping'] + SESSION_CSV + CONTRAST_COLUMNS
        assert list(row) == expected_header, list(row)
        cursor = next_cursor
    assert trial['plan'] == expected_plan
    assert trial['staircase'] == staircase_record(state, cursor, state['streak'])
    estimate = session_estimate(state)
    assert estimate['reason'] == 'Estimated'
    final_condition = expected_plan['moving'] if mode == 'moving' else expected_plan['crowding']
    expected = expected_result(mode, expected_plan, attempts_data, estimate, state,
                               final_condition)
    result = document['result']
    assert set(result) == set(expected), (set(result) ^ set(expected))
    for key, value in expected.items():
        if key in ('threshold', 'log10_sd'):
            if value is None:
                assert result[key] is None
            else:
                near(result[key], value)
        else:
            assert result[key] == value, (key, result[key], value)
    if mode == 'moving':
        near(estimate['threshold'], 0.9486832980505138)
    else:
        near(estimate['threshold'], 0.4472135954999579)


def replay_moving(directory, width, height, dpr):
    replay_protocol('moving', directory, width, height, dpr)


def replay_crowding(directory, width, height, dpr):
    replay_protocol('crowding', directory, width, height, dpr)


def replay_direction(directory, width, height, dpr):
    replay_protocol('direction', directory, width, height, dpr)


def mutations(directory, width, height, dpr):
    count = 0
    documents = {}
    row_sets = {}
    for mode, filename in (('moving', 'moving'), ('crowding', 'crowding'),
                           ('direction', 'direction')):
        documents[mode] = json.loads((directory / f'{filename}.json').read_text())
        with (directory / f'{filename}.csv').open(newline='') as stream:
            row_sets[mode] = list(csv.DictReader(stream))
    altered_docs = []
    doc = copy.deepcopy(documents['moving'])
    doc['checkpoint']['trial']['attempts'][2]['plan_snapshot']['moving'][
        'direction'] = 'Down'
    altered_docs.append(('moving-direction', 'moving', doc))
    doc = copy.deepcopy(documents['moving'])
    doc['checkpoint']['trial']['attempts'][0]['calibration']['distance_mm'] = 550
    altered_docs.append(('moving-calibration', 'moving', doc))
    doc = copy.deepcopy(documents['crowding'])
    doc['checkpoint']['trial']['attempts'][1]['plan_snapshot']['crowding'][
        'opening'] = 'Up'
    altered_docs.append(('crowding-opening', 'crowding', doc))
    doc = copy.deepcopy(documents['crowding'])
    doc['result']['contrast_definition'] = 'Lmin = L0 * (1 - contrast)'
    altered_docs.append(('crowding-definition', 'crowding', doc))
    doc = copy.deepcopy(documents['direction'])
    doc['checkpoint']['trial']['attempts'][2]['plan_snapshot']['crowding'][
        'opening'] = 'Up'
    altered_docs.append(('direction-opening', 'direction', doc))
    doc = copy.deepcopy(documents['direction'])
    doc['checkpoint']['trial']['attempts'][3]['selected_opening'] = 'Up'
    altered_docs.append(('direction-selected-opening', 'direction', doc))
    altered_rows = []
    rows = copy.deepcopy(row_sets['moving'])
    rows[1]['moving_direction'] = 'left'
    altered_rows.append(('moving-csv-direction', 'moving', rows))
    rows = copy.deepcopy(row_sets['moving'])
    rows[3]['applied_level_step'] = '0.2'
    altered_rows.append(('moving-csv-step', 'moving', rows))
    rows = copy.deepcopy(row_sets['crowding'])
    rows[0]['crowding_opening'] = 'left'
    altered_rows.append(('crowding-csv-opening', 'crowding', rows))
    rows = copy.deepcopy(row_sets['crowding'])
    rows[2]['contrast_after'] = '0.5'
    altered_rows.append(('crowding-csv-contrast', 'crowding', rows))
    rows = copy.deepcopy(row_sets['direction'])
    rows[0]['response_opening'] = 'left'
    altered_rows.append(('direction-csv-response', 'direction', rows))
    rows = copy.deepcopy(row_sets['direction'])
    rows[1]['opening_key_mapping'] = 'left:ArrowLeft'
    altered_rows.append(('direction-csv-mapping', 'direction', rows))
    for name, mode, document in altered_docs:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            filename = mode
            (path / f'{filename}.json').write_text(json.dumps(document))
            with (path / f'{filename}.csv').open('w', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=list(row_sets[mode][0]))
                writer.writeheader()
                writer.writerows(row_sets[mode])
            try:
                replay_protocol(mode, path, width, height, dpr)
            except AssertionError:
                count += 1
            else:
                raise AssertionError(('accepted mutation', name))
    for name, mode, rows in altered_rows:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            filename = mode
            (path / f'{filename}.json').write_text(json.dumps(documents[mode]))
            with (path / f'{filename}.csv').open('w', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            try:
                replay_protocol(mode, path, width, height, dpr)
            except AssertionError:
                count += 1
            else:
                raise AssertionError(('accepted mutation', name))
    print(f'Rejected {count} moving/crowding/direction mutations')


def main():
    global STAMP
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, nargs='+')
    parser.add_argument('--stamp', type=Path, required=True)
    parser.add_argument('--mutations', action='store_true')
    options = parser.parse_args()
    STAMP = json.loads(options.stamp.read_text())
    assert set(STAMP) == {'version', 'kind', 'sha256'}, STAMP
    assert STAMP['version'] == '0.6.0', STAMP
    for directory in options.directory:
        width, height, dpr = map(
            int, directory.name.replace('-dpr', 'x').split('x'))
        replay_moving(directory, width, height, dpr)
        replay_crowding(directory, width, height, dpr)
        replay_direction(directory, width, height, dpr)
        if options.mutations:
            mutations(directory, width, height, dpr)
        print(directory.name, 'moving, crowding and direction replayed, all CSV columns checked')


if __name__ == '__main__':
    main()
