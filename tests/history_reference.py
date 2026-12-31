"""Independent reference helpers for the Lab history center.

These helpers never import MoonBit code: they derive expected chart markers,
comparability groups and archive envelopes from real downloaded JSON/CSV
records and the documented storage contract.
"""
import csv
import io
import json
import math
from pathlib import Path

from full_mode_reference import estimate_from_sim, simulate

SCIENCE_CURRENT = {
    'version': '0.6.1',
    'kind': 'registry',
    'sha256': 'd6a63f908ab72ed85bbd9bf7fa32321c81e66c66c8a26d11174b011db6d270ed',
}
SCIENCE_020_SHA = '303d302d0f223dbb4fcb281a8a37b4fec3660b8e5371053ef3f9a33703cde689'
ARCHIVE_INDEX_KEY = 'gabor-sight:history:index:v1'


def state_level(state):
    if state is None:
        return None
    spacing = state.get('spacing_lambda')
    if spacing is not None:
        return float(spacing)
    return float(state['contrast'])


def outcome_parts(outcome):
    if isinstance(outcome, list):
        return outcome[0], outcome[1] if len(outcome) > 1 else None
    return outcome, None


def expected_counts(trial):
    valid = invalid = open_count = correct = incorrect = 0
    for attempt in trial['attempts']:
        kind, payload = outcome_parts(attempt['outcome'])
        if kind in ('Valid', 'ValidOpening'):
            valid += 1
            cls = attempt_class(attempt)
            if cls == 'correct':
                correct += 1
            elif cls == 'incorrect':
                incorrect += 1
        elif kind == 'Invalid':
            invalid += 1
        elif kind == 'InProgress':
            open_count += 1
    return valid, invalid, open_count, correct, incorrect


def attempt_class(attempt):
    kind, payload = outcome_parts(attempt['outcome'])
    if kind == 'Valid':
        return 'correct' if payload == attempt['target'] else 'incorrect'
    if kind == 'ValidOpening':
        plan = attempt.get('plan_snapshot') or {}
        crowding = plan.get('crowding') or {}
        opening = crowding.get('opening')
        if opening is None:
            return 'unknown'
        return 'correct' if payload == opening else 'incorrect'
    if kind == 'Invalid':
        return 'invalid'
    if kind == 'InProgress':
        return 'open'
    return 'unknown'


def reversal_flags(trial):
    attempts = trial['attempts']
    recorded = any(a.get('session_reversal') is not None for a in attempts)
    if recorded:
        return [a.get('session_reversal') is True for a in attempts]
    flags = []
    last_direction = 0
    for attempt in attempts:
        kind, _ = outcome_parts(attempt['outcome'])
        if kind in ('Valid', 'ValidOpening') and attempt.get('staircase_after'):
            before = state_level(attempt.get('staircase_before'))
            if before is None:
                before = float(attempt['contrast'])
            after = state_level(attempt['staircase_after'])
            change = after - before
            if abs(change) > 1e-12:
                direction = 1 if change > 0 else -1
                flags.append(last_direction != 0 and direction != last_direction)
                last_direction = direction
            else:
                flags.append(False)
        else:
            flags.append(False)
    return flags


def expected_markers(raw_checkpoint):
    """Replay the visual marker/table model from one checkpoint document."""
    trial = raw_checkpoint['trial']
    flags = reversal_flags(trial)
    markers = []
    for index, attempt in enumerate(trial['attempts']):
        before = attempt.get('staircase_before')
        level = state_level(before)
        if level is None:
            level = float(attempt['contrast'])
        kind, payload = outcome_parts(attempt['outcome'])
        if kind in ('Valid', 'ValidOpening'):
            after = state_level(attempt.get('staircase_after'))
            if after is None:
                after = None
        else:
            after = None
        cls = attempt_class(attempt)
        invalid_reason = payload if kind == 'Invalid' else ''
        markers.append({
            'attempt_id': attempt['id'],
            'plan_id': attempt['plan_id'],
            'x': index + 1,
            'level': level,
            'after': after,
            'kind': cls,
            'reversal': flags[index],
            'invalid_reason': invalid_reason or '',
            'calibration_epoch': attempt['calibration_epoch'],
        })
    return markers


