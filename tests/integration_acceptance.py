"""Cross-module integration acceptance for the P2 Lab modules.

Covers A (config -> experiment -> history -> export -> draft change),
B (multiple sessions, trends, missing thresholds, demo/exploratory records),
C (history backup, fresh-context restore, tamper/quarantine, storage failure),
D (cross-tab and save-failure recovery), and E (legacy fixture compatibility).

All data are synthetic and all browser contexts are isolated WSL/Linux
headless Chromium contexts. No real display or clinical claim is measured.
"""
import argparse
import copy
import csv
import io
import json
import math
from pathlib import Path

from playwright.sync_api import expect

from backup_browser import choose_file, download as backup_download, storage_snapshot
from browser import headless_browser
from config_browser import fill_field
from quality_harness import (
    activate,
    answer_key_for,
    calibrate,
    download,
    exit_fullscreen_to_history,
    modes,
    practice,
    prompt_ready,
    serve,
    stored,
    tab_to,
    wait_presentation,
)

SPECS = modes()
SPEC_A = SPECS['single-a']
SPEC_B = SPECS['single-b']
PREFIX_A = SPEC_A['prefix']
PREFIX_B = SPEC_B['prefix']
RESPONSES = [True, True, True, False, True, True, True]


def new_page(context, errors, name='page'):
    page = context.new_page()
    page.on('pageerror', lambda exc: errors.append(f'{name} pageerror: {exc}'))
    page.on('console', lambda msg: errors.append(
        f'{name} console: {msg.text}') if msg.type == 'error' else None)
    return page


def configure_single(page, origin, slot='a', *, frequency='3.5',
                     start='0.5', max_valid='8', target='2',
                     stimulus_ms='400', response_ms='1200'):
    page.goto(origin + f'/?mode=single&session={slot}&configure=1')
    expect(page.locator('h1')).to_contain_text('实验配置 · 单图检测')
    if page.locator('#config-new').count() > 0:
        page.locator('#config-new').click()
        expect(page.locator('#config-new-notice')).to_be_visible()
    fill_field(page, 'start_level', start)
    fill_field(page, 'max_valid_trials', max_valid)
    fill_field(page, 'target_reversals', target)
    fill_field(page, 'frequency_cpd', frequency)
    fill_field(page, 'stimulus_ms', stimulus_ms)
    fill_field(page, 'response_ms', response_ms)
    expect(page.locator('#cfg-preset-custom')).to_have_attribute(
        'aria-pressed', 'true')
    page.locator('#config-apply').click()
    page.wait_for_function(
        "slot => location.search === `?mode=single&session=${slot}`", arg=slot)
    expect(page.locator('#config-summary-block')).to_be_visible()


def prefix_keys(page, prefix):
    return set(page.evaluate(
        "prefix => Object.keys(localStorage).filter(k => k.startsWith(prefix))",
        prefix))


def wait_trial(page, key, expr, timeout=5000):
    page.wait_for_function(
        """args => {
            const raw = localStorage.getItem(args.key);
            if (!raw) return false;
            const saved = JSON.parse(raw);
            if (!saved.trial) return false;
            return Function('trial', 'return ' + args.expr)(saved.trial);
        }""", arg={'key': key, 'expr': expr}, timeout=timeout)


def wait_new_active_key(page, prefix, before):
    page.wait_for_function(
        """args => {
            for (const key of Object.keys(localStorage)) {
                if (!key.startsWith(args.prefix) || args.before.includes(key)) continue;
                try {
                    const saved = JSON.parse(localStorage.getItem(key));
                    if (saved.trial && saved.trial.active) return true;
                } catch (_) {}
            }
            return false;
        }""", arg={'prefix': prefix, 'before': sorted(before)}, timeout=5000)
    after = prefix_keys(page, prefix) - before
    assert len(after) == 1, after
    return next(iter(after))


def answer_attempt(page, spec, key, correct, index):
    wait_presentation(page, spec['kind'])
    prompt_ready(page, spec['kind'])
    record = json.loads(page.evaluate('k => localStorage.getItem(k)', key))
    plan = record['trial']['plan']
    press = answer_key_for(spec['kind'], plan, correct)
    page.keyboard.press(press)
    wait_trial(
        page, key,
        f'trial.accepted_responses === {index} && trial.attempts.length === {index}')
    page.wait_for_timeout(40)
    return press


