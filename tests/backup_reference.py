"""Independent reference checks for GaborSight Lab backups and re-exports.

The MoonBit importer validates structure, checkpoint replay and result
consistency. This module independently checks the synthetic backup fixtures
and re-exported JSON using the replay rules in full_mode_reference.py. It
cannot prove that a checkpoint came from a real human session or that a
declared Science package generated the original pixels; those remain external
provenance facts.
"""
import argparse
import json
import math
from pathlib import Path

from contrast_reference import CONTRAST_COLUMNS, assert_result

from full_mode_reference import (
    assert_close,
    assert_equal,
    assert_json_close,
    estimate_from_sim,
    expected_targets,
    simulate,
    verify_json,
)

CENTER_FULL_SPEC = {
    'url': '?mode=triplet&protocol=contrast-full&session=a',
    'prefix': 'gabor-sight:triplet_center_contrast_2ifc_full_v1:v1:a:',
    'protocol': 'triplet_center_contrast_2ifc_full_v1',
    'protocol_version': 1,
    'download': 'gabor-sight-triplet_center_contrast_2ifc_full_v1-session-a',
    'result_text': '三图实验 · 固定间距测中心对比度结果',
    'kind': 'triplet',
    'condition_protocol': 'CenterContrastFull',
    'config': {
        'start_level': 0.4,
        'min_level': 0.1,
        'max_level': 0.9,
        'step_domain': 'linear',
        'decrease_step': 0.1,
        'increase_step': 0.1,
        'target_reversals': 2,
        'max_valid_trials': 12,
        'discard_initial_reversals': 0,
        'min_used_reversals': 2,
    },
    'unit': 'michelson_ratio',
    'frequency': 6.0,
    'seed': 2147483646,
    'threshold': math.sqrt(0.3 * 0.4),
}

SINGLE_CONFIG = {
    'start_level': 0.4,
    'min_level': 0.1,
    'max_level': 0.9,
    'step_domain': 'geometric',
    'decrease_ratio': 0.5,
    'increase_ratio': 2.0,
    'target_reversals': 2,
    'max_valid_trials': 12,
    'discard_initial_reversals': 0,
    'min_used_reversals': 2,
}

RESPONSES = [True, True, True, False, True, True, True]


def load_json(path):
    return json.loads(Path(path).read_text())


def verify_backup_structure(document, expected_records=None, *, app_version='0.6.1'):
    assert isinstance(document, dict), 'backup must be an object'
    assert_equal(document.get('format'), 'gabor-sight-backup', 'format')
    assert_equal(document.get('backup_version'), 1, 'backup_version')
    assert isinstance(document.get('created_at'), str) and document['created_at'], (
        'created_at missing'
    )
    assert_equal(document.get('app_version'), app_version, 'app_version')
    records = document.get('records')
    assert isinstance(records, list), 'records must be an array'
    if expected_records is not None:
        assert_equal(len(records), expected_records, 'record count')
    for index, record in enumerate(records):
        label = f'records[{index}]'
        assert isinstance(record, dict), f'{label}: object required'
        if 'checkpoint' not in record:
            # Malformed entries are intentionally present in partial fixtures;
            # the importer must report them instead of guessing fields.
            continue
        record_id = record.get('record_id')
        assert isinstance(record_id, str) and len(record_id) == 16, (
            f'{label}.record_id'
        )
        assert isinstance(record.get('protocol'), str), f'{label}.protocol'
        assert isinstance(record.get('mode'), str), f'{label}.mode'
        assert isinstance(record.get('slot'), str), f'{label}.slot'
        checkpoint = record.get('checkpoint')
        assert isinstance(checkpoint, dict), f'{label}.checkpoint'
        assert_equal(checkpoint.get('version'), 1, f'{label}.checkpoint.version')
        assert checkpoint.get('slot') in ('SessionA', 'SessionB'), (
            f'{label}.checkpoint.slot'
        )
        trial = checkpoint.get('trial')
        assert isinstance(trial, dict), f'{label}.checkpoint.trial'
        assert isinstance(trial.get('attempts'), list), (
            f'{label}.checkpoint.trial.attempts'
        )
        assert isinstance(record.get('result'), dict), f'{label}.result'
        assert isinstance(record.get('source'), dict), f'{label}.source'
    return records


