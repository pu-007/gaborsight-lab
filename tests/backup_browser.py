"""Headless browser regression for local backup preview and import.

Runs only with a Linux Chromium through browser.py (WSL or CI). All fixtures
are synthetic JSON files under tests/fixtures; the test verifies read-only
preview, cancellation, idempotent import, rollback on write failure, migration
to a fresh browser context and independent replay of re-exported JSON.
"""
import argparse
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from browser import headless_browser
from playwright.sync_api import expect

from backup_reference import (
    verify_backup_structure,
    verify_center_reexport,
    verify_legacy_reexport,
    verify_single_reexport,
)


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def shot(page, dest, name):
    page.screenshot(path=dest / name, full_page=True)


def storage_snapshot(page):
    return page.evaluate(
        '() => Object.fromEntries(Object.entries(localStorage).sort())'
    )


def backup_keys(page):
    return sorted(
        key for key in storage_snapshot(page)
        if key.startswith(('gabor-sight:backup-history:', 'gabor-sight:backup-opaque:'))
    )


def choose_file(page, path):
    with page.expect_file_chooser() as chooser:
        page.click('#backup-choose')
    chooser.value.set_files(str(path))


def download(page, selector, target):
    with page.expect_download() as result:
        page.click(selector)
    result.value.save_as(str(target))
    return target


