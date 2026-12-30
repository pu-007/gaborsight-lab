"""Headless browser regression and screenshot evidence for the history center.

Real full-mode and single sessions are driven through the Lab UI first; their
actual downloaded JSON/CSV and browser checkpoints are then seeded into the
versioned history archive contract. Validation reads chart/table DOM data and
compares it with independent Python replay from the exported records.
"""
import argparse
import json
import math
import re
import sys
import threading
from datetime import datetime, timezone
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

from browser import headless_browser
from playwright.sync_api import expect

from full_modes import Handler, activate, calibrate, phase, stored, tab_to
from history_reference import (
    ARCHIVE_INDEX_KEY,
    SCIENCE_CURRENT,
    archive_entry,
    archive_record,
    expected_markers,
    expected_session,
    format_record_meta_key_ok,
)

# The helper is defined locally to keep this file importable on its own.
def mb_num(value):
    if value is None:
        return '—'
    rounded = round(float(value) * 1_000_000) / 1_000_000
    if rounded == int(rounded):
        return str(int(rounded))
    return repr(rounded)


def iso_ms(text):
    return int(datetime.fromisoformat(text).replace(tzinfo=timezone.utc).timestamp() * 1000)


def utc_text(ms):
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime('%Y-%m-%d %H:%M UTC')


RESP_STD = [True, True, True, False, True, True, True]
RESP_VARIANT = [True, True, True, False, False, True, True, True]

REAL_SPECS = [
    {
        'name': 'single-a',
        'url': '?mode=single&session=a',
        'prefix': 'gabor-sight:single:training:v1:a:',
        'mode_id': 'single',
        'protocol_id': 'single_target_2ifc',
        'protocol_version': None,
        'kind': 'full',
        'slot': 'a',
        'answer_kind': 'pair',
        'responses': RESP_STD,
        'distance': 500,
        'started': '2026-12-19T09:00:00+00:00',
        'ended': '2026-12-19T09:04:00+00:00',
    },
    {
        'name': 'center-a',
        'url': '?mode=triplet&protocol=contrast-full&session=a',
        'prefix': 'gabor-sight:triplet_center_contrast_2ifc_full_v1:v1:a:',
        'mode_id': 'triplet',
        'protocol_id': 'triplet_center_contrast_2ifc_full_v1',
        'protocol_version': 1,
        'kind': 'full',
        'slot': 'a',
        'answer_kind': 'pair',
        'responses': RESP_STD,
        'distance': 500,
        'started': '2026-12-20T09:00:00+00:00',
        'ended': '2026-12-20T09:05:00+00:00',
    },
    {
        'name': 'control-a',
        'url': '?mode=triplet&protocol=control-full&session=a',
        'prefix': 'gabor-sight:triplet_unflanked_control_2ifc_full_v1:v1:a:',
        'mode_id': 'triplet',
        'protocol_id': 'triplet_unflanked_control_2ifc_full_v1',
        'protocol_version': 1,
        'kind': 'full',
        'slot': 'a',
        'answer_kind': 'pair',
        'responses': RESP_STD,
        'distance': 500,
        'started': '2026-12-21T10:00:00+00:00',
        'ended': '2026-12-21T10:05:00+00:00',
    },
    {
        'name': 'center-b',
        'url': '?mode=triplet&protocol=contrast-full&session=b',
        'prefix': 'gabor-sight:triplet_center_contrast_2ifc_full_v1:v1:b:',
        'mode_id': 'triplet',
        'protocol_id': 'triplet_center_contrast_2ifc_full_v1',
        'protocol_version': 1,
        'kind': 'full',
        'slot': 'b',
        'answer_kind': 'pair',
        'responses': RESP_VARIANT,
        'distance': 500,
        'started': '2026-12-22T09:00:00+00:00',
        'ended': '2026-12-22T09:06:00+00:00',
    },
    {
        'name': 'control-b',
        'url': '?mode=triplet&protocol=control-full&session=b',
        'prefix': 'gabor-sight:triplet_unflanked_control_2ifc_full_v1:v1:b:',
        'mode_id': 'triplet',
        'protocol_id': 'triplet_unflanked_control_2ifc_full_v1',
        'protocol_version': 1,
        'kind': 'full',
        'slot': 'b',
        'answer_kind': 'pair',
        'responses': RESP_STD,
        'distance': 550,
        'started': '2026-12-23T11:00:00+00:00',
        'ended': '2026-12-23T11:05:00+00:00',
    },
    {
        'name': 'spacing-a',
        'url': '?mode=triplet&protocol=spacing-full&session=a',
        'prefix': 'gabor-sight:triplet_flanker_spacing_2ifc_full_v1:v1:a:',
        'mode_id': 'triplet',
        'protocol_id': 'triplet_flanker_spacing_2ifc_full_v1',
        'protocol_version': 1,
        'kind': 'full',
        'slot': 'a',
        'answer_kind': 'pair',
        'responses': RESP_STD,
        'distance': 550,
        'started': '2026-12-24T09:00:00+00:00',
        'ended': '2026-12-24T09:05:00+00:00',
    },
    {
        'name': 'clear-a',
        'url': '?mode=clear-full&session=a',
        'prefix': 'gabor-sight:clear:full:v1:a:',
        'mode_id': 'clear_full',
        'protocol_id': 'clear_image_2ifc_full_v1',
        'protocol_version': None,
        'kind': 'full',
        'slot': 'a',
        'answer_kind': 'clear',
        'responses': RESP_STD,
        'distance': 500,
        'started': '2026-12-25T09:00:00+00:00',
        'ended': '2026-12-25T09:05:00+00:00',
    },
]

INTERRUPT_SPEC = {
    'name': 'clear-b-interrupted',
    'url': '?mode=clear-full&session=b',
    'prefix': 'gabor-sight:clear:full:v1:b:',
    'mode_id': 'clear_full',
    'protocol_id': 'clear_image_2ifc_full_v1',
    'protocol_version': None,
    'kind': 'full',
    'slot': 'b',
    'answer_kind': 'clear',
    'started': '2026-12-18T08:00:00+00:00',
}

ZERO_SPEC = {
    'name': 'single-b-zero',
    'url': '?mode=single&session=b',
    'prefix': 'gabor-sight:single:training:v1:b:',
    'mode_id': 'single',
    'protocol_id': 'single_target_2ifc',
    'protocol_version': None,
    'kind': 'full',
    'slot': 'b',
    'answer_kind': 'pair',
    'started': '2026-12-27T08:00:00+00:00',
    'ended': '2026-12-27T08:02:00+00:00',
}


def expect_prompt(page, answer_kind):
    if answer_kind == 'clear':
        expect(page.locator('.clear-answer')).to_contain_text(
            '哪段对比度更高？', timeout=4000)
    else:
        expect(page.locator('#trial-status')).to_contain_text(
            '按 1 选择时段 01，按 2 选择时段 02。', timeout=4000)


