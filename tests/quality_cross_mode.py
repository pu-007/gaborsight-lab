"""Same-origin, same-profile switching regression across every Lab mode.

Runs every current protocol and both history slots in one persistent browser
profile, interleaving navigation, verifying that calibration is never reused
across pages, storage keys never alias, records keep only their own protocol
fields, real JSON/CSV downloads replay independently, and a browser-process
restart preserves every record and export byte-for-byte.
"""
import argparse
import json
import os
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from browser import headless_playwright
from quality_harness import (
    RESPONSES_FOUR,
    RESPONSES_SEVEN,
    activate,
    all_records,
    answer_once,
    assert_no_console_errors,
    calibrate,
    download,
    export_after_finish,
    modes,
    practice,
    prompt_ready,
    wait_presentation,
    run_session,
    serve,
    stored,
)
from contrast_reference import applicable as contrast_applicable
from quality_reference import verify_download

SEQUENCE = [
    ('single-a', RESPONSES_SEVEN),
    ('clear-demo', RESPONSES_FOUR),
    ('triplet-contrast-demo', RESPONSES_FOUR),
    ('triplet-spacing-full', RESPONSES_SEVEN),
    ('moving-a', RESPONSES_SEVEN),
    ('single-b', RESPONSES_SEVEN),
    ('triplet-spacing-demo', RESPONSES_FOUR),
    ('crowding-a', RESPONSES_SEVEN),
    ('direction-a', RESPONSES_SEVEN),
    ('triplet-control-demo', RESPONSES_FOUR),
    ('clear-full', RESPONSES_SEVEN),
    ('triplet-control-full', RESPONSES_SEVEN),
    ('triplet-contrast-full', RESPONSES_SEVEN),
]


def launch_profile(playwright, profile, width, height, dpr):
    executable = os.getenv('CHROMIUM_PATH') or None
    viewport = {'width': width, 'height': height}
    context = playwright.chromium.launch_persistent_context(
        str(profile), executable_path=executable, headless=True,
        viewport=viewport, screen=viewport, device_scale_factor=dpr,
        accept_downloads=True, service_workers='block')
    return context


def assert_record_shape(spec, key, record, stamp):
    assert key.startswith(spec['prefix']), (key, spec['prefix'])
    suffix = f":registry:{stamp['sha256']}"
    assert key.endswith(suffix), (key, suffix)
    assert record['version'] == 1
    assert record['slot'] == 'Session' + spec['slot'].upper()
    protocol_version = 1 if spec['kind'] == 'triplet' else None
    assert record.get('protocol_version') == protocol_version
    trial = record['trial']
    plan = trial['plan']
    # A record must only contain the discriminator of its own mode.
    if spec['kind'] == 'single':
        assert all(plan.get(field) is None for field in
                   ('triplet', 'clear_stimulus', 'moving', 'crowding',
                    'crowding_direction'))
    elif spec['kind'] == 'triplet':
        assert plan['triplet']['protocol'] == {
            'triplet_center_contrast_2ifc': 'CenterContrast',
            'triplet_flanker_spacing_2ifc': 'FlankerSpacing',
            'triplet_unflanked_control_2ifc': 'UnflankedControl',
            'triplet_center_contrast_2ifc_full_v1': 'CenterContrastFull',
            'triplet_flanker_spacing_2ifc_full_v1': 'FlankerSpacingFull',
            'triplet_unflanked_control_2ifc_full_v1': 'UnflankedControlFull',
        }[spec['protocol']]
        assert all(plan.get(field) is None for field in
                   ('clear_stimulus', 'moving', 'crowding',
                    'crowding_direction'))
    elif spec['kind'] == 'clear':
        assert plan.get('clear_stimulus') is not None
        assert all(plan.get(field) is None for field in
                   ('triplet', 'moving', 'crowding', 'crowding_direction'))
    elif spec['kind'] == 'moving':
        assert plan.get('moving') is not None
        assert all(plan.get(field) is None for field in
                   ('triplet', 'clear_stimulus', 'crowding',
                    'crowding_direction'))
    elif spec['kind'] == 'crowding':
        assert plan.get('crowding') is not None
        assert plan.get('crowding_direction') is None
        assert all(plan.get(field) is None for field in
                   ('triplet', 'clear_stimulus', 'moving'))
    elif spec['kind'] == 'direction':
        assert plan.get('crowding') is not None
        assert plan.get('crowding_direction') is True
        assert all(plan.get(field) is None for field in
                   ('triplet', 'clear_stimulus', 'moving'))


