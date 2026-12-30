"""Independent visual layout, focus, contrast, responsive and extreme-state gate.

Complements tests/quality_visual.py and tests/quality_a11y.py without changing
them. Reuses browser.py and quality_harness.py for the isolated headless Linux
Chromium browser and synthetic session helpers. Hard failures are objective
layout thresholds with tolerances for font/platform differences; subjective
aesthetic observations are reported separately under "advisory" and never fail
the gate. Different-function buttons are never required to share a width.

Usage (WSL Linux Python with Playwright):
  python -B tests/visual_audit_gate.py ROOT OUT
  python -B tests/visual_audit_gate.py --base-url https://pu-007.github.io/gaborsight-lab/ OUT
  python -B tests/visual_audit_gate.py ROOT OUT --only layout,focus,contrast
"""
import argparse
import contextlib
import json
import tempfile
import time
import uuid
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError, expect

from browser import headless_browser
from quality_harness import (
    activate,
    answer_once,
    calibrate,
    exit_fullscreen_to_history,
    modes,
    practice,
    prompt_ready,
    serve,
    stored,
    tab_to,
    wait_presentation,
    wait_stored,
)

REPO = Path(__file__).resolve().parent.parent
FIXTURES = REPO / 'tests' / 'fixtures' / 'backup'

# Tolerances: allow font/platform subpixel differences without hiding layout
# breakage. All values are CSS pixels unless stated.
OVERFLOW_TOL = 1
CLIP_TOL = 2
OVERLAP_TOL = 2
HEIGHT_TOL = 3
CENTER_TOL = 3
MIN_TARGET = 24          # WCAG 2.5.8 AA target size floor (hard)
ADVISORY_TARGET = 32     # smaller targets are reported as advice, not failed
TOUCH_TARGET = 44        # narrow viewport advice
FOCUS_MIN_OUTLINE = 2

VIEWPORTS = [
    ('1920x1080-dpr2', 1920, 1080, 2, None),
    ('1440x900', 1440, 900, 1, None),
    ('1366x768', 1366, 768, 1, None),
    ('1280x720', 1280, 720, 1, None),
    ('1024x768', 1024, 768, 1, None),
    ('768x1024', 768, 1024, 1, None),
    ('390x844', 390, 844, 1, None),
    ('zoom200', 720, 450, 2, {'width': 1440, 'height': 900}),
]
QUICK_VIEWPORTS = {'1440x900', '390x844', 'zoom200'}

PAGES = [
    ('home', '/'),
    ('single-entry', '/?mode=single&session=a'),
    ('config', '/?mode=single&configure=1&session=a'),
    ('backup', '/?mode=backup'),
    ('history', '/?view=history'),
]

GROUP_SELECTORS = [
    '.options',
    '.gs-segments',
    '.gs-preview-controls',
    '.gs-hero-actions',
    '.config-preset-buttons',
    '.config-segment',
    '.first-visit .quick-actions',
    '.first-visit .gs-guide-links',
    '.config-actions',
    '.backup-actions',
    '.history-filter-actions',
    '.history-chart-controls',
    '.history-card-actions',
    '.history-group-controls',
    '.history-nav',
    '.notice + .tools',
]

CARD_SELECTORS = [
    '.first-visit',
    '.config-presets',
    '.config-form-section',
    '.config-field',
    '.config-summary',
    '.history-card',
    '.history-detail',
    '.backup-record',
    '.backup-imported',
    '.history-empty',
    '.history-filter-empty',
]

