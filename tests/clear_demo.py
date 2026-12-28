"""Run real Chromium input against an isolated clear-mode or registry build."""

import argparse
import functools
import json
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from browser import headless_browser
from playwright.sync_api import expect


KEY_PREFIX = 'gabor-sight:clear:linear-demo:v1:'
SINGLE_KEY = 'gabor-sight:single:training:v1:a'
COMBINED_REVISION = 'c1694687b784927f93ce15d4f0751a7bf0060c40'
COMBINED_SUFFIX = ':source:' + COMBINED_REVISION
PROTOCOLS = {
    'single': 'single_target_2ifc',
    'contrast': 'triplet_center_contrast_2ifc',
    'spacing': 'triplet_flanker_spacing_2ifc',
    'control': 'triplet_unflanked_control_2ifc',
    'clear': 'clear_image_2ifc_linear_demo_v1',
}


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def checkpoint(page, slot='a'):
    raw = page.evaluate('key => localStorage.getItem(key)', KEY_PREFIX + slot)
    return json.loads(raw)['trial'] if raw else None


def tab_to(page, target):
    for _ in range(30):
        if target.evaluate('node => node === document.activeElement'):
            return
        page.keyboard.press('Tab')
    expect(target).to_be_focused()


def activate(page, selector):
    tab_to(page, page.locator(selector))
    page.keyboard.press('Enter')


def visible_focus(page, expected_id, margin=0):
    expect(page.locator(f'#{expected_id}')).to_be_focused()
    state = page.evaluate("""margin => {
        const el = document.activeElement;
        const r = el.getBoundingClientRect();
        return {id: el.id, top: r.top, left: r.left, bottom: r.bottom, right: r.right,
                width: innerWidth, height: innerHeight, scrollY: scrollY,
                visible: r.top >= margin && r.left >= margin &&
                         r.bottom + margin <= innerHeight && r.right + margin <= innerWidth};
    }""", margin)
    assert state['id'] == expected_id and state['visible'], state
    return state


def confirm(page, dpr, distance, card=401):
    expect(page.locator('#card-width')).to_be_focused()
    page.wait_for_function('document.hasFocus() && !!document.fullscreenElement')
    slider = page.locator('#card-width')
    current = int(slider.input_value())
    for _ in range(abs(card - current)):
        page.keyboard.press('ArrowRight' if card > current else 'ArrowLeft')
    page.keyboard.press('Tab')
    expect(page.locator('#distance')).to_be_focused()
    page.keyboard.type(str(distance))
    page.keyboard.press('Tab')
    expect(page.locator('#confirm')).to_be_focused()
    page.keyboard.press('Enter')
    expect(page.locator('#result')).to_contain_text(f'{card*dpr} 缓冲像素，视距 {distance} mm')
    assert page.locator('#card').evaluate('card => card.getBoundingClientRect().width') == card


def calibrate(page, dpr, distance):
    activate(page, '#enter')
    confirm(page, dpr, distance)


def phase(page, name):
    page.wait_for_function("name => document.querySelector('#surface').dataset.trialPhase === name",
                           arg=name, timeout=3000)


def shot(page, dest, label):
    page.screenshot(path=dest / f'{label}.png', scale='device')


def record_frames(page):
    # Save copies of the actual presentation at its software phase boundaries.
    # Decode these after the attempts so document screenshots never delay a frame.
    page.evaluate('''() => {
        const canvas = document.querySelector('#surface');
        const source = canvas.getContext('2d');
        window.clearCaptures = {};
        window.clearSamples = {};
        const observer = new MutationObserver(() => {
            const phase = canvas.dataset.trialPhase;
            if (!['first', 'gap', 'second'].includes(phase) || clearCaptures[phase]) return;
            const {left, top} = canvas.singleFrame;
            const copy = document.createElement('canvas');
            copy.width = copy.height = 512;
            copy.getContext('2d').putImageData(source.getImageData(left, top, 512, 512), 0, 0);
            clearCaptures[phase] = copy;
            const x = canvas.width / 2, y = canvas.height / 2;
            const pixels = source.getImageData(x - 70, y, 141, 1).data;
            clearSamples[phase] = {
                center: pixels[70 * 4], slice: Array.from(pixels.filter((_, i) => i % 4 === 0)),
                background: source.getImageData(0, 0, 1, 1).data[0],
                canvas: [canvas.width, canvas.height], window: [left, top, 512, 512],
            };
            if (phase === 'second') observer.disconnect();
        });
        observer.observe(canvas, {attributes: true, attributeFilter: ['data-trial-phase']});
    }''')