def run_single_session(page, spec, prefix, responses, *,
                       stop_after=None, practice_once=True,
                       expect_complete=True):
    calibrate(page, dpr=1)
    if practice_once:
        expect(page.locator('#trial-phase')).to_have_text('等待练习')
        assert not prefix_keys(page, prefix)
        practice(page, spec)
        assert not prefix_keys(page, prefix)
    responses = list(responses)
    if stop_after is not None:
        responses = responses[:stop_after]
    before = prefix_keys(page, prefix)
    key = None
    for index, correct in enumerate(responses, 1):
        activate(page, '#trial-start')
        if key is None:
            key = wait_new_active_key(page, prefix, before)
        else:
            wait_trial(page, key, 'trial.active != null')
        answer_attempt(page, spec, key, correct, index)
    if stop_after is not None:
        activate(page, '#trial-stop')
        wait_trial(page, key, 'trial.stopped === true')
        expect(page.locator('#trial-history')).to_be_visible(timeout=5000)
        if page.evaluate('!!document.fullscreenElement'):
            exit_fullscreen_to_history(page)
        expect(page.locator('#session-phase-status')).to_have_text('已结束')
    elif expect_complete:
        expect(page.locator('#trial-history')).to_be_focused(timeout=5000)
        exit_fullscreen_to_history(page)
        expect(page.locator('#session-phase-status')).to_have_text('已结束')
    return key


def replay_single_custom(document):
    """Independent replay of a single custom session from its export."""
    saved = document['checkpoint']
    trial = saved['trial']
    snapshot = trial['config_snapshot']
    session_config = trial['staircase']['session']['config']
    assert snapshot['stimulus']['frequency_cpd'] == 3.5
    assert snapshot['timing']['stimulus_ms'] == 400.0
    assert snapshot['timing']['response_ms'] == 1200.0
    assert snapshot['staircase']['start_level'] == 0.5
    assert snapshot['staircase']['max_valid_trials'] == 8
    assert snapshot['staircase']['target_reversals'] == 2
    assert session_config['start_level'] == 0.5
    assert session_config['max_valid_trials'] == 8
    assert session_config['target_reversals'] == 2
    assert session_config['step_domain'] == 'geometric'
    assert session_config['decrease_ratio'] == 0.5
    assert session_config['increase_ratio'] == 2.0

    streak = 0
    level = session_config['start_level']
    last_direction = 0
    reversal_levels = []
    expected_before = []
    responses = []
    for attempt in trial['attempts']:
        expected_before.append(level)
        outcome = attempt['outcome']
        outcome_kind = outcome[0] if isinstance(outcome, list) else outcome
        correct = outcome_kind == 'Valid' and \
            attempt['selected'] == attempt['target']
        responses.append(correct)
        if correct:
            if streak == 2:
                streak = 0
                direction = -1
            else:
                streak += 1
                direction = 0
        else:
            streak = 0
            direction = 1
        if direction == -1:
            level = level * session_config['decrease_ratio']
        elif direction == 1:
            level = level * session_config['increase_ratio']
        if direction != 0 and last_direction != 0 and \
                direction != last_direction:
            reversal_levels.append(level)
        if direction != 0:
            last_direction = direction
    assert responses == RESPONSES
    assert len(reversal_levels) == 2
    threshold = math.sqrt(reversal_levels[0] * reversal_levels[1])
    logs = [math.log10(value) for value in reversal_levels]
    mean = sum(logs) / len(logs)
    log10_sd = math.sqrt(
        sum((value - mean) ** 2 for value in logs) / (len(logs) - 1))
    assert trial['accepted_responses'] == 7
    assert trial.get('stopped') is None or trial.get('stopped') is True
    result = document['result']
    assert abs(result['threshold'] - threshold) <= 1e-9
    assert abs(result['log10_sd'] - log10_sd) <= 1e-9
    assert result['threshold_reason'] == 'estimated'
    assert result['threshold_unit'] == 'michelson_ratio'
    return {
        'threshold': threshold,
        'log10_sd': log10_sd,
        'config_fingerprint': snapshot.get('fingerprint'),
    }