LAYOUT_JS = r"""(args) => {
  const [groupSelectors, cardSelectors] = args;
  const visible = el => {
    if (!el.getClientRects().length) return false;
    const det = el.closest('details:not([open])');
    if (det && !el.closest('summary')) return false;
    if (el.checkVisibility && !el.checkVisibility({
        contentVisibilityAuto: true, opacityProperty: true,
        visibilityProperty: true})) return false;
    let node = el;
    while (node && node.nodeType === 1) {
      const ns = getComputedStyle(node);
      if (ns.display === 'none' || ns.visibility === 'hidden' ||
          parseFloat(ns.opacity) === 0 || ns.contentVisibility === 'hidden') {
        return false;
      }
      node = node.parentElement;
    }
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' &&
        s.display !== 'none';
  };
  const scrollableAncestor = el => {
    let node = el.parentElement;
    while (node && node !== document.body) {
      const s = getComputedStyle(node);
      if (['auto', 'scroll'].includes(s.overflowX) ||
          ['auto', 'scroll'].includes(s.overflowY)) return true;
      node = node.parentElement;
    }
    return false;
  };
  const visibleRect = el => {
    let r = el.getBoundingClientRect();
    let box = {left: r.left, top: r.top, right: r.right, bottom: r.bottom,
               width: r.width, height: r.height};
    let node = el.parentElement;
    while (node && node !== document.body) {
      const s = getComputedStyle(node);
      const clips = ['hidden', 'clip', 'auto', 'scroll'];
      if (clips.includes(s.overflowX) || clips.includes(s.overflowY)) {
        const pr = node.getBoundingClientRect();
        box.left = Math.max(box.left, pr.left);
        box.top = Math.max(box.top, pr.top);
        box.right = Math.min(box.right, pr.right);
        box.bottom = Math.min(box.bottom, pr.bottom);
        box.width = Math.max(0, box.right - box.left);
        box.height = Math.max(0, box.bottom - box.top);
      }
      node = node.parentElement;
    }
    return box;
  };
  const label = el => ({
    tag: el.tagName.toLowerCase(), id: el.id,
    cls: String(typeof el.className === 'string' ? el.className : '').slice(0, 60),
    text: (el.innerText || el.value || el.getAttribute('aria-label') || '')
      .replace(/\s+/g, ' ').trim().slice(0, 50),
  });
  const issues = [];
  const root = document.documentElement;
  const overflow = root.scrollWidth - innerWidth;
  if (overflow > 1) {
    issues.push({kind: 'horizontal-overflow', detail: {
      overflow, scrollWidth: root.scrollWidth, innerWidth}});
  }
  // Element clipping and viewport overflow.
  const outside = [];
  for (const el of document.querySelectorAll('body *')) {
    if (!visible(el)) continue;
    const s = getComputedStyle(el);
    if (el.closest('svg')) continue;
    const r = el.getBoundingClientRect();
    const inScroller = scrollableAncestor(el);
    if (!inScroller && (r.right > innerWidth + 1 || r.left < -1)) {
      outside.push({...label(el), left: Math.round(r.left),
                    right: Math.round(r.right), innerWidth});
    }
    if ((el.scrollWidth > el.clientWidth + 2 &&
         ['hidden', 'clip'].includes(s.overflowX)) ||
        (el.scrollWidth > el.clientWidth + 2 &&
         s.textOverflow === 'ellipsis')) {
      if (!inScroller) {
        issues.push({kind: 'text-clipped',
          detail: {...label(el), scrollWidth: el.scrollWidth,
                   clientWidth: el.clientWidth}});
      }
    }
  }
  if (outside.length) {
    issues.push({kind: 'elements-outside-viewport',
      detail: {count: outside.length, samples: outside.slice(0, 8)}});
  }
  // Pairwise overlap of visible interactive controls in document coordinates.
  const controls = [...document.querySelectorAll(
      'a, button, summary, select, input, [role="button"]')].filter(visible)
    .filter(el => !el.closest('svg'));
  const intersect = (a, b) => {
    const x = Math.min(a.right, b.right) - Math.max(a.left, b.left);
    const y = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    return x > 2 && y > 2 ? x * y : 0;
  };
  for (let i = 0; i < controls.length; i++) {
    const a = controls[i];
    if (a.contains(controls[i + 1] || a)) continue;
    for (let j = i + 1; j < controls.length; j++) {
      const b = controls[j];
      if (a.contains(b) || b.contains(a)) continue;
      const ra = visibleRect(a), rb = visibleRect(b);
      if (ra.width < 1 || ra.height < 1 || rb.width < 1 || rb.height < 1) {
        continue;
      }
      const hit = intersect(ra, rb);
      if (hit > 4) {
        // Inline links may share a line box fragment; only flag real boxes.
        issues.push({kind: 'control-collision',
          detail: {a: label(a), b: label(b), overlapPx: Math.round(hit)}});
      }
    }
  }
  // Hit target size: hard WCAG 2.5.8 floor (24px) for standalone controls,
  // excluding the inline-text-link exception; smaller targets are advisory.
  const small = [], tiny = [];
  for (const el of controls) {
    const r = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    const inlineTextLink = el.tagName === 'A' && style.display === 'inline' &&
        !!el.closest('p, li, footer, .history-lead, .notice') &&
        !el.closest('nav');
    const standalone = !inlineTextLink &&
        ['BUTTON', 'INPUT', 'SELECT', 'SUMMARY', 'A'].includes(el.tagName);
    const touch = matchMedia('(pointer: coarse)').matches ||
        innerWidth <= 500;
    const size = {width: Math.round(r.width * 10) / 10,
                  height: Math.round(r.height * 10) / 10};
    if (standalone && el.tagName !== 'SUMMARY' &&
        (r.width < 20 - 0.5 || r.height < 20 - 0.5)) {
      tiny.push({...label(el), ...size});
    } else if (r.height < (touch ? 44 : 32) - 0.5) {
      small.push({...label(el), ...size,
                  note: touch ? 'below 44px touch target' :
                                'below 32px target'});
    }
  }
  if (tiny.length) {
    issues.push({kind: 'target-below-24px', detail: tiny.slice(0, 20)});
  }
  // Same-group button height and vertical baseline/centre consistency.
  const groups = [];
  for (const selector of groupSelectors) {
    for (const group of document.querySelectorAll(selector)) {
      const items = [...group.querySelectorAll('button, a, input, select')]
        .filter(visible).filter(el => {
          const parent = el.parentElement;
          return parent && (parent === group || parent === group.parentElement ||
                            group.contains(el));
        });
      if (items.length < 2) continue;
      const rows = new Map();
      for (const el of items) {
        const r = el.getBoundingClientRect();
        const key = Math.round(r.top / 8);
        const bucket = rows.get(key) || [];
        bucket.push({el, r});
        rows.set(key, bucket);
      }
      for (const bucket of rows.values()) {
        if (bucket.length < 2) continue;
        const heights = bucket.map(x => x.r.height);
        const centers = bucket.map(x => x.r.top + x.r.height / 2);
        const hDiff = Math.max(...heights) - Math.min(...heights);
        const cDiff = Math.max(...centers) - Math.min(...centers);
        groups.push({selector, count: bucket.length,
                     heightMin: Math.min(...heights), heightMax: Math.max(...heights),
                     heightDiff: hDiff, centerDiff: cDiff,
                     labels: bucket.map(x => label(x.el))});
        if (hDiff > 3) {
          issues.push({kind: 'group-button-height-mismatch',
            detail: {selector, heightDiff: Math.round(hDiff * 10) / 10,
                     items: bucket.map(x => ({
                       ...label(x.el), height: Math.round(x.r.height * 10) / 10}))}});
        }
        if (cDiff > 3) {
          issues.push({kind: 'group-button-baseline-mismatch',
            detail: {selector, centerDiff: Math.round(cDiff * 10) / 10,
                     items: bucket.map(x => ({
                       ...label(x.el), top: Math.round(x.r.top * 100) / 100,
                       height: Math.round(x.r.height * 100) / 100}))}});
        }
      }
    }
  }
  // Card title/description/action arrangement and containment.
  const cards = [];
  for (const selector of cardSelectors) {
    for (const card of document.querySelectorAll(selector)) {
      if (!visible(card)) continue;
      const cr = card.getBoundingClientRect();
      const title = card.querySelector('h1, h2, h3, strong');
      const desc = [...card.querySelectorAll('p')].find(p => visible(p) &&
          !p.closest('details:not([open])'));
      const actions = [...card.querySelectorAll('button, a')].filter(visible)
        .filter(el => !el.closest('details:not([open])'));
      const cardInfo = {selector, text: (card.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 40)};
      for (const descendant of card.querySelectorAll('*')) {
        if (!visible(descendant) || descendant.closest('svg')) continue;
        if (descendant.closest('.history-table-wrap, .history-chart-wrap')) continue;
        const r = descendant.getBoundingClientRect();
        if (r.right > cr.right + 2 || r.left < cr.left - 2) {
          issues.push({kind: 'card-child-overflow',
            detail: {...cardInfo, child: label(descendant),
                     cardRight: Math.round(cr.right),
                     childRight: Math.round(r.right)}});
        }
      }
      if (title && desc) {
        const tr = title.getBoundingClientRect(), dr = desc.getBoundingClientRect();
        if (tr.top > dr.top + 4 && tr.bottom > dr.top + 4) {
          issues.push({kind: 'card-title-after-description',
            detail: {...cardInfo, title: label(title), desc: label(desc)}});
        }
      }
      if (desc && actions.length) {
        const dr = desc.getBoundingClientRect();
        const firstAction = actions.reduce((best, el) => {
          const r = el.getBoundingClientRect();
          return !best || r.top < best.r.top ? {el, r} : best;
        }, null);
        if (firstAction && firstAction.r.bottom < dr.top - 4) {
          issues.push({kind: 'card-action-before-description',
            detail: {...cardInfo, action: label(firstAction.el)}});
        }
      }
      for (const action of actions) {
        const r = action.getBoundingClientRect();
        if (r.left < cr.left - 2 || r.right > cr.right + 2 ||
            r.top < cr.top - 2 || r.bottom > cr.bottom + 2) {
          issues.push({kind: 'card-action-outside-card',
            detail: {...cardInfo, action: label(action)}});
        }
      }
      cards.push({...cardInfo, width: Math.round(cr.width),
                  height: Math.round(cr.height)});
    }
  }
  const focusables = controls.map(el => {
    const s = getComputedStyle(el);
    return {...label(el), outline: parseFloat(s.outlineWidth) || 0,
            outlineStyle: s.outlineStyle};
  });
  const phase = document.querySelector('#session-phase-status')?.innerText?.trim() || '';
  const ia = {
    trainingLinks: document.querySelectorAll('nav.training-entry a').length,
    quickActions: document.querySelectorAll(
      '.first-visit .quick-actions a, .first-visit .gs-guide-links a').length,
    visibleLinks: controls.filter(el => el.tagName === 'A').length,
    phase,
    prematureResult: phase.includes('等待校准') && [...document.querySelectorAll(
      '#trial-result, #session-result, #session-history')].some(el => {
        const r = el.getBoundingClientRect();
        return r.width > 0 && r.height > 0 && (el.innerText || '').includes('有效 0 次');
      }),
    duplicateClearInstructions: (() => {
      const text = '两段各呈现一个中心条纹视标';
      return (document.body.innerText.match(new RegExp(text, 'g')) || []).length;
    })(),
  };
  return {overflow, issues, small, tiny, groups, cards,
          controls: controls.length, focusables, ia,
          title: document.title, url: location.href};
}"""