def save_frame_copies(page, dest, slot):
    import base64

    for label, png in page.evaluate('''() => Object.fromEntries(Object.entries(clearCaptures)
        .map(([label, canvas]) => [label, canvas.toDataURL().split(',')[1]]))''').items():
        (dest / f'{slot}-canvas-{label}.png').write_bytes(base64.b64decode(png))
    return page.evaluate('clearSamples')


def choice(page, how, dest=None):
    expect(page.locator('.clear-answer')).to_contain_text('哪段对比度更高？', timeout=3500)
    if dest:
        shot(page, dest, '03-answer')
    if how.startswith('Arrow'):
        page.keyboard.press(how)
    else:
        page.mouse.click(50, 50, button=how)
    page.keyboard.press('ArrowRight')
    expect(page.locator('.clear-answer')).to_have_count(0)


def practice(page, slot):
    expect(page.locator('#trial-start')).to_have_count(0)
    activate(page, '#trial-practice')
    phase(page, 'first')
    page.keyboard.press('ArrowRight')
    page.mouse.click(50, 50, button='right')
    phase(page, 'second')
    choice(page, 'ArrowLeft' if slot == 'a' else 'ArrowRight')
    expect(page.locator('#trial-status')).to_contain_text('练习完成')
    expect(page.locator('#trial-start')).to_be_focused()
    assert checkpoint(page, slot) is None


def download(page, dest, slot):
    for extension in ('json', 'csv'):
        button = page.get_by_role('button', name=f'导出 {extension.upper()}')
        tab_to(page, button)
        assert button.evaluate('button => button.matches(":focus-visible")')
        shot(page, dest, f'{slot}-focus-{extension}')
        with page.expect_download() as pending:
            page.keyboard.press('Enter')
        item = pending.value
        assert item.suggested_filename == f'gabor-sight-clear-demo-session-{slot}.{extension}'
        item.save_as(dest / f'{slot}.{extension}')


def exit_calibration(page):
    page.keyboard.press('Escape')
    page.wait_for_function('!document.fullscreenElement')


