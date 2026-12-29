"""Shared isolated-browser helpers for P2 quality regressions.

These helpers only drive the public Lab UI with keyboard/mouse input and read
the browser's own localStorage. They never modify Lab state directly.
"""
import contextlib
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from playwright.sync_api import expect


RESPONSES_SEVEN = [True, True, True, False, True, True, True]
RESPONSES_FOUR = [True, True, False, True]

ANSWER_KEY = {
    'Right': 'ArrowRight',
    'Down': 'ArrowDown',
    'Left': 'ArrowLeft',
    'Up': 'ArrowUp',
}

KEY_TO_OPENING = {value: key for key, value in ANSWER_KEY.items()}


def modes():
    """Every current Lab training route with its session and protocol id."""
    return {
        'single-a': {
            'url': '/?mode=single&session=a',
            'prefix': 'gabor-sight:single:training:v1:a:',
            'slot': 'a', 'kind': 'single', 'protocol': 'single_target_2ifc',
            'download': 'gabor-sight-session-a',
            'session': True,
            'seed': 1, 'frequency': 2.0,
        },
        'single-b': {
            'url': '/?mode=single&session=b',
            'prefix': 'gabor-sight:single:training:v1:b:',
            'slot': 'b', 'kind': 'single', 'protocol': 'single_target_2ifc',
            'download': 'gabor-sight-session-b',
            'session': True,
            'seed': 30000, 'frequency': 4.0,
        },
        'triplet-contrast-demo': {
            'url': '/?mode=triplet&protocol=contrast&session=a',
            'prefix': 'gabor-sight:triplet_center_contrast_2ifc:v1:a:',
            'slot': 'a', 'kind': 'triplet',
            'protocol': 'triplet_center_contrast_2ifc',
            'download': 'gabor-sight-triplet_center_contrast_2ifc-session-a',
            'session': False,
            'seed': 2147483646, 'frequency': 6.0,
        },
        'triplet-spacing-demo': {
            'url': '/?mode=triplet&protocol=spacing&session=a',
            'prefix': 'gabor-sight:triplet_flanker_spacing_2ifc:v1:a:',
            'slot': 'a', 'kind': 'triplet',
            'protocol': 'triplet_flanker_spacing_2ifc',
            'download': 'gabor-sight-triplet_flanker_spacing_2ifc-session-a',
            'session': False,
            'seed': 2147483646, 'frequency': 6.0,
        },
        'triplet-control-demo': {
            'url': '/?mode=triplet&protocol=control&session=a',
            'prefix': 'gabor-sight:triplet_unflanked_control_2ifc:v1:a:',
            'slot': 'a', 'kind': 'triplet',
            'protocol': 'triplet_unflanked_control_2ifc',
            'download': 'gabor-sight-triplet_unflanked_control_2ifc-session-a',
            'session': False,
            'seed': 2147483646, 'frequency': 6.0,
        },
        'triplet-contrast-full': {
            'url': '/?mode=triplet&protocol=contrast-full&session=a',
            'prefix': 'gabor-sight:triplet_center_contrast_2ifc_full_v1:v1:a:',
            'slot': 'a', 'kind': 'triplet',
            'protocol': 'triplet_center_contrast_2ifc_full_v1',
            'download': 'gabor-sight-triplet_center_contrast_2ifc_full_v1-session-a',
            'session': True,
            'seed': 2147483646, 'frequency': 6.0,
        },
        'triplet-spacing-full': {
            'url': '/?mode=triplet&protocol=spacing-full&session=a',
            'prefix': 'gabor-sight:triplet_flanker_spacing_2ifc_full_v1:v1:a:',
            'slot': 'a', 'kind': 'triplet',
            'protocol': 'triplet_flanker_spacing_2ifc_full_v1',
            'download': 'gabor-sight-triplet_flanker_spacing_2ifc_full_v1-session-a',
            'session': True,
            'seed': 2147483646, 'frequency': 6.0,
        },
        'triplet-control-full': {
            'url': '/?mode=triplet&protocol=control-full&session=a',
            'prefix': 'gabor-sight:triplet_unflanked_control_2ifc_full_v1:v1:a:',
            'slot': 'a', 'kind': 'triplet',
            'protocol': 'triplet_unflanked_control_2ifc_full_v1',
            'download': 'gabor-sight-triplet_unflanked_control_2ifc_full_v1-session-a',
            'session': True,
            'seed': 2147483646, 'frequency': 6.0,
        },
        'clear-demo': {
            'url': '/?mode=clear&session=a',
            'prefix': 'gabor-sight:clear:linear-demo:v1:a:',
            'slot': 'a', 'kind': 'clear', 'protocol': 'clear_image_2ifc_linear_demo_v1',
            'download': 'gabor-sight-clear-demo-session-a',
            'session': False,
            'seed': 1, 'frequency': 2.0,
        },
        'clear-full': {
            'url': '/?mode=clear-full&session=a',
            'prefix': 'gabor-sight:clear:full:v1:a:',
            'slot': 'a', 'kind': 'clear', 'protocol': 'clear_image_2ifc_full_v1',
            'download': 'gabor-sight-clear-full-session-a',
            'session': True,
            'seed': 1, 'frequency': 2.0,
        },
        'moving-a': {
            'url': '/?mode=moving&session=a',
            'prefix': 'gabor-sight:moving_gabor:v1:a:',
            'slot': 'a', 'kind': 'moving', 'protocol': 'moving_gabor_direction_1afc_v1',
            'download': 'gabor-sight-moving-session-a',
            'session': True,
            'seed': 2147483646, 'frequency': 6.0,
        },
        'moving-b': {
            'url': '/?mode=moving&session=b',
            'prefix': 'gabor-sight:moving_gabor:v1:b:',
            'slot': 'b', 'kind': 'moving', 'protocol': 'moving_gabor_direction_1afc_v1',
            'download': 'gabor-sight-moving-session-b',
            'session': True,
            'seed': 1, 'frequency': 6.0,
        },
        'crowding-a': {
            'url': '/?mode=crowding&session=a',
            'prefix': 'gabor-sight:crowding:v1:a:',
            'slot': 'a', 'kind': 'crowding', 'protocol': 'crowding_letter_array_2ifc_v1',
            'download': 'gabor-sight-crowding-session-a',
            'session': True,
            'seed': 2147483646, 'frequency': None,
        },
        'direction-a': {
            'url': '/?mode=crowding-direction&session=a',
            'prefix': 'gabor-sight:crowding-direction:v1:a:',
            'slot': 'a', 'kind': 'direction',
            'protocol': 'crowding_opening_direction_4afc_v1',
            'download': 'gabor-sight-crowding-direction-session-a',
            'session': True,
            'seed': 2147483646, 'frequency': None,
        },
        'direction-b': {
            'url': '/?mode=crowding-direction&session=b',
            'prefix': 'gabor-sight:crowding-direction:v1:b:',
            'slot': 'b', 'kind': 'direction',
            'protocol': 'crowding_opening_direction_4afc_v1',
            'download': 'gabor-sight-crowding-direction-session-b',
            'session': True,
            'seed': 1, 'frequency': None,
        },
    }


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