def scenario_a(browser, root, origin, dest):
    folder = dest / 'A-config-experiment-history'
    folder.mkdir(parents=True, exist_ok=True)
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        device_scale_factor=1, accept_downloads=True)
    errors = []
    try:
        page = new_page(context, errors, 'scenario-a')
        page.goto(origin + '/')
        page.get_by_role('link', name='实验配置 · 单图检测').click()
        expect(page.locator('h1')).to_contain_text('实验配置 · 单图检测')
        fill_field(page, 'start_level', '0.5')
        fill_field(page, 'max_valid_trials', '8')
        fill_field(page, 'target_reversals', '2')
        fill_field(page, 'frequency_cpd', '3.5')
        fill_field(page, 'stimulus_ms', '400')
        fill_field(page, 'response_ms', '1200')
        expect(page.locator('#cfg-preset-custom')).to_have_attribute(
            'aria-pressed', 'true')
        page.screenshot(path=str(folder / 'config-custom.png'), full_page=True)
        page.locator('#config-apply').click()
        page.wait_for_function(
            "location.search === '?mode=single&session=a'")
        expect(page.locator('#config-summary-block')).to_be_visible()
        assert '3.5 cpd' in page.locator('main').inner_text()

        key = run_single_session(
            page, SPEC_A, PREFIX_A, RESPONSES, practice_once=True)
        assert ':cfg:' in key
        raw_before = page.evaluate('k => localStorage.getItem(k)', key)
        draft_before = page.evaluate(
            "() => localStorage.getItem('gabor-sight:config:draft:v1:single:a')")
        path_json = download(page, folder, SPEC_A, 'json')
        path_csv = download(page, folder, SPEC_A, 'csv')
        document = json.loads(path_json.read_text())
        replay = replay_single_custom(document)
        fingerprint = document['result']['config_fingerprint']
        assert key.endswith(':cfg:' + fingerprint)
        rows = list(csv.reader(io.StringIO(path_csv.read_text())))
        header = rows[0]
        assert 'config_fingerprint' in header
        assert 'config_snapshot_json' in header
        assert len(rows) == 8, len(rows)
        fp_col = header.index('config_fingerprint')
        for row in rows[1:]:
            assert row[fp_col] == fingerprint
            assert len(row) == len(header)
        page.screenshot(path=str(folder / 'result-custom.png'), full_page=True)

        page.goto(origin + '/?view=history')
        expect(page.locator('.history-card')).to_have_count(1)
        card = page.locator('.history-card').first
        assert card.get_attribute('data-protocol') == 'single_target_2ifc'
        detail = page.locator('#history-detail').inner_text()
        for needle in ('自定义配置', '3.5 cpd', '起始 0.5', '8 次有效',
                       '2 次反转', '0.353553'):
            assert needle in detail, (needle, detail[:500])
        assert page.locator('#history-exploratory-note').count() == 0
        page.screenshot(path=str(folder / 'history-custom.png'), full_page=True)
        archive_index = page.evaluate(
            "() => localStorage.getItem('gabor-sight:history:index:v1')")
        assert key in archive_index
        detail_raw_before = page.locator('#raw-record pre').inner_text()

        # Change the current config draft; the old history must stay intact.
        configure_single(page, origin, 'a', frequency='4.5', start='0.6',
                         max_valid='9', target='3')
        draft_after = page.evaluate(
            "() => localStorage.getItem('gabor-sight:config:draft:v1:single:a')")
        assert draft_after != draft_before and '4.5' in draft_after
        page.goto(origin + '/?view=history')
        expect(page.locator('.history-card')).to_have_count(1)
        detail_after = page.locator('#history-detail').inner_text()
        for needle in ('自定义配置', '3.5 cpd', '起始 0.5', '8 次有效',
                       '0.353553'):
            assert needle in detail_after
        assert page.locator('#raw-record pre').inner_text() == detail_raw_before
        assert page.evaluate('k => localStorage.getItem(k)', key) == raw_before
        assert page.evaluate(
            "() => localStorage.getItem('gabor-sight:history:index:v1')"
        ) == archive_index
        assert not errors, errors
    finally:
        context.close()
    return {'path': str(folder), 'threshold': replay['threshold']}


def import_fixture(page, root, relative, expect_summary=None,
                   expect_imported=None):
    fixtures = root / 'tests' / 'fixtures'
    choose_file(page, fixtures / relative)
    if expect_summary:
        expect(page.locator('#backup-summary')).to_contain_text(expect_summary)
    page.click('#backup-confirm')
    if expect_imported:
        expect(page.locator('#backup-result-summary')).to_contain_text(
            expect_imported)
    page.wait_for_timeout(80)