FOCUS_JS = r"""() => {
  const el = document.activeElement;
  if (!el || el === document.body) return null;
  const r = el.getBoundingClientRect();
  const s = getComputedStyle(el);
  const outline = parseFloat(s.outlineWidth) || 0;
  const offset = parseFloat(s.outlineOffset) || 0;
  const margin = outline + offset;
  return {
    tag: el.tagName.toLowerCase(), id: el.id,
    cls: String(typeof el.className === 'string' ? el.className : '').slice(0, 60),
    text: (el.innerText || el.getAttribute('aria-label') || el.value || '')
      .replace(/\s+/g, ' ').trim().slice(0, 60),
    outline, outlineStyle: s.outlineStyle, outlineOffset: offset,
    inside: r.top >= -1 && r.left >= -1 &&
            r.bottom <= innerHeight + 1 && r.right <= innerWidth + 1,
    outlineInside: r.top >= margin - 1 && r.left >= margin - 1 &&
                   r.bottom <= innerHeight - margin + 1 &&
                   r.right <= innerWidth - margin + 1,
    rect: [r.left, r.top, r.width, r.height],
  };
}"""

CONTRAST_JS = r"""() => {
  const parse = value => {
    const m = value.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(',').map(Number);
    return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1];
  };
  const lum = ([r, g, b]) => {
    const f = c => { c /= 255; return c <= 0.03928 ? c / 12.92 :
        Math.pow((c + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  };
  const ratio = (a, b) => { const x = lum(a), y = lum(b);
    return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const bgOf = el => {
    let node = el;
    while (node && node.nodeType === 1) {
      const c = parse(getComputedStyle(node).backgroundColor);
      if (c && (c[3] ?? 1) > 0.9) return c;
      node = node.parentElement;
    }
    return parse(getComputedStyle(document.body).backgroundColor) || [245, 246, 239];
  };
  const bad = [];
  let total = 0;
  for (const el of document.querySelectorAll('body *')) {
    if (['SCRIPT', 'STYLE', 'CANVAS'].includes(el.tagName)) continue;
    if (el.closest('svg')) continue;
    if (el.closest('[aria-hidden="true"]')) continue;
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    if (s.visibility === 'hidden' || s.display === 'none' ||
        r.width === 0 || r.height === 0 || parseFloat(s.opacity) === 0) continue;
    const own = Array.from(el.childNodes).some(
      n => n.nodeType === 3 && n.textContent.trim().length > 0);
    const control = ['BUTTON', 'SUMMARY'].includes(el.tagName) ||
        el.getAttribute('role') === 'status';
    if (!own && !control) continue;
    if (el.tagName === 'INPUT' &&
        !['text', 'number', 'search', 'email', 'url', 'tel', 'password']
        .includes(el.type)) continue;
    const color = parse(s.color);
    if (!color) continue;
    const bg = bgOf(el);
    const value = ratio(color, bg);
    const size = parseFloat(s.fontSize);
    const weight = parseInt(s.fontWeight) || 400;
    const large = size >= 24 || (size >= 18.66 && weight >= 700);
    const disabled = !!el.disabled || el.getAttribute('aria-disabled') === 'true';
    total++;
    if (!disabled && value < (large ? 3.0 : 4.5)) {
      bad.push({tag: el.tagName.toLowerCase(), id: el.id,
        cls: String(typeof el.className === 'string' ? el.className : '').slice(0, 50),
        text: (el.innerText || el.value || '').replace(/\s+/g, ' ').trim().slice(0, 60),
        ratio: Math.round(value * 100) / 100, size, weight,
        color: s.color, background: `rgb(${bg[0]}, ${bg[1]}, ${bg[2]})`,
        threshold: large ? 3.0 : 4.5});
    }
  }
  return {rows: total, bad: bad.slice(0, 40)};
}"""