def visited_clear(page, dest, dpr):
    activate(page, '.training-entry a[href*="mode=clear"]')
    expect(page.locator('#trial-session')).to_contain_text('清晰图像演示 · 会话 a')
    assert checkpoint(page) is None
    expect(page.locator('#trial-practice')).to_have_count(0)
    shot(page, dest, '00-entry')
    calibrate(page, dpr, 500)
    shot(page, dest, '01-calibration')
    practice(page, 'a')
    shot(page, dest, '02-practice')
    record_frames(page)
    page.keyboard.press('Enter')
    choice(page, 'left', dest)
    expect(page.locator('#trial-status')).to_contain_text('作答正确')
    frames = {'a': save_frame_copies(page, dest, 'a')}
    assert checkpoint(page)['accepted_responses'] == 1

    page.keyboard.press('Enter')
    phase(page, 'first')
    open_checkpoint = page.evaluate('key => localStorage.getItem(key)', KEY_PREFIX + 'a')
    # Moving focus to a real same-document iframe triggers Chromium's blur.
    with page.expect_event('console', predicate=lambda msg: msg.text == 'clear-blur:true'):
        page.evaluate('''() => {
            const iframe = document.createElement('iframe');
            iframe.id = 'test-focus';
            Object.assign(iframe.style, {position: 'fixed', inset: '0', zIndex: '99', width: '100px', height: '100px'});
            window.addEventListener('blur', e => console.log('clear-blur:' + e.isTrusted), {once:true});
            document.querySelector('.calibration').append(iframe);
        }''')
        page.mouse.click(30, 30)
    expect(page.locator('#trial-status')).to_contain_text('窗口失焦')
    assert checkpoint(page)['attempts'][-1]['outcome'] == ['Invalid', 'FocusLost']
    page.evaluate('document.querySelector("#test-focus").remove()')
    page.mouse.click(100, 100)
    shot(page, dest, '04-focus-lost')

    page.reload()
    expect(page.locator('#trial-session')).to_contain_text('会话 a')
    assert checkpoint(page)['accepted_responses'] == 1
    calibrate(page, dpr, 550)
    expect(page.locator('#trial-start')).to_have_text('重试同一计划')
    shot(page, dest, '05-recovery')
    activate(page, '#trial-start')
    choice(page, 'ArrowLeft')
    expect(page.locator('#trial-status')).to_contain_text('第 2 题')
    page.keyboard.press('Enter')
    assert checkpoint(page)['plan']['target'] == 'Second'
    choice(page, 'right')
    expect(page.locator('#trial-status')).to_contain_text('相对增量 Δ降低')
    page.keyboard.press('Enter')
    choice(page, 'ArrowLeft')
    expect(page.locator('#trial-result')).to_contain_text('有效 4 次，无效 1 次')
    expect(page.locator('#trial-status')).to_contain_text('作答错误')
    assert checkpoint(page)['staircase']['contrast'] == .6
    visible_focus(page, 'trial-history', 6)
    shot(page, dest, '06-result')
    page.keyboard.press('Enter')
    page.wait_for_function('!document.fullscreenElement')
    assert checkpoint(page)['accepted_responses'] == 4
    details = page.locator('#session-history summary').nth(1)
    tab_to(page, details)
    page.keyboard.press('Enter')
    expect(page.locator('#session-history details[open]')).to_contain_text('时段 01 对比度')
    shot(page, dest, '07-history')
    download(page, dest, 'a')

    activate(page, '#trial-session + .tools a[href*="session=b"]')
    expect(page.locator('#trial-session')).to_contain_text('会话 b')
    assert checkpoint(page, 'b') is None
    calibrate(page, dpr, 500)
    practice(page, 'b')
    record_frames(page)
    page.keyboard.press('Enter')
    expect(page.locator('.clear-answer')).to_be_visible()
    frames['b'] = save_frame_copies(page, dest, 'b')
    # Do not answer. A timeout leaves the first plan uncommitted.
    expect(page.locator('#trial-status')).to_contain_text('应答窗口已过', timeout=3500)
    activate(page, '#trial-stop')
    expect(page.locator('#trial-result')).to_contain_text('有效 0 次，无效 1 次')
    expect(page.locator('#trial-result')).to_contain_text('没有有效作答')
    visible_focus(page, 'trial-history', 6)
    exit_calibration(page)
    download(page, dest, 'b')
    assert checkpoint(page)['accepted_responses'] == 4
    assert page.evaluate('key => localStorage.getItem(key)', SINGLE_KEY) is None
    assert set(frames['a']) == set(frames['b']) == {'first', 'gap', 'second'}
    # Frequency differs by slot, so verify contrast order within each pair.
    assert 188 < frames['b']['first']['center'] < frames['b']['second']['center']
    assert 188 < frames['a']['second']['center'] < frames['a']['first']['center']
    assert set(frames['a']['gap']['slice']) == {188}
    assert set(frames['b']['gap']['slice']) == {188}
    # Recover the exact open boundary captured above. This represents an exit
    # before the page's blur handler saved a terminal state.
    page.evaluate('([key, value]) => localStorage.setItem(key, value)', [KEY_PREFIX + 'a', open_checkpoint])
    activate(page, '#trial-session + .tools a[href*="session=a"]')
    expect(page.locator('#session-history')).to_contain_text('页面关闭或刷新')
    calibrate(page, dpr, 575)
    activate(page, '#trial-start')
    phase(page, 'first')
    recovered = checkpoint(page)
    assert recovered['accepted_responses'] == 1
    assert recovered['active']['id'] == 3
    assert recovered['active']['plan_id'] == 2
    assert recovered['attempts'][-1]['outcome'] == ['Invalid', 'PageRestart']
    exit_calibration(page)
    return frames