def scenario_b(browser, root, origin, dest):
    folder = dest / 'B-multi-session-trends'
    folder.mkdir(parents=True, exist_ok=True)
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        device_scale_factor=1, accept_downloads=True)
    errors = []
    try:
        page = new_page(context, errors, 'scenario-b')
        # Two comparable sessions: same custom config on slots a and b.
        configure_single(page, origin, 'a')
        key_a = run_single_session(page, SPEC_A, PREFIX_A, RESPONSES)
        configure_single(page, origin, 'b')
        key_b = run_single_session(page, SPEC_B, PREFIX_B, RESPONSES)
        # Third session with a different configuration and only one valid
        # answer stopped early: missing threshold, different config group.
        configure_single(page, origin, 'a', frequency='4.0', start='0.5',
                         max_valid='8', target='2')
        before = prefix_keys(page, PREFIX_A)
        calibrate(page, dpr=1)
        expect(page.locator('#trial-phase')).to_have_text('等待练习')
        practice(page, SPEC_A)
        start_keys = prefix_keys(page, PREFIX_A)
        activate(page, '#trial-start')
        key_missing = wait_new_active_key(page, PREFIX_A, start_keys)
        answer_attempt(page, SPEC_A, key_missing, True, 1)
        activate(page, '#trial-stop')
        wait_trial(page, key_missing, 'trial.stopped === true')
        exit_fullscreen_to_history(page)

        # Demo and exploratory protocols via legacy fixtures stay read-only.
        page.goto(origin + '/?mode=backup')
        import_fixture(page, root, 'science-020/clear.json',
                       expect_summary='可导入 1', expect_imported='已导入 1 条')
        choose_file(page, root / 'tests' / 'fixtures' / 'science-020' /
                    'spacing.json')
        expect(page.locator('#backup-summary')).to_contain_text('可导入 1')
        page.click('#backup-confirm')
        expect(page.locator('#backup-result-summary')).to_contain_text(
            '已导入 1 条')
        page.wait_for_timeout(100)

        page.goto(origin + '/?view=history')
        expect(page.locator('.history-card')).to_have_count(5)
        assert prefix_keys(page, PREFIX_A) == {key_a, key_missing}
        assert prefix_keys(page, PREFIX_B) == {key_b}
        points = page.locator('[data-role="trend-point"]').evaluate_all(
            """nodes => nodes.map(n => ({
                group: n.getAttribute('data-group'),
                session: n.getAttribute('data-session-id'),
                threshold: n.getAttribute('data-threshold'),
            }))""")
        assert len(points) == 2, points
        assert points[0]['group'] == points[1]['group']
        assert len({p['session'] for p in points}) == 2
        for point in points:
            assert float(point['threshold']) > 0
        paths = page.locator('[data-role="trend-path"]').evaluate_all(
            "nodes => nodes.map(n => n.getAttribute('data-group'))")
        assert points[0]['group'] in paths
        assert '未纳入趋势' in page.locator('#trend-excluded').inner_text()
        expect(page.locator('#history-summary-threshold')).to_have_text('2')

        # Demo card/selection has no scientific threshold; spacing is marked
        # exploratory, not a clinical estimate.
        cards = page.locator('.history-card')
        found_demo = False
        found_spacing = False
        for index in range(cards.count()):
            card = cards.nth(index)
            sid = card.get_attribute('data-session-id')
            card.locator('.history-detail-button').click()
            expect(page.locator('#history-detail')).to_have_attribute(
                'data-session-id', sid)
            detail = page.locator('#history-detail').inner_text()
            protocol = page.locator('#history-detail').get_attribute(
                'data-protocol')
            if protocol == 'clear_image_2ifc_linear_demo_v1':
                found_demo = True
                assert '演示协议' in detail
                assert '无有效阈值' in detail
                assert '0' not in page.locator(
                    '#history-detail').get_attribute('data-threshold')
            if protocol == 'triplet_flanker_spacing_2ifc':
                found_spacing = True
                assert '探索性估计' in detail
                assert '无有效阈值' in detail
        assert found_demo and found_spacing
        assert not errors, errors
    finally:
        context.close()
    return {'path': str(folder), 'keys': [key_a, key_b, key_missing]}