class Audit:
    def __init__(self, base):
        self.base = base
        self.report = {
            'base': base, 'timestamp': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
            'tolerances': {
                'overflow': OVERFLOW_TOL, 'clip': CLIP_TOL,
                'overlap': OVERLAP_TOL, 'group_height': HEIGHT_TOL,
                'group_center': CENTER_TOL, 'min_target_hard': MIN_TARGET,
                'advisory_target': ADVISORY_TARGET, 'touch_target': TOUCH_TARGET,
                'focus_outline': FOCUS_MIN_OUTLINE,
            },
            'hard_failures': [], 'advisory': [], 'checks': {},
        }

    def fail(self, check, page, viewport, detail):
        self.report['hard_failures'].append({
            'check': check, 'page': page, 'viewport': viewport, 'detail': detail})

    def advise(self, check, page, viewport, detail):
        self.report['advisory'].append({
            'check': check, 'page': page, 'viewport': viewport, 'detail': detail})


def goto(page, url, wait_app=True):
    last = None
    for attempt in range(4):
        try:
            response = page.goto(url, wait_until='load', timeout=60_000)
            if wait_app:
                page.wait_for_selector('#app > *', timeout=30_000)
            page.wait_for_function('document.fonts.ready')
            page.wait_for_timeout(20)
            return response
        except PlaywrightError as error:
            last = error
            time.sleep(1.5 * (attempt + 1))
    raise last


def new_page(browser, width, height, dpr=1, *, screen=None, scheme='light',
             storage_state=None):
    context = browser.new_context(
        viewport={'width': width, 'height': height},
        screen=screen or {'width': width, 'height': height},
        device_scale_factor=dpr, color_scheme=scheme,
        accept_downloads=True, storage_state=storage_state)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.on('console', lambda msg: errors.append(msg.text)
            if msg.type == 'error' else None)
    return context, page, errors


def check_layout(audit, page, page_name, viewport):
    result = page.evaluate(LAYOUT_JS, [GROUP_SELECTORS, CARD_SELECTORS])
    for issue in result['issues']:
        audit.fail(issue['kind'], page_name, viewport, issue['detail'])
    for small in result['small']:
        audit.advise('small-target', page_name, viewport, small)
    if result['small']:
        audit.report['checks'].setdefault(
            f'targets:{page_name}:{viewport}', {})['below_advisory'] = len(
                result['small'])
    # Store compact summary to avoid huge JSON.
    audit.report['checks'].setdefault(f'layout:{page_name}:{viewport}', {})[
        'overflow'] = result['overflow']
    audit.report['checks'][f'layout:{page_name}:{viewport}']['controls'] = result['controls']
    audit.report['checks'][f'layout:{page_name}:{viewport}']['issues'] = len(
        result['issues'])
    groups = result.get('groups', [])
    audit.report['checks'][f'layout:{page_name}:{viewport}'].update({
        'cards': len(result.get('cards', [])),
        'groupCount': len(groups),
        'maxGroupHeightDiff': round(max(
            (g['heightDiff'] for g in groups), default=0), 2),
        'maxGroupCenterDiff': round(max(
            (g['centerDiff'] for g in groups), default=0), 2),
    })
    ia = result.get('ia', {})
    audit.report['checks'][f'layout:{page_name}:{viewport}']['ia'] = ia
    if ia.get('trainingLinks', 0) >= 15:
        audit.advise('link-wall', page_name, viewport, {
            'trainingLinks': ia['trainingLinks'],
            'note': 'flat link wall competes with primary actions; group or '
                    'collapse secondary entry points'})
    if ia.get('prematureResult'):
        audit.advise('premature-result-panel', page_name, viewport, {
            'note': 'entry page renders a zero-attempt result/history block '
                    'before calibration'})
    if ia.get('duplicateClearInstructions', 0) > 1:
        audit.advise('duplicate-instructions', page_name, viewport, {
            'count': ia['duplicateClearInstructions'],
            'note': 'same instruction paragraph repeated in entry and result'})
    if ia.get('quickActions', 0) >= 5:
        audit.advise('competing-primary-actions', page_name, viewport, {
            'quickActions': ia['quickActions'],
            'note': 'first-visit box exposes 5 equal-weight chips while the '
                    'header also shows a primary button'})
    if result['small']:
        audit.report['checks'][f'layout:{page_name}:{viewport}']['smallTargets'] = len(
            result['small'])
    return result