def check_entry_page(page, origin, spec):
    page.goto(origin + spec['url'])
    if page.locator('#session-phase-status').count():
        expect(page.locator('#session-phase-status')).to_have_text(
            '尚未开始 · 请先全屏校准')
    expect(page.locator('#trial-session')).to_be_visible()
    assert not page.evaluate('!!document.fullscreenElement')
    assert page.evaluate(
        "() => !document.querySelector('.calibration')"), 'calibration leaked'
    start = page.locator('#trial-start')
    if start.count():
        expect(start).to_be_disabled()
    export_json = page.get_by_role('button', name='导出 JSON')
    if export_json.count():
        expect(export_json).to_be_disabled()


def run_flow(page, origin, dest, stamp, flows, all_specs):
    completed = {}
    original_keys = {}
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    for order, (name, responses) in enumerate(flows):
        spec = all_specs[name]
        before = all_records(page)
        check_entry_page(page, origin, spec)
        after_load = all_records(page)
        assert after_load == before, (name, 'load changed storage')
        calibrate(page, dpr=1)
        expect(page.locator('#trial-phase')).to_have_text('等待练习')
        practice(page, spec)
        assert all_records(page) == before, (name, 'practice changed storage')
        plan_targets = []
        for index, correct in enumerate(responses, 1):
            activate(page, '#trial-start')
            # Wait for the active checkpoint to be persisted before reading it.
            page.wait_for_function(
                """prefix => {
                    for (const key of Object.keys(localStorage)) {
                        if (!key.startsWith(prefix)) continue;
                        const t = JSON.parse(localStorage.getItem(key)).trial;
                        return !!t.active;
                    }
                    return false;
                }""", arg=spec['prefix'])
            _, record = stored(page, spec['prefix'])
            plan = record['trial']['plan']
            plan_targets.append(
                plan['crowding']['opening'] if spec['kind'] == 'direction'
                else plan['target'])
            wait_presentation(page, spec['kind'])
            answer_once(page, spec, correct, index)
            # Only this mode's live key may change outside the history
            # archive namespace (the save also archives the checkpoint).
            # All other modes' live records must remain byte-identical, and
            # archived records may only be added or updated for this source.
            now = all_records(page)
            history_prefix = 'gabor-sight:history:'
            changed = {key for key in set(now) | set(before)
                       if before.get(key) != now.get(key)}
            live_changed = {key for key in changed
                            if not key.startswith(history_prefix)}
            assert len(live_changed) == 1, (name, index, changed)
            key = next(iter(live_changed))
            assert key.startswith(spec['prefix']), (name, key)
            assert_record_shape(spec, key, json.loads(now[key]), stamp)
            for old_key, old_value in before.items():
                if old_key == key or old_key.startswith(history_prefix):
                    continue
                assert now[old_key] == old_value, (name, index, old_key)
            for changed_key in changed:
                assert changed_key in now, (name, index, changed_key)
                if changed_key.startswith(
                        'gabor-sight:history:record:v1:'):
                    record = json.loads(now[changed_key])
                    assert record['source_key'] == key, (
                        name, index, changed_key, record.get('source_key'))
                else:
                    assert changed_key in (key, 'gabor-sight:history:index:v1'), (
                        name, index, changed_key)
        expect(page.locator('#trial-history')).to_be_focused()
        mode_dir = dest / name / 'first'
        files = export_after_finish(page, spec, mode_dir)
        verify_download(spec, files['json'], files['csv'], stamp=stamp,
                        width=1440, height=900, dpr=1)
        cs = page.locator('#contrast-sensitivity')
        if contrast_applicable(spec['kind'], spec['protocol']):
            expect(cs).to_have_count(1)
            text = cs.inner_text()
            assert '对比敏感度（1/C）' in text, (name, text)
            assert '不表示视力或临床结果' in text, (name, text)
            result = json.loads(files['json'].read_text())['result']
            if result['contrast_sensitivity'] is None:
                assert '未提供' in text, (name, text)
            else:
                assert '由 Michelson 检测阈值换算' in text, (name, text)
        else:
            expect(cs).to_have_count(0)
        original_keys[name] = stored(page, spec['prefix'])
        completed[name] = {
            'key': stored(page, spec['prefix'])[0],
            'bytes': {
                'json': files['json'].read_bytes(),
                'csv': files['csv'].read_bytes(),
            },
            'targets': plan_targets,
        }
        print(f'{order + 1:02d}/{len(flows)} {name}: ok', flush=True)
    assert_no_console_errors(errors)
    return completed


