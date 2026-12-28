"""Independently replay the two synthetic clear-image downloads. No Lab or Science imports."""

import argparse
import copy
import csv
import json
import math
from pathlib import Path


PROTOCOL = 'clear_image_2ifc_linear_demo_v1'
DEFINITION = 'high = reference * (1 + delta); low = reference / (1 + delta)'
ALGORITHM = 'minstd-rand-2ifc-v1'
CALIBRATION = ('card_mm', 'card_buffer_px', 'distance_mm', 'width_css_px',
               'height_css_px', 'width_buffer_px', 'height_buffer_px')
NUMBER = {'First': '1', 'Second': '2', None: ''}


def near(value, expected):
    assert math.isfinite(float(value)) and abs(float(value) - expected) <= 2e-12, (value, expected)


def timing(row, attempt):
    plan = attempt['plan_snapshot']
    assert tuple(plan[key] for key in ('stimulus_ms', 'gap_ms', 'response_ms',
                                     'max_frame_ms', 'max_lateness_ms')) == (500, 200, 1500, 80, 80)
    edges = ('first_requested_at', 'first_presented_at', 'first_due_at', 'gap_started_at',
             'gap_due_at', 'second_requested_at', 'second_presented_at', 'second_due_at',
             'response_started_at', 'response_deadline_at')
    if attempt['outcome'] == ['Invalid', 'FocusLost']:
        assert attempt['first_requested_at'] <= attempt['first_presented_at'] <= attempt['interrupted_at']
        assert 'responded_at' not in attempt and row['response_ms'] == ''
        return
    values = [attempt[key] for key in edges]
    assert all(math.isfinite(value) and value >= 0 for value in values)
    assert values == sorted(values)
    first_req, first, first_due, gap, gap_due, second_req, second, second_due, response, deadline = values
    for a, b, duration in ((first, first_due, 500), (gap, gap_due, 200),
                           (second, second_due, 500), (response, deadline, 1500)):
        near(b - a, duration)
    assert all(0 <= elapsed <= 80 for elapsed in (
        first - first_req, gap - first_due, second_req - gap_due, second - second_req, response - second_due,
    ))
    if attempt['outcome'][0] == 'Valid':
        assert response <= attempt['responded_at'] < deadline
        near(row['response_ms'], attempt['responded_at'] - response)
    else:
        assert attempt['interrupted_at'] >= deadline and 'responded_at' not in attempt
        assert row['response_ms'] == ''


