"""Visual and layout evidence across viewports, DPR, 4K, zoom and fullscreen.

Captures real screenshots with isolated headless Linux Chromium and records
layout/focus/canvas metrics. Optional --webp-out converts the committed
screenshot set to compressed WebP (and preserves lossless WebP for the 4K
local stimulus crop) while the full PNG evidence remains under the destination.
"""
import argparse
import json
from pathlib import Path

from playwright.sync_api import expect

from browser import headless_browser
from quality_harness import (
    activate,
    answer_key_for,
    calibrate,
    modes,
    practice,
    prompt_ready,
    serve,
    stored,
    wait_presentation,
    wait_stored,
)

SPECS = modes()
MODES = [
    ('single', SPECS['single-a'], '单图'),
    ('moving', SPECS['moving-a'], '移图'),
    ('crowding', SPECS['crowding-a'], '拥挤'),
    ('direction', SPECS['direction-a'], '方向识别'),
]

METRICS_JS = r"""() => {
  const visible = el => {
    const closed = el.closest('details:not([open])');
    if (closed && !el.closest('summary')) return false;
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' &&
        s.display !== 'none' && r.bottom > 0 && r.top < innerHeight;
  };
  const clipped = [];
  const occluded = [];
  for (const el of document.querySelectorAll(
      'button, a, input, summary, h1, h2, p, label, #trial-status, #result')) {
    if (!visible(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.right > innerWidth + 1 || r.left < -1) {
      clipped.push({tag: el.tagName, id: el.id, text: el.innerText?.slice(0, 60),
                    left: r.left, right: r.right, width: innerWidth});
    }
    const style = getComputedStyle(el);
    if (el.scrollWidth > el.clientWidth + 2 && style.overflowX !== 'visible' &&
        el.id !== 'result' && el.id !== 'surface') {
      clipped.push({tag: el.tagName, id: el.id, text: el.innerText?.slice(0, 60),
                    scrollWidth: el.scrollWidth, clientWidth: el.clientWidth});
    }
    if (['BUTTON', 'A', 'INPUT', 'SUMMARY'].includes(el.tagName) &&
        r.width > 2 && r.height > 2) {
      const x = Math.max(0, Math.min(innerWidth - 1, r.left + r.width / 2));
      const y = Math.max(0, Math.min(innerHeight - 1, r.top + r.height / 2));
      const hit = document.elementFromPoint(x, y);
      if (hit && hit !== el && !el.contains(hit) && !hit.contains(el)) {
        occluded.push({tag: el.tagName, id: el.id,
                       text: (el.innerText || el.value || '').slice(0, 40),
                       hit: hit.id || hit.className || hit.tagName});
      }
    }
  }
  const active = document.activeElement;
  const activeStyle = active ? getComputedStyle(active) : null;
  const activeRect = active && active !== document.body ?
      active.getBoundingClientRect() : null;
  const disabled = Array.from(document.querySelectorAll('button:disabled'))
      .map(el => ({text: el.innerText, background: getComputedStyle(el).backgroundColor,
                   color: getComputedStyle(el).color}));
  const enabled = Array.from(document.querySelectorAll('button:not(:disabled)'))
      .filter(visible).slice(0, 3)
      .map(el => ({text: el.innerText, background: getComputedStyle(el).backgroundColor,
                   color: getComputedStyle(el).color}));
  const canvas = document.getElementById('surface');
  const cr = canvas?.getBoundingClientRect();
  return {
    viewport: [innerWidth, innerHeight], dpr: devicePixelRatio,
    scroll: [document.documentElement.scrollWidth, document.documentElement.scrollHeight],
    overflow: document.documentElement.scrollWidth - innerWidth,
    clipped, occluded,
    focus: active ? {
      tag: active.tagName, id: active.id,
      outline: activeStyle ? parseFloat(activeStyle.outlineWidth) || 0 : 0,
      outlineStyle: activeStyle?.outlineStyle,
      visible: activeRect ? (activeRect.top >= 0 && activeRect.left >= 0 &&
          activeRect.bottom <= innerHeight + 1 && activeRect.right <= innerWidth + 1)
          : false,
    } : null,
    disabled, enabled,
    fullscreen: !!document.fullscreenElement,
    canvas: canvas ? {
      css: cr && [cr.width, cr.height],
      buffer: [canvas.width, canvas.height],
      overlay: !!document.querySelector('.clear-answer'),
      phase: canvas.dataset.trialPhase || null,
    } : null,
    prompt: document.querySelector('.clear-answer')?.innerText ||
        document.querySelector('#trial-status')?.innerText || '',
    bodyText: document.body.innerText.slice(0, 4000),
  };
}"""