def run_suite(browser, origin, root, dest, stamp):
    dest.mkdir(parents=True, exist_ok=True)
    fixtures = root / 'tests' / 'fixtures' / 'backup'
    legacy_dir = root / 'tests' / 'fixtures' / 'science-020'

    context = browser.new_context(
        viewport={'width': 1440, 'height': 900}, accept_downloads=True
    )
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    try:
        page.goto(origin + '/?mode=backup')
        expect(page.locator('h1')).to_have_text('本地备份与恢复')
        expect(page.locator('#backup-imported-empty')).to_be_visible()
        page.evaluate(
            "() => localStorage.setItem('gabor-sight:test:live', 'keep')"
        )
        initial = storage_snapshot(page)
        assert initial == {'gabor-sight:test:live': 'keep'}, initial
        shot(page, dest, '00-entry.png')

        # Whole-file failures do not change storage.
        for filename, expected in [
            ('malformed.json', 'corrupt_json'),
            ('future-backup.json', 'unsupported_backup_version'),
            ('runtime-state.json', 'unsupported_runtime_state'),
            ('limit-records.json', 'limit_records'),
            ('future-export.json', 'unsupported_export_version'),
        ]:
            choose_file(page, fixtures / filename)
            expect(page.locator('#backup-error')).to_contain_text(expected)
            assert storage_snapshot(page) == initial, filename
        shot(page, dest, '01-file-error.png')

        # Partial corruption previews importable and rejected ranges; cancel
        # leaves every key untouched.
        choose_file(page, fixtures / 'partial-corrupt.json')
        expect(page.locator('#backup-summary')).to_contain_text(
            '可导入 1'
        )
        expect(page.locator('#backup-summary')).to_contain_text('损坏 2')
        expect(page.locator('.backup-corrupt')).to_have_count(2)
        expect(page.locator('#backup-preview')).to_contain_text(
            'result field disagrees with checkpoint: threshold'
        )
        assert storage_snapshot(page) == initial
        shot(page, dest, '02-preview-partial.png')
        page.click('#backup-cancel')
        expect(page.locator('#backup-notice')).to_contain_text('已取消导入')
        assert storage_snapshot(page) == initial
        expect(page.locator('#backup-preview')).to_have_count(0)

        # Current backup: two valid records, preview only, then confirm.
        choose_file(page, fixtures / 'current-backup.json')
        expect(page.locator('#backup-summary')).to_contain_text('可导入 2')
        expect(page.locator('#backup-preview')).to_contain_text(
            'single_target_2ifc'
        )
        expect(page.locator('#backup-preview')).to_contain_text(
            'triplet_center_contrast_2ifc_full_v1'
        )
        assert storage_snapshot(page) == initial
        shot(page, dest, '03-preview-current.png')
        page.click('#backup-confirm')
        expect(page.locator('#backup-result-summary')).to_contain_text(
            '已导入 2 条'
        )
        expect(page.locator('#backup-result-summary')).to_contain_text(
            '失败 0 条'
        )
        expect(page.locator('#backup-imported li')).to_have_count(2)
        keys = backup_keys(page)
        assert len(keys) == 2 and all(
            key.startswith('gabor-sight:backup-history:v1:') for key in keys
        ), keys
        after_current = storage_snapshot(page)
        assert after_current['gabor-sight:test:live'] == 'keep'
        shot(page, dest, '04-result.png')

        # Re-export both imported records and verify them independently.
        current_doc = json.loads((fixtures / 'current-backup.json').read_text())
        single_record = current_doc['records'][0]
        triplet_record = current_doc['records'][1]
        single_button = f"#imported-export-{single_record['record_id']}"
        triplet_button = f"#imported-export-{triplet_record['record_id']}"
        single_path = download(page, single_button, dest / 'reexport-single.json')
        triplet_path = download(
            page, triplet_button, dest / 'reexport-triplet.json'
        )
        verify_single_reexport(single_path, single_record)
        verify_center_reexport(
            triplet_path, stamp, triplet_record['storage_key'],
            triplet_record.get('source'),
        )

        # Duplicate import is a no-op and cannot be confirmed again.
        choose_file(page, fixtures / 'duplicate-records.json')
        expect(page.locator('#backup-summary')).to_contain_text('已存在 1')
        expect(page.locator('#backup-summary')).to_contain_text('重复 1')
        expect(page.locator('#backup-confirm')).to_be_disabled()
        page.click('#backup-cancel')
        choose_file(page, fixtures / 'current-backup.json')
        expect(page.locator('#backup-summary')).to_contain_text('已存在 2')
        expect(page.locator('#backup-confirm')).to_be_disabled()
        page.click('#backup-cancel')
        assert storage_snapshot(page) == after_current

        # Legacy Science 0.2.0 export fixtures (no export_version/protocol).
        legacy_cases = [
            ('single.json', 'single_target_2ifc'),
            ('clear.json', 'clear_image_2ifc_linear_demo_v1'),
            ('contrast.json', 'triplet_center_contrast_2ifc'),
            ('spacing.json', 'triplet_flanker_spacing_2ifc'),
            ('control.json', 'triplet_unflanked_control_2ifc'),
        ]
        for filename, expected_protocol in legacy_cases:
            keys_before = set(backup_keys(page))
            choose_file(page, legacy_dir / filename)
            expect(page.locator('#backup-summary')).to_contain_text('可导入 1')
            expect(page.locator('#backup-preview')).to_contain_text(
                '旧版单次训练导出'
            )
            expect(page.locator('#backup-preview')).to_contain_text(
                expected_protocol
            )
            page.click('#backup-confirm')
            expect(page.locator('#backup-result-summary')).to_contain_text(
                '已导入 1 条'
            )
            new_keys = sorted(set(backup_keys(page)) - keys_before)
            assert len(new_keys) == 1, (filename, new_keys)
            if filename == 'single.json':
                legacy_record_id = new_keys[0][
                    len('gabor-sight:backup-history:v1:'):
                ]
                legacy_path = download(
                    page,
                    f'#imported-export-{legacy_record_id}',
                    dest / 'reexport-legacy.json',
                )
                verify_legacy_reexport(
                    legacy_path, legacy_dir / 'single.json', expected_protocol
                )

        # Open checkpoint: imported read-only with explicit recalibration note.
        choose_file(page, fixtures / 'incomplete-checkpoint.json')
        expect(page.locator('#backup-summary')).to_contain_text('可导入 1')
        expect(page.locator('#backup-preview')).to_contain_text(
            '续跑必须在当前构建重新校准'
        )
        page.click('#backup-confirm')
        expect(page.locator('#backup-imported')).to_contain_text(
            '未完成 · 需重新校准，只读历史'
        )
        expect(page.locator('#backup-imported')).to_contain_text(
            '当前应用不提供无校准续跑'
        )
        assert not any(
            key.startswith('gabor-sight:single:') for key in storage_snapshot(page)
        ), storage_snapshot(page)
        shot(page, dest, '05-incomplete.png')

        # All legacy single-target builds 0.1 source..0.5 registry import.
        choose_file(page, fixtures / 'legacy-versions-backup.json')
        expect(page.locator('#backup-summary')).to_contain_text('可导入 5')
        page.click('#backup-confirm')
        expect(page.locator('#backup-result-summary')).to_contain_text(
            '已导入 5 条'
        )
        expect(page.locator('#backup-imported li')).to_have_count(13)
        shot(page, dest, '06-all-imported.png')

        # Download a multi-record backup of everything currently stored.
        backup_path = download(
            page, '#backup-download', dest / 'downloaded-backup.json'
        )
        downloaded = json.loads(backup_path.read_text())
        verify_backup_structure(downloaded, expected_records=13)
        assert not any(
            key.startswith('gabor-sight:backup-opaque:')
            for key in storage_snapshot(page)
        )
        assert not errors, errors
    finally:
        context.close()

    # Migration: import the downloaded backup in a brand new browser context.
    migration = browser.new_context(
        viewport={'width': 390, 'height': 844}, accept_downloads=True
    )
    page = migration.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    try:
        page.goto(origin + '/?mode=backup')
        expect(page.locator('#backup-imported-empty')).to_be_visible()
        choose_file(page, dest / 'downloaded-backup.json')
        expect(page.locator('#backup-summary')).to_contain_text('可导入 13')
        shot(page, dest, '07-migration-preview.png')
        page.click('#backup-confirm')
        expect(page.locator('#backup-result-summary')).to_contain_text(
            '已导入 13 条'
        )
        expect(page.locator('#backup-imported li')).to_have_count(13)
        assert len(backup_keys(page)) == 13
        shot(page, dest, '08-migration-result.png')
        assert not errors, errors
    finally:
        migration.close()

    # Failed write midway must roll back all writes and keep existing keys.
    failure = browser.new_context(
        viewport={'width': 1440, 'height': 900}, accept_downloads=True
    )
    page = failure.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    try:
        page.goto(origin + '/?mode=backup')
        page.evaluate(
            "() => localStorage.setItem('gabor-sight:test:existing', 'keep')"
        )
        page.evaluate(
            """() => {
              window.__originalSetItem = Storage.prototype.setItem;
              let written = 0;
              Storage.prototype.setItem = function (key, value) {
                if (key.startsWith('gabor-sight:backup-')) {
                  written += 1;
                  if (written === 2) throw new Error('quota');
                }
                return window.__originalSetItem.call(this, key, value);
              };
            }"""
        )
        baseline = storage_snapshot(page)
        choose_file(page, fixtures / 'current-backup.json')
        expect(page.locator('#backup-summary')).to_contain_text('可导入 2')
        page.click('#backup-confirm')
        expect(page.locator('#backup-result-error')).to_contain_text('回滚')
        assert storage_snapshot(page) == baseline, storage_snapshot(page)
        expect(page.locator('#backup-imported li')).to_have_count(0)
        shot(page, dest, '09-failure.png')
        page.evaluate('() => { Storage.prototype.setItem = window.__originalSetItem; }')
        choose_file(page, fixtures / 'current-backup.json')
        expect(page.locator('#backup-summary')).to_contain_text('可导入 2')
        page.click('#backup-confirm')
        expect(page.locator('#backup-result-summary')).to_contain_text(
            '已导入 2 条'
        )
        assert storage_snapshot(page)['gabor-sight:test:existing'] == 'keep'
        assert len(backup_keys(page)) == 2
        assert not errors, errors
    finally:
        failure.close()

    # Same content-derived record id already present locally but with different
    # checkpoint bytes: preview must flag a conflict, import must not overwrite
    # the existing key, and the unrelated valid record may still be imported.
    conflict = browser.new_context(
        viewport={'width': 1440, 'height': 900}, accept_downloads=True
    )
    page = conflict.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    try:
        page.goto(origin + '/?mode=backup')
        document = json.loads((fixtures / 'current-backup.json').read_text())
        record_id = document['records'][0]['record_id']
        existing_key = 'gabor-sight:backup-history:v1:' + record_id
        existing_raw = json.dumps({
            'import_version': 1,
            'record_id': record_id,
            'imported_at': '2026-12-28T00:00:00Z',
            'local_note': 'different bytes under the same content id',
            'checkpoint': {'different': True},
        }, ensure_ascii=False, separators=(',', ':'))
        page.evaluate(
            '([key, value]) => localStorage.setItem(key, value)',
            [existing_key, existing_raw]
        )
        baseline = storage_snapshot(page)
        before_keys = backup_keys(page)
        choose_file(page, fixtures / 'current-backup.json')
        expect(page.locator('#backup-summary')).to_contain_text('可导入 1')
        expect(page.locator('#backup-summary')).to_contain_text('冲突 1')
        expect(page.locator('#backup-preview')).to_contain_text(
            '相同标识的本地记录内容不同，默认不覆盖'
        )
        page.click('#backup-confirm')
        expect(page.locator('#backup-result-summary')).to_contain_text(
            '已导入 1 条'
        )
        expect(page.locator('#backup-result-summary')).to_contain_text(
            '跳过 1 条'
        )
        after = storage_snapshot(page)
        assert after[existing_key] == existing_raw
        new_keys = sorted(set(backup_keys(page)) - set(before_keys))
        assert len(new_keys) == 1 and new_keys[0].startswith(
            'gabor-sight:backup-history:v1:'
        ), new_keys
        expect(page.locator('#backup-result-summary')).to_contain_text(
            '写入 1 个键'
        )
        assert baseline[existing_key] == existing_raw
        page.click('#backup-dismiss')
        choose_file(page, fixtures / 'current-backup.json')
        expect(page.locator('#backup-summary')).to_contain_text('已存在 1')
        expect(page.locator('#backup-summary')).to_contain_text('冲突 1')
        expect(page.locator('#backup-confirm')).to_be_disabled()
        page.click('#backup-cancel')
        assert storage_snapshot(page) == after
        shot(page, dest, '10-same-id-conflict.png')
        assert not errors, errors
    finally:
        conflict.close()

    # Failure while writing an opaque quarantined original must roll back the
    # earlier valid import too, then succeed on retry.
    quarantine = browser.new_context(
        viewport={'width': 1440, 'height': 900}, accept_downloads=True
    )
    page = quarantine.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    try:
        page.goto(origin + '/?mode=backup')
        page.evaluate(
            "() => localStorage.setItem('gabor-sight:test:existing', 'keep')"
        )
        page.evaluate(
            """() => {
              window.__originalSetItem = Storage.prototype.setItem;
              let written = 0;
              Storage.prototype.setItem = function (key, value) {
                if (key.startsWith('gabor-sight:backup-')) {
                  written += 1;
                  if (written === 2) throw new Error('quota');
                }
                return window.__originalSetItem.call(this, key, value);
              };
            }"""
        )
        baseline = storage_snapshot(page)
        choose_file(page, fixtures / 'partial-corrupt.json')
        expect(page.locator('#backup-summary')).to_contain_text('可导入 1')
        expect(page.locator('#backup-summary')).to_contain_text('损坏 2')
        page.click('#backup-confirm')
        expect(page.locator('#backup-result-error')).to_contain_text('回滚')
        assert storage_snapshot(page) == baseline, storage_snapshot(page)
        assert backup_keys(page) == [], backup_keys(page)
        page.evaluate(
            '() => { Storage.prototype.setItem = window.__originalSetItem; }'
        )
        choose_file(page, fixtures / 'partial-corrupt.json')
        page.click('#backup-confirm')
        expect(page.locator('#backup-result-summary')).to_contain_text(
            '已导入 1 条'
        )
        expect(page.locator('#backup-result-summary')).to_contain_text(
            '保留未验证原件 2 条'
        )
        assert len(backup_keys(page)) == 3
        assert storage_snapshot(page)['gabor-sight:test:existing'] == 'keep'
        shot(page, dest, '11-quarantine-rollback.png')
        assert not errors, errors
    finally:
        quarantine.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--stamp', type=Path)
    args = parser.parse_args()
    stamp = json.loads(args.stamp.read_text()) if args.stamp else None
    args.destination.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(
        ('127.0.0.1', 0), partial(Handler, directory=str(args.root))
    )
    threading.Thread(target=server.serve_forever, daemon=True).start()
    origin = f'http://127.0.0.1:{server.server_port}'
    try:
        with headless_browser() as browser:
            run_suite(browser, origin, args.root, args.destination, stamp)
            print('backup browser suite: ok', flush=True)
    finally:
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    main()