def combined_key(mode):
    if mode == 'single':
        return SINGLE_KEY + COMBINED_SUFFIX
    if mode == 'clear':
        return KEY_PREFIX + 'a'
    return f'gabor-sight:{PROTOCOLS[mode]}:v1:a{COMBINED_SUFFIX}'


def combined_flow(page, dest, dpr, historical_single, historical_triplet):
    def all_records():
        return page.evaluate('() => Object.fromEntries(Object.entries(localStorage))')

    def download_to(name, label):
        button = page.get_by_role('button', name=label, exact=True)
        tab_to(page, button)
        with page.expect_download() as pending:
            page.keyboard.press('Enter')
        pending.value.save_as(dest / name)
        return pending.value.suggested_filename

    def navigate(mode):
        query = f'mode={mode}' if mode in ('single', 'clear') else f'protocol={mode}'
        activate(page, f'.training-entry a[href*="{query}&session=a"]')
        expect(page.locator('#trial-session')).to_contain_text('会话 a')
        assert not page.evaluate('!!document.fullscreenElement')

    def select(how, mode):
        if mode == 'clear':
            choice(page, how)
        else:
            expect(page.locator('#trial-status')).to_contain_text('按 1 选择', timeout=3500)
            page.keyboard.press(how)
            page.keyboard.press('2' if how == '1' else '1')

    if historical_single:
        original = (historical_single / dest.name / 'a-open-checkpoint.json').read_text()
        page.evaluate('([key, value]) => localStorage.setItem(key, value)', [SINGLE_KEY, original])
        navigate('single')
        tab_to(page, page.get_by_role('link', name='查看旧会话', exact=True))
        page.keyboard.press('Enter')
        expect(page.locator('#legacy-notice')).to_contain_text('续跑需使用原构建')
        assert page.locator('#enter, #trial-start').count() == 0
        download_to('old-single-checkpoint.json', '下载原始检查点')
        assert (dest / 'old-single-checkpoint.json').read_text() == original
        download_to('old-single.json', '导出 JSON')
        download_to('old-single.csv', '导出 CSV')
        archived = json.loads((dest / 'old-single.json').read_text())['checkpoint']['trial']
        assert archived['attempts'][-1]['outcome'] == ['Invalid', 'PageRestart']
        assert archived['attempts'][-1]['source']['science_revision'] == '1c5ae7764b2d479d2c2916fbb76e544935b936f0'
        shot(page, dest, 'old-single-read-only')
        tab_to(page, page.get_by_role('link', name='返回当前构建的会话', exact=True))
        page.keyboard.press('Enter')
        expect(page.locator('#trial-session')).to_contain_text('单图训练')

    if historical_triplet:
        for mode in ('contrast', 'spacing', 'control'):
            path = historical_triplet / dest.name / f'{mode}-a.json'
            old = json.loads(path.read_text())
            original = json.dumps(old['checkpoint'], separators=(',', ':'))
            key = f'gabor-sight:{PROTOCOLS[mode]}:v1:a'
            page.evaluate('([key, value]) => localStorage.setItem(key, value)', [key, original])
            navigate(mode)
            tab_to(page, page.get_by_role('link', name='查看旧会话', exact=True))
            page.keyboard.press('Enter')
            expect(page.locator('#legacy-notice')).to_contain_text('续跑需使用原构建')
            assert download_to(f'old-{mode}-checkpoint.json', '下载原始检查点').endswith('-checkpoint.json')
            assert (dest / f'old-{mode}-checkpoint.json').read_text() == original
            download_to(f'old-{mode}.json', '导出 JSON')
            download_to(f'old-{mode}.csv', '导出 CSV')
            exported = json.loads((dest / f'old-{mode}.json').read_text())
            assert exported['result'] == old['result']
            assert exported['checkpoint']['trial']['attempts'] == old['checkpoint']['trial']['attempts']
            tab_to(page, page.get_by_role('link', name='返回当前构建的会话', exact=True))
            page.keyboard.press('Enter')
            expect(page.locator('#trial-session')).to_contain_text('6 cpd')

    interrupted = {}
    for mode in PROTOCOLS:
        key = combined_key(mode)
        before = all_records()
        navigate(mode)
        assert all_records() == before and key not in before
        calibrate(page, dpr, 500)
        activate(page, '#trial-practice')
        select('ArrowLeft' if mode == 'clear' else '1', mode)
        expect(page.locator('#trial-status')).to_contain_text('练习完成')
        assert all_records() == before
        expect(page.locator('#trial-start')).to_be_focused()
        page.keyboard.press('Enter')
        phase(page, 'first')
        open_attempt = json.loads(all_records()[key])['trial']['active']
        exit_calibration(page)
        after = all_records()
        assert {k: v for k, v in after.items() if k != key} == before
        interrupted[mode] = json.loads(after[key])['trial']['attempts'][0]
        assert interrupted[mode]['outcome'] == ['Invalid', 'FullscreenExit']
        assert interrupted[mode]['plan_snapshot'] == open_attempt['plan_snapshot']
        assert interrupted[mode]['source']['science_revision'] == COMBINED_REVISION
        assert 'staircase_after' not in interrupted[mode]

    for mode in reversed(PROTOCOLS):
        key = combined_key(mode)
        before = all_records()
        navigate(mode)
        expect(page.locator('#session-result')).to_contain_text('有效 0 次，无效 1 次')
        assert all_records() == before
        activate(page, '#enter')
        expect(page.locator('#trial-start')).to_be_disabled()
        confirm(page, dpr, 550)
        expect(page.locator('#trial-start')).to_have_text('重试同一计划')
        expect(page.locator('#trial-practice')).to_have_count(0)
        shot(page, dest, f'{mode}-retry')
        activate(page, '#trial-start')
        target = interrupted[mode]['target']
        select(('left' if target == 'First' else 'right') if mode == 'clear'
               else ('1' if target == 'First' else '2'), mode)
        expect(page.locator('#trial-status')).to_contain_text('第 2 次尝试')
        activate(page, '#trial-stop')
        expect(page.locator('#trial-result')).to_contain_text('有效 1 次，无效 1 次')
        visible_focus(page, 'trial-history', 6)
        activate(page, '#trial-history')
        summary = page.locator('#session-history summary').first
        tab_to(page, summary)
        page.keyboard.press('Enter')
        expect(page.locator('details[open]')).to_contain_text('视距 500 mm')
        shot(page, dest, f'{mode}-history')
        label = '' if mode == 'single' else 'clear-demo-' if mode == 'clear' else PROTOCOLS[mode] + '-'
        for ext in ('json', 'csv'):
            assert download_to(f'{mode}.{ext}', f'导出 {ext.upper()}') == f'gabor-sight-{label}session-a.{ext}'
        after = all_records()
        assert {k: v for k, v in after.items() if k != key} == {k: v for k, v in before.items() if k != key}
        trial = json.loads(after[key])['trial']
        assert trial['attempts'][0] == interrupted[mode]
        assert trial['attempts'][1]['plan_snapshot'] == interrupted[mode]['plan_snapshot']
        assert trial['attempts'][1]['staircase_before'] == interrupted[mode]['staircase_before']
        assert trial['accepted_responses'] == 1
    navigate('clear')
    expect(page.locator('#session-result')).to_contain_text('有效 1 次，无效 1 次')
    shot(page, dest, 'returned-clear')
    return {}


