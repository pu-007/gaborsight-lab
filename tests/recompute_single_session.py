"""Independently replay single-target Science staircase session downloads."""

import argparse
import copy
import csv
import json
import math
from decimal import Decimal
from pathlib import Path

from contrast_reference import assert_result, expected as expected_contrast


ALGORITHM = 'minstd-rand-2ifc-v1'
SESSION_VERSION = 'staircase-session-v1'
CONFIG = {
    'start_level': Decimal('0.4'),
    'min_level': Decimal('0.1'),
    'max_level': Decimal('0.9'),
    'step_domain': 'geometric',
    'decrease_ratio': Decimal('0.5'),
    'increase_ratio': Decimal('2.0'),
    'target_reversals': 2,
    'max_valid_trials': 12,
    'discard_initial_reversals': 0,
    'min_used_reversals': 2,
}
CALIBRATION = ('card_mm', 'card_buffer_px', 'distance_mm', 'width_css_px',
               'height_css_px', 'width_buffer_px', 'height_buffer_px')
NUMBER = {'First': '1', 'Second': '2', None: ''}
REASON_TEXT = {
    'Estimated': 'estimated',
    'NoValidResponses': 'no_valid_responses',
    'NotStopped': 'not_stopped',
    'InsufficientReversals': 'insufficient_reversals',
    'BoundDominated': 'bound_dominated',
    'UnrepresentableThreshold': 'unrepresentable_threshold',
}


def near(value, expected, tol=1.0e-12):
    actual = float(value)
    assert math.isfinite(actual) and abs(actual - float(expected)) <= tol, (value, expected)


def session_apply(state, correct):
    next_state = {
        'streak': state['streak'], 'level': state['level'],
        'direction': state['direction'], 'valid': state['valid'],
        'bound': state['bound'], 'reversals': list(state['reversals']),
        'responses': list(state['responses']), 'stop': state['stop'],
    }
    next_state['valid'] += 1
    next_state['responses'].append(correct)
    if not correct:
        step, next_state['streak'] = 'Increase', 0
    elif next_state['streak'] == 2:
        step, next_state['streak'] = 'Decrease', 0
    else:
        step, next_state['streak'] = 'Hold', next_state['streak'] + 1
    before = next_state['level']
    after, moved, reversal = before, False, False
    if step != 'Hold':
        ratio = CONFIG['decrease_ratio'] if step == 'Decrease' else CONFIG['increase_ratio']
        raw = before * ratio
        hits = raw <= CONFIG['min_level'] or raw >= CONFIG['max_level']
        if raw <= CONFIG['min_level']:
            after = CONFIG['min_level']
        elif raw >= CONFIG['max_level']:
            after = CONFIG['max_level']
        else:
            after = raw
        moved = after != before
        if hits:
            next_state['bound'] += 1
        if moved:
            if next_state['direction'] is not None and next_state['direction'] != step:
                reversal = True
                next_state['reversals'].append(before)
            next_state['direction'] = step
    next_state['level'] = after
    if len(next_state['reversals']) >= CONFIG['target_reversals']:
        next_state['stop'] = 'ReversalTarget'
    elif next_state['valid'] >= CONFIG['max_valid_trials']:
        next_state['stop'] = 'ValidTrialLimit'
    else:
        next_state['stop'] = None
    transition = dict(step=step, moved=moved, reversal=reversal, value=after - before)
    return next_state, transition


def initial_state():
    return dict(streak=0, level=CONFIG['start_level'], direction=None, valid=0,
                bound=0, reversals=[], responses=[], stop=None)


def state_of(cursor, state):
    session = dict(
        algorithm_version=SESSION_VERSION,
        config=dict(CONFIG),
        responses=list(state['responses']),
        valid_count=state['valid'],
        reversal_count=len(state['reversals']),
        bound_hit_count=state['bound'],
    )
    if state['stop'] is not None:
        session['stop_reason'] = state['stop']
    return dict(cursor=str(cursor), streak=state['streak'],
                contrast=state['level'], session=session)