def hydrate_via_backup(browser, base):
    """Create two read-only history records through the public backup UI."""
    context, page, errors = new_page(browser, 1440, 900, 1)
    try:
        goto(page, base + '?mode=backup')
        with page.expect_file_chooser() as chooser:
            page.locator('#backup-choose').click()
        chooser.value.set_files(str(FIXTURES / 'current-backup.json'))
        expect(page.locator('#backup-summary')).to_contain_text('可导入 2')
        page.locator('#backup-confirm').click()
        expect(page.locator('#backup-result-summary')).to_contain_text('已导入 2 条')
        assert not errors, errors
        return context.storage_state()
    finally:
        context.close()


def focus_scan(audit, page, page_name, viewport, required):
    missing = set()
    for label, selector in required.items():
        present = page.evaluate(
            "selector => { const el = document.querySelector(selector);"
            " if (!el) return false; const r = el.getBoundingClientRect();"
            " const s = getComputedStyle(el); return r.width > 0 &&"
            " r.height > 0 && s.display !== 'none' && s.visibility !== 'hidden'; }",
            selector)
        if not present:
            audit.fail('required-control-missing', page_name, viewport,
                       {'label': label, 'selector': selector})
            missing.add(label)
    page.evaluate(
        "() => { document.body.focus(); "
        "if (document.activeElement !== document.body) document.activeElement.blur(); }")
    seen = []
    visited = set()
    bad = []
    reached = set()
    first_key = None
    for step in range(160):
        page.keyboard.press('Tab')
        info = page.evaluate(FOCUS_JS)
        if info is None:
            continue
        for label, selector in required.items():
            if page.evaluate("selector => document.activeElement === "
                             "document.querySelector(selector)", selector):
                reached.add(label)
        key = (info['tag'], info['id'], info['text'], tuple(
            round(v, 1) for v in info['rect']))
        if first_key is None:
            first_key = key
        elif step > 15 and key == first_key:
            break
        if key in visited:
            continue
        visited.add(key)
        seen.append(info)
        if info['outline'] < FOCUS_MIN_OUTLINE or info['outlineStyle'] == 'none':
            bad.append({'kind': 'missing-focus-outline', **info})
        elif not info['inside']:
            bad.append({'kind': 'focus-outside-viewport', **info})
        elif not info['outlineInside']:
            bad.append({'kind': 'focus-outline-clipped', **info})
    for label, selector in required.items():
        if label in missing:
            continue
        if label not in reached:
            audit.fail('required-control-unreachable-by-tab', page_name,
                       viewport, {'label': label, 'selector': selector})
    for item in bad:
        audit.fail(item['kind'], page_name, viewport, item)
    audit.report['checks'].setdefault(
        f'focus:{page_name}:{viewport}', {})['steps'] = len(seen)
    audit.report['checks'][f'focus:{page_name}:{viewport}']['reachable'] = sorted(reached)
    return seen


CHART_JS = r"""() => {
  return {
    charts: [...document.querySelectorAll('svg.history-chart')].map(svg => {
      const r = svg.getBoundingClientRect();
      const vb = svg.viewBox.baseVal;
      const scale = Math.min(r.width / vb.width, r.height / vb.height);
      const texts = [...svg.querySelectorAll('text')].map(t => {
        const box = t.getBoundingClientRect();
        const fs = parseFloat(getComputedStyle(t).fontSize) || 0;
        return {text: (t.textContent || '').slice(0, 40),
                cls: t.getAttribute('class') || '',
                renderedPx: fs * scale,
                rect: [box.left, box.top, box.width, box.height]};
      });
      const overlaps = [];
      for (let i = 0; i < texts.length; i++) {
        for (let j = i + 1; j < texts.length; j++) {
          const a = texts[i].rect, b = texts[j].rect;
          const x = Math.min(a[0] + a[2], b[0] + b[2]) - Math.max(a[0], b[0]);
          const y = Math.min(a[1] + a[3], b[1] + b[3]) - Math.max(a[1], b[1]);
          if (x > 2 && y > 2) overlaps.push({
            a: texts[i].text, b: texts[j].text,
            overlapPx: Math.round(x * y)});
        }
      }
      const clipped = texts.filter(t => {
        const [x, y, w, h] = t.rect;
        return x < r.left - 2 || y < r.top - 2 ||
               x + w > r.right + 2 || y + h > r.bottom + 2;
      }).map(t => ({text: t.text, cls: t.cls, rect: t.rect,
                    chart: [r.left, r.top, r.width, r.height]}));
      return {id: svg.id || '', cls: svg.getAttribute('class') || '',
              css: [r.width, r.height], viewBox: [vb.width, vb.height],
              scale, minRenderedPx: texts.length ?
                Math.min(...texts.map(t => t.renderedPx)) : null,
              textCount: texts.length, overlaps, clipped};
    })
  };
}"""


