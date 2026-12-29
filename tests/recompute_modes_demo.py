"""Independently replay Lab moving-Gabor and crowding browser downloads.

No Lab or Science imports are used. Each protocol is regenerated from the
documented constants, deterministic random seeds, response rows and the
supplied Science 0.4.0 identity stamp, then compared with both JSON and CSV.
"""

import argparse
import copy
import csv
import json
import math
from pathlib import Path


ALGORITHM = 'minstd-rand-2ifc-v1'
MOD = 2147483647
MOVING_PROTOCOL = 'moving_gabor_direction_1afc_v1'
CROWDING_PROTOCOL = 'crowding_letter_array_2ifc_v1'
CROWDING_DEFINITION = (
    'Lmin = L0 * (1 - contrast) / (1 + contrast); L0 = 0.5 linear'
)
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


def respond(streak, correct, before, low, high):
    if not correct:
        next_streak, step = 0, 0.1
    elif streak == 0:
        next_streak, step = 1, 0.0
    elif streak == 1:
        next_streak, step = 2, 0.0
    else:
        next_streak, step = 0, -0.1
    rounded = math.floor((before + step) * 10 + 0.5) / 10
    after = max(low, min(high, rounded))
    return next_streak, step, after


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


def crowding_interval_for(state):
    return target_for(next_state(state))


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


def csv_source():
    return dict(
        science_revision='',
        science_version=STAMP['version'],
        science_source_kind=STAMP['kind'],
        science_package_sha256=STAMP['sha256'],
    )


def common_row(mode, plan, attempt, row, width, height, dpr):
    assert row['session'] == 'a'
    assert row['plan'] == row['attempt'] == str(attempt['id'])
    assert row['status'] == 'valid' and row['invalid_reason'] == ''
    target = plan['target']
    assert row['target'] == ('1' if target == 'First' else '2')
    assert row['selected'] == row['target']
    assert row['algorithm_version'] == ALGORITHM
    draw = plan['source']['random_states']
    assert row['draw_before'] == draw[0] and row['draw_after'] == draw[1]
    before, after = attempt['staircase_before'], attempt['staircase_after']
    assert row['cursor_before'] == before['cursor']
    assert row['streak_before'] == str(before['streak'])
    near(row['contrast_before'], before['contrast'])
    assert row['cursor_after'] == after['cursor']
    assert row['streak_after'] == str(after['streak'])
    near(row['contrast_after'], after['contrast'])
    near(row['requested_step'], attempt['step'])
    near(row['stimulus_contrast'], plan['contrast'])
    assert row['stop_reason'] == 'plan_exhausted'
    assert row['threshold_reason'] == 'estimator_unavailable'
    assert row['calibration_epoch'] == str(attempt['calibration_epoch'])
    calibration = calibration_for(width, height, dpr)
    for key in CALIBRATION:
        near(row[key], calibration[key])
    row_source = dict(
        protocol=row['protocol'],
        **csv_source(),
    )
    for key, value in row_source.items():
        assert row[key] == value, (key, row[key], value)