def estimate_of(state):
    valid = state['valid']
    reversals = state['reversals']
    rev = len(reversals)
    used = max(0, rev - CONFIG['discard_initial_reversals'])
    threshold = spread = None
    if valid == 0:
        reason = 'NoValidResponses'
    elif state['stop'] is None:
        reason = 'NotStopped'
    elif state['bound'] >= valid - valid // 2:
        reason = 'BoundDominated'
    elif used < CONFIG['min_used_reversals']:
        reason = 'InsufficientReversals'
    else:
        logs = [math.log10(float(v)) for v in reversals[CONFIG['discard_initial_reversals']:]]
        mean = sum(logs) / len(logs)
        candidate = 10 ** mean
        if not math.isfinite(candidate) or candidate <= 0:
            reason = 'UnrepresentableThreshold'
        else:
            reason = 'Estimated'
            threshold = candidate
            if len(logs) >= 2:
                spread = math.sqrt(sum((value - mean) ** 2 for value in logs) / (len(logs) - 1))
    return dict(reason=reason, threshold=threshold, log10_sd=spread,
                valid=valid, reversals=rev, used=used, bound=state['bound'])


def compare_row(row, expected):
    assert set(row) == set(expected), (set(row) ^ set(expected))
    for key, value in expected.items():
        if key == 'staircase_config_json':
            parsed = json.loads(row[key])
            assert set(parsed) == set(value), (key, parsed)
            for field, number in value.items():
                if isinstance(number, str):
                    assert parsed[field] == number, (key, field)
                elif isinstance(number, int):
                    assert parsed[field] == number, (key, field)
                else:
                    near(parsed[field], number)
        elif value is None:
            assert row[key] == '', (key, row[key])
        elif isinstance(value, bool):
            assert row[key] == ('true' if value else 'false'), (key, row[key], value)
        elif isinstance(value, Decimal):
            near(row[key], float(value))
        elif isinstance(value, int):
            assert int(row[key]) == value, (key, row[key], value)
        else:
            assert row[key] == str(value), (key, row[key], value)