def scenario_c(browser, root, origin, dest):
    folder = dest / 'C-backup-restore'
    folder.mkdir(parents=True, exist_ok=True)

    # Context C1 creates live custom + incomplete records plus imported
    # default/legacy/full/demo records, then downloads a backup.
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        device_scale_factor=1, accept_downloads=True)
    errors = []
    backup_path = folder / 'downloaded-backup.json'
    try:
        page = new_page(context, errors, 'scenario-c1')
        configure_single(page, origin, 'a')
        key_custom = run_single_session(
            page, SPEC_A, PREFIX_A, [True], stop_after=1)
        assert ':cfg:' in key_custom
        # Incomplete live record in slot b: active attempt saved, page leaves.
        page.goto(origin + '/?mode=single&session=b')
        calibrate(page, dpr=1)
        practice(page, SPEC_B)
        start_keys = prefix_keys(page, PREFIX_B)
        activate(page, '#trial-start')
        key_incomplete = wait_new_active_key(page, PREFIX_B, start_keys)
        wait_trial(page, key_incomplete, 'trial.active != null')
        page.goto(origin + '/?mode=backup')
        expect(page.locator('h1')).to_have_text('本地备份与恢复')
        for fixture, summary, imported in [
            ('backup/current-backup.json', '可导入 2', '已导入 2 条'),
            ('backup/legacy-versions-backup.json', '可导入 5', '已导入 5 条'),
            ('science-020/clear.json', '可导入 1', '已导入 1 条'),
            ('science-020/spacing.json', '可导入 1', '已导入 1 条'),
        ]:
            choose_file(page, root / 'tests' / 'fixtures' / fixture)
            expect(page.locator('#backup-summary')).to_contain_text(summary)
            page.click('#backup-confirm')
            expect(page.locator('#backup-result-summary')).to_contain_text(
                imported)
            page.wait_for_timeout(80)
        # Ensure the history center archives live records before backup.
        page.goto(origin + '/?view=history')
        page.wait_for_selector('#history-summary')
        assert page.locator('.history-card').count() >= 11
        page.goto(origin + '/?mode=backup')
        backup_download(page, '#backup-download', backup_path)
        document = json.loads(backup_path.read_text())
        assert document['format'] == 'gabor-sight-backup'
        assert document['backup_version'] == 1
        records = document['records']
        record_ids = [record['record_id'] for record in records]
        assert len(record_ids) == len(set(record_ids)), 'duplicate record_id'
        keys = [record.get('storage_key', '') for record in records]
        assert any(':cfg:' in key for key in keys)
        assert any(key.startswith('gabor-sight:triplet_center_contrast_2ifc_full_v1') for key in keys)
        assert any('gabor-sight:single:training:v1:a' in key and ':cfg:' not in key for key in keys)
        assert any(record.get('protocol') == 'clear_image_2ifc_linear_demo_v1' for record in records)
        assert any(record.get('completed') is False and record.get('requires_recalibration') is True for record in records)
        assert any('303d302d' in key for key in keys), 'legacy 0.2 source record missing'
        assert not errors, errors
    finally:
        context.close()

    # Context C2: live default session exists; import backup in fresh context;
    # verify no overwrite, history read-only display, reexport and idempotence.
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        device_scale_factor=1, accept_downloads=True)
    errors = []
    try:
        page = new_page(context, errors, 'scenario-c2')
        page.goto(origin + '/?mode=single&session=a')
        live_key = run_single_session(
            page, SPEC_A, PREFIX_A, [True], stop_after=1)
        assert ':cfg:' not in live_key
        live_raw = page.evaluate('k => localStorage.getItem(k)', live_key)
        page.goto(origin + '/?mode=backup')
        before = storage_snapshot(page)
        choose_file(page, backup_path)
        expect(page.locator('#backup-summary')).to_be_visible()
        page.click('#backup-cancel')
        expect(page.locator('#backup-notice')).to_contain_text('已取消导入')
        assert storage_snapshot(page) == before

        choose_file(page, backup_path)
        expect(page.locator('#backup-summary')).to_be_visible()
        page.click('#backup-confirm')
        expect(page.locator('#backup-result-summary')).to_contain_text('已导入')
        after = storage_snapshot(page)
        assert after[live_key] == live_raw
        assert not any(
            key.startswith('gabor-sight:single:') and key != live_key
            for key in after), 'import touched live training slots'
        imported_keys = [key for key in after if key.startswith(
            'gabor-sight:backup-history:v1:')]
        assert len(imported_keys) >= 11, len(imported_keys)
        page.screenshot(path=str(folder / 'backup-imported.png'), full_page=True)

        # Re-export the custom-config record from the backup page.
        document = json.loads(backup_path.read_text())
        custom_record = next(record for record in document['records']
                             if ':cfg:' in record.get('storage_key', ''))
        reexport_path = backup_download(
            page, f"#imported-export-{custom_record['record_id']}",
            folder / 'reexport-custom.json')
        reexport = json.loads(reexport_path.read_text())
        assert reexport['protocol'] == 'single_target_2ifc'
        saved = reexport['checkpoint']
        snapshot = saved['trial']['config_snapshot']
        assert snapshot['stimulus']['frequency_cpd'] == 3.5
        assert snapshot['timing']['stimulus_ms'] == 400.0
        assert snapshot['staircase']['max_valid_trials'] == 8
        assert snapshot['preset'] == 'Custom'
        assert reexport['result']['threshold_unit'] == 'michelson_ratio'
        assert 'config_fingerprint' in reexport['result']

        page.goto(origin + '/?view=history')
        cards = page.locator('.history-card')
        assert cards.count() >= 12
        imported_cards = 0
        custom_detail = ''
        for index in range(cards.count()):
            card = cards.nth(index)
            sid = card.get_attribute('data-session-id')
            if sid.startswith('import:'):
                imported_cards += 1
                card.locator('.history-detail-button').click()
                expect(page.locator('#history-detail')).to_have_attribute(
                    'data-session-id', sid)
                detail = page.locator('#history-detail').inner_text()
                assert '导入只读' in detail
                if '自定义配置' in detail and '3.5 cpd' in detail:
                    custom_detail = detail
        assert imported_cards >= 11, imported_cards
        assert custom_detail, 'custom imported record not visible in history'
        assert '起始 0.5' in custom_detail
        assert '8 次有效' in custom_detail
        card_count = cards.count()
        page.screenshot(path=str(folder / 'history-imported.png'), full_page=True)

        # Duplicate import has no effect and cannot be confirmed.
        page.goto(origin + '/?mode=backup')
        choose_file(page, backup_path)
        expect(page.locator('#backup-summary')).to_contain_text('已存在')
        expect(page.locator('#backup-confirm')).to_be_disabled()
        page.click('#backup-cancel')
        assert storage_snapshot(page) == after
        page.goto(origin + '/?view=history')
        expect(page.locator('.history-card')).to_have_count(card_count)
        assert not errors, errors
    finally:
        context.close()

    # Context C3: tampered fields (config, threshold, unit, source, protocol)
    # are rejected/quarantined and quarantined originals never enter history.
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        device_scale_factor=1, accept_downloads=True)
    errors = []
    try:
        page = new_page(context, errors, 'scenario-c3')
        document = json.loads(backup_path.read_text())
        valid_record = copy.deepcopy(next(
            record for record in document['records']
            if record.get('protocol') == 'single_target_2ifc'
            and record.get('completed') is True
            and float(record.get('threshold') or 0) > 0))
        tamper_cases = []
        tampered = copy.deepcopy(valid_record)
        tampered['result']['threshold'] = 999.0
        tampered['threshold'] = 999.0
        tamper_cases.append(('threshold', tampered))
        tampered = copy.deepcopy(valid_record)
        tampered['checkpoint']['trial']['config_snapshot'] = {
            **(tampered['checkpoint']['trial'].get('config_snapshot') or {}),
            'stimulus': {
                **(tampered['checkpoint']['trial'].get('config_snapshot') or {}).get('stimulus', {}),
                'frequency_cpd': 9.5,
            },
        }
        if tampered['checkpoint']['trial'].get('config_snapshot') is None:
            # Prefer a custom record if the default record has no snapshot.
            custom = copy.deepcopy(custom_record)
            custom['checkpoint']['trial']['config_snapshot']['stimulus']['frequency_cpd'] = 9.5
            tampered = custom
        tamper_cases.append(('config', tampered))
        tampered = copy.deepcopy(valid_record)
        tampered['threshold_unit'] = 'not_a_unit'
        tampered['result']['threshold_unit'] = 'not_a_unit'
        tamper_cases.append(('unit', tampered))
        tampered = copy.deepcopy(valid_record)
        tampered['source'] = {'science_summary': 'tampered'}
        tamper_cases.append(('source', tampered))
        tampered = copy.deepcopy(valid_record)
        tampered['protocol'] = 'unknown_protocol_v9'
        tamper_cases.append(('protocol', tampered))

        for label, record in tamper_cases:
            single_doc = copy.deepcopy(document)
            single_doc['records'] = [record]
            single_doc['quarantine'] = []
            path = folder / f'tampered-{label}.json'
            path.write_text(json.dumps(single_doc, ensure_ascii=False))
            page.goto(origin + '/?mode=backup')
            choose_file(page, path)
            page.wait_for_timeout(120)
            text = page.locator('body').inner_text()
            assert '可导入 1' not in text
            confirm = page.locator('#backup-confirm')
            assert confirm.count() == 0 or confirm.is_disabled(), label
            assert any(word in text for word in (
                '损坏', '不支持', '拒绝', '不一致', '错误')), (label, text[:400])

        # One valid + one tampered record: valid imports, tampered retained
        # only as opaque raw and excluded from history.
        mixed = copy.deepcopy(document)
        tampered = copy.deepcopy(valid_record)
        tampered['result']['threshold'] = 999.0
        tampered['threshold'] = 999.0
        mixed['records'] = [copy.deepcopy(valid_record), tampered]
        mixed['quarantine'] = []
        mixed_path = folder / 'mixed-valid-tampered.json'
        mixed_path.write_text(json.dumps(mixed, ensure_ascii=False))
        page.goto(origin + '/?mode=backup')
        choose_file(page, mixed_path)
        expect(page.locator('#backup-summary')).to_contain_text('可导入 1')
        page.click('#backup-confirm')
        expect(page.locator('#backup-result-summary')).to_contain_text('已导入 1')
        snapshot_after = storage_snapshot(page)
        opaque = [key for key in snapshot_after
                  if key.startswith('gabor-sight:backup-opaque:v1:')]
        assert opaque, 'tampered original not quarantined'
        page.goto(origin + '/?view=history')
        assert page.locator('.history-card').count() == 1
        detail = page.locator('#history-detail').inner_text()
        assert '999' not in detail
        assert '无有效阈值' not in detail or valid_record['completed'] is False
        assert not errors, errors
    finally:
        context.close()

    # Context C4: injected quota failure during import rolls back partial
    # writes and leaves a live marker intact.
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        device_scale_factor=1, accept_downloads=True)
    errors = []
    try:
        page = new_page(context, errors, 'scenario-c4')
        page.goto(origin + '/?mode=backup')
        page.evaluate(
            "() => localStorage.setItem('gabor-sight:test:live', 'keep')")
        before = storage_snapshot(page)
        page.evaluate("""() => {
            const original = Storage.prototype.setItem;
            window.__restoreStorage = () => { Storage.prototype.setItem = original; };
            let count = 0;
            Storage.prototype.setItem = function(key, value) {
                if (key.startsWith('gabor-sight:backup-history:v1:')) {
                    count += 1;
                    if (count === 2) {
                        throw new DOMException('quota', 'QuotaExceededError');
                    }
                }
                return original.call(this, key, value);
            };
        }""")
        choose_file(page, root / 'tests' / 'fixtures' / 'backup' /
                    'current-backup.json')
        expect(page.locator('#backup-summary')).to_contain_text('可导入 2')
        page.click('#backup-confirm')
        page.wait_for_timeout(200)
        text = page.locator('body').inner_text()
        assert any(word in text for word in ('失败', '回滚', '存储')), text[:500]
        after = storage_snapshot(page)
        assert after == before, after
        assert not any(key.startswith('gabor-sight:backup-history:v1:')
                       for key in after)
        page.evaluate('() => window.__restoreStorage()')
        assert not errors, errors
    finally:
        context.close()
    return {'path': str(folder), 'backup': str(backup_path)}