def canvas_stats(page):
    return page.evaluate("""() => {
        const c = document.getElementById('surface');
        const f = c && c.singleFrame;
        const ctx = c && c.getContext('2d');
        if (!c || !f || !ctx) return null;
        const d = ctx.getImageData(f.left, f.top, f.image.width, f.image.height).data;
        let non = 0;
        for (let i = 0; i < d.length; i += 4) if (d[i] !== f.background) non++;
        return {canvas: [c.width, c.height], window: [f.left, f.top, f.image.width, f.image.height],
                non, background: f.background};
    }""")


def shot(page, dest, name, metrics_report, *, full_page=False):
    path = dest / f'{name}.png'
    page.screenshot(path=path, full_page=full_page)
    metrics = page.evaluate(METRICS_JS)
    metrics_report[name] = metrics
    return path, metrics


def assert_layout(metrics, label, *, allow_overlay=False):
    assert metrics['overflow'] <= 0, (label, metrics['overflow'], metrics['viewport'])
    assert not metrics['clipped'], (label, 'clipped', metrics['clipped'])
    assert not metrics['occluded'], (label, 'occluded', metrics['occluded'])
    if metrics['canvas']:
        css = metrics['canvas']['css']
        buf = metrics['canvas']['buffer']
        assert buf == [round(css[0] * metrics['dpr']),
                       round(css[1] * metrics['dpr'])], (
            label, css, buf, metrics['dpr'])


def capture_mode(browser, origin, dest, label, spec, dpr, width, height,
                 metrics_report, *, capture_stimulus):
    context = browser.new_context(
        viewport={'width': width, 'height': height},
        screen={'width': width, 'height': height}, device_scale_factor=dpr,
        accept_downloads=True)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    try:
        page.goto(origin + spec['url'])
        page.wait_for_function('document.fonts.ready')
        expect(page.locator('#session-phase-status')).to_have_text(
            '尚未开始 · 请先全屏校准')
        shot(page, dest, f'{label}-entry', metrics_report)
        assert_layout(metrics_report[f'{label}-entry'], f'{label}-entry')
        calibrate(page, dpr=dpr)
        if capture_stimulus and label.startswith('single-1440'):
            shot(page, dest, f'{label}-calibration-confirmed', metrics_report)
            assert_layout(metrics_report[f'{label}-calibration-confirmed'],
                          f'{label}-calibration-confirmed')
        activate(page, '#trial-practice')
        if capture_stimulus:
            stats = None
            for _ in range(160):
                stats = canvas_stats(page)
                if stats and stats['non'] > 0:
                    break
                page.wait_for_timeout(15)
            metrics_report[f'{label}-stimulus-stats'] = stats
            shot(page, dest, f'{label}-stimulus', metrics_report)
            assert stats and stats['non'] > 0, (label, stats)
            assert stats['background'] == 188, (label, stats)
            assert stats['canvas'] == [width * dpr, height * dpr], (
                label, stats, width, height, dpr)
            assert_layout(metrics_report[f'{label}-stimulus'],
                          f'{label}-stimulus')
        else:
            wait_presentation(page, spec['kind'])
        prompt_ready(page, spec['kind'])
        shot(page, dest, f'{label}-prompt', metrics_report)
        assert_layout(metrics_report[f'{label}-prompt'], f'{label}-prompt')
        assert len(metrics_report[f'{label}-prompt']['prompt'].strip()) > 5, (
            label, metrics_report[f'{label}-prompt']['prompt'])
        assert metrics_report[f'{label}-prompt']['fullscreen'], label
        # Finish practice without persistence.
        page.keyboard.press('ArrowLeft' if spec['kind'] in ('clear', 'moving')
                            else '1')
        expect(page.locator('#trial-status')).to_contain_text('练习完成')
        # One formal valid attempt then explicit stop for result/history view.
        activate(page, '#trial-start')
        wait_presentation(page, spec['kind'])
        prompt_ready(page, spec['kind'])
        _, record = stored(page, spec['prefix'])
        plan = record['trial']['plan']
        page.keyboard.press(answer_key_for(spec['kind'], plan, True))
        wait_stored(page, spec['prefix'],
                    'trial.accepted_responses === 1 && trial.attempts.length === 1')
        activate(page, '#trial-stop')
        wait_stored(page, spec['prefix'], 'trial.stopped === true')
        activate(page, '#trial-history')
        page.wait_for_function('!document.fullscreenElement')
        expect(page.locator('#session-phase-status')).to_have_text('已结束')
        page.evaluate("document.getElementById('session-result')"
                      "?.scrollIntoView({block: 'start'})")
        shot(page, dest, f'{label}-result', metrics_report)
        assert_layout(metrics_report[f'{label}-result'], f'{label}-result')
        assert not metrics_report[f'{label}-result']['fullscreen']
        assert not errors, (label, errors)
    finally:
        context.close()