def verify_single_reexport(export_path, original_record=None):
    obj = load_json(export_path)
    assert_equal(obj.get('export_version'), 1, 'export_version')
    assert_equal(obj.get('protocol'), 'single_target_2ifc', 'protocol')
    checkpoint = obj.get('checkpoint')
    result = obj.get('result')
    assert isinstance(checkpoint, dict), 'checkpoint missing'
    assert isinstance(result, dict), 'result missing'
    trial = checkpoint.get('trial')
    attempts = trial.get('attempts')
    assert_equal(trial.get('stage'), 'Complete', 'trial.stage')
    assert trial.get('active') is None and trial.get('next_plan') is None
    assert_equal(trial.get('stopped'), None, 'trial.stopped')
    assert_equal(len(attempts), len(RESPONSES), 'attempts length')
    responses = [attempt.get('selected') == attempt.get('target')
                 for attempt in attempts]
    assert_equal(responses, RESPONSES, 'responses')
    sim = simulate(SINGLE_CONFIG, responses)
    estimate = estimate_from_sim(SINGLE_CONFIG, responses, sim)
    assert_equal(sim['stop'], 'ReversalTarget', 'replay stop')
    assert_equal(estimate['reason'], 'Estimated', 'replay estimate')
    assert_close(math.sqrt(0.2 * 0.4), estimate['threshold'],
                 'independent threshold')
    assert_equal(result.get('stop_reason'), 'reversal_target', 'stop_reason')
    assert_equal(result.get('threshold_reason'), 'estimated', 'threshold_reason')
    assert_equal(result.get('estimate_reason'), 'Estimated', 'estimate_reason')
    assert_equal(result.get('threshold_unit'), 'michelson_ratio', 'unit')
    assert_close(result.get('threshold'), estimate['threshold'], 'threshold')
    assert_close(result.get('log10_sd'), estimate['sd'], 'log10_sd')
    assert_equal(result.get('valid_count'), len(RESPONSES), 'valid_count')
    assert_equal(result.get('invalid_count'), 0, 'invalid_count')
    assert_equal(result.get('reversal_count'), len(sim['reversals']),
                 'reversal_count')
    assert_equal(result.get('used_reversal_count'), estimate['used'],
                 'used_reversal_count')
    assert_json_close(result.get('staircase_config'), SINGLE_CONFIG,
                      'staircase_config')
    assert_result(result, 'single', 'single_target_2ifc', '0.6.1')
    if original_record is not None:
        assert_json_close(checkpoint, original_record.get('checkpoint'),
                          'roundtrip.checkpoint')
        original_result = {
            key: value for key, value in original_record.get('result', {}).items()
            if key not in CONTRAST_COLUMNS
        }
        current_result = {
            key: value for key, value in result.items()
            if key not in CONTRAST_COLUMNS
        }
        assert_json_close(current_result, original_result,
                          'roundtrip.result')
    return obj


def verify_center_reexport(export_path, stamp, key, record_source=None):
    obj = load_json(export_path)
    plan_targets = [target[2] for target in
                    expected_targets(CENTER_FULL_SPEC['seed'], len(RESPONSES))]
    package = None
    if record_source is not None:
        source_package = record_source.get('science_package')
        assert isinstance(source_package, dict), 'record source package missing'
        package = {
            'version': source_package['version'],
            'kind': source_package['kind'],
            'sha256': source_package['sha256'],
        }
    verify_json(CENTER_FULL_SPEC, obj, plan_targets, key, stamp,
                1920, 1080, 2, package=package)
    return obj


def verify_legacy_reexport(export_path, original_fixture_path, expected_protocol):
    obj = load_json(export_path)
    original = load_json(original_fixture_path)
    assert_equal(obj.get('export_version'), 1, 'export_version')
    assert_equal(obj.get('protocol'), expected_protocol, 'protocol')
    assert_json_close(obj.get('checkpoint'), original.get('checkpoint'),
                      'legacy.checkpoint')
    current_result = {
        key: value for key, value in obj.get('result', {}).items()
        if key not in CONTRAST_COLUMNS
    }
    original_result = {
        key: value for key, value in original.get('result', {}).items()
        if key not in CONTRAST_COLUMNS
    }
    assert_json_close(current_result, original_result, 'legacy.result')
    assert_result(obj.get('result'), 'single', 'single_target_2ifc', '0.6.1')
    return obj


def verify_partial_corrupt_fixture(path):
    document = load_json(path)
    records = verify_backup_structure(document, expected_records=3, app_version='0.6.0')
    valid_threshold = records[0]['result']['threshold']
    assert_close(valid_threshold, 0.28284271247461906, 'valid threshold')
    assert_close(records[1]['result']['threshold'], 0.5, 'tampered threshold')
    assert records[1]['result']['threshold'] != valid_threshold, (
        'tampered threshold must differ from replay value'
    )
    assert records[2] == {}, 'third record is empty malformed entry'
    return document


def verify_current_fixture(path):
    document = load_json(path)
    records = verify_backup_structure(document, expected_records=2, app_version='0.6.0')
    single = records[0]
    assert_equal(single.get('protocol'), 'single_target_2ifc', 'single protocol')
    assert_close(single['result']['threshold'], math.sqrt(0.2 * 0.4),
                 'single threshold')
    triplet = records[1]
    assert_equal(triplet.get('protocol'),
                 'triplet_center_contrast_2ifc_full_v1', 'triplet protocol')
    assert_close(triplet['result']['threshold'], math.sqrt(0.3 * 0.4),
                 'triplet threshold')
    return document


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fixture', type=Path)
    parser.add_argument('--mode', choices=['current', 'partial'], required=True)
    args = parser.parse_args()
    if args.mode == 'current':
        verify_current_fixture(args.fixture)
    else:
        verify_partial_corrupt_fixture(args.fixture)
    print(f'{args.mode} backup fixture: ok')


if __name__ == '__main__':
    main()