def answer_key(answer_kind, target, correct):
    if answer_kind == 'clear':
        good, bad = ('ArrowLeft', 'ArrowRight') if target == 'First' else (
            'ArrowRight', 'ArrowLeft')
    else:
        good, bad = ('1', '2') if target == 'First' else ('2', '1')
    return good if correct else bad


def do_practice(page, spec):
    activate(page, '#trial-practice')
    phase(page, 'first')
    phase(page, 'second')
    expect_prompt(page, spec['answer_kind'])
    page.keyboard.press('1')
    expect(page.locator('#trial-status')).to_contain_text(
        '练习完成', timeout=4000)
    assert stored(page, spec['prefix']) is None
    expect(page.locator('#trial-phase')).to_have_text('尚未开始')


def wait_stored(page, prefix, predicate, timeout=4000):
    page.wait_for_function(
        """args => {
            const [prefix, expr] = args;
            for (const key of Object.keys(localStorage)) {
                if (!key.startsWith(prefix)) continue;
                const record = JSON.parse(localStorage.getItem(key));
                return Function('trial', 'return ' + expr)(record.trial);
            }
            return false;
        }""",
        arg=[prefix, predicate], timeout=timeout)


def download_via_keyboard(page, dest, name):
    paths = {}
    for ext in ('json', 'csv'):
        button = page.get_by_role('button', name=f'导出 {ext.upper()}')
        tab_to(page, button)
        with page.expect_download() as pending:
            page.keyboard.press('Enter')
        item = pending.value
        path = dest / f'{name}.{ext}'
        item.save_as(path)
        paths[ext] = path
    return paths


def save_checkpoint(page, key, dest, name):
    raw = page.evaluate('key => localStorage.getItem(key)', key)
    assert raw, key
    path = dest / f'{name}.checkpoint.json'
    path.write_text(raw)
    return raw


def run_real_session(browser, origin, spec, dest):
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
    try:
        page.goto(origin + '/' + spec['url'])
        calibrate(page, 401, distance=spec['distance'])
        expect(page.locator('#trial-phase')).to_have_text('等待练习')
        do_practice(page, spec)
        for index, correct in enumerate(spec['responses']):
            activate(page, '#trial-start')
            phase(page, 'first')
            phase(page, 'second')
            current = stored(page, spec['prefix'])
            assert current is not None, f'checkpoint missing {spec["name"]}'
            key, record = current
            trial = record['trial']
            assert trial['plan']['id'] == index + 1
            target = trial['plan']['target']
            expect_prompt(page, spec['answer_kind'])
            page.keyboard.press(answer_key(spec['answer_kind'], target, correct))
            wait_stored(
                page,
                spec['prefix'],
                f'trial.accepted_responses === {index + 1} && '
                f'trial.attempts.length === {index + 1}',
            )
        expect(page.locator('#trial-phase')).to_have_text('已结束')
        activate(page, '#trial-history')
        page.wait_for_function('!document.fullscreenElement')
        expect(page.locator('#session-phase-status')).to_have_text('已结束')
        paths = download_via_keyboard(page, dest, spec['name'])
        current = stored(page, spec['prefix'])
        assert current is not None
        key, _ = current
        raw = save_checkpoint(page, key, dest, spec['name'])
        assert not errors, errors
        return {
            'spec': spec,
            'key': key,
            'raw_text': raw,
            'json_path': str(paths['json']),
            'csv_path': str(paths['csv']),
            'export': json.loads(paths['json'].read_text()),
        }
    finally:
        context.close()


def run_interrupted_snapshot(browser, origin, spec, dest):
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
    try:
        page.goto(origin + '/' + spec['url'])
        calibrate(page, 401, distance=500)
        expect(page.locator('#trial-phase')).to_have_text('等待练习')
        do_practice(page, spec)
        activate(page, '#trial-start')
        phase(page, 'first')
        page.keyboard.press('Escape')
        page.wait_for_function('!document.fullscreenElement')
        wait_stored(
            page, spec['prefix'],
            'trial.attempts.length === 1 && trial.attempts[0].outcome[0] === "Invalid"')
        current = stored(page, spec['prefix'])
        assert current is not None
        key, _ = current
        raw = save_checkpoint(page, key, dest, spec['name'])
        assert not errors, errors
        return {'spec': spec, 'key': key, 'raw_text': raw}
    finally:
        context.close()


def run_zero_valid_stopped(browser, origin, spec, dest):
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
    try:
        page.goto(origin + '/' + spec['url'])
        calibrate(page, 401, distance=500)
        expect(page.locator('#trial-phase')).to_have_text('等待练习')
        do_practice(page, spec)
        activate(page, '#trial-start')
        phase(page, 'first')
        page.keyboard.press('Escape')
        page.wait_for_function('!document.fullscreenElement')
        wait_stored(
            page, spec['prefix'],
            'trial.attempts.length === 1 && trial.attempts[0].outcome[0] === "Invalid"')
        current = stored(page, spec['prefix'])
        assert current is not None
        key, _ = current
        interrupted_raw = save_checkpoint(
            page, key, dest, spec['name'] + '-interrupted')
        page.goto(origin + '/' + spec['url'])
        expect(page.locator('#session-phase-status')).to_have_text('已中断')
        calibrate(page, 401, distance=500)
        expect(page.locator('#trial-phase')).to_have_text('已中断')
        activate(page, '#trial-stop')
        wait_stored(page, spec['prefix'], 'trial.stopped === true')
        activate(page, '#trial-history')
        page.wait_for_function('!document.fullscreenElement')
        expect(page.locator('#session-phase-status')).to_have_text('已结束')
        paths = download_via_keyboard(page, dest, spec['name'])
        raw = save_checkpoint(page, key, dest, spec['name'])
        assert not errors, errors
        return {
            'spec': spec,
            'key': key,
            'raw_text': raw,
            'interrupted_raw_text': interrupted_raw,
            'json_path': str(paths['json']),
            'csv_path': str(paths['csv']),
            'export': json.loads(paths['json'].read_text()),
        }
    finally:
        context.close()


def meta_for_generated(record, session_id, started, ended, archived):
    spec = record['spec']
    return {
        'id': session_id,
        'source_key': record['key'],
        'mode': spec['mode_id'],
        'protocol': spec['protocol_id'],
        'protocol_version': spec['protocol_version'],
        'build': SCIENCE_CURRENT,
        'slot': spec['slot'],
        'kind': spec['kind'],
        'started_at_ms': iso_ms(started),
        'ended_at_ms': iso_ms(ended) if ended else None,
        'archived_at_ms': iso_ms(archived),
        'updated_at_ms': iso_ms(archived),
    }