def capture_narrow(browser, origin, dest, metrics_report):
    context = browser.new_context(
        viewport={'width': 390, 'height': 844},
        screen={'width': 390, 'height': 844}, device_scale_factor=1,
        accept_downloads=True)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    try:
        page.goto(origin + '/')
        page.wait_for_function('document.fonts.ready')
        shot(page, dest, 'narrow-390x844-home', metrics_report, full_page=True)
        assert_layout(metrics_report['narrow-390x844-home'],
                      'narrow-390x844-home')
        spec = SPECS['single-a']
        page.goto(origin + spec['url'])
        shot(page, dest, 'narrow-390x844-single-entry',
             metrics_report, full_page=True)
        assert_layout(metrics_report['narrow-390x844-single-entry'],
                      'narrow-390x844-single-entry')
        # Enter full-screen calibration with a 300 CSS px card: below the
        # 512-pixel render buffer minimum, practice must stay unstarted.
        activate(page, '#enter')
        expect(page.locator('#card-width')).to_be_focused()
        page.wait_for_function('document.hasFocus() && !!document.fullscreenElement')
        slider = page.locator('#card-width')
        current = int(slider.input_value())
        for _ in range(abs(300 - current)):
            page.keyboard.press('ArrowLeft' if 300 < current else 'ArrowRight')
        page.keyboard.press('Tab')
        expect(page.locator('#distance')).to_be_focused()
        page.keyboard.type('500')
        page.keyboard.press('Tab')
        expect(page.locator('#confirm')).to_be_focused()
        page.keyboard.press('Enter')
        expect(page.locator('#result')).to_contain_text('300 缓冲像素')
        expect(page.locator('#result')).to_have_class('guidance')
        expect(page.locator('#trial-practice')).to_be_disabled()
        gate = page.locator('#display-gate')
        expect(gate).to_be_visible()
        expect(gate).to_contain_text('至少 512 像素')
        message = gate.inner_text()
        assert '512 像素' in message and '放大视口' in message, message
        assert page.locator('#trial-status').inner_text().strip() == ''
        expect(page.locator('#trial-phase')).to_have_text('无法开始训练')
        assert '显示条件不足' not in page.locator('#result').inner_text()
        assert page.evaluate('localStorage.length') == 0
        metrics_report['narrow-message'] = message
        shot(page, dest, 'narrow-390x844-window-too-small', metrics_report)
        metrics = metrics_report['narrow-390x844-window-too-small']
        assert metrics['overflow'] <= 0 and not metrics['clipped'], metrics
        assert not errors, errors
    finally:
        context.close()


def capture_4k(browser, origin, dest, metrics_report):
    context = browser.new_context(
        viewport={'width': 3840, 'height': 2160},
        screen={'width': 3840, 'height': 2160}, device_scale_factor=1,
        accept_downloads=True)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    try:
        spec = SPECS['single-a']
        page.goto(origin + spec['url'])
        page.wait_for_function('document.fonts.ready')
        calibrate(page, dpr=1)
        activate(page, '#trial-practice')
        phase_first = page.wait_for_function(
            "() => document.querySelector('#surface')?.dataset.trialPhase === 'first'",
            timeout=4500)
        stats = None
        for _ in range(20):
            stats = canvas_stats(page)
            if stats and stats['non'] > 0:
                break
            page.wait_for_timeout(20)
        windows = page.evaluate("""() => {
            const c = document.getElementById('surface'); const f = c?.singleFrame;
            return f ? {canvas:[c.width, c.height], window:[f.left, f.top,
                f.image.width, f.image.height], background: f.background,
                non: (() => {
                    const d = c.getContext('2d').getImageData(f.left, f.top,
                        f.image.width, f.image.height).data;
                    let n = 0; for (let i = 0; i < d.length; i += 4)
                        if (d[i] !== f.background) n++; return n;
                })()} : null;
        }""")
        assert windows and windows['non'] > 0, windows
        assert windows['canvas'] == [3840, 2160], windows
        assert windows['window'] == [1664, 824, 512, 512], windows
        metrics_report['4k-local-stimulus-stats'] = windows
        # Full 4K screenshot and a lossless local 512x512 crop.
        page.screenshot(path=dest / '4k-fullscreen.png')
        metrics_report['4k-fullscreen'] = page.evaluate(METRICS_JS)
        assert_layout(metrics_report['4k-fullscreen'], '4k-fullscreen')
        page.screenshot(path=dest / '4k-local-stimulus.png',
                        clip={'x': 1664, 'y': 824, 'width': 512, 'height': 512})
        assert not errors, errors
    finally:
        context.close()