def differing_paths(left, right, prefix=''):
    if type(left) is not type(right):
        return [prefix]
    if isinstance(left, dict):
        paths = []
        for key in sorted(set(left) | set(right)):
            if key not in left or key not in right:
                paths.append(f'{prefix}.{key}' if prefix else key)
            else:
                paths += differing_paths(
                    left[key], right[key],
                    f'{prefix}.{key}' if prefix else key)
        return paths
    if isinstance(left, list):
        if len(left) != len(right):
            return [prefix]
        paths = []
        for index, (a, b) in enumerate(zip(left, right)):
            paths += differing_paths(a, b, f'{prefix}.{index}')
        return paths
    return [] if left == right else [prefix]


def revisit_and_verify(page, origin, dest, stamp, completed, all_specs):
    """Re-open each stored mode and re-export from its persisted history."""
    expected_records = all_records(page)
    revisit = {}
    for name, item in completed.items():
        spec = all_specs[name]
        page.goto(origin + spec['url'])
        expect(page.locator('#session-phase-status')).to_have_text('已结束')
        expect(page.locator('#session-result')).to_be_visible()
        assert all_records(page) == expected_records, (
            name, 'revisit changed storage')
        files = {
            'json': download(page, dest / name / 'revisit', spec, 'json'),
            'csv': download(page, dest / name / 'revisit', spec, 'csv'),
        }
        # CSV is byte-identical. JSON may differ only in the documented
        # per-page runtime gate required_calibration_epoch, which reload
        # recomputes from the last historical calibration epoch; every
        # historical attempt/staircase/result field must be identical.
        assert files['csv'].read_bytes() == item['bytes']['csv'], (
            name, 'csv', 're-export changed bytes')
        first = json.loads(item['bytes']['json'])
        second = json.loads(files['json'].read_text())
        diff = differing_paths(first, second)
        allowed = {'checkpoint.trial.required_calibration_epoch'}
        assert set(diff) <= allowed, (name, 'json re-export diff', diff)
        revisit[name] = diff
        verify_download(spec, files['json'], files['csv'], stamp=stamp,
                        width=1440, height=900, dpr=1)
    assert all_records(page) == expected_records
    (dest / 'cross-mode-revisit.json').write_text(
        json.dumps(revisit, ensure_ascii=False, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--stamp', type=Path, required=True)
    args = parser.parse_args()
    stamp = json.loads(args.stamp.read_text())
    args.destination.mkdir(parents=True, exist_ok=True)
    all_specs = modes()
    aliases = [spec['prefix'] for spec in all_specs.values()]
    assert len(set(aliases)) == len(aliases), 'storage prefixes must be unique'
    with serve(args.root) as origin, \
            tempfile.TemporaryDirectory(prefix='cross-profile-',
                                        dir=args.destination) as temp:
        profile = Path(temp) / 'profile'
        with headless_playwright() as playwright:
            context = launch_profile(playwright, profile, 1440, 900, 1)
            context.route(
                '**/*',
                lambda route: route.continue_()
                if route.request.url.startswith(origin + '/') else route.abort())
            page = context.pages[0]
            page.goto(origin + '/')
            completed = run_flow(
                page, origin, args.destination, stamp, SEQUENCE, all_specs)
            expected_records = all_records(page)
            context.close()

            # A fresh browser process over the same profile must preserve every
            # record and allow deterministic re-export and independent replay.
            context = launch_profile(playwright, profile, 1440, 900, 1)
            context.route(
                '**/*',
                lambda route: route.continue_()
                if route.request.url.startswith(origin + '/') else route.abort())
            page = context.pages[0]
            page.goto(origin + '/')
            assert page.evaluate('() => Object.fromEntries('
                                 'Object.entries(localStorage))') \
                == expected_records, 'restart changed localStorage'
            revisit_and_verify(
                page, origin, args.destination, stamp, completed, all_specs)
            context.close()
    print(f'cross-mode: {len(SEQUENCE)} routes, slots a/b, restart ok')


if __name__ == '__main__':
    main()