def build_seed(generated, interrupted, zero, fixture_dir, bulk_count=12):
    """Return seed storage entries plus independent expected session records."""
    records = []
    entries = []
    meta_by_id = {}
    raw_by_id = {}
    export_by_id = {}
    expected = {}

    for rec in generated:
        spec = rec['spec']
        meta = meta_for_generated(
            rec, spec['name'], spec['started'], spec['ended'], spec['ended'])
        raw_text = rec['raw_text']
        raw_doc = json.loads(raw_text)
        export_doc = rec['export']
        record = archive_record(
            meta, raw_text, meta['started_at_ms'], meta['ended_at_ms'],
            meta['archived_at_ms'], meta['updated_at_ms'])
        format_record_meta_key_ok(record)
        entry = archive_entry(
            meta, raw_doc, export_doc, meta['started_at_ms'],
            meta['ended_at_ms'], meta['archived_at_ms'], meta['updated_at_ms'])
        records.append((f'gabor-sight:history:record:v1:{meta["id"]}', json.dumps(record)))
        entries.append(entry)
        meta_by_id[meta['id']] = meta
        raw_by_id[meta['id']] = raw_doc
        export_by_id[meta['id']] = export_doc
        expected[meta['id']] = expected_session(meta, raw_doc, export_doc)

    # Interrupted snapshot of clear-full session b.
    spec = interrupted['spec']
    meta = meta_for_generated(
        interrupted, spec['name'], spec['started'], None,
        spec['started'])
    raw_doc = json.loads(interrupted['raw_text'])
    record = archive_record(
        meta, interrupted['raw_text'], meta['started_at_ms'], None,
        meta['archived_at_ms'], meta['updated_at_ms'])
    entry = archive_entry(meta, raw_doc, None, meta['started_at_ms'], None,
                          meta['archived_at_ms'], meta['updated_at_ms'])
    records.append((f'gabor-sight:history:record:v1:{meta["id"]}', json.dumps(record)))
    entries.append(entry)
    meta_by_id[meta['id']] = meta
    raw_by_id[meta['id']] = raw_doc
    expected[meta['id']] = expected_session(meta, raw_doc, None)

    # Zero-valid stopped single session b.
    spec = zero['spec']
    meta = meta_for_generated(
        zero, spec['name'], spec['started'], spec['ended'], spec['ended'])
    raw_doc = json.loads(zero['raw_text'])
    record = archive_record(
        meta, zero['raw_text'], meta['started_at_ms'], meta['ended_at_ms'],
        meta['archived_at_ms'], meta['updated_at_ms'])
    entry = archive_entry(meta, raw_doc, zero['export'],
                          meta['started_at_ms'], meta['ended_at_ms'],
                          meta['archived_at_ms'], meta['updated_at_ms'])
    records.append((f'gabor-sight:history:record:v1:{meta["id"]}', json.dumps(record)))
    entries.append(entry)
    meta_by_id[meta['id']] = meta
    raw_by_id[meta['id']] = raw_doc
    export_by_id[meta['id']] = zero['export']
    expected[meta['id']] = expected_session(meta, raw_doc, zero['export'])

    # Bulk duplicates of the real single session over November dates to test
    # long lists, date filtering and multi-point trends.
    base_rec = next(rec for rec in generated if rec['spec']['name'] == 'single-a')
    base_spec = base_rec['spec']
    base_raw_doc = json.loads(base_rec['raw_text'])
    base_export = base_rec['export']
    for index in range(bulk_count):
        started = f'2026-11-{1 + index * 2:02d}T08:00:00+00:00'
        ended = f'2026-11-{1 + index * 2:02d}T08:03:00+00:00'
        meta = {
            'id': f'bulk-{index + 1:02d}',
            'source_key': base_rec['key'],
            'mode': base_spec['mode_id'],
            'protocol': base_spec['protocol_id'],
            'protocol_version': base_spec['protocol_version'],
            'build': SCIENCE_CURRENT,
            'slot': base_spec['slot'],
            'kind': base_spec['kind'],
            'started_at_ms': iso_ms(started),
            'ended_at_ms': iso_ms(ended),
            'archived_at_ms': iso_ms(ended),
            'updated_at_ms': iso_ms(ended),
        }
        record = archive_record(
            meta, base_rec['raw_text'], meta['started_at_ms'],
            meta['ended_at_ms'], meta['archived_at_ms'], meta['updated_at_ms'])
        entry = archive_entry(
            meta, base_raw_doc, base_export, meta['started_at_ms'],
            meta['ended_at_ms'], meta['archived_at_ms'], meta['updated_at_ms'])
        records.append((f'gabor-sight:history:record:v1:{meta["id"]}', json.dumps(record)))
        entries.append(entry)
        meta_by_id[meta['id']] = meta
        raw_by_id[meta['id']] = base_raw_doc
        export_by_id[meta['id']] = base_export
        expected[meta['id']] = expected_session(meta, base_raw_doc, base_export)

    # Corrupt archive record referenced by the index.
    bad_meta = {
        'id': 'bad-archive',
        'source_key': base_rec['key'],
        'mode': 'single',
        'protocol': 'single_target_2ifc',
        'protocol_version': None,
        'build': SCIENCE_CURRENT,
        'slot': 'a',
        'kind': 'full',
        'started_at_ms': iso_ms('2026-12-28T08:00:00+00:00'),
        'ended_at_ms': iso_ms('2026-12-28T08:01:00+00:00'),
        'archived_at_ms': iso_ms('2026-12-28T08:01:00+00:00'),
        'updated_at_ms': iso_ms('2026-12-28T08:01:00+00:00'),
    }
    bad_record = archive_record(
        bad_meta, '{bad archive raw', bad_meta['started_at_ms'],
        bad_meta['ended_at_ms'], bad_meta['archived_at_ms'],
        bad_meta['updated_at_ms'])
    records.append((
        'gabor-sight:history:record:v1:bad-archive',
        json.dumps(bad_record),
    ))
    entries.append({
        'id': 'bad-archive',
        'source_key': bad_meta['source_key'],
        'mode': bad_meta['mode'],
        'protocol': bad_meta['protocol'],
        'kind': bad_meta['kind'],
        'slot': bad_meta['slot'],
        'started_at_ms': bad_meta['started_at_ms'],
        'ended_at_ms': bad_meta['ended_at_ms'],
        'archived_at_ms': bad_meta['archived_at_ms'],
        'updated_at_ms': bad_meta['updated_at_ms'],
        'status': 'completed',
        'valid_count': 0,
        'invalid_count': 0,
        'has_threshold': False,
        'threshold_unit': 'michelson_ratio',
    })

    index = {'schema_version': 1, 'entries': entries}
    seed = {
        'index': index,
        'records': records,
        'live': {},
        'expected': expected,
        'meta_by_id': meta_by_id,
        'raw_by_id': raw_by_id,
        'export_by_id': export_by_id,
    }
    # Legacy 0.2.0 live fixtures are synced on first history load.
    legacy_keys = {
        'single.json': 'gabor-sight:single:training:v1:a:registry:' + '303d302d0f223dbb4fcb281a8a37b4fec3660b8e5371053ef3f9a33703cde689',
        'clear.json': 'gabor-sight:clear:linear-demo:v1:a:registry:' + '303d302d0f223dbb4fcb281a8a37b4fec3660b8e5371053ef3f9a33703cde689',
        'contrast.json': 'gabor-sight:triplet_center_contrast_2ifc:v1:a:registry:' + '303d302d0f223dbb4fcb281a8a37b4fec3660b8e5371053ef3f9a33703cde689',
    }
    for filename, key in legacy_keys.items():
        fixture = json.loads((fixture_dir / filename).read_text())
        seed['live'][key] = json.dumps(fixture['checkpoint'])
        raw_doc = fixture['checkpoint']
        # Legacy id is generated on first sync; identify by protocol/status.
        seed.setdefault('legacy', []).append({
            'key': key,
            'protocol': 'single_target_2ifc' if filename == 'single.json' else (
                'clear_image_2ifc_linear_demo_v1' if filename == 'clear.json'
                else 'triplet_center_contrast_2ifc'),
            'fixture': filename,
            'raw': raw_doc,
            'status': reference_status(raw_doc['trial']),
            'threshold': fixture['result'].get('threshold'),
        })
    # Corrupt live checkpoint key for the 0.3.0 single source.
    corrupt_live_key = (
        'gabor-sight:single:training:v1:a:registry:'
        'b2720daf8f7039d9089de9b42853895a8cc9546b0e77491ce6d83daa5cf19596')
    seed['corrupt_live_key'] = corrupt_live_key
    seed['corrupt_live_value'] = '{broken live checkpoint'
    seed['live'][corrupt_live_key] = seed['corrupt_live_value']
    seed['corrupt_archive_id'] = 'bad-archive'
    return seed