def replay(slot, record, rows, width, height, dpr, revision):
    assert (record['protocol'], record['export_version']) == (PROTOCOL, 1)
    saved = record['checkpoint']
    assert (saved['version'], saved['slot']) == (1, 'Session' + slot.upper())
    trial, result = saved['trial'], record['result']
    assert 'active' not in trial
    if slot == 'a':
        frequency, seed, stop = 2, 1, 'plan_exhausted'
        outcomes = [('Valid', 'First'), ('Invalid', 'FocusLost'), ('Valid', 'First'),
                    ('Valid', 'Second'), ('Valid', 'First')]
        epochs, distances = [1, 1, 2, 2, 2], [500, 500, 550, 550, 550]
    else:
        frequency, seed, stop = 4, 30000, 'user_stopped'
        outcomes = [('Invalid', 'ResponseTimeout')]
        epochs, distances = [1], [500]
    assert trial['frequency_cpd'] == frequency
    assert len(trial['attempts']) == len(rows) == len(outcomes)
    count = sum(status == 'Valid' for status, _ in outcomes)
    threshold_reason = 'estimator_unavailable' if count else 'no_valid_attempts'
    assert result == {
        'frequency_cpd': frequency, 'valid_count': count, 'invalid_count': len(outcomes) - count,
        'stop_reason': stop, 'threshold': None, 'threshold_reason': threshold_reason,
        'relative_increment_definition': DEFINITION, 'reference_source': 'fixed_demo_reference',
        'staircase_variable': 'relative_increment', 'linear_increment_step': .1, 'max_valid_trials': 4,
        'stimulus_geometry': dict(sigma_u_deg=.25, sigma_v_deg=.5, direction_deg=0, phase_deg=0,
                                  background_linear=.5, quantization='Nearest',
                                  window_width_buffer_px=512, window_height_buffer_px=512),
    }
    cursor, streak, increment, plan_id = seed, 0, .6, 1
    for index, (row, attempt, outcome, epoch, distance) in enumerate(zip(
            rows, trial['attempts'], outcomes, epochs, distances, strict=True), start=1):
        assert None not in row and all(value is not None for value in row.values())
        next_cursor = 48271 * cursor % 2147483647
        target = 'First' if next_cursor <= 1073741823 else 'Second'
        high, low = .4 * (1 + increment), .4 / (1 + increment)
        first, second = (high, low) if target == 'First' else (low, high)
        assert 0 < low < .4 < high <= 1
        source = dict(science_revision=revision, algorithm_version=ALGORITHM,
                      random_states=[str(cursor), str(next_cursor)])
        plan = attempt['plan_snapshot']
        assert (attempt['id'], attempt['plan_id'], attempt['target'], attempt['calibration_epoch']) == (index, plan_id, target, epoch)
        assert (plan['id'], plan['target'], plan['source'], attempt['source']) == (plan_id, target, source, source)
        for value in (plan['contrast'], attempt['contrast'], row['relative_increment'], row['relative_increment_before']):
            near(value, increment)
        pair = plan['clear_stimulus']
        assert set(pair) == {'reference_contrast', 'first_contrast', 'second_contrast'}
        for expected, key in zip((.4, first, second), ('reference_contrast', 'first_contrast', 'second_contrast'), strict=True):
            near(pair[key], expected)
            near(row[key], expected)
        assert attempt['calibration'] == dict(zip(CALIBRATION, (85.6, 401*dpr, distance, width, height, width*dpr, height*dpr), strict=True))
        for key in CALIBRATION:
            near(row[key], attempt['calibration'][key])
        status, value = outcome
        assert attempt['outcome'] == list(outcome)
        selected = value if status == 'Valid' else None
        assert attempt.get('selected') == selected
        assert attempt['staircase_before'] == dict(cursor=str(cursor), streak=streak, contrast=increment)
        assert all(row[key] == expected for key, expected in {
            'session': slot, 'plan': str(plan_id), 'attempt': str(index), 'status': status.lower(),
            'invalid_reason': value if selected is None else '', 'target': NUMBER[target], 'selected': NUMBER[selected],
            'science_revision': revision, 'algorithm_version': ALGORITHM, 'draw_before': str(cursor),
            'draw_after': str(next_cursor), 'cursor_before': str(cursor), 'streak_before': str(streak),
            'stop_reason': stop, 'threshold_reason': threshold_reason, 'calibration_epoch': str(epoch),
            'frequency_cpd': str(frequency), 'protocol': PROTOCOL, 'reference_source': 'fixed_demo_reference',
            'relative_increment_definition': DEFINITION, 'max_valid_trials': '4',
        }.items())
        near(row['linear_increment_step'], .1)
        if selected is None:
            assert 'staircase_after' not in attempt and 'step' not in attempt
            assert all(row[key] == '' for key in ('cursor_after', 'streak_after', 'relative_increment_after', 'requested_increment_step'))
        else:
            correct = selected == target
            step = -.1 if correct and streak == 2 else .1 if not correct else 0.0
            streak = streak + 1 if correct and streak < 2 else 0
            cursor = next_cursor
            increment = max(.04, min(1, round(increment + step, 2)))
            assert attempt['staircase_after'] == dict(cursor=str(cursor), streak=streak, contrast=increment)
            assert attempt['step'] == step
            assert (row['cursor_after'], row['streak_after']) == (str(cursor), str(streak))
            near(row['relative_increment_after'], increment)
            near(row['requested_increment_step'], step)
            plan_id += 1
        timing(row, attempt)
    assert trial['accepted_responses'] == count and trial['next_attempt_id'] == len(rows)
    assert trial['plan'] == trial['attempts'][-1]['plan_snapshot'] and 'next_plan' not in trial
    assert trial['staircase'] == dict(cursor=str(cursor), streak=streak, contrast=increment)
    assert trial['stage'] == ('Complete' if count else 'Retry')
    assert trial.get('stopped', False) == (slot == 'b')
    return result


def run(directory, revision):
    width, height, dpr = map(int, directory.name.replace('-dpr', 'x').split('x'))
    for slot in ('a', 'b'):
        record = json.loads((directory / f'{slot}.json').read_text())
        with (directory / f'{slot}.csv').open(newline='') as source:
            rows = list(csv.DictReader(source))
        args = (width, height, dpr, revision)
        result = replay(slot, record, rows, *args)
        for key in ('first_contrast', 'second_contrast', 'reference_contrast', 'relative_increment',
                    'target', 'distance_mm', 'card_buffer_px', 'calibration_epoch', 'protocol'):
            tampered = copy.deepcopy(rows)
            tampered[0][key] = '-9'
            try:
                replay(slot, record, tampered, *args)
            except AssertionError:
                continue
            raise AssertionError(f'accepted mutation of {slot}/{key}')
        print(directory.name, slot, len(rows), 'rows, 9 mutations rejected', json.dumps(result))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, nargs='+')
    parser.add_argument('--revision', required=True)
    options = parser.parse_args()
    for directory in options.directory:
        run(directory, options.revision)