def expected_status(trial):
    stop = trial.get('stop_reason')
    if stop is None:
        stopped = trial.get('stopped')
        stage = trial.get('stage')
        attempts = trial.get('attempts', [])
        if stopped is True:
            stop = 'user_stopped'
        elif stage == 'Complete' and trial.get('next_plan') is None:
            session_stop = (trial.get('staircase') or {}).get('session') or {}
            st = session_stop.get('stop_reason')
            stop = {
                'ReversalTarget': 'reversal_target',
                'ValidTrialLimit': 'valid_trial_limit',
            }.get(st, 'plan_exhausted')
        elif stage == 'Retry':
            stop = ''
        else:
            stop = ''
    if stop == 'user_stopped':
        return 'user_stopped', stop
    if stop:
        return 'completed', stop
    if trial.get('stage') == 'Retry':
        return 'interrupted', ''
    if not trial.get('attempts') and trial.get('active') is None:
        return 'not_started', ''
    return 'in_progress', ''


def expected_unit(raw_checkpoint, meta):
    mode = meta['mode']
    if mode in ('clear', 'clear_full'):
        return 'relative_increment'
    if mode == 'moving':
        return 'deg'
    if mode == 'triplet':
        plan = raw_checkpoint['trial'].get('plan') or {}
        triplet = plan.get('triplet') or {}
        protocol = triplet.get('protocol')
        if protocol in ('FlankerSpacing', 'FlankerSpacingFull'):
            return 'lambda'
        return 'michelson_ratio'
    return 'michelson_ratio'


def calibration_geometry(raw_checkpoint):
    seen = []
    for attempt in raw_checkpoint['trial']['attempts']:
        cal = attempt.get('calibration')
        if not cal:
            continue
        key = (
            round(float(cal['card_mm']), 6),
            round(float(cal['card_buffer_px']), 6),
            round(float(cal['distance_mm']), 6),
            round(float(cal['width_css_px']), 6),
            round(float(cal['height_css_px']), 6),
            int(cal['width_buffer_px']),
            int(cal['height_buffer_px']),
        )
        if key not in seen:
            seen.append(key)
    return sorted(seen)


def task_family(meta):
    if meta['mode'] == 'moving':
        return 'direction_1afc'
    if meta['mode'] == 'crowding_direction':
        return 'opening_4afc'
    return '2ifc'


def effective_time(meta):
    if meta.get('ended_at_ms') is not None:
        return meta['ended_at_ms']
    if meta.get('started_at_ms') is not None:
        return meta['started_at_ms']
    return meta.get('archived_at_ms')


def expected_session(meta, raw_checkpoint, export_obj=None):
    trial = raw_checkpoint['trial']
    valid, invalid, open_count, correct, incorrect = expected_counts(trial)
    status, stop_reason = expected_status(trial)
    unit = expected_unit(raw_checkpoint, meta)
    result = export_obj.get('result') if export_obj else None
    if result is not None:
        threshold = result.get('threshold')
        threshold_reason = result.get('threshold_reason')
        log10_sd = result.get('log10_sd')
        reversal_count = result.get('reversal_count')
    else:
        threshold = None
        threshold_reason = 'no_valid_responses' if valid == 0 else 'not_stopped'
        log10_sd = None
        reversal_count = sum(reversal_flags(trial))
    return {
        'id': meta['id'],
        'source_key': meta['source_key'],
        'mode': meta['mode'],
        'protocol': meta['protocol'],
        'protocol_version': meta.get('protocol_version'),
        'kind': meta['kind'],
        'slot': meta['slot'],
        'legacy': bool(meta.get('legacy', False)),
        'unit': unit,
        'frequency': trial.get('frequency_cpd'),
        'calibration': calibration_geometry(raw_checkpoint),
        'task_family': task_family(meta),
        'status': status,
        'stop_reason': stop_reason,
        'valid_count': valid,
        'invalid_count': invalid,
        'open_count': open_count,
        'correct_count': correct,
        'incorrect_count': incorrect,
        'threshold': threshold,
        'threshold_reason': threshold_reason,
        'log10_sd': log10_sd,
        'reversal_count': reversal_count,
        'effective_time_ms': effective_time(meta),
        'markers': expected_markers(raw_checkpoint),
        'attempt_count': len(trial['attempts']),
    }