def reference_status(trial):
    if trial.get('stopped') is True:
        return 'user_stopped'
    if trial.get('stage') == 'Complete' and trial.get('next_plan') is None:
        return 'completed'
    if trial.get('stage') == 'Retry':
        return 'interrupted'
    if not trial.get('attempts') and trial.get('active') is None:
        return 'not_started'
    return 'in_progress'


def seed_page(page, origin, seed):
    page.goto(origin + '/index.html')
    payload = {
        'indexKey': ARCHIVE_INDEX_KEY,
        'indexRaw': json.dumps(seed['index']),
        'records': seed['records'],
        'live': [[key, raw] for key, raw in seed['live'].items()],
    }
    page.evaluate("""payload => {
        localStorage.clear();
        localStorage.setItem(payload.indexKey, payload.indexRaw);
        for (const [key, value] of payload.records) localStorage.setItem(key, value);
        for (const [key, value] of payload.live) localStorage.setItem(key, value);
    }""", payload)


def card_ids(page):
    return page.locator('.history-card').evaluate_all(
        "nodes => nodes.map(n => n.dataset.sessionId)")


def marker_rows(page):
    return page.locator('[data-role="staircase-point"]').evaluate_all(
        """nodes => nodes.map(n => ({
            attempt: n.getAttribute('data-attempt'),
            plan: n.getAttribute('data-plan'),
            x: n.getAttribute('data-x'),
            level: n.getAttribute('data-level'),
            after: n.getAttribute('data-after'),
            kind: n.getAttribute('data-kind'),
            reversal: n.getAttribute('data-reversal'),
            reason: n.getAttribute('data-invalid-reason'),
            epoch: n.getAttribute('data-calibration-epoch'),
        }))""")


def close_value(actual_text, expected):
    if expected is None:
        return actual_text == ''
    return abs(float(actual_text) - float(expected)) <= 2e-6


def validate_detail(page, session):
    expect(page.locator('#history-detail')).to_have_attribute(
        'data-session-id', session['id'])
    expect(page.locator('#history-detail')).to_have_attribute(
        'data-protocol', session['protocol'])
    expect(page.locator('#history-detail')).to_have_attribute(
        'data-threshold',
        mb_num(session['threshold']) if session['threshold'] is not None else '')
    detail_text = page.locator('#history-detail').inner_text()
    assert session['protocol'] in detail_text, detail_text[:300]
    assert 'required_calibration_epoch' not in detail_text
    if session['threshold'] is not None:
        assert mb_num(session['threshold']) in detail_text
    else:
        assert '无有效阈值' in detail_text
    rows = page.locator('#staircase-table tbody tr')
    assert rows.count() == len(session['markers']), (
        rows.count(), len(session['markers']))
    for index, expected in enumerate(session['markers']):
        cells = rows.nth(index).locator('td')
        assert cells.nth(0).text_content() == str(expected['attempt_id'])
        assert cells.nth(1).text_content() == str(expected['plan_id'])
        assert close_value(cells.nth(2).text_content(), expected['level'])
        if expected['after'] is None:
            assert cells.nth(3).text_content() == '—'
        else:
            assert close_value(cells.nth(3).text_content(), expected['after'])
        assert cells.nth(4).text_content() == {
            'correct': '正确', 'incorrect': '错误',
            'invalid': '无效', 'open': '未结算', 'unknown': '未判定',
        }[expected['kind']]
        assert cells.nth(6).text_content() == (
            '是' if expected['reversal'] else '否')
        assert cells.nth(8).text_content() == str(expected['calibration_epoch'])
        if expected['invalid_reason']:
            assert cells.nth(7).text_content() != '—'
    chart = page.locator('#staircase-chart')
    expect(chart).to_have_attribute('data-session-id', session['id'])
    expect(chart).to_have_attribute(
        'data-marker-count', str(len(session['markers'])))
    expect(chart).to_have_attribute(
        'data-threshold',
        mb_num(session['threshold']) if session['threshold'] is not None else '')
    markers = marker_rows(page)
    assert len(markers) == len(session['markers'])
    for actual, expected in zip(markers, session['markers']):
        assert actual['attempt'] == str(expected['attempt_id'])
        assert actual['plan'] == str(expected['plan_id'])
        assert actual['x'] == str(expected['x'])
        assert close_value(actual['level'], expected['level'])
        assert close_value(actual['after'], expected['after']), (
            actual, expected)
        assert actual['kind'] == expected['kind']
        assert actual['reversal'] == (
            'true' if expected['reversal'] else 'false')
        assert actual['epoch'] == str(expected['calibration_epoch'])
        if expected['invalid_reason']:
            assert actual['reason'] == expected['invalid_reason']
        else:
            assert actual['reason'] == ''
    if session['threshold'] is not None:
        threshold_line = page.locator(
            '#staircase-chart [data-role="threshold-line"]')
        assert threshold_line.count() == 1
        assert close_value(
            threshold_line.get_attribute('data-threshold'),
            session['threshold'])
    else:
        assert page.locator(
            '#staircase-chart [data-role="threshold-line"]').count() == 0
        assert page.locator(
            '#staircase-chart [data-role="threshold-label"]').count() == 0
    assert page.locator('#trial-list > li').count() == session['attempt_count']
    # Linear/log toggle works for positive data and updates the SVG.
    toggle = page.locator('#scale-toggle')
    if not toggle.is_disabled():
        before = chart.get_attribute('data-scale')
        toggle.click()
        page.wait_for_function(
            "id => document.getElementById('staircase-chart')?.dataset.scale === 'log'",
            arg=session['id'])
        assert chart.get_attribute('data-scale') == 'log'
        toggle.click()
        page.wait_for_function(
            "prev => document.getElementById('staircase-chart')?.dataset.scale === prev",
            arg=before)
        assert chart.get_attribute('data-scale') == before
    # Accessible SVG title and data table are present.
    assert chart.locator('title').count() == 1
    assert chart.locator('title').text_content().strip() != ''
    assert page.locator('#staircase-data').count() == 1