def scenario_d(browser, root, origin, dest):
    folder = dest / 'D-cross-tab-recovery'
    folder.mkdir(parents=True, exist_ok=True)
    # Two slots interleaved in separate pages -> independent keys and archive
    # index keeps both entries without lost updates.
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        device_scale_factor=1, accept_downloads=True)
    errors = []
    try:
        p1 = new_page(context, errors, 'd-slot-a')
        p2 = new_page(context, errors, 'd-slot-b')
        p1.goto(origin + '/?mode=single&session=a')
        p2.goto(origin + '/?mode=single&session=b')
        for page, spec, prefix, correct in (
            (p1, SPEC_A, PREFIX_A, True), (p2, SPEC_B, PREFIX_B, False)
        ):
            page.bring_to_front()
            calibrate(page, dpr=1)
            practice(page, spec)
            before = prefix_keys(page, prefix)
            activate(page, '#trial-start')
            key = wait_new_active_key(page, prefix, before)
            if page is p1:
                key_a = key
            else:
                key_b = key
            answer_attempt(page, spec, key, correct, 1)
            activate(page, '#trial-stop')
            wait_trial(page, key, 'trial.stopped === true')
            expect(page.locator('#trial-history')).to_be_visible(timeout=5000)
            exit_fullscreen_to_history(page)
        assert key_a != key_b
        index = json.loads(p1.evaluate(
            "() => localStorage.getItem('gabor-sight:history:index:v1')"))
        sources = {entry['source_key'] for entry in index['entries']}
        assert key_a in sources and key_b in sources, sources
        p1.goto(origin + '/?view=history')
        expect(p1.locator('.history-card')).to_have_count(2)
        p1.screenshot(path=str(folder / 'two-slots-history.png'),
                      full_page=True)
        assert not errors, errors
    finally:
        context.close()

    # Same slot two tabs: stale tab is blocked and can reload.
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        device_scale_factor=1, accept_downloads=True)
    errors = []
    try:
        p1 = new_page(context, errors, 'd-same-1')
        p2 = new_page(context, errors, 'd-same-2')
        p1.goto(origin + '/?mode=single&session=a')
        p2.goto(origin + '/?mode=single&session=a')
        before = prefix_keys(p1, PREFIX_A)
        calibrate(p1, dpr=1)
        practice(p1, SPEC_A)
        activate(p1, '#trial-start')
        key = wait_new_active_key(p1, PREFIX_A, before)
        answer_attempt(p1, SPEC_A, key, True, 1)
        p1.keyboard.press('Escape')
        p1.wait_for_function('!document.fullscreenElement')
        expect(p1.locator('#enter')).to_be_visible()
        p2.bring_to_front()
        expect(p2.locator('#trial-reload')).to_be_visible(timeout=5000)
        expect(p2.locator('#trial-storage-status')).to_contain_text('冲突')
        with p2.expect_navigation():
            p2.locator('#trial-reload').click()
        saved = json.loads(p2.evaluate('k => localStorage.getItem(k)', key))
        assert len(saved['trial']['attempts']) == 1
        assert saved['trial']['accepted_responses'] == 1
        assert not errors, errors
    finally:
        context.close()

    # Storage failure during a save keeps retry flow and writes once after.
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        device_scale_factor=1, accept_downloads=True)
    errors = []
    try:
        page = new_page(context, errors, 'd-save-failure')
        page.goto(origin + '/?mode=single&session=a')
        calibrate(page, dpr=1)
        practice(page, SPEC_A)
        before = prefix_keys(page, PREFIX_A)
        activate(page, '#trial-start')
        key = wait_new_active_key(page, PREFIX_A, before)
        page.evaluate("""() => {
            const original = Storage.prototype.setItem;
            window.__restoreStorage = () => { Storage.prototype.setItem = original; };
            Storage.prototype.setItem = function(k, v) {
                if (k === window.__failKey) {
                    throw new DOMException('quota', 'QuotaExceededError');
                }
                return original.call(this, k, v);
            };
        }""")
        page.evaluate('k => { window.__failKey = k; }', key)
        wait_presentation(page, SPEC_A['kind'])
        prompt_ready(page, SPEC_A['kind'])
        raw = json.loads(page.evaluate('k => localStorage.getItem(k)', key))
        plan = raw['trial']['plan']
        page.keyboard.press(answer_key_for(SPEC_A['kind'], plan, True))
        expect(page.locator('#trial-save')).to_be_visible(timeout=5000)
        expect(page.locator('#trial-storage-status')).to_contain_text('未能保存')
        raw_failed = page.evaluate('k => localStorage.getItem(k)', key)
        assert json.loads(raw_failed)['trial']['attempts'] == []
        page.evaluate('() => window.__restoreStorage()')
        activate(page, '#trial-save')
        wait_trial(page, key, 'trial.accepted_responses === 1 && trial.attempts.length === 1')
        expect(page.locator('#trial-save')).to_have_count(0)
        saved = json.loads(page.evaluate('k => localStorage.getItem(k)', key))
        assert saved['trial']['accepted_responses'] == 1
        assert len(saved['trial']['attempts']) == 1
        assert not errors, errors
    finally:
        context.close()
    return {'path': str(folder)}