def replay_moving(directory, width, height, dpr):
    document = json.loads((directory / 'moving.json').read_text())
    with (directory / 'moving.csv').open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    assert set(document) == {'export_version', 'protocol', 'checkpoint', 'result'}
    assert (document['export_version'], document['protocol']) == (1, MOVING_PROTOCOL)
    saved = document['checkpoint']
    assert set(saved) == {'version', 'slot', 'trial'}
    assert (saved['version'], saved['slot']) == (1, 'SessionA')
    trial = saved['trial']
    assert set(trial) == {
        'frequency_cpd', 'plan', 'staircase', 'stage',
        'required_calibration_epoch', 'attempts', 'next_attempt_id',
        'accepted_responses', 'notice',
    }, set(trial)
    assert trial['frequency_cpd'] == 6
    assert (trial['stage'], trial['required_calibration_epoch'],
            trial['next_attempt_id'], trial['accepted_responses'],
            trial['notice']) == ('Complete', 0, 4, 4, ''), trial
    assert len(trial['attempts']) == len(rows) == 4
    state = 2147483646
    streak, contrast = 0, 1.0
    expected_plan = None
    for index, (attempt, row) in enumerate(zip(trial['attempts'], rows), 1):
        plan, after = moving_plan(index, state, contrast)
        expected_plan = plan
        assert attempt['plan_snapshot'] == plan, attempt['plan_snapshot']
        assert attempt['id'] == attempt['plan_id'] == index
        assert attempt['calibration_epoch'] == 1
        assert attempt['target'] == plan['target']
        near(attempt['contrast'], contrast)
        assert attempt['source'] == plan['source']
        assert attempt['calibration'] == calibration_for(width, height, dpr)
        assert attempt['staircase_before'] == {
            'cursor': str(state), 'streak': streak, 'contrast': contrast,
        }
        selected = row['selected']
        chosen = 'First' if selected == '1' else 'Second'
        assert chosen == plan['target'], (selected, plan['target'])
        new_streak, step, new_contrast = respond(
            streak, chosen == plan['target'], contrast, 0.2, 1.5)
        assert attempt['step'] == step
        assert attempt['staircase_after'] == {
            'cursor': str(after), 'streak': new_streak,
            'contrast': new_contrast,
        }
        assert attempt['outcome'] == ['Valid', plan['target']]
        assert attempt['selected'] == plan['target']
        assert set(attempt) == {
            'id', 'plan_id', 'calibration_epoch', 'target', 'contrast', 'source',
            'plan_snapshot', 'calibration', 'staircase_before',
            'staircase_after', 'step', 'outcome', 'first_requested_at',
            'first_presented_at', 'first_due_at', 'response_started_at',
            'response_deadline_at', 'responded_at', 'selected',
        }, set(attempt)
        single_timing(attempt, row)
        common_row('moving', plan, attempt, row, width, height, dpr)
        assert row['frequency_cpd'] == '6'
        condition = plan['moving']
        assert row['protocol'] == MOVING_PROTOCOL
        assert row['moving_direction'] == moving_direction_name(
            condition['direction'])
        assert row['shift_axis'] == condition['axis']
        assert row['flank_arrangement'] == condition['flank_arrangement']
        near(row['carrier_direction_deg'], condition['carrier_direction_deg'])
        near(row['gap_deg'], condition['gap_deg'])
        assert row['key_mapping'] == condition['key_mapping']
        expected_header = BASE_CSV[:31] + [
            'frequency_cpd', 'science_version', 'science_source_kind',
            'science_package_sha256', 'protocol', 'moving_direction',
            'shift_axis', 'flank_arrangement', 'carrier_direction_deg',
            'gap_deg', 'key_mapping',
        ]
        assert list(row) == expected_header, list(row)
        state, streak, contrast = after, new_streak, new_contrast
    assert trial['plan'] == expected_plan
    assert trial['staircase'] == {
        'cursor': str(state), 'streak': streak, 'contrast': contrast,
    }
    result = document['result']
    assert set(result) == {
        'stop_reason', 'threshold', 'threshold_reason', 'frequency_cpd',
        'valid_count', 'invalid_count', 'moving_condition', 'adjustment_unit',
    }, set(result)
    assert result['stop_reason'] == 'plan_exhausted'
    assert result['threshold'] is None
    assert result['threshold_reason'] == 'estimator_unavailable'
    assert result['frequency_cpd'] == 6
    assert (result['valid_count'], result['invalid_count']) == (4, 0)
    assert result['moving_condition'] == expected_plan['moving']
    assert result['adjustment_unit'] == 'deg'