def validate_history_page(page, origin, seed, dest, width, height, dpr):
    label = f'{width}x{height}-dpr{dpr}'
    expected = seed['expected']
    total = len(expected)
    with_threshold = sum(1 for s in expected.values() if s['threshold'] is not None)
    missing = total - with_threshold
    completed = sum(1 for s in expected.values() if s['status'] == 'completed')
    stopped = sum(1 for s in expected.values() if s['status'] == 'user_stopped')
    interrupted = sum(1 for s in expected.values() if s['status'] == 'interrupted')
    full = sum(1 for s in expected.values() if s['kind'] == 'full')
    demo = total - full
    legacy_expected = seed.get('legacy', [])
    legacy_count = len(legacy_expected)
    expected_total = total + legacy_count
    expected_missing = missing + sum(
        1 for item in legacy_expected if item['threshold'] is None)
    legacy_completed = sum(1 for item in legacy_expected if item['status'] == 'completed')
    legacy_stopped = sum(1 for item in legacy_expected if item['status'] == 'user_stopped')
    legacy_interrupted = sum(1 for item in legacy_expected if item['status'] == 'interrupted')
    expected_full = full
    expected_demo = demo + legacy_count
    # Legacy fixtures are synced into the archive when the page loads.
    expect(page.locator('#history-summary-total')).to_have_text(
        str(expected_total), timeout=5000)
    expect(page.locator('#history-count')).to_have_attribute(
        'data-visible', str(expected_total))
    expect(page.locator('#history-count')).to_have_attribute(
        'data-total', str(expected_total))
    expect(page.locator('#history-summary-threshold')).to_have_text(
        str(with_threshold))
    expect(page.locator('#history-summary-missing')).to_have_text(
        str(expected_missing))
    expect(page.locator('#history-summary-completed')).to_have_text(
        str(completed + legacy_completed))
    expect(page.locator('#history-summary-stopped')).to_have_text(
        str(stopped + legacy_stopped))
    expect(page.locator('#history-summary-interrupted')).to_have_text(
        str(interrupted + legacy_interrupted))
    expect(page.locator('#history-summary-kind')).to_have_text(
        f'{expected_full} / {expected_demo}')
    expect(page.locator('#history-summary-legacy')).to_have_text(
        str(legacy_count))
    assert page.locator('.history-card').count() == expected_total
    assert page.locator('#history-problems').count() == 1
    problems_text = page.locator('#history-problems').inner_text()
    assert seed['corrupt_archive_id'] in problems_text
    assert seed['corrupt_live_key'] in problems_text
    assert '记录提示（2）' in problems_text
    if legacy_count:
        expect(page.locator('#history-legacy-notice')).to_contain_text(
            f'检测到 {legacy_count} 条旧版来源记录')
    # Original corrupt/live values stay untouched.
    assert page.evaluate(
        "key => localStorage.getItem(key)", seed['corrupt_live_key']
    ) == seed['corrupt_live_value']
    assert page.evaluate(
        "key => localStorage.getItem(key)",
        'gabor-sight:history:record:v1:' + seed['corrupt_archive_id']
    ) is not None

    page.evaluate("() => scrollTo(0, 0)")
    page.screenshot(path=str(dest / f'history-overview-{label}.png'))

    # Filters: mode, protocol, kind legacy, status interrupted, date range.
    def visible_ids():
        return card_ids(page)

    def wait_visible(count):
        page.wait_for_function(
            "n => document.querySelectorAll('.history-card').length === n",
            arg=count, timeout=3000)

    page.locator('#filter-mode').select_option('single')
    single_ids = [s['id'] for s in expected.values()
                  if s['mode'] == 'single' and s['legacy'] is False]
    # Legacy single fixture also matches mode=single after sync.
    assert len(single_ids) >= 1
    wait_visible(len(single_ids) + 1)
    # Legacy synced session id is not in seed['expected']; verify mode count
    # by protocol/kind instead of guessing its generated id.
    visible = visible_ids()
    assert len(visible) == len(single_ids) + 1
    assert set(single_ids).issubset(set(visible))
    page.locator('#filter-clear').click()
    wait_visible(expected_total)

    page.locator('#filter-protocol').select_option(
        'triplet_center_contrast_2ifc_full_v1')
    wait_visible(2)
    assert set(visible_ids()) == {'center-a', 'center-b'}
    # Selected detail follows the filtered list to the newest matching record.
    expect(page.locator('#history-detail')).to_have_attribute(
        'data-session-id', 'center-b')
    page.locator('#filter-clear').click()
    wait_visible(expected_total)

    page.locator('#filter-kind').select_option('legacy')
    wait_visible(legacy_count)
    legacy_protocols = page.locator('.history-card').evaluate_all(
        "nodes => nodes.map(n => n.dataset.protocol).sort()")
    assert legacy_protocols == sorted(l['protocol'] for l in legacy_expected)
    page.locator('#filter-clear').click()
    wait_visible(expected_total)

    page.locator('#filter-status').select_option('interrupted')
    wait_visible(1)
    assert visible_ids() == ['clear-b-interrupted']
    expect(page.locator('#history-detail')).to_have_attribute(
        'data-session-id', 'clear-b-interrupted')
    page.locator('#filter-clear').click()
    wait_visible(expected_total)

    page.locator('#filter-from').fill('2026-11-05')
    page.locator('#filter-to').fill('2026-11-09')
    wait_visible(3)  # bulk-03, bulk-04, bulk-05 (Nov 5, 7, 9)
    assert set(visible_ids()) == {'bulk-03', 'bulk-04', 'bulk-05'}
    page.locator('#filter-clear').click()
    wait_visible(expected_total)

    # Sorting and empty invalid range.
    page.locator('#filter-sort').select_option('earliest')
    page.wait_for_function(
        "() => document.querySelector('.history-card')?.dataset.sessionId === 'bulk-01'")
    page.locator('#filter-sort').select_option('latest')
    page.wait_for_function(
        "() => document.querySelector('.history-card')?.dataset.sessionId !== 'bulk-01'")
    page.locator('#filter-from').fill('2026-12-30')
    page.locator('#filter-to').fill('2026-12-01')
    expect(page.locator('#filter-date-warning')).to_be_visible()
    page.locator('#filter-clear').click()
    wait_visible(expected_total)

    # Detail validation for every real record with known id.
    for session_id in ['center-a', 'center-b', 'spacing-a', 'clear-a',
                       'single-a', 'control-a', 'control-b',
                       'clear-b-interrupted', 'single-b-zero']:
        session = expected[session_id]
        # Click the card's detail button; use keyboard for one record below.
        button = page.locator(
            f'.history-card[data-session-id="{session_id}"] .history-detail-button')
        button.scroll_into_view_if_needed()
        button.click()
        expect(page.locator('#history-detail')).to_have_attribute(
            'data-session-id', session_id)
        validate_detail(page, session)
    # Keyboard activation and visible focus for one card.
    page.locator('#filter-clear').click()
    target_button = page.locator(
        '.history-card[data-session-id="center-b"] .history-detail-button')
    target_button.scroll_into_view_if_needed()
    target_button.focus()
    page.keyboard.press('Tab')
    page.keyboard.press('Shift+Tab')
    assert target_button.evaluate(
        "node => node.matches(':focus-visible') && "
        "parseFloat(getComputedStyle(node).outlineWidth) >= 2")
    page.keyboard.press('Enter')
    expect(page.locator('#history-detail')).to_have_attribute(
        'data-session-id', 'center-b')

    # Show the staircase chart and capture a readable viewport screenshot.
    page.locator('#history-detail .history-chart-section').scroll_into_view_if_needed()
    page.wait_for_timeout(100)
    page.screenshot(path=str(dest / f'history-detail-{label}.png'))

    # Trend groups: validate every option has only compatible conditions and
    # verify the center-contrast 500 mm group contains exactly center-a/center-b.
    options = page.locator('#trend-group option').evaluate_all(
        "nodes => nodes.map(n => ({value: n.value, text: n.textContent}))")
    assert len(options) == 6, [o['text'] for o in options]
    center_group = next(o for o in options if '固定间距测中心对比度' in o['text']
                        and '完整实验' in o['text'] and '500 mm' in o['text'])
    page.locator('#trend-group').select_option(center_group['value'])
    expect(page.locator('#trend-table')).to_have_attribute(
        'data-group', center_group['value'])
    trend_rows = page.locator('#trend-table tbody tr')
    assert trend_rows.count() == 2
    trend_pairs = []
    for index in range(2):
        cells = trend_rows.nth(index).locator('td')
        trend_pairs.append((cells.nth(0).text_content(), cells.nth(2).text_content()))
    assert trend_pairs == [
        ('center-a', mb_num(expected['center-a']['threshold'])),
        ('center-b', mb_num(expected['center-b']['threshold'])),
    ], trend_pairs
    trend_chart = page.locator('#trend-chart')
    expect(trend_chart).to_have_attribute('data-group', center_group['value'])
    expect(trend_chart).to_have_attribute('data-point-count', '2')
    points = trend_chart.locator('[data-role="trend-point"]').evaluate_all(
        """nodes => nodes.map(n => ({
            id: n.getAttribute('data-session-id'),
            threshold: n.getAttribute('data-threshold'),
            time: n.getAttribute('data-time'),
            group: n.getAttribute('data-group'),
        }))""")
    assert [p['id'] for p in points] == ['center-a', 'center-b']
    assert [float(p['threshold']) for p in points] == [
        round(expected['center-a']['threshold'], 6),
        round(expected['center-b']['threshold'], 6),
    ] or all(
        close_value(p['threshold'], expected[p['id']]['threshold'])
        for p in points)
    assert trend_chart.locator('[data-role="trend-path"]').count() == 1
    assert trend_chart.locator('title').count() == 1
    assert trend_chart.locator('title').text_content().strip() != ''
    page.locator('#history-trend').scroll_into_view_if_needed()
    page.wait_for_timeout(100)
    page.screenshot(path=str(dest / f'history-trend-{label}.png'))

    # Every trend group must be internally comparable (same protocol, unit,
    # frequency, kind, calibration set) by the independent metadata.
    for option in options:
        page.locator('#trend-group').select_option(option['value'])
        page.wait_for_function(
            "value => document.getElementById('trend-chart')?.dataset.group === value",
            arg=option['value'])
        ids = [t.locator('td').nth(0).text_content()
               for t in page.locator('#trend-table tbody tr').all()]
        summaries = [expected[sid] for sid in ids]
        first = summaries[0]
        for item in summaries:
            assert item['kind'] == first['kind'], (option['text'], ids)
            assert item['protocol'] == first['protocol'], (option['text'], ids)
            assert item['protocol_version'] == first['protocol_version']
            assert item['unit'] == first['unit'], (option['text'], ids)
            assert item['frequency'] == first['frequency']
            assert item['calibration'] == first['calibration'], (
                option['text'], ids)
            assert item['task_family'] == first['task_family']
    # Calibration difference must split the same protocol (control a/b).
    control_groups = [o for o in options if '三图匹配对照' in o['text']]
    assert len(control_groups) == 2, [o['text'] for o in control_groups]
    # Excluded sessions list includes every threshold-less record.
    excluded = page.locator('#trend-excluded li').evaluate_all(
        "nodes => nodes.map(n => n.dataset.sessionId)")
    expected_excluded_known = {
        sid for sid, item in expected.items() if item['threshold'] is None
    }
    assert expected_excluded_known.issubset(set(excluded))
    assert len(excluded) == expected_missing
    # Trend log/linear toggle changes the SVG scale for positive thresholds.
    page.locator('#trend-group').select_option(center_group['value'])
    toggle = page.locator('#scale-toggle')
    toggle.click()
    page.wait_for_function(
        "() => document.getElementById('trend-chart')?.dataset.scale === 'log'")
    assert page.locator('#staircase-chart').get_attribute('data-scale') == 'log'
    toggle.click()
    page.wait_for_function(
        "() => document.getElementById('trend-chart')?.dataset.scale === 'linear'")
    # The staircase chart must still render the selected filtered detail.
    page.locator('#history-trend').scroll_into_view_if_needed()
    page.wait_for_timeout(100)

    # Condition comparison bars: shared unit/task/calibration only, latest per
    # condition. Expected group is Michelson 2IFC 500 mm full records.
    compare_options = page.locator('#compare-group option').evaluate_all(
        "nodes => nodes.map(n => ({value: n.value, text: n.textContent}))")
    assert len(compare_options) == 1, [o['text'] for o in compare_options]
    compare_chart = page.locator('#condition-chart')
    expect(compare_chart).to_have_attribute('data-bar-count', '3')
    bars = compare_chart.locator('[data-role="compare-bar"]').evaluate_all(
        """nodes => nodes.map(n => ({
            session: n.getAttribute('data-session-id'),
            threshold: n.getAttribute('data-threshold'),
            unit: n.getAttribute('data-unit'),
        }))""")
    bar_map = {bar['session']: bar for bar in bars}
    expected_bars = {
        'center-b': expected['center-b']['threshold'],
        'single-a': expected['single-a']['threshold'],
        'control-a': expected['control-a']['threshold'],
    }
    assert set(bar_map.keys()) == set(expected_bars.keys()), bar_map
    for session_id, value in expected_bars.items():
        assert close_value(bar_map[session_id]['threshold'], value)
        assert bar_map[session_id]['unit'] == 'michelson_ratio'
    assert 'spacing-a' not in bar_map
    assert 'clear-a' not in bar_map
    page.locator('#history-compare').scroll_into_view_if_needed()
    page.wait_for_timeout(100)
    page.screenshot(path=str(dest / f'history-compare-{label}.png'))
    assert page.locator('#condition-table tbody tr').count() == 3

    # Dark background readability capture (1440 only).
    if width == 1440:
        page.emulate_media(color_scheme='dark')
        page.evaluate("() => scrollTo(0, 0)")
        page.wait_for_timeout(100)
        page.screenshot(path=str(dest / f'history-dark-{label}.png'))
        page.emulate_media(color_scheme='light')

    assert page.evaluate(
        '() => document.documentElement.scrollWidth <= innerWidth')