def capture_zoom(browser, origin, dest, metrics_report):
    # Same 1440x900 device pixels rendered at 200% page zoom: 720 CSS px at
    # device pixel ratio 2 (the layout a browser reports at 200% zoom).
    context = browser.new_context(
        viewport={'width': 720, 'height': 450},
        screen={'width': 1440, 'height': 900}, device_scale_factor=2,
        accept_downloads=True)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    try:
        page.wait_for_function('devicePixelRatio === 2 && innerWidth === 720')
        page.goto(origin + '/')
        page.wait_for_function('document.fonts.ready')
        shot(page, dest, 'zoom-200-home', metrics_report, full_page=True)
        assert_layout(metrics_report['zoom-200-home'], 'zoom-200-home')
        spec = SPECS['single-a']
        page.goto(origin + spec['url'])
        shot(page, dest, 'zoom-200-single-entry', metrics_report,
             full_page=True)
        assert_layout(metrics_report['zoom-200-single-entry'],
                      'zoom-200-single-entry')
        calibrate(page, dpr=2)
        shot(page, dest, 'zoom-200-calibration-confirmed', metrics_report)
        assert_layout(metrics_report['zoom-200-calibration-confirmed'],
                      'zoom-200-calibration-confirmed')
        activate(page, '#trial-practice')
        wait_presentation(page, spec['kind'])
        prompt_ready(page, spec['kind'])
        shot(page, dest, 'zoom-200-single-prompt', metrics_report)
        assert_layout(metrics_report['zoom-200-single-prompt'],
                      'zoom-200-single-prompt')
        assert not errors, errors
    finally:
        context.close()


def convert_webp(source, target, *, lossless=False):
    from PIL import Image
    image = Image.open(source)
    if lossless:
        image.save(target, 'WEBP', lossless=True, quality=100)
    else:
        image.save(target, 'WEBP', quality=82, method=6)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--webp-out', type=Path)
    parser.add_argument('--only', default='core,narrow,4k,zoom',
                        help='comma-separated sections: core,narrow,4k,zoom')
    args = parser.parse_args()
    sections = {item.strip() for item in args.only.split(',') if item.strip()}
    args.destination.mkdir(parents=True, exist_ok=True)
    metrics_report = {}
    outputs = {}
    with serve(args.root) as origin, headless_browser() as browser:
        if 'core' in sections:
            for width, height, dpr in ((1440, 900, 1), (1920, 1080, 2)):
                for key, spec, cn in MODES:
                    label = f'{key}-{width}x{height}-dpr{dpr}'
                    capture_mode(
                        browser, origin, args.destination, label, spec, dpr,
                        width, height, metrics_report,
                        capture_stimulus=(width == 1440))
                    outputs[label] = [
                        f'{label}-{part}.png'
                        for part in (('entry', 'stimulus', 'prompt', 'result')
                                     if width == 1440 else
                                     ('entry', 'prompt', 'result'))
                    ]
                    if label.startswith('single-1440'):
                        outputs[label].append(
                            f'{label}-calibration-confirmed.png')
                    print(f'{label}: ok', flush=True)
        # Fullscreen confirmation above is captured during single-1440 as well.
        if 'narrow' in sections:
            capture_narrow(browser, origin, args.destination, metrics_report)
            outputs['narrow'] = [
                'narrow-390x844-home.png',
                'narrow-390x844-single-entry.png',
                'narrow-390x844-window-too-small.png',
            ]
            print('narrow 390x844: ok', flush=True)
        if '4k' in sections:
            capture_4k(browser, origin, args.destination, metrics_report)
            outputs['4k'] = ['4k-fullscreen.png', '4k-local-stimulus.png']
            print('4K local stimulus: ok', flush=True)
        if 'zoom' in sections:
            capture_zoom(browser, origin, args.destination, metrics_report)
            outputs['zoom'] = [
                'zoom-200-home.png',
                'zoom-200-single-entry.png',
                'zoom-200-calibration-confirmed.png',
                'zoom-200-single-prompt.png',
            ]
            print('200% zoom: ok', flush=True)
    report_path = args.destination / 'visual-report.json'
    if report_path.exists() and sections != {'core', 'narrow', '4k', 'zoom'}:
        previous = json.loads(report_path.read_text())
        previous.update(metrics_report)
        metrics_report = previous
    report_path.write_text(
        json.dumps(metrics_report, ensure_ascii=False, indent=2) + '\n')
    if args.webp_out:
        args.webp_out.mkdir(parents=True, exist_ok=True)
        for group, names in outputs.items():
            for name in names:
                source = args.destination / name
                if not source.exists():
                    continue
                target = args.webp_out / (Path(name).stem + '.webp')
                convert_webp(
                    source, target,
                    lossless=(name == '4k-local-stimulus.png'))
        print(f'webp output: {args.webp_out}')
    print(f'visual report: {args.destination / "visual-report.json"}')


if __name__ == '__main__':
    main()