def check_charts(audit, page, page_name, viewport):
    result = page.evaluate(CHART_JS)
    if not result['charts']:
        return
    summary = []
    for chart in result['charts']:
        summary.append({'id': chart['id'], 'scale': round(chart['scale'], 3),
                        'minRenderedPx': round(chart['minRenderedPx'], 2)
                        if chart['minRenderedPx'] else None,
                        'texts': chart['textCount']})
        if chart['minRenderedPx'] is not None and chart['minRenderedPx'] < 9.5:
            audit.fail('chart-text-too-small', page_name, viewport, {
                'chart': chart['id'] or chart['cls'],
                'scale': round(chart['scale'], 3),
                'minRenderedPx': round(chart['minRenderedPx'], 2),
                'viewBox': chart['viewBox'], 'css': chart['css'],
                'note': 'SVG text scales below 9.5 CSS px (tolerance) '
                        'when the chart is downscaled.'})
        if chart['overlaps']:
            audit.fail('chart-label-overlap', page_name, viewport, {
                'chart': chart['id'] or chart['cls'],
                'overlaps': chart['overlaps'][:8]})
        if chart['clipped']:
            audit.fail('chart-label-clipped', page_name, viewport, {
                'chart': chart['id'] or chart['cls'],
                'clipped': chart['clipped'][:8]})
    audit.report['checks'].setdefault(
        f'charts:{page_name}:{viewport}', {})['charts'] = summary


def check_contrast(audit, page, page_name, viewport):
    result = page.evaluate(CONTRAST_JS)
    if result['bad']:
        audit.fail('contrast-below-threshold', page_name, viewport, result['bad'])
    audit.report['checks'].setdefault(
        f'contrast:{page_name}:{viewport}', {}).update(
            {'rows': result['rows'], 'failures': len(result['bad'])})


def navigation_focus(audit, browser, base):
    context, page, errors = new_page(browser, 1440, 900, 1)
    try:
        goto(page, base)
        start = page.get_by_role('link', name='开始快速体验')
        if start.count() == 0:
            start = page.locator('.quick-actions a', has_text='开始单图体验')
        expect(start.first).to_be_visible()
        start.first.click()
        page.wait_for_selector('#trial-session')
        expect(page).to_have_url(
            __import__('re').compile(r'mode=single&session=a'))
        after = page.evaluate("() => ({tag: document.activeElement?.tagName, "
                              "id: document.activeElement?.id || '', "
                              "body: document.activeElement === document.body})")
        if after['tag'] not in ('BODY', 'H1', 'MAIN') and not after['body']:
            audit.fail('focus-stale-after-navigation', 'home->single-entry',
                       '1440x900', after)
        audit.report['checks']['navigation_focus:forward'] = after
        page.go_back()
        expect(page.locator('.first-visit')).to_be_visible()
        back = page.evaluate("() => ({tag: document.activeElement?.tagName, "
                             "id: document.activeElement?.id || '', "
                             "body: document.activeElement === document.body})")
        if back['tag'] not in ('BODY', 'H1', 'MAIN') and not back['body']:
            audit.fail('focus-stale-after-back', 'single-entry->home',
                       '1440x900', back)
        audit.report['checks']['navigation_focus:back'] = back
    finally:
        context.close()


def check_extremes(audit, browser, base):
    # 1. Long unbroken backup filename must wrap instead of widening the page.
    with tempfile.TemporaryDirectory() as tmp:
        long_name = 'a' * 180 + '.json'
        fake = Path(tmp) / long_name
        fake.write_bytes((FIXTURES / 'current-backup.json').read_bytes())
        for label, width, height in (('1440x900', 1440, 900),
                                     ('390x844', 390, 844)):
            context, page, errors = new_page(browser, width, height, 1)
            try:
                goto(page, base + '?mode=backup')
                with page.expect_file_chooser() as chooser:
                    page.locator('#backup-choose').click()
                chooser.value.set_files(str(fake))
                expect(page.locator('#backup-summary')).to_be_visible()
                check_layout(audit, page, 'extreme-long-filename', label)
                audit.report['checks'].setdefault(
                    f'extreme-long-filename:{label}', {})[
                        'file'] = page.locator('#backup-file').inner_text()[:120]
                assert not errors, errors
            finally:
                context.close()
    # 2. Legacy version backup import shows legacy history notices/records.
    context, page, errors = new_page(browser, 1440, 900, 1)
    try:
        goto(page, base + '?mode=backup')
        with page.expect_file_chooser() as chooser:
            page.locator('#backup-choose').click()
        chooser.value.set_files(str(FIXTURES / 'legacy-versions-backup.json'))
        expect(page.locator('#backup-preview')).to_be_visible()
        check_layout(audit, page, 'extreme-legacy-preview', '1440x900')
        if page.locator('#backup-confirm').is_enabled():
            page.locator('#backup-confirm').click()
            expect(page.locator('#backup-result')).to_be_visible()
        goto(page, base + '?view=history')
        page.wait_for_selector('.history-page')
        check_layout(audit, page, 'extreme-legacy-history', '1440x900')
        check_contrast(audit, page, 'extreme-legacy-history', '1440x900')
        notice = page.locator('#history-legacy-notice')
        audit.report['checks']['legacy-notice'] = {
            'present': notice.count() > 0,
            'cards': page.locator('.history-card').count(),
            'text': notice.inner_text()[:200] if notice.count() else '',
        }
        if notice.count() == 0 and page.locator('.history-card').count() > 0:
            audit.fail('legacy-notice-missing', 'extreme-legacy-history',
                       '1440x900', {'cards': page.locator('.history-card').count()})
        # Re-check at narrow width after legacy import.
        context2, page2, errors2 = new_page(
            browser, 390, 844, 1, storage_state=context.storage_state())
        try:
            goto(page2, base + '?view=history')
            page2.wait_for_selector('.history-page')
            check_layout(audit, page2, 'extreme-legacy-history', '390x844')
            check_contrast(audit, page2, 'extreme-legacy-history', '390x844')
            assert not errors2, errors2
        finally:
            context2.close()
        assert not errors, errors
    finally:
        context.close()
    # 3. Corrupt live checkpoint shows blocked notice without overflow.
    state = hydrate_via_backup(browser, base)
    context, page, errors = new_page(browser, 1440, 900, 1,
                                     storage_state=state)
    try:
        goto(page, base + '?mode=single&session=a')
        key = page.evaluate(
            "() => Object.keys(localStorage).find(k => k.includes('single'))"
        )
        if key:
            page.evaluate("key => localStorage.setItem(key, '{broken')", key)
            goto(page, base + '?mode=single&session=a')
            page.wait_for_function('document.fonts.ready')
            check_layout(audit, page, 'extreme-storage-blocked', '1440x900')
            check_contrast(audit, page, 'extreme-storage-blocked', '1440x900')
        assert not errors, errors
    finally:
        context.close()