def replay_crowding(directory, width, height, dpr):
    document = json.loads((directory / 'crowding.json').read_text())
    with (directory / 'crowding.csv').open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    assert set(document) == {'export_version', 'protocol', 'checkpoint', 'result'}
    assert (document['export_version'], document['protocol']) == (
        1, CROWDING_PROTOCOL)
    saved = document['checkpoint']
    assert set(saved) == {'version', 'slot', 'trial'}
    assert (saved['version'], saved['slot']) == (1, 'SessionA')
    trial = saved['trial']
    assert set(trial) == {
        'plan', 'staircase', 'stage', 'required_calibration_epoch', 'attempts',
        'next_attempt_id', 'accepted_responses', 'notice',
    }, set(trial)
    assert (trial['stage'], trial['required_calibration_epoch'],
            trial['next_attempt_id'], trial['accepted_responses'],
            trial['notice']) == ('Complete', 0, 4, 4, ''), trial
    assert len(trial['attempts']) == len(rows) == 4
    state = 2147483646
    streak, contrast = 0, 0.5
    expected_plan = None
    for index, (attempt, row) in enumerate(zip(trial['attempts'], rows), 1):
        plan, after = crowding_plan(index, state, contrast)
        expected_plan = plan
        assert attempt['plan_snapshot'] == plan, attempt['plan_snapshot']
        assert attempt['id'] == attempt['plan_id'] == index
        assert attempt['calibration_epoch'] == 1
        assert attempt['target'] == plan['target']
        near(attempt['contrast'], contrast)
        assert attempt['source'] == plan['source']
        assert attempt['calibration'] == calibration_for(width, height, dpr)
        assert attempt['staircase_before'] == {
            'cursor': str(state), 'streak': streak, 'contrast': contrast,
        }
        selected = row['selected']
        chosen = 'First' if selected == '1' else 'Second'
        assert chosen == plan['target'], (selected, plan['target'])
        new_streak, step, new_contrast = respond(
            streak, chosen == plan['target'], contrast, 0.1, 0.9)
        assert attempt['step'] == step
        assert attempt['staircase_after'] == {
            'cursor': str(after), 'streak': new_streak,
            'contrast': new_contrast,
        }
        assert attempt['outcome'] == ['Valid', plan['target']]
        assert attempt['selected'] == plan['target']
        assert set(attempt) == {
            'id', 'plan_id', 'calibration_epoch', 'target', 'contrast', 'source',
            'plan_snapshot', 'calibration', 'staircase_before',
            'staircase_after', 'step', 'outcome', 'first_requested_at',
            'first_presented_at', 'first_due_at', 'gap_started_at',
            'gap_due_at', 'second_requested_at', 'second_presented_at',
            'second_due_at', 'response_started_at', 'response_deadline_at',
            'responded_at', 'selected',
        }, set(attempt)
        two_interval_timing(attempt, row)
        common_row('crowding', plan, attempt, row, width, height, dpr)
        condition = plan['crowding']
        assert row['protocol'] == CROWDING_PROTOCOL
        assert row['crowding_opening'] == condition['opening'].lower()
        near(row['letter_size_deg'], condition['letter_size_deg'])
        near(row['gap_ratio'], condition['gap_ratio'])
        near(row['center_spacing_deg'], condition['center_spacing_deg'])
        near(row['edge_gap_deg'], condition['edge_gap_deg'])
        assert row['grid_n'] == str(condition['grid_n'])
        assert row['contrast_definition'] == CROWDING_DEFINITION
        expected_header = BASE_CSV[:30] + [
            'science_version', 'science_source_kind',
            'science_package_sha256', 'protocol', 'crowding_opening',
            'letter_size_deg', 'gap_ratio', 'center_spacing_deg',
            'edge_gap_deg', 'grid_n', 'contrast_definition',
        ]
        assert list(row) == expected_header, list(row)
        state, streak, contrast = after, new_streak, new_contrast
    assert trial['plan'] == expected_plan
    assert trial['staircase'] == {
        'cursor': str(state), 'streak': streak, 'contrast': contrast,
    }
    result = document['result']
    assert set(result) == {
        'stop_reason', 'threshold', 'threshold_reason', 'valid_count',
        'invalid_count', 'crowding_condition', 'adjustment_unit',
        'contrast_definition',
    }, set(result)
    assert result['stop_reason'] == 'plan_exhausted'
    assert result['threshold'] is None
    assert result['threshold_reason'] == 'estimator_unavailable'
    assert (result['valid_count'], result['invalid_count']) == (4, 0)
    assert result['crowding_condition'] == expected_plan['crowding']
    assert result['adjustment_unit'] == 'michelson_ratio'
    assert result['contrast_definition'] == CROWDING_DEFINITION


