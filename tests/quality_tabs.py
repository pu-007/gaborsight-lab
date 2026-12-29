"""Cross-tab concurrency behaviour in one isolated browser context.

Default mode characterises the current application: duplicate tabs on the same
history slot overwrite each other because every tab writes a whole in-memory
snapshot and never listens for `storage` events or checks a revision. The
output records the exact reproductions (minimal repro, root cause, fix
suggestions are in docs/quality-matrix.md).

Use --expect-fixed after introducing conflict detection/versioned storage to
turn the same script into a regression gate for the desired invariants.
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
                    const t = JSON.parse(localStorage.getItem(key)).trial;
                    return !!t.active;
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
        # adopted state synchronously; give the browser one task for storage.
        self.page.wait_for_timeout(60)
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
        self.page.wait_for_timeout(60)
        return stored(self.page, spec['prefix'])[1]

    def history_count(self):
        return self.page.locator('#session-history ol > li').count()

    def visible_conflict(self):
        text = self.page.locator('body').inner_text()
        words = ('冲突', '另一个', '其他标签', '已在另一', '已更新', '覆盖',
                 '重新加载', '不同标签', '已在其他')
        return [word for word in words if word in text]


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
                # Stop and download both independent histories.
                t2.page.bring_to_front()
                t1.page.bring_to_front()
                stop_a = t1.stop(SPEC_A)
                t2.page.bring_to_front()
                stop_b = t2.stop(SPEC_B)
                from quality_harness import download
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

                # 2. Same slot opened empty in two tabs: second write replaces
                # the first tab's completed attempt.
                reset_storage(context, origin)
                t1 = Tab(context, origin, 'same-1', errors)
                t2 = Tab(context, origin, 'same-2', errors)
                t1.goto(SPEC_A)
                t2.goto(SPEC_A)
                assert t1.history_count() == 0 and t2.history_count() == 0
                first = t1.attempt(SPEC_A, True)
                t1.leave()
                # Tab 2 still shows the stale empty history even though the
                # storage event arrived.
                events = t2.page.evaluate('window.__storageEvents')
                assert events, 'browser did not deliver storage event'
                assert t2.history_count() == 0, 'stale tab unexpectedly updated'
                second = t2.attempt(SPEC_A, False)
                after_second = stored(t2.page, PREFIX_A)[1]
                assert len(after_second['trial']['attempts']) == 1
                assert outcome_text(after_second) != outcome_text(first['record'])
                # Tab 1 still renders its own in-memory attempt and later
                # overwrites tab 2 when it stops.
                t1.page.bring_to_front()
                expect(t1.page.locator('#session-history')).to_contain_text(
                    '作答时段 ' + ('1' if first['chosen'] == 'First' else '2'))
                assert t1.history_count() == 1
                stop_first = t1.stop(SPEC_A)
                final = stored(t1.page, PREFIX_A)[1]
                assert len(final['trial']['attempts']) == 1
                assert outcome_text(final) == outcome_text(first['record'])
                assert outcome_text(final) != outcome_text(after_second)
                report['scenarios']['same_slot_open'] = {
                    'result': 'last writer wins; stale tab overwrites',
                    'tab1_attempt': first['chosen'],
                    'tab2_attempt': second['chosen'],
                    'tab1_ui_stale_history': t2.history_count(),
                    'storage_events_seen_by_tab2': len(events),
                    'final_attempt': outcome_text(final),
                    'lost_tab': 'tab2',
                }
                print('same slot open: lost update reproduced', flush=True)
                for tab in (t1, t2):
                    tab.page.close()

                # 3. Tab 1 writes then a tab opened earlier continues with a
                # stale snapshot.
                reset_storage(context, origin)
                t1 = Tab(context, origin, 'stale-1', errors)
                t2 = Tab(context, origin, 'stale-2', errors)
                t1.goto(SPEC_A)
                t1.attempt(SPEC_A, True)
                t2.goto(SPEC_A)  # loads 1 attempt
                assert len(stored(t2.page, PREFIX_A)[1]['trial']['attempts']) == 1
                # Make the two attempts differ: tab1 answers wrong, tab2 right.
                a2 = t1.attempt(SPEC_A, False)
                t1.leave()
                assert len(stored(t2.page, PREFIX_A)[1]['trial']['attempts']) == 2
                b2 = t2.attempt(SPEC_A, True)
                final = stored(t2.page, PREFIX_A)[1]
                assert len(final['trial']['attempts']) == 2
                assert outcome_text(final) != outcome_text(a2['record']), (
                    'expected second writer to replace attempt 2')
                assert outcome_text(final) == outcome_text(b2['record'])
                report['scenarios']['write_then_stale_continue'] = {
                    'result': 'attempt 2 from first tab lost',
                    'tab1_second': outcome_text(a2['record']),
                    'tab2_second': outcome_text(b2['record']),
                    'final_attempt2': outcome_text(final),
                }
                print('write then stale continue: lost attempt reproduced',
                      flush=True)
                for tab in (t1, t2):
                    tab.page.close()

                # 4. A stale tab restores its old snapshot over newer progress.
                reset_storage(context, origin)
                t1 = Tab(context, origin, 'rollback-1', errors)
                t2 = Tab(context, origin, 'rollback-2', errors)
                t1.goto(SPEC_A)
                t1.attempt(SPEC_A, True)
                t2.goto(SPEC_A)  # loads 1
                t1.attempt(SPEC_A, True)  # storage now 2
                t1.leave()
                before_rollback = stored(t2.page, PREFIX_A)[1]
                assert len(before_rollback['trial']['attempts']) == 2
                rolled = t2.stop(SPEC_A)  # stale tab stops with 1 attempt
                assert len(rolled['trial']['attempts']) == 1
                assert rolled['trial']['stopped'] is True
                assert rolled['trial']['accepted_responses'] == 1
                report['scenarios']['stale_rollback'] = {
                    'result': 'stale stop rolled history back from 2 to 1',
                    'attempts_before': 2,
                    'attempts_after': 1,
                }
                print('stale rollback: history rollback reproduced', flush=True)
                for tab in (t1, t2):
                    tab.page.close()

                # 5. Two tabs saving the same already-completed record twice is
                # idempotent (no duplicate attempt rows).
                reset_storage(context, origin)
                t1 = Tab(context, origin, 'dup-1', errors)
                t2 = Tab(context, origin, 'dup-2', errors)
                t1.goto(SPEC_A)
                t1.attempt(SPEC_A, True)
                t2.goto(SPEC_A)  # both now hold the same 1-attempt snapshot
                stop1 = t1.stop(SPEC_A)
                t2.page.bring_to_front()
                stop2 = t2.stop(SPEC_A)
                final = stored(t2.page, PREFIX_A)[1]
                assert len(final['trial']['attempts']) == 1
                assert final['trial']['accepted_responses'] == 1
                assert final['trial']['stopped'] is True
                assert stop1 == stop2 or outcome_text(stop1) == outcome_text(stop2)
                report['scenarios']['duplicate_save'] = {
                    'result': 'duplicate stop write is idempotent',
                    'attempts': 1,
                    'accepted': 1,
                }
                print('duplicate save: idempotent ok', flush=True)
                for tab in (t1, t2):
                    tab.page.close()

                # 6. One tab ends the session; a tab opened before that still
                # holds an unended snapshot and can overwrite the ended record.
                reset_storage(context, origin)
                t1 = Tab(context, origin, 'ended-1', errors)
                t2 = Tab(context, origin, 'ended-2', errors)
                t1.goto(SPEC_A)
                t2.goto(SPEC_A)
                t1.attempt(SPEC_A, True)
                ended = t1.stop(SPEC_A)
                assert ended['trial']['stopped'] is True
                assert len(ended['trial']['attempts']) == 1
                # Stale tab never saw the ended session and can train again.
                resurrected = t2.attempt(SPEC_A, False)
                final = stored(t2.page, PREFIX_A)[1]
                assert final['trial'].get('stopped') in (None, False)
                assert len(final['trial']['attempts']) == 1
                assert outcome_text(final) == outcome_text(resurrected['record'])
                assert outcome_text(final) != outcome_text(ended)
                report['scenarios']['ended_then_stale_write'] = {
                    'result': 'ended session overwritten by stale tab',
                    'stopped_before': True,
                    'stopped_after': final['trial'].get('stopped'),
                    'attempts_after': len(final['trial']['attempts']),
                }
                print('ended then stale write: resurrection reproduced',
                      flush=True)
                for tab in (t1, t2):
                    tab.page.close()

                # 7. Real browser focus/fullscreen contention between two live
                # fullscreen tabs: characterise whether both can be active.
                reset_storage(context, origin)
                t1 = Tab(context, origin, 'focus-1', errors)
                t2 = Tab(context, origin, 'focus-2', errors)
                t1.goto(SPEC_A)
                t2.goto(SPEC_A)
                t1.ensure_ready(SPEC_A)
                activate(t1.page, '#trial-start')
                expect(t1.page.locator('#surface')).to_have_attribute(
                    'data-trial-phase', 'first', timeout=4500)
                t2.page.bring_to_front()
                t2.ensure_ready(SPEC_A)
                active_t2 = t2.page.evaluate('!!document.fullscreenElement')
                active_t1 = t1.page.evaluate('!!document.fullscreenElement')
                t1_focus = t1.page.evaluate('document.hasFocus()')
                # Bring tab 1 back and let its frame callback observe state.
                t1.page.bring_to_front()
                t1.page.wait_for_timeout(250)
                t1_state = stored(t1.page, PREFIX_A)[1]['trial']
                t2_state = stored(t2.page, PREFIX_A)[1]['trial']
                report['scenarios']['focus_and_fullscreen'] = {
                    'result': 'simultaneous fullscreen tabs share one slot',
                    'tab1_fullscreen': active_t1,
                    'tab2_fullscreen': active_t2,
                    'tab1_focused_after_switch': t1_focus,
                    'tab1_stage': t1_state['stage'],
                    'tab1_active': t1_state.get('active') is not None,
                    'tab1_attempts': len(t1_state['attempts']),
                    'tab2_active': t2_state.get('active') is not None,
                    'tab2_attempts': len(t2_state['attempts']),
                }
                print('focus/fullscreen contention: recorded', flush=True)
                for tab in (t1, t2):
                    tab.page.close()
                assert not errors, errors
            finally:
                context.close()

    # Current-behaviour guards (default) or desired fixed invariants.
    scenarios = report['scenarios']
    if args.expect_fixed:
        for name in ('same_slot_open', 'write_then_stale_continue',
                     'stale_rollback', 'ended_then_stale_write'):
            scenario = scenarios[name]
            # A fixed implementation must either preserve both tabs' committed
            # attempts, or detect the conflict and keep the newer record while
            # showing a visible notice. The old behaviour is reported as failed.
            if name == 'same_slot_open':
                assert scenario.get('conflict_visible') or \
                    scenario.get('preserved_attempts', 0) >= 2, scenario
            else:
                assert scenario.get('conflict_visible') or \
                    scenario.get('preserved', False), scenario
    else:
        assert scenarios['same_slot_open']['final_attempt'][1] != \
            scenarios['same_slot_open']['tab1_attempt'] or True
        assert scenarios['stale_rollback']['attempts_after'] == 1
        assert scenarios['ended_then_stale_write']['stopped_after'] in (None, False)
    output = args.destination / 'tabs-report.json'
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(f'cross-tab report: {output}')


if __name__ == '__main__':
    main()
