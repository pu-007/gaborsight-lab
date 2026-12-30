"""Keyboard, focus, accessibility-tree, contrast and zoom checks.

This is an automated DOM/CDP audit, not a screen-reader test. Real screen
reader behaviour (NVDA/JAWS/VoiceOver/Orca) remains explicitly unverified and
is recorded as such in the output.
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
    tab_to,
    wait_presentation,
    wait_stored,
)

SPEC = modes()['single-a']

CONTRAST_JS = r"""() => {
  const parse = value => {
    const m = value.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const parts = m[1].split(',').map((x, i) => i < 3 ? parseFloat(x) : 1);
    const alpha = parts.length >= 4 ? parseFloat(m[1].split(',')[3]) : 1;
    return [parts[0], parts[1], parts[2], alpha];
  };
  const lum = ([r, g, b]) => {
    const f = c => { c /= 255; return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  };
  const ratio = (a, b) => {
    const la = lum(a), lb = lum(b);
    return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
  };
  const bgOf = el => {
    let node = el;
    while (node && node.nodeType === 1) {
      const c = parse(getComputedStyle(node).backgroundColor);
      if (c && (c[3] ?? 1) > 0.9) return c;
      node = node.parentElement;
    }
    return [245, 246, 239];
  };
  const rows = [];
  for (const el of document.querySelectorAll('body *')) {
    if (['SCRIPT', 'STYLE', 'CANVAS'].includes(el.tagName)) continue;
    const rect = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    if (style.visibility === 'hidden' || style.display === 'none' ||
        rect.width === 0 || rect.height === 0) continue;
    const own = Array.from(el.childNodes).some(
      n => n.nodeType === 3 && n.textContent.trim().length > 0);
    const control = ['BUTTON', 'SUMMARY', 'INPUT'].includes(el.tagName) ||
        el.getAttribute('role') === 'status';
    if (!own && !control) continue;
    if (el.tagName === 'INPUT' &&
        !['text', 'number', 'search', 'email', 'url', 'tel', 'password']
        .includes(el.type)) continue;
    const color = parse(style.color);
    if (!color) continue;
    const bg = bgOf(el);
    const r = ratio(color, bg);
    const size = parseFloat(style.fontSize);
    const weight = parseInt(style.fontWeight) || 400;
    const large = size >= 24 || (size >= 18.66 && weight >= 700);
    const disabled = !!el.disabled || el.getAttribute('aria-disabled') === 'true';
    const text = (el.innerText || el.value || el.getAttribute('aria-label') ||
        '').trim().slice(0, 80);
    rows.push({
      tag: el.tagName.toLowerCase(), id: el.id,
      cls: el.className && String(el.className).slice(0, 50),
      text, color: style.color, background: `rgb(${bg[0]}, ${bg[1]}, ${bg[2]})`,
      ratio: Math.round(r * 100) / 100, size, weight, large, disabled,
    });
  }
  return rows;
}"""


def ax_summary(page):
    cdp = page.context.new_cdp_session(page)
    cdp.send('Accessibility.enable')
    tree = cdp.send('Accessibility.getFullAXTree')
    nodes = []
    for node in tree.get('nodes', []):
        if node.get('ignored'):
            continue
        role = (node.get('role') or {}).get('value')
        name = (node.get('name') or {}).get('value') or ''
        props = {}
        for prop in node.get('properties', []):
            props[prop.get('name')] = prop.get('value', {}).get('value')
        if role in ('none', 'generic', 'InlineTextBox', 'StaticText', 'RootWebArea'):
            continue
        nodes.append({
            'role': role, 'name': name,
            'disabled': props.get('disabled'),
            'focusable': props.get('focusable'),
            'level': props.get('level'),
            'live': props.get('live'),
            'checked': props.get('checked'),
        })
    cdp.detach()
    return nodes


def focus_sequence(page, steps=40):
    page.evaluate(
        '() => { document.body.focus(); '
        'if (document.activeElement !== document.body) document.activeElement.blur(); }')
    sequence = []
    for _ in range(steps):
        page.keyboard.press('Tab')
        item = page.evaluate("""() => {
            const el = document.activeElement;
            if (!el) return null;
            const r = el.getBoundingClientRect();
            return {
                tag: el.tagName.toLowerCase(), id: el.id,
                text: (el.innerText || el.getAttribute('aria-label') ||
                       el.getAttribute('href') || el.value || '').trim().slice(0, 60),
                visible: r.width > 0 && r.height > 0 &&
                    r.bottom > 0 && r.right > 0 && r.top < innerHeight + 2000,
                disabled: !!el.disabled,
                ariaDisabled: el.getAttribute('aria-disabled'),
            };
        }""")
        if not sequence or (item and
                            (sequence[-1]['tag'], sequence[-1]['id'],
                             sequence[-1]['text']) !=
                            (item['tag'], item['id'], item['text'])):
            sequence.append(item)
        if len(sequence) > 1 and item and (
                (item['tag'], item['id'], item['text']) ==
                (sequence[0]['tag'], sequence[0]['id'], sequence[0]['text'])):
            break
    return sequence


def focus_visible(page, selector):
    return page.evaluate("""selector => {
        const el = document.querySelector(selector);
        if (!el) return null;
        const r = el.getBoundingClientRect();
        const s = getComputedStyle(el);
        const outline = (parseFloat(s.outlineWidth) || 0);
        return {
            active: el === document.activeElement,
            outlineWidth: outline,
            outlineStyle: s.outlineStyle,
            outlineColor: s.outlineColor,
            top: r.top, left: r.left, bottom: r.bottom, right: r.right,
            inside: r.top >= 0 && r.left >= 0 && r.bottom <= innerHeight + 1 &&
                    r.right <= innerWidth + 1,
        };
    }""", selector)


def check_contrast(page, label, report):
    rows = page.evaluate(CONTRAST_JS)
    bad = []
    for row in rows:
        threshold = 3.0 if row['large'] else 4.5
        if not row['disabled'] and row['ratio'] < threshold:
            bad.append({**row, 'threshold': threshold})
    disabled_low = [row for row in rows
                    if row['disabled'] and row['ratio'] < 4.5]
    report[label] = {
        'rows': len(rows),
        'enabled_below_threshold': bad,
        'disabled_below_4_5': disabled_low[:20],
    }
    assert not bad, (label, 'enabled contrast failures', bad[:5])


def run(args, browser, origin, destination):
    report = {'screen_reader': 'NOT RUN: headless Linux has no real screen reader',
              'contrast': {}, 'ax': {}, 'focus': {}, 'zoom': {}}
    errors = []
    context = browser.new_context(
        viewport={'width': 1440, 'height': 900},
        screen={'width': 1440, 'height': 900}, device_scale_factor=1,
        accept_downloads=True)
    page = context.new_page()
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    try:
        # Home / preview.
        page.goto(origin + '/')
        expect(page.locator('html')).to_have_attribute('lang', 'zh-CN')
        assert page.title()
        expect(page.locator('h1')).to_be_visible()
        assert page.evaluate('document.activeElement === document.body')
        home_focus = focus_sequence(page)
        report['focus']['home_tab_order'] = home_focus
        assert any(item and item['id'] == 'enter' for item in home_focus)
        assert all(item is None or item['visible'] for item in home_focus), home_focus
        # Enter toggles the preview protocol; Space swaps intervals.
        activate(page, 'button:has-text("侧向掩蔽")')
        expect(page.locator('article strong')).to_have_text(
            ['侧翼 + 中心目标', '仅有侧翼'])
        expect(page.get_by_role('button', name='单目标检测')).to_be_enabled()
        expect(page.get_by_role('button', name='侧向掩蔽')).to_be_disabled()
        activate(page, 'button:has-text("交换时段顺序")')
        expect(page.locator('article strong')).to_have_text(
            ['仅有侧翼', '侧翼 + 中心目标'])
        # Tab goes to visible focusable controls and Space activates buttons.
        swap = page.get_by_role('button', name='交换时段顺序')
        tab_to(page, swap)
        page.keyboard.press('Space')
        expect(page.locator('article strong')).to_have_text(
            ['侧翼 + 中心目标', '仅有侧翼'])
        report['focus']['preview_space_activation'] = 'ok'
        original = page.locator('#app').inner_text()
        page.screenshot(path=destination / 'a11y-home.png', full_page=True)
        check_contrast(page, 'home_preview', report['contrast'])
        report['ax']['home_preview'] = ax_summary(page)

        # Training entry (single-a).
        page.goto(origin + SPEC['url'])
        expect(page.locator('#trial-session')).to_contain_text('单图训练')
        assert page.evaluate('document.activeElement === document.body')
        entry_focus = focus_sequence(page)
        report['focus']['training_entry_tab_order'] = entry_focus
        assert any(item and item['id'] == 'enter' for item in entry_focus)
        assert all(item is None or item['visible'] for item in entry_focus)
        expect(page.locator('nav.training-entry')).to_have_attribute(
            'aria-label', '训练模式')
        links = page.locator('nav.training-entry a')
        assert links.count() == 23, links.count()
        assert page.locator('nav.training-entry a:visible').count() == 0
        names = [text.strip() for text in links.all_text_contents()]
        assert all(name.strip() for name in names)
        assert any('实验配置' in name for name in names)
        assert any('备份与恢复' in name for name in names)
        expect(page.locator('#session-phase-status')).to_have_text(
            '尚未开始 · 请先全屏校准')
        expect(page.locator('#session-result')).to_have_count(0)
        assert page.get_by_role('button', name='导出 JSON').count() == 0
        assert page.locator('#export-unavailable').count() == 0
        expect(page.locator('#session-empty-state')).to_contain_text('尚未开始')
        check_contrast(page, 'training_entry', report['contrast'])
        report['ax']['training_entry'] = ax_summary(page)

        # Invalid control state: unconfirmed start hidden/disabled, export
        # disabled and reason text. Open fullscreen calibration.
        activate(page, '#enter')
        expect(page.locator('#card-width')).to_be_focused()
        page.wait_for_function('document.hasFocus() && !!document.fullscreenElement')
        slider = page.locator('#card-width')
        expect(slider).to_have_attribute('aria-describedby', 'keys')
        assert page.evaluate(
            "() => document.querySelector('label[for=card-width]')?.innerText"
            ".includes('卡片宽度')")
        distance = page.locator('#distance')
        assert page.evaluate(
            "() => document.querySelector('label[for=distance]')?.innerText"
            ".includes('观看距离')")
        expect(distance).to_have_attribute('aria-describedby', 'hint')
        before = int(slider.input_value())
        page.keyboard.press('ArrowRight')
        expect(slider).to_have_value(str(before + 1))
        page.keyboard.press('ArrowLeft')
        expect(slider).to_have_value(str(before))
        # Invalid distance: aria-invalid + textual warning, confirm stays
        # aria-disabled and Enter does not confirm.
        page.keyboard.press('Tab')
        expect(distance).to_be_focused()
        page.keyboard.type('0')
        expect(distance).to_have_attribute('aria-invalid', 'true')
        expect(page.locator('#hint')).to_contain_text('只填大于零的毫米数字')
        confirm = page.locator('#confirm')
        expect(confirm).to_have_attribute('aria-disabled', 'true')
        page.keyboard.press('Tab')
        expect(confirm).to_be_focused()
        page.keyboard.press('Enter')
        expect(page.locator('#result')).not_to_contain_text('输入已确认')
        # Tab to restart with Space, clearing input.
        page.keyboard.press('Tab')
        expect(page.locator('#restart')).to_be_focused()
        page.keyboard.press('Space')
        expect(slider).to_be_focused()
        expect(distance).to_have_value('')
        # Adjust to 401 and confirm via Space on the confirm button.
        current = int(slider.input_value())
        for _ in range(abs(401 - current)):
            page.keyboard.press('ArrowRight' if 401 > current else 'ArrowLeft')
        page.keyboard.press('Tab')
        page.keyboard.type('500')
        page.keyboard.press('Tab')
        expect(confirm).to_be_focused()
        page.keyboard.press('Space')
        expect(page.locator('#result')).to_contain_text(
            '401 缓冲像素，视距 500 mm')
        report['focus']['calibration_arrow_enter_space'] = 'ok'
        assert focus_visible(page, '#confirm')['outlineWidth'] >= 2
        report['focus']['confirm_outline'] = focus_visible(page, '#confirm')
        check_contrast(page, 'calibration_fullscreen', report['contrast'])
        report['ax']['calibration_fullscreen'] = ax_summary(page)
        page.screenshot(path=destination / 'a11y-calibration.png',
                        full_page=True)
        # Exit fullscreen returns focus to #enter with a status message.
        tab_to(page, page.locator('#exit'))
        page.keyboard.press('Enter')
        page.wait_for_function('!document.fullscreenElement')
        expect(page.locator('#enter')).to_be_focused()
        expect(page.locator('.notice')).to_contain_text('已退出全屏')
        report['focus']['exit_returns_to_enter'] = 'ok'

        # Training + history/result focus after one stopped attempt.
        calibrate(page, dpr=1)
        practice(page, SPEC)
        activate(page, '#trial-start')
        wait_presentation(page, SPEC['kind'])
        prompt_ready(page, SPEC['kind'])
        plan = stored(page, SPEC['prefix'])[1]['trial']['plan']
        page.keyboard.press(answer_key_for(SPEC['kind'], plan, True))
        wait_stored(page, SPEC['prefix'],
                    'trial.accepted_responses === 1 && trial.attempts.length === 1')
        activate(page, '#trial-stop')
        wait_stored(page, SPEC['prefix'], 'trial.stopped === true')
        expect(page.locator('#trial-history')).to_be_focused()
        history_outline = focus_visible(page, '#trial-history')
        assert history_outline['outlineWidth'] >= 2 and history_outline['inside'], \
            history_outline
        report['focus']['trial_history_after_stop'] = history_outline
        activate(page, '#trial-history')
        page.wait_for_function('!document.fullscreenElement')
        expect(page.locator('#session-result')).to_be_focused()
        expect(page.locator('#session-result')).to_be_visible()
        assert page.locator('#session-result').get_attribute('tabindex') == '-1'
        report['focus']['exit_after_stop'] = {
            'focus': 'session-result', 'result_visible': True}
        summary = page.locator('#session-history summary').first
        tab_to(page, summary)
        expect(summary).to_be_focused()
        outline = focus_visible(page, '#session-history ol > li:first-child summary')
        assert outline['outlineWidth'] >= 1 and outline['inside'], outline
        page.keyboard.press('Enter')
        expect(page.locator('details[open]')).to_contain_text('视距 500 mm')
        page.keyboard.press('Enter')
        expect(page.locator('details[open]')).to_have_count(0)
        report['focus']['history_summary_enter'] = 'ok'
        # Download buttons are enabled, named and reachable.
        export_json = page.get_by_role('button', name='导出 JSON')
        expect(export_json).to_be_enabled()
        tab_to(page, export_json)
        expect(export_json).to_be_focused()
        check_contrast(page, 'session_history', report['contrast'])
        report['ax']['session_history'] = ax_summary(page)

        # Accessibility tree assertions.
        home_ax = report['ax']['home_preview']
        assert any(n['role'] == 'button' and n['name'] == '试用校准'
                   for n in home_ax)
        assert any(n['role'] == 'navigation' and n['name'] == '主导航'
                   for n in home_ax)
        assert any(n['role'] == 'heading' and n['name'] == '探索视觉感知'
                   for n in home_ax)
        assert any(n['role'] == 'link' and n['name'] == '进入单图练习'
                   for n in home_ax)
        train_ax = report['ax']['training_entry']
        assert not any(n['role'] == 'button' and n['name'] == '导出 JSON'
                       for n in train_ax)
        assert any(n['role'] == 'button' and n['name'] == '全屏校准'
                   for n in train_ax)
        assert any(n['role'] == 'link' and n['name'] == '返回实验大厅'
                   for n in train_ax)
        cal_ax = report['ax']['calibration_fullscreen']
        assert any(n['role'] == 'slider' and '卡片宽度' in (n['name'] or '')
                   for n in cal_ax)
        assert any(n['role'] == 'textbox' and '观看距离' in (n['name'] or '')
                   for n in cal_ax)
        assert any(n['role'] == 'status' for n in cal_ax)
        assert not errors, errors
    finally:
        context.close()

    # 200% browser zoom equivalent (720 CSS px at DPR 2, same 1440 screen) and
    # the narrow 390x844 auxiliary viewport.
    for label, width, height, dpr, screen_w, screen_h in (
            ('zoom_200', 720, 450, 2, 1440, 900),
            ('narrow_390x844', 390, 844, 1, 390, 844)):
        zcontext = browser.new_context(
            viewport={'width': width, 'height': height},
            screen={'width': screen_w, 'height': screen_h},
            device_scale_factor=dpr, accept_downloads=True)
        zpage = zcontext.new_page()
        zerrors = []
        zpage.on('pageerror', lambda exc: zerrors.append(str(exc)))
        zpage.on('console', lambda msg: zerrors.append(msg.text)
                if msg.type == 'error' else None)
        try:
            zpage.goto(origin + '/')
            zpage.wait_for_function('document.fonts.ready')
            home = zpage.evaluate("""() => ({
                inner: [innerWidth, innerHeight], dpr: devicePixelRatio,
                overflow: document.documentElement.scrollWidth - innerWidth,
                clipped: Array.from(document.querySelectorAll('button, nav a')).filter(el => {
                    const r = el.getBoundingClientRect();
                    return r.width > 0 && (r.right > innerWidth + 1 || r.left < -1);
                }).map(el => el.innerText.slice(0, 40)),
            })""")
            assert home['overflow'] <= 0, (label, home)
            assert not home['clipped'], (label, home)
            zpage.goto(origin + SPEC['url'])
            entry = zpage.evaluate("""() => ({
                overflow: document.documentElement.scrollWidth - innerWidth,
                clipped: Array.from(document.querySelectorAll('button, nav a')).filter(el => {
                    const r = el.getBoundingClientRect();
                    return r.width > 0 && (r.right > innerWidth + 1 || r.left < -1);
                }).map(el => el.innerText.slice(0, 40)),
                phase: document.querySelector('#session-phase-status')?.innerText,
            })""")
            assert entry['overflow'] <= 0, (label, entry)
            assert not entry['clipped'], (label, entry)
            # Keyboard reaches and activates the calibration entry at this size.
            activate(zpage, '#enter')
            expect(zpage.locator('#card-width')).to_be_focused()
            zpage.wait_for_function('!!document.fullscreenElement')
            focus = zpage.evaluate("""() => {
                const el = document.activeElement; const r = el.getBoundingClientRect();
                const s = getComputedStyle(el);
                return {
                    id: el.id, inside: r.top >= 0 && r.left >= 0 &&
                        r.bottom <= innerHeight + 1 && r.right <= innerWidth + 1,
                    outline: parseFloat(s.outlineWidth) || 0,
                    overflow: document.documentElement.scrollWidth - innerWidth,
                };
            }""")
            assert focus['overflow'] <= 0, (label, focus)
            assert focus['inside'], (label, focus)
            assert focus['outline'] >= 2, (label, focus)
            zpage.keyboard.press('Tab')
            zpage.keyboard.press('Tab')
            confirm_focus = zpage.evaluate("""() => {
                const el = document.activeElement; const r = el.getBoundingClientRect();
                return {id: el.id, inside: r.top >= 0 && r.left >= 0 &&
                    r.bottom <= innerHeight + 1 && r.right <= innerWidth + 1,
                    scrollX: document.documentElement.scrollWidth - innerWidth};
            }""")
            assert confirm_focus['inside'] and confirm_focus['scrollX'] <= 0, (
                label, confirm_focus)
            report['zoom'][label] = {
                'home': home, 'entry': entry,
                'calibration_first_focus': focus,
                'calibration_confirm_focus': confirm_focus,
            }
            assert not zerrors, zerrors
        finally:
            zcontext.close()
    (destination / 'a11y-report.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(f'a11y report: {destination / "a11y-report.json"}')
    print('screen_reader: NOT RUN (no real screen reader in headless WSL)')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    args.destination.mkdir(parents=True, exist_ok=True)
    with serve(args.root) as origin, headless_browser() as browser:
        run(args, browser, origin, args.destination)


if __name__ == '__main__':
    main()