@contextlib.contextmanager
def serve(root):
    server = ThreadingHTTPServer(
        ('127.0.0.1', 0), partial(Handler, directory=str(root)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f'http://127.0.0.1:{server.server_port}'
    finally:
        server.shutdown()
        server.server_close()


def all_records(page):
    return page.evaluate('() => Object.fromEntries(Object.entries(localStorage))')


def stored(page, prefix):
    value = page.evaluate(
        "prefix => { for (const k of Object.keys(localStorage)) "
        "if (k.startsWith(prefix)) return [k, localStorage.getItem(k)]; "
        "return null }", prefix)
    return None if value is None else (value[0], json.loads(value[1]))


def wait_stored(page, prefix, predicate, timeout=5000):
    page.wait_for_function(
        """args => {
            const [prefix, expr] = args;
            for (const key of Object.keys(localStorage)) {
                if (!key.startsWith(prefix)) continue;
                const trial = JSON.parse(localStorage.getItem(key)).trial;
                return Function('trial', 'return ' + expr)(trial);
            }
            return false;
        }""",
        arg=[prefix, predicate], timeout=timeout)


def tab_to(page, target, limit=80):
    for _ in range(limit):
        if target.evaluate('node => node === document.activeElement'):
            return
        page.keyboard.press('Tab')
    expect(target).to_be_focused()


def activate(page, selector):
    target = page.locator(selector)
    tab_to(page, target)
    page.keyboard.press('Enter')


def phase(page, name, timeout=5000):
    page.wait_for_function(
        "name => document.querySelector('#surface')?.dataset.trialPhase === name",
        arg=name, timeout=timeout)


def calibrate(page, dpr=1, distance=500, card=401, use_keyboard=True):
    activate(page, '#enter')
    expect(page.locator('#card-width')).to_be_focused()
    page.wait_for_function('document.hasFocus() && !!document.fullscreenElement')
    slider = page.locator('#card-width')
    if use_keyboard:
        current = int(slider.input_value())
        for _ in range(abs(card - current)):
            page.keyboard.press('ArrowRight' if card > current else 'ArrowLeft')
    else:
        slider.fill(str(card))
    page.keyboard.press('Tab')
    expect(page.locator('#distance')).to_be_focused()
    page.keyboard.type(str(distance))
    page.keyboard.press('Tab')
    expect(page.locator('#confirm')).to_be_focused()
    page.keyboard.press('Enter')
    expect(page.locator('#result')).to_contain_text(
        f'{card * dpr} 缓冲像素，视距 {distance} mm')


def prompt_ready(page, kind):
    if kind == 'clear':
        expect(page.locator('.clear-answer')).to_contain_text(
            '哪段对比度更高？', timeout=4500)
    elif kind == 'moving':
        expect(page.locator('#trial-status')).to_contain_text(
            '偏移方向', timeout=4500)
    elif kind == 'direction':
        expect(page.locator('#trial-status')).to_contain_text(
            '中心 E 朝哪个方向开口', timeout=4500)
    elif kind == 'crowding':
        expect(page.locator('#trial-status')).to_contain_text(
            '中心格有 E', timeout=4500)
    else:
        expect(page.locator('#trial-status')).to_contain_text(
            '按 1 选择时段 01', timeout=4500)


def answer_key_for(kind, plan, correct):
    if kind == 'direction':
        opening = plan['crowding']['opening']
        good = ANSWER_KEY[opening]
        bad = ANSWER_KEY['Down' if opening != 'Down' else 'Right']
        return good if correct else bad
    if kind == 'moving':
        good = 'ArrowLeft' if plan['target'] == 'First' else 'ArrowRight'
        bad = 'ArrowRight' if plan['target'] == 'First' else 'ArrowLeft'
        return good if correct else bad
    if kind == 'clear':
        good = 'ArrowLeft' if plan['target'] == 'First' else 'ArrowRight'
        bad = 'ArrowRight' if plan['target'] == 'First' else 'ArrowLeft'
        return good if correct else bad
    good = '1' if plan['target'] == 'First' else '2'
    bad = '2' if plan['target'] == 'First' else '1'
    return good if correct else bad


def wait_presentation(page, kind):
    if kind in ('moving', 'direction'):
        phase(page, 'first')
    elif kind == 'crowding':
        phase(page, 'first')
        phase(page, 'gap')
        phase(page, 'second')
    else:
        phase(page, 'first')
        phase(page, 'second')


def practice(page, spec):
    activate(page, '#trial-practice')
    wait_presentation(page, spec['kind'])
    prompt_ready(page, spec['kind'])
    page.keyboard.press('1' if spec['kind'] != 'clear' else 'ArrowLeft')
    expect(page.locator('#trial-status')).to_contain_text('练习完成', timeout=4500)


def start_formal(page, spec):
    activate(page, '#trial-start')


def answer_once(page, spec, correct, expect_valid_index):
    """Answer the currently presented formal attempt and wait for persistence."""
    prompt_ready(page, spec['kind'])
    key, record = stored(page, spec['prefix'])
    plan = record['trial']['plan']
    chosen_key = answer_key_for(spec['kind'], plan, correct)
    page.keyboard.press(chosen_key)
    if spec['kind'] == 'direction':
        chosen = KEY_TO_OPENING[chosen_key]
    else:
        chosen = ('First' if chosen_key in ('1', 'ArrowLeft') else 'Second')
    wait_stored(
        page, spec['prefix'],
        f'trial.accepted_responses === {expect_valid_index} && '
        f'trial.attempts.length === {expect_valid_index}',
        timeout=4500)
    return key, chosen


def run_session(page, spec, responses, dest=None, download=False):
    """Run one clean completed session with the given correctness pattern."""
    plan_targets = []
    for index, correct in enumerate(responses, 1):
        start_formal(page, spec)
        wait_presentation(page, spec['kind'])
        prompt_ready(page, spec['kind'])
        _, record = stored(page, spec['prefix'])
        plan = record['trial']['plan']
        plan_targets.append(
            plan['crowding']['opening'] if spec['kind'] == 'direction'
            else plan['target'])
        answer_once(page, spec, correct, index)
    expect(page.locator('#trial-history')).to_be_focused()
    _, record = stored(page, spec['prefix'])
    trial = record['trial']
    result = {
        'plan_targets': plan_targets,
        'key': stored(page, spec['prefix'])[0],
        'trial': trial,
    }
    if download:
        assert dest is not None
        export_after_finish(page, spec, dest)
    return result


def exit_fullscreen_to_history(page):
    activate(page, '#trial-history')
    page.wait_for_function('!document.fullscreenElement')


def download(page, dest, spec, extension):
    button = page.get_by_role('button', name=f'导出 {extension.upper()}')
    tab_to(page, button)
    with page.expect_download() as pending:
        page.keyboard.press('Enter')
    item = pending.value
    assert item.suggested_filename == f"{spec['download']}.{extension}", (
        item.suggested_filename, spec['download'])
    path = dest / f"{spec['download']}.{extension}"
    item.save_as(path)
    return path


def export_after_finish(page, spec, dest):
    dest.mkdir(parents=True, exist_ok=True)
    if page.evaluate('!!document.fullscreenElement'):
        exit_fullscreen_to_history(page)
    expect(page.locator('#session-phase-status')).to_have_text('已结束')
    expect(page.locator('#session-result')).to_be_visible()
    return {
        'json': download(page, dest, spec, 'json'),
        'csv': download(page, dest, spec, 'csv'),
    }


def assert_no_console_errors(errors):
    assert not errors, errors