def replay(slot, document, rows, width, height, dpr, stamp):
    assert document['export_version'] == 1
    assert document['protocol'] == 'single_target_2ifc'
    saved = document['checkpoint']
    assert (saved['version'], saved['slot']) == (1, 'Session' + slot.upper())
    trial, result = saved['trial'], document['result']
    cpd = 2 if slot == 'a' else 4
    seed = 1 if slot == 'a' else 30000
    assert trial['frequency_cpd'] == cpd
    assert 'active' not in trial
    if slot == 'a':
        outcomes = [
            ('Valid', True),
            ('Invalid', 'FocusLost' if dpr == 1 else 'PageRestart'),
            ('Valid', True), ('Valid', True), ('Valid', False),
            ('Valid', True), ('Valid', True), ('Valid', True),
        ]
    else:
        outcomes = [('Invalid', 'FullscreenExit')]
    settings = ([(401, 500, 1)] * 2 + [(428, 550, 2)] * 6
                if slot == 'a' else [(401, 600, 1)])
    calibrations = [
        dict(zip(CALIBRATION, (Decimal('85.6'), card * dpr, distance, width, height,
                               width * dpr, height * dpr), strict=True),
             calibration_epoch=epoch)
        for card, distance, epoch in settings
    ]
    assert len(trial['attempts']) == len(rows) == len(outcomes) == len(calibrations)

    cursor = seed
    plan_id = 1
    pending = None
    plan_draw = None
    state = initial_state()
    last_plan = None
    final_state = initial_state()
    for status, detail in outcomes:
        if status == 'Valid':
            final_state, _ = session_apply(final_state, detail)
    final_estimate = estimate_of(final_state)
    for index, (attempt, row, outcome, calibration) in enumerate(
            zip(trial['attempts'], rows, outcomes, calibrations, strict=True), 1):
        if pending is None:
            plan_draw = cursor * 48271 % 2147483647
            target = 'First' if plan_draw <= 1073741823 else 'Second'
            pending = dict(
                id=plan_id, target=target,
                source=dict(science_package=stamp, algorithm_version=ALGORITHM,
                            random_states=[str(cursor), str(plan_draw)]),
                contrast=state['level'],
                stimulus_ms=500, gap_ms=200, response_ms=1500,
                max_frame_ms=80, max_lateness_ms=80,
            )
            last_plan = pending
        plan = pending
        assert attempt['plan_id'] == plan_id
        assert attempt['plan_snapshot'] == plan
        assert attempt['source'] == plan['source']
        assert attempt['target'] == plan['target']
        assert attempt['contrast'] == plan['contrast']
        before = state_of(cursor, state)
        assert attempt['staircase_before'] == before
        observed_cal = dict(attempt['calibration'], calibration_epoch=attempt['calibration_epoch'])
        assert observed_cal == calibration, (index, observed_cal, calibration)
        assert {key: Decimal(row[key]) for key in calibration
                if key != 'calibration_epoch'} == {
            key: Decimal(str(value)) for key, value in calibration.items()
            if key != 'calibration_epoch'
        }

        status, detail = outcome
        transition = None
        selected_label = None
        after = None
        if status == 'Valid':
            correct = detail
            selected_label = plan['target'] if correct else (
                'Second' if plan['target'] == 'First' else 'First')
            assert attempt['outcome'] == ['Valid', selected_label]
            assert attempt['selected'] == selected_label
            state, transition = session_apply(state, correct)
            cursor = plan_draw
            after = state_of(cursor, state)
            assert attempt['staircase_after'] == after
            assert attempt['session_step'] == transition['step']
            assert attempt['session_moved'] is transition['moved']
            assert attempt['session_reversal'] is transition['reversal']
            assert Decimal(attempt['step']) == transition['value'], (
                attempt['step'], transition['value'])
            elapsed = attempt['responded_at'] - attempt['response_started_at']
            assert 0 <= elapsed < plan['response_ms']
            plan_id_used = plan['id']
            if state['stop'] is None:
                pending = None
                plan_id += 1
        else:
            assert attempt['outcome'] == ['Invalid', detail]
            assert attempt.get('selected') is None
            for key in ('staircase_after', 'step', 'session_step',
                        'session_moved', 'session_reversal'):
                assert key not in attempt, (index, key)
            plan_id_used = plan['id']

        estimate = estimate_of(state)
        after_row = None if after is None else after
        expected = dict(
            session=slot, plan=str(plan_id_used), attempt=str(index),
            status=status.lower(), invalid_reason='' if status == 'Valid' else detail,
            target=NUMBER[plan['target']], selected=NUMBER[selected_label],
            science_revision='', algorithm_version=ALGORITHM,
            draw_before=plan['source']['random_states'][0],
            draw_after=plan['source']['random_states'][1],
            cursor_before=before['cursor'], streak_before=str(before['streak']),
            contrast_before=before['contrast'],
            cursor_after='' if after_row is None else after_row['cursor'],
            streak_after='' if after_row is None else str(after_row['streak']),
            contrast_after='' if after_row is None else after_row['contrast'],
            applied_level_step='' if transition is None else transition['value'],
            stimulus_contrast=plan['contrast'],
            response_ms='' if status != 'Valid' else attempt['responded_at'] - attempt['response_started_at'],
            stop_reason=result['stop_reason'] or '',
            threshold_reason=result['threshold_reason'],
            calibration_epoch=str(calibration['calibration_epoch']),
            frequency_cpd=str(cpd),
            science_version=stamp['version'], science_source_kind=stamp['kind'],
            science_package_sha256=stamp['sha256'],
            staircase_algorithm_version=SESSION_VERSION,
            session_step='' if transition is None else transition['step'],
            transition_moved=None if transition is None else transition['moved'],
            transition_reversal=None if transition is None else transition['reversal'],
            session_valid_count=final_estimate['valid'],
            session_reversal_count=final_estimate['reversals'],
            session_bound_hit_count=final_estimate['bound'],
            session_stop_reason=final_state['stop'] or '',
            estimate_reason=final_estimate['reason'],
            threshold='' if final_estimate['threshold'] is None else final_estimate['threshold'],
            log10_sd='' if final_estimate['log10_sd'] is None else final_estimate['log10_sd'],
            used_reversal_count=final_estimate['used'],
            staircase_config_json=dict(CONFIG),
        )
        expected.update(expected_contrast(
            'single', 'single_target_2ifc', final_estimate['threshold'],
            stamp['version']))
        expected.update({key: calibration[key] for key in CALIBRATION})
        # Calibration fields in CSV are numbers, not the epoch column.
        expected.update(calibration_epoch=str(calibration['calibration_epoch']))
        # Compare with numeric tolerance for Decimal and float fields.
        assert set(row) == set(expected), (index, set(row) ^ set(expected))
        for key, value in expected.items():
            if key == 'staircase_config_json':
                parsed = json.loads(row[key])
                assert set(parsed) == set(CONFIG)
                for field, number in CONFIG.items():
                    if isinstance(number, str):
                        assert parsed[field] == number
                    elif isinstance(number, int):
                        assert parsed[field] == number
                    else:
                        near(parsed[field], number)
            elif value is None:
                assert row[key] == '', (index, key, row[key])
            elif value == '':
                assert row[key] == '', (index, key, row[key])
            elif isinstance(value, bool):
                assert row[key] == ('true' if value else 'false'), (index, key, row[key])
            elif isinstance(value, (int, Decimal, float)):
                if isinstance(value, int):
                    assert int(row[key]) == value, (index, key, row[key])
                else:
                    near(row[key], value)
            else:
                assert row[key] == str(value), (index, key, row[key], value)

    assert trial['accepted_responses'] == state['valid']
    assert trial['next_attempt_id'] == len(outcomes)
    assert trial['plan'] == last_plan
    assert trial['staircase'] == state_of(cursor, state)
    if slot == 'a':
        assert trial['stage'] == 'Complete' and 'next_plan' not in trial
        assert trial.get('stopped') is None
    else:
        assert trial['stage'] == 'Retry' and 'next_plan' not in trial
        assert trial.get('stopped') is True
    estimate = estimate_of(state)
    assert result['stop_reason'] == ('reversal_target' if slot == 'a' else 'user_stopped')
    assert result['threshold_reason'] == REASON_TEXT[estimate['reason']]
    assert result['estimate_reason'] == estimate['reason']
    assert result['valid_count'] == estimate['valid']
    assert result['invalid_count'] == len(outcomes) - estimate['valid']
    assert result['frequency_cpd'] == cpd
    assert result['reversal_count'] == estimate['reversals']
    assert result['used_reversal_count'] == estimate['used']
    assert result['bound_hit_count'] == estimate['bound']
    assert result['threshold_unit'] == 'michelson_ratio'
    assert result['staircase_algorithm_version'] == SESSION_VERSION
    assert result['staircase_stop_reason'] == state['stop']
    assert result['staircase_config'] == dict(CONFIG)
    if estimate['threshold'] is None:
        assert result['threshold'] is None
    else:
        near(result['threshold'], estimate['threshold'])
    if estimate['log10_sd'] is None:
        assert result['log10_sd'] is None
    else:
        near(result['log10_sd'], estimate['log10_sd'])
    expected_keys = {
        'stop_reason', 'threshold', 'threshold_reason', 'estimate_reason',
        'valid_count', 'invalid_count', 'frequency_cpd', 'log10_sd',
        'reversal_count', 'used_reversal_count', 'bound_hit_count',
        'threshold_unit', 'staircase_algorithm_version', 'staircase_stop_reason',
        'staircase_config', 'contrast_sensitivity',
        'contrast_sensitivity_unit', 'contrast_sensitivity_source',
        'contrast_sensitivity_reason',
    }
    assert set(result) == expected_keys, set(result) ^ expected_keys
    assert_result(result, 'single', 'single_target_2ifc', stamp['version'])
    return result