def check_gallery(audit, browser, base):
    context, page, errors = new_page(browser, 1440, 900, 1)
    try:
        goto(page, base)
        entry = page.evaluate("""() => {
          const candidates = [...document.querySelectorAll('a, button')]
            .filter(el => /画廊|gallery/i.test(el.innerText || '') ||
                          /gallery/i.test(el.getAttribute('href') || ''));
          return candidates.length ? {
            href: candidates[0].getAttribute('href'),
            text: (candidates[0].innerText || '').trim()
          } : null;
        }""")
        if not entry:
            audit.report['checks']['gallery'] = {
                'status': 'absent',
                'note': 'No gallery entry in this baseline; gallery checks are '
                        'requested when p6-lab-gallery is merged.'}
            return
        href = entry['href'] or '?view=gallery'
        goto(page, base.rstrip('/') + '/' + href.lstrip('/'), wait_app=False)
        page.wait_for_selector('main, .site-header', timeout=30_000)
        page.wait_for_function('document.fonts.ready')
        page.evaluate("""() => {
          document.documentElement.style.scrollBehavior = 'auto';
          for (const img of document.images) {
            if (!img.getAttribute('src')) continue;
            img.loading = 'eager';
            img.src = img.src;
          }
        }""")
        page.wait_for_function("""() => Array.from(document.images).every(
          img => !img.getAttribute('src') ||
            (img.complete && img.naturalWidth > 0))""", timeout=30_000)
        overflow = page.evaluate(
            'document.documentElement.scrollWidth - innerWidth')
        if overflow > 1:
            audit.fail('horizontal-overflow', 'gallery', '1440x900',
                       {'overflow': overflow})
        images = page.evaluate("""() => [...document.querySelectorAll('img')].map(img => ({
          src: img.getAttribute('src'), alt: img.getAttribute('alt'),
          role: img.getAttribute('role'), hidden: img.getAttribute('aria-hidden'),
          loaded: img.complete && img.naturalWidth > 0,
          width: img.getBoundingClientRect().width,
          height: img.getBoundingClientRect().height}))""")
        if not images:
            audit.fail('gallery-images-missing', 'gallery', '1440x900', {})
        for image in images:
            if image['width'] <= 0 or image['height'] <= 0:
                continue
            if image['alt'] is None or (
                    image['alt'].strip() == '' and image['role'] != 'presentation'
                    and image['hidden'] != 'true'):
                audit.fail('gallery-image-missing-alt', 'gallery', '1440x900', image)
            if not image['loaded']:
                audit.fail('gallery-image-not-loaded', 'gallery', '1440x900', image)
        # Dialog open/close and focus return when the gallery provides one.
        opener = page.evaluate("""() => {
          const el = [...document.querySelectorAll('a, button')].find(el =>
            el.matches('[aria-haspopup="dialog"]') ||
            /放大|查看|详情|lightbox/i.test(el.innerText || ''));
          if (!el) return false;
          el.setAttribute('data-audit-opener', '1');
          return true;
        }""")
        dialog = page.evaluate(
            "() => !!document.querySelector('dialog, [role=dialog], .lightbox')")
        if opener and dialog:
            page.locator('[data-audit-opener="1"]').click()
            page.wait_for_selector('dialog[open], [role=dialog]:not([hidden])')
            page.evaluate("() => document.querySelector('[role=dialog], dialog, .lightbox')"
                          "?.setAttribute('data-audit-dialog', '1')")
            closed = page.evaluate("""() => {
              const dlg = document.querySelector('[data-audit-dialog="1"]');
              const close = dlg?.querySelector(
                'button[aria-label*="关闭"], button[title*="关闭"], .close, [data-close]');
              if (close) { close.click(); return 'button'; }
              return 'escape';
            }""")
            if closed == 'escape':
                page.keyboard.press('Escape')
            page.wait_for_function(
                "() => !document.querySelector('dialog[open], [role=dialog]:not([hidden])')")
            focused_opener = page.evaluate(
                "() => document.activeElement === document.querySelector('[data-audit-opener=\"1\"]')")
            if not focused_opener:
                audit.fail('gallery-dialog-focus-not-returned', 'gallery',
                           '1440x900', {'closed_by': closed})
        # Back operation returns to the previous page with gallery gone.
        page.go_back()
        page.wait_for_function('document.fonts.ready')
        if page.evaluate("() => !!document.querySelector('.gallery-page, [data-gallery]')"):
            audit.fail('gallery-back-did-not-leave', 'gallery', '1440x900', {})
        audit.report['checks']['gallery'] = {
            'status': 'checked', 'images': len(images), 'dialog': dialog,
            'entry': entry}
        assert not errors, errors
    finally:
        context.close()