def validate_empty_and_corrupt_index(browser, origin, dest, seed):
    # Empty state.
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
    try:
        page.goto(origin + '/index.html')
        page.evaluate('() => localStorage.clear()')
        page.goto(origin + '/?view=history')
        expect(page.locator('#history-empty')).to_be_visible()
        expect(page.locator('#history-summary')).to_have_count(0)
        page.screenshot(path=str(dest / 'history-empty-1440x900-dpr1.png'))
        assert not errors, errors
    finally:
        context.close()

    # Corrupt index must be reported without clobbering originals; live
    # checkpoints remain readable.
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900}, device_scale_factor=1)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
    try:
        page.goto(origin + '/index.html')
        for rec_key, rec_value in seed['records']:
            record = json.loads(rec_value)
            if record['id'] == 'center-a':
                live_raw = record['raw']
                break
        page.evaluate("""args => {
            localStorage.clear();
            localStorage.setItem('gabor-sight:history:index:v1', '{broken index');
            localStorage.setItem(args.key, args.raw);
        }""", {'key': seed['meta_by_id']['center-a']['source_key'], 'raw': live_raw})
        page.goto(origin + '/?view=history')
        expect(page.locator('#history-problems')).to_contain_text('历史索引损坏')
        expect(page.locator('#history-summary-total')).to_have_text('1')
        assert page.evaluate(
            "() => localStorage.getItem('gabor-sight:history:index:v1')"
        ) == '{broken index'
        page.screenshot(path=str(dest / 'history-corrupt-index-1440x900-dpr1.png'))
        assert not errors, errors
    finally:
        context.close()