def mutations(slot, document, rows, width, height, dpr, stamp):
    count = 0
    for index in range(len(rows)):
        for key, value in (
            ('estimate_reason', 'Estimated' if slot == 'b' else 'NoValidResponses'),
            ('session_valid_count', '99'),
            ('session_reversal_count', '99'),
            ('transition_reversal',
             'false' if rows[index]['transition_reversal'] == 'true' else 'true'),
        ):
            changed = copy.deepcopy(rows)
            changed[index][key] = value
            try:
                replay(slot, document, changed, width, height, dpr, stamp)
            except AssertionError:
                count += 1
            else:
                raise AssertionError(('accepted CSV mutation', key, index))
    attempts = copy.deepcopy(document['checkpoint']['trial']['attempts'])
    for index, attempt in enumerate(attempts):
        if 'session_step' in attempt:
            changed = copy.deepcopy(document['checkpoint']['trial']['attempts'])
            changed[index]['session_reversal'] = not attempt['session_reversal']
            altered = copy.deepcopy(document)
            altered['checkpoint']['trial']['attempts'] = changed
            try:
                replay(slot, altered, rows, width, height, dpr, stamp)
            except AssertionError:
                count += 1
            else:
                raise AssertionError(('accepted JSON mutation', index))
    print(f'Rejected {count} session mutations')