def scenario_e(browser, root, origin, dest):
    folder = dest / 'E-legacy-compatibility'
    folder.mkdir(parents=True, exist_ok=True)
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        device_scale_factor=1, accept_downloads=True)
    errors = []
    try:
        page = new_page(context, errors, 'scenario-e')
        page.goto(origin + '/?mode=backup')
        legacy_cases = [
            ('single.json', 'single_target_2ifc'),
            ('clear.json', 'clear_image_2ifc_linear_demo_v1'),
            ('contrast.json', 'triplet_center_contrast_2ifc'),
            ('spacing.json', 'triplet_flanker_spacing_2ifc'),
            ('control.json', 'triplet_unflanked_control_2ifc'),
        ]
        for filename, protocol in legacy_cases:
            choose_file(page, root / 'tests' / 'fixtures' / 'science-020' /
                        filename)
            expect(page.locator('#backup-preview')).to_contain_text(
                '旧版单次训练导出')
            expect(page.locator('#backup-preview')).to_contain_text(protocol)
            page.click('#backup-confirm')
            expect(page.locator('#backup-result-summary')).to_contain_text(
                '已导入 1 条')
            page.wait_for_timeout(60)
        snapshot = storage_snapshot(page)
        legacy_keys = [key for key in snapshot if key.startswith(
            'gabor-sight:backup-history:v1:')]
        assert len(legacy_keys) == 5
        assert not any(key.startswith(('gabor-sight:single:',
                                       'gabor-sight:triplet_',
                                       'gabor-sight:clear:'))
                       for key in snapshot)
        page.goto(origin + '/?view=history')
        expect(page.locator('.history-card')).to_have_count(5)
        cards = page.locator('.history-card')
        protocols = set()
        for index in range(cards.count()):
            card = cards.nth(index)
            sid = card.get_attribute('data-session-id')
            card.locator('.history-detail-button').click()
            expect(page.locator('#history-detail')).to_have_attribute(
                'data-session-id', sid)
            detail = page.locator('#history-detail').inner_text()
            protocol = page.locator('#history-detail').get_attribute(
                'data-protocol')
            protocols.add(protocol)
            assert '导入只读记录' in detail
            assert '旧版只读' in detail
            assert '无有效阈值' in detail
            # Old records do not invent absolute experiment time.
            assert '导入于' in detail
        assert protocols == {protocol for _, protocol in legacy_cases}
        # Original imported bytes stay unchanged across page reloads.
        before = storage_snapshot(page)
        page.reload()
        assert storage_snapshot(page) == before
        assert not errors, errors
    finally:
        context.close()
    return {'path': str(folder)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--stamp', type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    args.destination.mkdir(parents=True, exist_ok=True)
    results = {}
    with serve(root) as origin, headless_browser() as browser:
        for name, function in (
            ('A', scenario_a),
            ('B', scenario_b),
            ('C', scenario_c),
            ('D', scenario_d),
            ('E', scenario_e),
        ):
            print(f'integration scenario {name}: starting', flush=True)
            results[name] = function(browser, root, origin, args.destination)
            print(f'integration scenario {name}: ok', flush=True)
    (args.destination / 'summary.json').write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + '\n')
    print('integration acceptance: ok', flush=True)


if __name__ == '__main__':
    main()