def validate_narrow_trend(browser, origin, seed, dest_root):
    """390/720 narrow trend regression: single-point fit, multi-point scroll,
    outside summary, missing values and keyboard access to both ends."""
    for width, height, dpr in [(390, 844, 1), (720, 450, 2)]:
        label = f'{width}x{height}-dpr{dpr}'
        case_dir = dest_root / ('narrow-' + label)
        case_dir.mkdir(parents=True, exist_ok=True)
        context = browser.new_context(
            viewport={'width': width, 'height': height},
            device_scale_factor=dpr)
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda exc: errors.append(str(exc)))
        page.on('console', lambda msg: errors.append(msg.text)
                if msg.type == 'error' else None)
        try:
            seed_page(page, origin, seed)
            page.goto(origin + '/?view=history')
            page.wait_for_selector('#history-summary')
            options = page.locator('#trend-group option').evaluate_all(
                "nodes => nodes.map(n => ({value: n.value, text: n.textContent}))")
            assert options, 'no trend groups'

            def select_group(value):
                page.locator('#trend-group').select_option(value)
                page.wait_for_function(
                    "v => document.getElementById('trend-chart')?.dataset.group === v",
                    arg=value)

            single = None
            multi = None
            multi_count = 0
            for option in options:
                select_group(option['value'])
                count = page.locator('#trend-table tbody tr').count()
                if count == 1 and single is None:
                    single = option
                if count >= 2 and count > multi_count:
                    multi = option
                    multi_count = count
            assert single is not None, options
            assert multi is not None, options

            # Single point: fit the container, show exact value and table entry.
            select_group(single['value'])
            chart = page.locator('#trend-chart')
            expect(chart).to_have_attribute('data-point-count', '1')
            expect(chart).to_have_attribute('data-single', 'true')
            assert 'history-chart-single' in (chart.get_attribute('class') or '')
            wrap_single = page.locator('.history-chart-wrap-single')
            assert wrap_single.count() == 1
            fit = page.evaluate("""() => {
                const wrap = document.querySelector('.history-chart-wrap-single');
                const chart = document.getElementById('trend-chart');
                const label = chart.querySelector('[data-role="trend-point"]');
                const text = chart.querySelector('.history-point-label');
                const wr = wrap.getBoundingClientRect();
                const cr = chart.getBoundingClientRect();
                const lr = label.getBoundingClientRect();
                const tr = text.getBoundingClientRect();
                return {
                    wrapScroll: wrap.scrollWidth, wrapClient: wrap.clientWidth,
                    chartLeft: cr.left, chartRight: cr.right,
                    chartWidth: cr.width, wrapWidth: wr.width,
                    pointLeft: lr.left, pointRight: lr.right,
                    labelLeft: tr.left, labelRight: tr.right,
                    innerWidth,
                };
            }""")
            assert fit['wrapScroll'] <= fit['wrapClient'] + 1, fit
            assert fit['chartLeft'] >= -1 and fit['chartRight'] <= fit['innerWidth'] + 1, fit
            assert fit['pointLeft'] >= fit['chartLeft'] - 1, fit
            assert fit['pointRight'] <= fit['chartRight'] + 1, fit
            assert fit['labelLeft'] >= fit['chartLeft'] - 1, fit
            assert fit['labelRight'] <= fit['chartRight'] + 1, fit
            row = page.locator('#trend-table tbody tr').first
            expected_sid = row.locator('td').nth(0).text_content()
            expected_value = mb_num(seed['expected'][expected_sid]['threshold'])
            summary = page.locator('#trend-chart-summary')
            expect(summary).to_contain_text('单点记录')
            expect(summary).to_contain_text(expected_value)
            expect(summary).to_contain_text('查看趋势数据表')
            expect(page.locator('#trend-scroll-hint')).to_have_count(0)
            expect(page.locator('#trend-data summary')).to_be_visible()
            page.locator('#trend-data summary').click()
            expect(page.locator('#trend-table')).to_be_visible()
            value_cell = page.locator('#trend-table tbody tr td').nth(2)
            assert value_cell.text_content() == expected_value, (
                value_cell.text_content(), expected_value)
            assert page.evaluate(
                "() => getComputedStyle(document.querySelector('#trend-table tbody tr td:nth-child(3)')).whiteSpace"
            ) == 'nowrap'
            page.wait_for_timeout(100)
            page.screenshot(path=str(case_dir / 'trend-single.png'), full_page=True)

            # Missing thresholds stay excluded and never become zero/connected.
            page.locator('#filter-status').select_option('interrupted')
            expect(page.locator('#trend-empty')).to_be_visible()
            expect(page.locator('#trend-chart')).to_have_count(0)
            assert page.locator('#trend-excluded li').evaluate_all(
                'nodes => nodes.map(n => n.dataset.sessionId)') == [
                    'clear-b-interrupted']
            expect(page.locator('#trend-excluded')).to_contain_text('无有效阈值')
            page.locator('#filter-clear').click()
            page.wait_for_selector('#trend-chart')

            # Multi-point: focusable in-chart scroll with edge hint, outside
            # summary, and keyboard access to both ends.
            select_group(multi['value'])
            chart = page.locator('#trend-chart')
            assert int(chart.get_attribute('data-point-count')) >= 2
            wrap = page.locator('.history-chart-wrap-scroll')
            assert wrap.count() == 1
            expect(wrap).to_have_attribute('tabindex', '0')
            expect(wrap).to_have_attribute('role', 'group')
            assert '横向滚动' in (wrap.get_attribute('aria-label') or '')
            hint = page.locator('#trend-scroll-hint')
            expect(hint).to_be_visible()
            expect(hint).to_contain_text('横向滚动')
            expect(hint).to_contain_text('Home / End')
            expect(page.locator('#trend-chart-summary')).to_contain_text('该组')
            expect(page.locator('#trend-chart-summary')).to_contain_text('首点')
            expect(page.locator('#trend-chart-summary')).to_contain_text('查看趋势数据表')
            labels = page.evaluate("""() => {
                const nodes = Array.from(document.querySelectorAll(
                    '#trend-chart .history-point-label'));
                const boxes = nodes.map(node => node.getBoundingClientRect());
                let overlaps = 0;
                for (let i = 1; i < boxes.length; i++) {
                    if (boxes[i].left < boxes[i - 1].right - 0.5) overlaps++;
                }
                return {count: boxes.length, overlaps};
            }""")
            assert labels['count'] >= 1, labels
            assert labels['overlaps'] == 0, labels
            scroll = page.evaluate("""() => {
                const w = document.querySelector('.history-chart-wrap-scroll');
                const s = document.getElementById('trend-chart-summary');
                return {scrollWidth: w.scrollWidth, clientWidth: w.clientWidth,
                        scrollLeft: w.scrollLeft,
                        wrapBottom: w.getBoundingClientRect().bottom,
                        summaryTop: s.getBoundingClientRect().top};
            }""")
            assert scroll['scrollWidth'] > scroll['clientWidth'] + 20, scroll
            assert scroll['summaryTop'] >= scroll['wrapBottom'] - 1, scroll
            wrap.focus()
            page.keyboard.press('End')
            page.wait_for_function(
                "() => { const w = document.querySelector('.history-chart-wrap-scroll'); "
                "return Math.abs(w.scrollLeft - (w.scrollWidth - w.clientWidth)) <= 2; }")
            page.keyboard.press('Home')
            page.wait_for_function(
                "() => document.querySelector('.history-chart-wrap-scroll').scrollLeft <= 2")
            page.keyboard.press('ArrowRight')
            page.wait_for_function(
                "() => document.querySelector('.history-chart-wrap-scroll').scrollLeft > 0")
            page.wait_for_timeout(100)
            page.screenshot(path=str(case_dir / 'trend-multi.png'), full_page=True)
            assert page.evaluate(
                '() => document.documentElement.scrollWidth <= innerWidth')
            assert not errors, errors
            print(f'trend narrow {label}: ok', flush=True)
        finally:
            context.close()