def calibration_mutations(slot, document, rows, width, height, dpr, stamp):
    count = 0
    attempts = document['checkpoint']['trial']['attempts']
    for index in range(len(attempts)):
        for key in CALIBRATION + ('calibration_epoch',):
            for json_change, csv_change in ((True, False), (False, True), (True, True)):
                altered = copy.deepcopy(document)
                altered_rows = copy.deepcopy(rows)
                if json_change:
                    target = altered['checkpoint']['trial']['attempts'][index]
                    if key == 'calibration_epoch':
                        target[key] = target[key] + 1
                    else:
                        target['calibration'][key] = target['calibration'][key] + (
                            Decimal('50') if key == 'distance_mm' else Decimal('1'))
                if csv_change:
                    current = Decimal(altered_rows[index][key])
                    altered_rows[index][key] = str(
                        current + (Decimal('50') if key == 'distance_mm' else Decimal('1')))
                try:
                    replay(slot, altered, altered_rows, width, height, dpr, stamp)
                except AssertionError:
                    count += 1
                else:
                    raise AssertionError(('accepted calibration mutation', slot, index, key,
                                          json_change, csv_change))
    print(f'Rejected {count} calibration mutations')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, nargs='+')
    parser.add_argument('--stamp', type=Path, required=True)
    parser.add_argument('--mutations', action='store_true')
    options = parser.parse_args()
    stamp = json.loads(options.stamp.read_text())
    for directory in options.directory:
        width, height, dpr = map(int, directory.name.replace('-dpr', 'x').split('x'))
        for slot in ('a', 'b'):
            document = json.loads((directory / f'{slot}.json').read_text(), parse_float=Decimal)
            with (directory / f'{slot}.csv').open(newline='') as stream:
                rows = list(csv.DictReader(stream))
            result = replay(slot, document, rows, width, height, dpr, stamp)
            if options.mutations:
                mutations(slot, document, rows, width, height, dpr, stamp)
                calibration_mutations(slot, document, rows, width, height, dpr, stamp)
            print(directory.name, slot, len(rows), 'rows replayed', json.dumps(result, default=float))


if __name__ == '__main__':
    main()