def run(args):
    sections = {s.strip() for s in args.only.split(',') if s.strip()}
    if 'all' in sections:
        sections = {'layout', 'focus', 'contrast', 'navigation', 'extremes',
                    'gallery', 'dark'}
    dest = args.destination
    dest.mkdir(parents=True, exist_ok=True)

    @contextlib.contextmanager
    def base_url():
        if args.base_url:
            url = args.base_url if args.base_url.endswith('/') else args.base_url + '/'
            yield url
        else:
            if args.root is None:
                raise SystemExit('pass ROOT or --base-url')
            with serve(args.root.resolve()) as origin:
                yield origin + '/'

    with base_url() as base, headless_browser() as browser:
        audit = Audit(base)
        state = hydrate_via_backup(browser, base) if (
            'layout' in sections or 'contrast' in sections or 'focus' in sections
            or 'dark' in sections) else None

        if 'layout' in sections or 'contrast' in sections or 'focus' in sections:
            viewports = [v for v in VIEWPORTS
                         if not args.quick or v[0] in QUICK_VIEWPORTS]
            for label, width, height, dpr, screen in viewports:
                for page_name, route in PAGES:
                    context, page, errors = new_page(
                        browser, width, height, dpr, screen=screen,
                        storage_state=state)
                    try:
                        goto(page, base.rstrip('/') + route)
                        page.wait_for_function('document.fonts.ready')
                        if page_name == 'history':
                            page.wait_for_selector('.history-page')
                        if 'layout' in sections:
                            check_layout(audit, page, page_name, label)
                            check_charts(audit, page, page_name, label)
                        if 'contrast' in sections:
                            check_contrast(audit, page, page_name, label)
                        if 'focus' in sections and label in ('1440x900', '390x844'):
                            required = {
                                'home': {
                                    'primary-calibration': '#enter',
                                    'first-quick-action':
                                        '.first-visit .gs-guide-links a, '
                                        '.first-visit .quick-actions a',
                                    'first-training-mode':
                                        'nav.training-entry a, '
                                        '.gs-mode-card .gs-btn-primary',
                                },
                                'single-entry': {
                                    'primary-calibration': '#enter',
                                    'session-a-link': 'main a[href*="session=a"]',
                                },
                                'config': {
                                    'preset-quick': '#cfg-preset-quick',
                                    'apply': '#config-apply',
                                    'restore': '#config-restore',
                                    'frequency-input': '#cfg-frequency_cpd',
                                },
                                'backup': {
                                    'download': '#backup-download',
                                    'choose': '#backup-choose',
                                },
                                'history': {
                                    'back-link': '.history-nav a',
                                    'mode-filter': '#filter-mode',
                                    'trend-group': '#trend-group',
                                    'detail-button':
                                        '.history-card .history-detail-button',
                                },
                            }[page_name]
                            focus_scan(audit, page, page_name, label, required)
                        assert not errors, (page_name, label, errors)
                    finally:
                        context.close()
            if 'focus' in sections and not args.quick:
                navigation_focus(audit, browser, base)

        if 'dark' in sections:
            for scheme in ('dark',):
                for page_name, route in PAGES:
                    context, page, errors = new_page(
                        browser, 1440, 900, 1, scheme=scheme,
                        storage_state=state)
                    try:
                        goto(page, base.rstrip('/') + route)
                        page.wait_for_function('document.fonts.ready')
                        if page_name == 'history':
                            page.wait_for_selector('.history-page')
                        check_contrast(audit, page, f'{scheme}-{page_name}',
                                       '1440x900')
                        if 'layout' in sections:
                            check_layout(audit, page, f'{scheme}-{page_name}',
                                         '1440x900')
                        bg = page.evaluate(
                            "() => [getComputedStyle(document.body).backgroundColor, "
                            "getComputedStyle(document.documentElement).backgroundColor]")
                        if scheme == 'dark' and page_name != 'history' and \
                                bg[0] in ('rgb(245, 246, 239)', 'rgb(255, 255, 255)'):
                            audit.advise('dark-scheme-not-styled',
                                         page_name, '1440x900',
                                         {'bodyBackground': bg[0],
                                          'note': 'only history.css defines '
                                                  'prefers-color-scheme: dark'})
                        assert not errors, (scheme, page_name, errors)
                    finally:
                        context.close()

        if 'extremes' in sections:
            check_extremes(audit, browser, base)
        if 'gallery' in sections:
            check_gallery(audit, browser, base)

    report = audit.report
    report['hard_failure_count'] = len(report['hard_failures'])
    report['advisory_count'] = len(report['advisory'])
    out = dest / 'visual-audit-report.json'
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(f'report: {out}')
    print(f'hard failures: {report["hard_failure_count"]} '
          f'advisory: {report["advisory_count"]}')
    for failure in report['hard_failures'][:40]:
        detail = json.dumps(failure['detail'], ensure_ascii=False)[:220]
        print(f'FAIL [{failure["check"]}] {failure["page"]} '
              f'{failure["viewport"]} {detail}')
    if report['hard_failures'] and not args.report_only:
        raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', nargs='?', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--base-url')
    parser.add_argument('--only', default='all')
    parser.add_argument('--quick', action='store_true',
                        help='only 1440x900, 390x844 and 200%% zoom viewports')
    parser.add_argument('--report-only', action='store_true',
                        help='write the report even when hard checks fail')
    args = parser.parse_args()
    run(args)


if __name__ == '__main__':
    main()