def derived_key(spec):
    return spec['prefix'] + 'registry:' + SCIENCE_CURRENT['sha256']


def cached_real(generated_dir, spec):
    raw_path = generated_dir / f'{spec["name"]}.checkpoint.json'
    json_path = generated_dir / f'{spec["name"]}.json'
    csv_path = generated_dir / f'{spec["name"]}.csv'
    if not (raw_path.exists() and json_path.exists() and csv_path.exists()):
        return None
    return {
        'spec': spec,
        'key': derived_key(spec),
        'raw_text': raw_path.read_text(),
        'json_path': str(json_path),
        'csv_path': str(csv_path),
        'export': json.loads(json_path.read_text()),
    }


def cached_interrupted(generated_dir, spec):
    raw_path = generated_dir / f'{spec["name"]}.checkpoint.json'
    if not raw_path.exists():
        return None
    return {'spec': spec, 'key': derived_key(spec), 'raw_text': raw_path.read_text()}


def cached_zero(generated_dir, spec):
    base = cached_real(generated_dir, spec)
    int_path = generated_dir / f'{spec["name"]}-interrupted.checkpoint.json'
    if base is None or not int_path.exists():
        return None
    base['interrupted_raw_text'] = int_path.read_text()
    return base


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--regenerate', action='store_true')
    args = parser.parse_args()
    root = args.root.resolve()
    dest_root = args.destination
    dest_root.mkdir(parents=True, exist_ok=True)
    generated_dir = dest_root / 'generated'
    generated_dir.mkdir(exist_ok=True)
    for path in [root / 'tests']:
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    server = ThreadingHTTPServer(
        ('127.0.0.1', 0), partial(Handler, directory=str(root)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    origin = f'http://127.0.0.1:{server.server_port}'
    try:
        with headless_browser() as browser:
            generated = []
            for spec in REAL_SPECS:
                rec = None if args.regenerate else cached_real(generated_dir, spec)
                if rec is None:
                    rec = run_real_session(browser, origin, spec, generated_dir)
                generated.append(rec)
                print(f"generated {spec['name']}: ok", flush=True)
            interrupted = (
                None if args.regenerate
                else cached_interrupted(generated_dir, INTERRUPT_SPEC))
            if interrupted is None:
                interrupted = run_interrupted_snapshot(
                    browser, origin, INTERRUPT_SPEC, generated_dir)
            print('generated clear-b-interrupted: ok', flush=True)
            zero = None if args.regenerate else cached_zero(generated_dir, ZERO_SPEC)
            if zero is None:
                zero = run_zero_valid_stopped(
                    browser, origin, ZERO_SPEC, generated_dir)
            print('generated single-b-zero: ok', flush=True)
            seed = build_seed(
                generated, interrupted, zero, root / 'tests' / 'fixtures' / 'science-020')
            seed_file = dest_root / 'seed.json'
            seed_file.write_text(json.dumps(seed['index'], indent=2))
            for width, height, dpr in [(1440, 900, 1), (1920, 1080, 2)]:
                label = f'{width}x{height}-dpr{dpr}'
                case_dir = dest_root / label
                case_dir.mkdir(exist_ok=True)
                context = browser.new_context(
                    viewport={'width': width, 'height': height},
                    device_scale_factor=dpr)
                page = context.new_page()
                errors = []
                page.on('pageerror', lambda exc: errors.append(str(exc)))
                page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)
                try:
                    seed_page(page, origin, seed)
                    page.goto(origin + '/?view=history')
                    page.wait_for_selector('#history-summary')
                    validate_history_page(
                        page, origin, seed, case_dir, width, height, dpr)
                    assert not errors, errors
                    print(f'history {label}: ok', flush=True)
                finally:
                    context.close()
            validate_narrow_trend(browser, origin, seed, dest_root)
            validate_empty_and_corrupt_index(browser, origin, dest_root, seed)
            print('history empty and corrupt index: ok', flush=True)
    finally:
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    main()
