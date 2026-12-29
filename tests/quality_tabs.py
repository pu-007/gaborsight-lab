"""Cross-tab concurrency behaviour in one isolated browser context.

The storage contract uses Web Locks (when available) with an optimistic
raw-record comparison fallback, plus cross-tab `storage` events. A stale tab
must stop writing, keep the newer record intact, show a visible conflict and
offer an explicit reload entry. `--expect-fixed` is the regression gate for
these invariants; the default run exercises the same fixed contract.
"""
import argparse
import json
import tempfile
from pathlib import Path

from playwright.sync_api import expect

from browser import headless_browser
from quality_harness import (
    activate,
    all_records,
    answer_key_for,
    calibrate,
    download,
    modes,
    practice,
    prompt_ready,
    serve,
    stored,
    wait_presentation,
)
from quality_reference import verify_download

SPECS = modes()
SPEC_A = SPECS['single-a']
SPEC_B = SPECS['single-b']
PREFIX_A = SPEC_A['prefix']
PREFIX_B = SPEC_B['prefix']
CONFLICT_WORDS = ('冲突', '另一个标签页', '已更新', '覆盖', '重新加载')


class Tab:
    def __init__(self, context, origin, name, errors):
        self.page = context.new_page()
        self.name = name
        self.origin = origin
        self.errors = errors
        self.page.on('pageerror', lambda exc: errors.append(
            f'{name} pageerror: {exc}'))
        self.page.on('console', lambda msg: errors.append(
            f'{name} console: {msg.text}') if msg.type == 'error' else None)

    def goto(self, spec):
        self.page.bring_to_front()
        self.page.goto(self.origin + spec['url'])
        self.page.evaluate("""() => {
            window.__storageEvents = [];
            window.addEventListener('storage', e => {
                window.__storageEvents.push([e.key, e.newValue ? e.newValue.length : null]);
            });
        }""")
        expect(self.page.locator('#session-phase-status')).to_have_text('等待校准')

    def fullscreen(self):
        return self.page.evaluate('!!document.fullscreenElement')

    def leave(self):
        if self.fullscreen():
            self.page.keyboard.press('Escape')
            self.page.wait_for_function('!document.fullscreenElement')
        expect(self.page.locator('#enter')).to_be_visible()

    def ensure_ready(self, spec):
        self.page.bring_to_front()
        if not self.fullscreen():
            calibrate(self.page, dpr=1)
        if self.page.locator('#trial-practice').count() and \
                self.page.locator('#trial-practice').is_visible():
            practice(self.page, spec)

    def attempt(self, spec, correct):
        self.ensure_ready(spec)
        activate(self.page, '#trial-start')
        self.page.wait_for_function(
            """prefix => {
                for (const key of Object.keys(localStorage)) {
                    if (!key.startsWith(prefix)) continue;
                    const saved = JSON.parse(localStorage.getItem(key));
                    return !!(saved.trial && saved.trial.active);
                }
                return false;
            }""", arg=spec['prefix'])
        _, record = stored(self.page, spec['prefix'])
        plan = record['trial']['plan']
        wait_presentation(self.page, spec['kind'])
        prompt_ready(self.page, spec['kind'])
        key = answer_key_for(spec['kind'], plan, correct)
        self.page.keyboard.press(key)
        chosen = 'First' if key in ('1', 'ArrowLeft') else 'Second'
        expect(self.page.locator('#trial-status')).to_contain_text(
            '第 ', timeout=4500)
        # The status label is painted after session_trial_update saved the
        # adopted state via the async commit command; give the browser a task.
        self.page.wait_for_timeout(80)
        _, after = stored(self.page, spec['prefix'])
        return {
            'key': key, 'chosen': chosen, 'target': plan['target'],
            'record': after,
            'trial': after['trial'],
        }

    def stop(self, spec):
        self.page.bring_to_front()
        activate(self.page, '#trial-stop')
        self.page.wait_for_function(
            """prefix => {
                for (const key of Object.keys(localStorage)) {
                    if (!key.startsWith(prefix)) continue;
                    return JSON.parse(localStorage.getItem(key)).trial.stopped === true;
                }
                return false;
            }""", arg=spec['prefix'])
        self.page.wait_for_timeout(80)
        return stored(self.page, spec['prefix'])[1]

    def history_count(self):
        return self.page.locator('#session-history ol > li').count()

    def conflict_visible(self):
        reload = self.page.locator('#trial-reload')
        if reload.count() != 1 or not reload.is_visible():
            return False
        text = self.page.locator('#trial-storage-status').inner_text()
        return all(word in text for word in ('冲突', '重新加载'))

    def wait_conflict(self):
        self.page.bring_to_front()
        expect(self.page.locator('#trial-reload')).to_be_visible(timeout=5000)
        expect(self.page.locator('#trial-storage-status')).to_contain_text(
            '冲突')
        return self.page.locator('#trial-storage-status').inner_text()

    def reload(self):
        self.page.bring_to_front()
        with self.page.expect_navigation():
            self.page.locator('#trial-reload').click()
        expect(self.page.locator('#trial-reload')).to_have_count(0)
        expect(self.page.locator('#session-phase-status')).to_be_visible()