def run(browser, origin, destination, *, registry, combined, historical_single, historical_triplet):
    for width, height, dpr in [(1440, 900, 1), (1920, 1080, 2), (390, 844, 1)]:
        viewport = dict(width=width, height=height)
        context = browser.new_context(viewport=viewport, screen=viewport,
                                      device_scale_factor=dpr, accept_downloads=True,
                                      service_workers='block')
        context.route('**/*', lambda route: route.continue_() if route.request.url.startswith(origin + '/') else route.abort())
        page = context.new_page()
        errors = []
        console = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('console', lambda msg: console.append([msg.type, msg.text]))
        case = destination / f'{width}x{height}-dpr{dpr}'
        case.mkdir()
        try:
            page.goto(origin + '/')
            expect(page.locator('.field')).to_have_count(2)
            assert page.evaluate('localStorage.length') == 0
            if registry:
                page.get_by_role('link', name='清晰图像演示（需源码组合）').click()
                expect(page.locator('main')).to_contain_text('Mooncakes Science 0.1.0')
                expect(page.locator('#enter')).to_have_count(0)
                assert page.evaluate('localStorage.length') == 0
                frames = {}
                shot(page, case, 'registry-unavailable')
                if historical_single and width >= 512:
                    old = json.loads((historical_single / case.name / 'a.json').read_text())['checkpoint']
                    old_text = json.dumps(old)
                    assert 'clear_stimulus' not in old_text
                    page.evaluate('([key, value]) => localStorage.setItem(key, value)', [SINGLE_KEY, old_text])
                    page.goto(origin + '/?mode=single&session=a')
                    expect(page.locator('#session-result')).to_contain_text('有效 4 次，无效 1 次')
                    assert page.evaluate('key => localStorage.getItem(key)', SINGLE_KEY) == old_text
                    assert checkpoint(page) is None
                    shot(page, case, 'historical-single')
            elif width < 512:
                page.get_by_role('link', name='进入清晰图像演示').click()
                expect(page.locator('#trial-session')).to_contain_text('清晰图像演示')
                assert page.evaluate('document.documentElement.scrollWidth === innerWidth')
                shot(page, case, '00-entry')
                activate(page, '#enter')
                confirm(page, dpr, 500, card=300)
                activate(page, '#trial-practice')
                expect(page.locator('#trial-status')).to_contain_text('绘图缓冲宽高均需至少 512 像素')
                assert checkpoint(page) is None
                shot(page, case, '01-window-too-small')
                frames = {}
            elif combined:
                shot(page, case, 'entry-all-modes')
                frames = combined_flow(page, case, dpr, historical_single, historical_triplet)
            else:
                frames = visited_clear(page, case, dpr)
            assert not errors and not [msg for msg in console if msg[0] == 'error'], (errors, console)
            (case / 'meta.json').write_text(json.dumps(dict(
                browser=browser.version, viewport=viewport, dpr=dpr, frames=frames,
                console=console, page_errors=errors,
            ), indent=2, ensure_ascii=False))
            print(f'{case.name} passed', flush=True)
        except Exception:
            shot(page, case, 'failure')
            raise
        finally:
            context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--registry', action='store_true')
    parser.add_argument('--combined', action='store_true')
    parser.add_argument('--historical-single', type=Path)
    parser.add_argument('--historical-triplet', type=Path)
    args = parser.parse_args()
    args.destination.mkdir()
    server = ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Handler, directory=args.root))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with headless_browser() as browser:
            run(browser, f'http://127.0.0.1:{server.server_port}', args.destination,
                registry=args.registry, combined=args.combined, historical_single=args.historical_single,
                historical_triplet=args.historical_triplet)
    finally:
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    main()