def verify_export_estimate(export_obj, raw_checkpoint):
    """Independently replay Science staircase responses against result fields."""
    trial = raw_checkpoint['trial']
    session = (trial.get('staircase') or {}).get('session')
    result = export_obj['result']
    if not session:
        return
    config = session['config']
    responses = session['responses']
    sim = simulate(config, responses)
    est = estimate_from_sim(config, responses, sim)
    assert result.get('threshold') == est['threshold'] or (
        result.get('threshold') is not None and est['threshold'] is not None
        and abs(result['threshold'] - est['threshold']) < 1e-12
    ), (result.get('threshold'), est)
    expected_reason = {
        'Estimated': 'estimated',
        'NoValidResponses': 'no_valid_responses',
        'NotStopped': 'not_stopped',
        'InsufficientReversals': 'insufficient_reversals',
        'BoundDominated': 'bound_dominated',
        'UnrepresentableThreshold': 'unrepresentable_threshold',
    }[est['reason']]
    assert result.get('threshold_reason') == expected_reason, (
        result.get('threshold_reason'), expected_reason)
    assert result.get('reversal_count') == len(sim['reversals']), (
        result.get('reversal_count'), sim['reversals'])
    if est['sd'] is not None:
        assert abs(result['log10_sd'] - est['sd']) < 1e-12
    assert result.get('estimate_reason') == est['reason']


def _compact(record):
    """MoonBit ToJson omits optional fields when None; mirror that contract."""
    return {k: v for k, v in record.items() if not (v is None and k not in {
        'schema_version', 'id', 'source_key', 'mode', 'protocol', 'slot',
        'kind', 'archived_at_ms', 'updated_at_ms', 'raw'})}


def archive_record(meta, raw_text, started, ended, archived, updated):
    build = meta.get('build', SCIENCE_CURRENT)
    return _compact({
        'schema_version': 1,
        'id': meta['id'],
        'source_key': meta['source_key'],
        'mode': meta['mode'],
        'protocol': meta['protocol'],
        'protocol_version': meta.get('protocol_version'),
        'build_revision': build.get('revision'),
        'build_version': build.get('version'),
        'build_kind': build.get('kind'),
        'build_sha256': build.get('sha256'),
        'slot': meta['slot'],
        'kind': meta['kind'],
        'started_at_ms': started,
        'ended_at_ms': ended,
        'archived_at_ms': archived,
        'updated_at_ms': updated,
        'raw': raw_text,
    })


def archive_entry(meta, raw_checkpoint, export_obj, started, ended, archived,
                  updated):
    summary = expected_session(meta, raw_checkpoint, export_obj)
    return _compact({
        'id': meta['id'],
        'source_key': meta['source_key'],
        'mode': meta['mode'],
        'protocol': meta['protocol'],
        'protocol_version': meta.get('protocol_version'),
        'kind': meta['kind'],
        'slot': meta['slot'],
        'started_at_ms': started,
        'ended_at_ms': ended,
        'archived_at_ms': archived,
        'updated_at_ms': updated,
        'status': summary['status'],
        'valid_count': summary['valid_count'],
        'invalid_count': summary['invalid_count'],
        'has_threshold': summary['threshold'] is not None,
        'threshold_unit': summary['unit'],
    })


def parse_csv(csv_text):
    return list(csv.DictReader(io.StringIO(csv_text)))


def format_record_meta_key_ok(record):
    required = {
        'schema_version', 'id', 'source_key', 'mode', 'protocol', 'slot',
        'kind', 'archived_at_ms', 'updated_at_ms', 'raw',
    }
    optional = {
        'protocol_version', 'build_revision', 'build_version', 'build_kind',
        'build_sha256', 'started_at_ms', 'ended_at_ms',
    }
    assert required.issubset(record.keys()), (
        sorted(record.keys()), sorted(required))
    assert set(record.keys()).issubset(required | optional), sorted(record.keys())
    assert record['schema_version'] == 1