def mutations(directory, width, height, dpr):
    count = 0
    moving = json.loads((directory / 'moving.json').read_text())
    with (directory / 'moving.csv').open(newline='') as stream:
        moving_rows = list(csv.DictReader(stream))
    crowding = json.loads((directory / 'crowding.json').read_text())
    with (directory / 'crowding.csv').open(newline='') as stream:
        crowding_rows = list(csv.DictReader(stream))
    altered_docs = []
    doc = copy.deepcopy(moving)
    doc['checkpoint']['trial']['attempts'][2]['plan_snapshot']['moving'][
        'direction'] = 'Down'
    altered_docs.append(('moving-direction', 'moving', doc, moving_rows))
    doc = copy.deepcopy(moving)
    doc['checkpoint']['trial']['attempts'][0]['calibration']['distance_mm'] = 550
    altered_docs.append(('moving-calibration', 'moving', doc, moving_rows))
    doc = copy.deepcopy(crowding)
    doc['checkpoint']['trial']['attempts'][1]['plan_snapshot']['crowding'][
        'opening'] = 'Up'
    altered_docs.append(('crowding-opening', 'crowding', doc, crowding_rows))
    doc = copy.deepcopy(crowding)
    doc['result']['contrast_definition'] = 'Lmin = L0 * (1 - contrast)'
    altered_docs.append(('crowding-definition', 'crowding', doc, crowding_rows))
    row_sets = []
    rows = copy.deepcopy(moving_rows)
    rows[1]['moving_direction'] = 'left'
    row_sets.append(('moving-csv-direction', 'moving', moving, rows))
    rows = copy.deepcopy(moving_rows)
    rows[3]['requested_step'] = '0.1'
    row_sets.append(('moving-csv-step', 'moving', moving, rows))
    rows = copy.deepcopy(crowding_rows)
    rows[0]['crowding_opening'] = 'left'
    row_sets.append(('crowding-csv-opening', 'crowding', crowding, rows))
    rows = copy.deepcopy(crowding_rows)
    rows[2]['contrast_after'] = '0.5'
    row_sets.append(('crowding-csv-contrast', 'crowding', crowding, rows))
    for name, mode, document, rows in altered_docs + row_sets:
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            (path / f'{mode}.json').write_text(json.dumps(document))
            writer_rows = rows
            with (path / f'{mode}.csv').open('w', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=list(writer_rows[0]))
                writer.writeheader()
                writer.writerows(writer_rows)
            try:
                if mode == 'moving':
                    replay_moving(path, width, height, dpr)
                else:
                    replay_crowding(path, width, height, dpr)
            except AssertionError:
                count += 1
            else:
                raise AssertionError(('accepted mutation', name))
    print(f'Rejected {count} moving/crowding mutations')


def main():
    global STAMP
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, nargs='+')
    parser.add_argument('--stamp', type=Path, required=True)
    parser.add_argument('--mutations', action='store_true')
    options = parser.parse_args()
    STAMP = json.loads(options.stamp.read_text())
    assert set(STAMP) == {'version', 'kind', 'sha256'}, STAMP
    assert STAMP['version'] == '0.4.0', STAMP
    for directory in options.directory:
        width, height, dpr = map(
            int, directory.name.replace('-dpr', 'x').split('x'))
        replay_moving(directory, width, height, dpr)
        replay_crowding(directory, width, height, dpr)
        if options.mutations:
            mutations(directory, width, height, dpr)
        print(directory.name, 'moving and crowding replayed, all CSV columns checked')


if __name__ == '__main__':
    main()