def reset_storage(context, origin):
    page = context.new_page()
    page.goto(origin + '/')
    page.evaluate('() => localStorage.clear()')
    page.close()


def outcome_text(record):
    attempts = record['trial']['attempts']
    if not attempts:
        return None
    return attempts[-1]['outcome']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--stamp', type=Path, required=True)
    parser.add_argument('--expect-fixed', action='store_true')
    args = parser.parse_args()
    stamp = json.loads(args.stamp.read_text())
    args.destination.mkdir(parents=True, exist_ok=True)
    report = {'expect_fixed': args.expect_fixed, 'scenarios': {}}
    with serve(args.root) as origin, headless_browser() as browser:
        with tempfile.TemporaryDirectory(prefix='tabs-',
                                        dir=args.destination) as temp:
            context = browser.new_context(
                viewport={'width': 1440, 'height': 900},
                device_scale_factor=1, accept_downloads=True)
            errors = []
            try:
                # 1. Different slots are independent and both remain writable.
                t1 = Tab(context, origin, 'slot-a', errors)
                t2 = Tab(context, origin, 'slot-b', errors)
                t1.goto(SPEC_A)
                t2.goto(SPEC_B)
                a = t1.attempt(SPEC_A, True)
                b = t2.attempt(SPEC_B, False)
                records = all_records(t2.page)
                keys = [key for key in records if key.startswith(
                    'gabor-sight:single:training:v1:')]
                assert len(keys) == 2, keys
                assert stored(t2.page, PREFIX_A)[1]['trial']['frequency_cpd'] == 2
                assert stored(t2.page, PREFIX_B)[1]['trial']['frequency_cpd'] == 4
                assert len(stored(t2.page, PREFIX_A)[1]['trial']['attempts']) == 1
                assert len(stored(t2.page, PREFIX_B)[1]['trial']['attempts']) == 1
                t2.page.bring_to_front()
                t1.page.bring_to_front()
                stop_a = t1.stop(SPEC_A)
                t2.page.bring_to_front()
                stop_b = t2.stop(SPEC_B)
                dir_a = args.destination / 'tabs' / 'slot-a'
                dir_b = args.destination / 'tabs' / 'slot-b'
                for tab, spec, dest in ((t1, SPEC_A, dir_a),
                                        (t2, SPEC_B, dir_b)):
                    dest.mkdir(parents=True, exist_ok=True)
                    tab.page.bring_to_front()
                    if tab.fullscreen():
                        activate(tab.page, '#trial-history')
                        tab.page.wait_for_function('!document.fullscreenElement')
                    files = {
                        'json': download(tab.page, dest, spec, 'json'),
                        'csv': download(tab.page, dest, spec, 'csv'),
                    }
                    verify_download(
                        spec, files['json'], files['csv'], stamp=stamp,
                        allowed_calibrations=[(401, 500)])
                report['scenarios']['different_slots'] = {
                    'result': 'independent records and verified downloads',
                    'keys': sorted(keys),
                }
                print('different slots: independent ok', flush=True)
                for tab in (t1, t2):
                    tab.page.close()

                # 2. Same slot opened empty in two tabs: first commit stays,
                # stale tab sees conflict and can reload the newer record.
                reset_storage(context, origin)
                t1 = Tab(context, origin, 'same-1', errors)
                t2 = Tab(context, origin, 'same-2', errors)
                t1.goto(SPEC_A)
                t2.goto(SPEC_A)
                first = t1.attempt(SPEC_A, True)
                t1.leave()
                notice = t2.wait_conflict()
                events = t2.page.evaluate('window.__storageEvents')
                assert events, 'browser did not deliver storage event'
                final = stored(t2.page, PREFIX_A)[1]
                assert len(final['trial']['attempts']) == 1
                assert outcome_text(final) == outcome_text(first['record'])
                t2.reload()
                reloaded = stored(t2.page, PREFIX_A)[1]
                assert len(reloaded['trial']['attempts']) == 1
                assert outcome_text(reloaded) == outcome_text(first['record'])
                report['scenarios']['same_slot_open'] = {
                    'result': 'stale tab blocked and reloaded newer record',
                    'conflict_visible': True,
                    'preserved_attempts': 1,
                    'reloaded_attempts': 1,
                    'notice': notice,
                    'storage_events_seen_by_tab2': len(events),
                }
                print('same slot open: conflict + reload ok', flush=True)
                for tab in (t1, t2):
                    tab.page.close()

                # 3. Tab 1 writes then a tab opened earlier continues with a
                # stale snapshot: it is blocked before overwriting attempt 2.
                reset_storage(context, origin)
                t1 = Tab(context, origin, 'stale-1', errors)
                t2 = Tab(context, origin, 'stale-2', errors)
                t1.goto(SPEC_A)
                t1.attempt(SPEC_A, True)
                t2.goto(SPEC_A)
                assert len(stored(t2.page, PREFIX_A)[1]['trial']['attempts']) == 1
                a2 = t1.attempt(SPEC_A, False)
                t1.leave()
                t2.wait_conflict()
                final = stored(t2.page, PREFIX_A)[1]
                assert len(final['trial']['attempts']) == 2
                assert outcome_text(final) == outcome_text(a2['record'])
                t2.reload()
                reloaded = stored(t2.page, PREFIX_A)[1]
                assert len(reloaded['trial']['attempts']) == 2
                assert outcome_text(reloaded) == outcome_text(a2['record'])
                report['scenarios']['write_then_stale_continue'] = {
                    'result': 'stale tab blocked; both tab1 attempts preserved',
                    'conflict_visible': True,
                    'preserved': True,
                    'attempts_after': 2,
                }
                print('write then stale continue: preserved ok', flush=True)
                for tab in (t1, t2):
                    tab.page.close()

                # 4. A stale tab cannot stop with its old one-attempt snapshot.
                reset_storage(context, origin)
                t1 = Tab(context, origin, 'rollback-1', errors)
                t2 = Tab(context, origin, 'rollback-2', errors)
                t1.goto(SPEC_A)
                t1.attempt(SPEC_A, True)
                t2.goto(SPEC_A)
                t1.attempt(SPEC_A, True)
                t1.leave()
                t2.wait_conflict()
                assert t2.page.locator('#trial-stop').count() == 0
                before = stored(t2.page, PREFIX_A)[1]
                assert len(before['trial']['attempts']) == 2
                assert before['trial'].get('stopped') is not True
                t2.reload()
                rolled = stored(t2.page, PREFIX_A)[1]
                assert len(rolled['trial']['attempts']) == 2
                assert rolled['trial'].get('stopped') is not True
                report['scenarios']['stale_rollback'] = {
                    'result': 'stale stop blocked; newer two-attempt record intact',
                    'conflict_visible': True,
                    'preserved': True,
                    'attempts_after': 2,
                }
                print('stale rollback: preserved ok', flush=True)
                for tab in (t1, t2):
                    tab.page.close()

                # 5. Same record stopped from two tabs stays one record.
                reset_storage(context, origin)
                t1 = Tab(context, origin, 'dup-1', errors)
                t2 = Tab(context, origin, 'dup-2', errors)
                t1.goto(SPEC_A)
                t1.attempt(SPEC_A, True)
                t2.goto(SPEC_A)
                stop1 = t1.stop(SPEC_A)
                t2.wait_conflict()
                final = stored(t2.page, PREFIX_A)[1]
                assert len(final['trial']['attempts']) == 1
                assert final['trial']['accepted_responses'] == 1
                assert final['trial']['stopped'] is True
                assert outcome_text(final) == outcome_text(stop1)
                t2.reload()
                reloaded = stored(t2.page, PREFIX_A)[1]
                assert len(reloaded['trial']['attempts']) == 1
                assert reloaded['trial']['stopped'] is True
                report['scenarios']['duplicate_save'] = {
                    'result': 'duplicate stop left one idempotent record',
                    'attempts': 1,
                    'accepted': 1,
                    'conflict_visible': True,
                }
                print('duplicate save: idempotent ok', flush=True)
                for tab in (t1, t2):
                    tab.page.close()

                # 6. An ended session cannot be resurrected by an older tab.
                reset_storage(context, origin)
                t1 = Tab(context, origin, 'ended-1', errors)
                t2 = Tab(context, origin, 'ended-2', errors)
                t1.goto(SPEC_A)
                t2.goto(SPEC_A)
                t1.attempt(SPEC_A, True)
                ended = t1.stop(SPEC_A)
                assert ended['trial']['stopped'] is True
                t2.wait_conflict()
                final = stored(t2.page, PREFIX_A)[1]
                assert final['trial']['stopped'] is True
                assert len(final['trial']['attempts']) == 1
                assert outcome_text(final) == outcome_text(ended)
                t2.reload()
                reloaded = stored(t2.page, PREFIX_A)[1]
                assert reloaded['trial']['stopped'] is True
                assert len(reloaded['trial']['attempts']) == 1
                report['scenarios']['ended_then_stale_write'] = {
                    'result': 'stale tab blocked; ended session not resurrected',
                    'conflict_visible': True,
                    'preserved': True,
                    'stopped_after': True,
                    'attempts_after': 1,
                }
                print('ended then stale write: blocked ok', flush=True)
                for tab in (t1, t2):
                    tab.page.close()

                # 7. Fullscreen/focus contention: the second tab is notified
                # by the storage event and stops before committing an attempt.
                reset_storage(context, origin)
                t1 = Tab(context, origin, 'focus-1', errors)
                t2 = Tab(context, origin, 'focus-2', errors)
                t1.goto(SPEC_A)
                t2.goto(SPEC_A)
                t1.ensure_ready(SPEC_A)
                activate(t1.page, '#trial-start')
                expect(t1.page.locator('#surface')).to_have_attribute(
                    'data-trial-phase', 'first', timeout=4500)
                t2.wait_conflict()
                assert t2.page.locator('#trial-start').count() == 0 or \
                    t2.page.locator('#trial-start').is_disabled()
                t1.page.bring_to_front()
                t1.page.wait_for_timeout(250)
                t1_state = stored(t1.page, PREFIX_A)[1]['trial']
                t2_state = stored(t2.page, PREFIX_A)[1]['trial']
                assert len(t1_state['attempts']) == 0
                assert len(t2_state['attempts']) == 0
                assert t1_state.get('active') is not None
                report['scenarios']['focus_and_fullscreen'] = {
                    'result': 'second tab notified and blocked before writing',
                    'tab2_conflict_visible': True,
                    'tab1_active': True,
                    'tab2_wrote': False,
                }
                print('focus/fullscreen contention: blocked ok', flush=True)
                for tab in (t1, t2):
                    tab.page.close()
                assert not errors, errors
            finally:
                context.close()

    scenarios = report['scenarios']
    for name in ('same_slot_open', 'write_then_stale_continue',
                 'stale_rollback', 'ended_then_stale_write'):
        scenario = scenarios[name]
        assert scenario.get('conflict_visible') and (
            scenario.get('preserved') or
            scenario.get('preserved_attempts', 0) >= 1), scenario
    assert scenarios['different_slots']['result'] == \
        'independent records and verified downloads'
    output = args.destination / 'tabs-report.json'
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(f'cross-tab report: {output}')


if __name__ == '__main__':
    main()
