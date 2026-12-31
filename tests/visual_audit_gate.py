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
  python -B tests/visual_audit_gate.py ROOT OUT --only gates  # new gate extensions only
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
MIN_TARGET = 24          # WCAG 2.5.8 AA target size floor (hard, width and height)
TARGET_TOLERANCE = 0.05  # CSS px subpixel rounding only; reported with thresholds
ADVISORY_TARGET = 32     # smaller targets are reported as advice, not failed
TOUCH_TARGET = 44        # narrow viewport advice
DENSE_SPACING_MIN = 8    # minimum gap between controls in dense action rows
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

# The 12 training URLs linked from the home mode cards and protocol lists.
TRAINING_ROUTES = [
    ('single', '/?mode=single&session=a'),
    ('triplet-contrast', '/?mode=triplet&protocol=contrast&session=a'),
    ('triplet-contrast-full', '/?mode=triplet&protocol=contrast-full&session=a'),
    ('triplet-spacing', '/?mode=triplet&protocol=spacing&session=a'),
    ('triplet-spacing-full', '/?mode=triplet&protocol=spacing-full&session=a'),
    ('triplet-control', '/?mode=triplet&protocol=control&session=a'),
    ('triplet-control-full', '/?mode=triplet&protocol=control-full&session=a'),
    ('clear-demo', '/?mode=clear&session=a'),
    ('clear-full', '/?mode=clear-full&session=a'),
    ('moving', '/?mode=moving&session=a'),
    ('crowding', '/?mode=crowding&session=a'),
    ('crowding-direction', '/?mode=crowding-direction&session=a'),
]

GROUP_SELECTORS = [
    '.options',
    '.gs-segments',
    '.gs-preview-controls',
    '.gs-hero-actions',
    '.gs-card-actions',
    '.gs-protocol-links',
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
    '.gs-mode-card',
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
  const componentOf = el => {
    const mapping = [
      ['.gs-site-header', 'site-header'], ['.gs-nav-menu', 'site-nav-menu'],
      ['.gs-protocol-links', 'protocol-links'],
      ['.gs-card-actions', 'card-actions'],
      ['.gs-protocols', 'protocol-disclosure'],
      ['.gs-card-triplet', 'card-triplet'], ['.gs-mode-card', 'mode-card'],
      ['.gs-guide-links', 'home-guide'],
      ['.first-visit', 'first-visit'], ['.history-detail', 'history-detail'],
      ['.history-chart-section', 'history-chart'],
      ['.history-trials-section', 'history-trials'],
      ['.history-card', 'history-card'],
      ['.history-page', 'history-page'],
      ['.session-history-panel', 'session-history'],
      ['.result-card', 'session-result'],
      ['.config-presets', 'config-presets'],
      ['.config-summary', 'config-summary'], ['.backup-panel', 'backup-panel'],
      ['.backup-record', 'backup-record'], ['footer', 'footer'],
    ];
    for (const [sel, name] of mapping) if (el.closest(sel)) return name;
    if (el.closest('main')) return 'main';
    if (el.closest('header')) return 'header';
    return 'page';
  };
  const label = el => ({
    tag: el.tagName.toLowerCase(), id: el.id,
    cls: String(typeof el.className === 'string' ? el.className : '').slice(0, 60),
    component: componentOf(el),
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
  // Hit target size: unified 24px hard floor for width AND height of standalone
  // controls (including real <summary> boxes). Inline text links, disabled
  // controls and collapsed details contents are recorded as exceptions with
  // explicit reasons; smaller actionable targets are advisory at 32/44px.
  const rectsOfTextNode = node => {
    const range = document.createRange();
    range.selectNodeContents(node);
    return [...range.getClientRects()];
  };
  const targetSelector = 'a, button, summary, select, input, textarea, [role="button"]';
  const sharesProseLine = el => {
    const r = el.getBoundingClientRect();
    if (r.height <= 0) return false;
    const overlapsLine = rect => rect.width > 0 && rect.height > 0 &&
      Math.min(r.bottom, rect.bottom) - Math.max(r.top, rect.top) > 2;
    const parent = el.parentElement;
    if (!parent) return false;
    for (const node of parent.childNodes) {
      if (node === el || el.contains(node)) continue;
      if (node.nodeType === 3) {
        if (!node.textContent.trim()) continue;
        if (rectsOfTextNode(node).some(overlapsLine)) return true;
      } else if (node.nodeType === 1) {
        // Adjacent controls cannot supply the surrounding prose for each other.
        if (node.matches(targetSelector) || node.querySelector(targetSelector)) continue;
        if (!visible(node)) continue;
        if (!(node.textContent || '').trim()) continue;
        const s = getComputedStyle(node);
        if (['block', 'flex', 'grid', 'table', 'list-item'].includes(
            s.display)) continue;
        if (overlapsLine(node.getBoundingClientRect())) return true;
      }
    }
    return false;
  };
  const isInlineTextLink = el => {
    if (el.tagName !== 'A') return false;
    const style = getComputedStyle(el);
    if (style.display !== 'inline') return false;
    // Chips, pills and buttons carry their own box affordances and must not
    // be exempted by a display/class heuristic.
    const hasBorder = ['Top', 'Right', 'Bottom', 'Left'].some(side => {
      const width = parseFloat(style['border' + side + 'Width']) || 0;
      return width > 0 && style['border' + side + 'Style'] !== 'none';
    });
    const bg = style.backgroundColor || '';
    const transparentBg = bg === 'transparent' ||
      bg.replace(/\s+/g, '') === 'rgba(0,0,0,0)';
    const padded = ['Top', 'Right', 'Bottom', 'Left'].some(
      side => (parseFloat(style['padding' + side]) || 0) > 1);
    if (hasBorder || !transparentBg || padded) return false;
    // Only links embedded in the same visual line as surrounding prose are
    // inline text links; a standalone CTA on its own line is not.
    return sharesProseLine(el);
  };
  const isDisabled = el => !!el.disabled ||
    el.getAttribute('aria-disabled') === 'true';
  const sizeOf = el => {
    const r = el.getBoundingClientRect();
    return {width: Math.round(r.width * 100) / 100,
            height: Math.round(r.height * 100) / 100};
  };
  const small = [], tiny = [], exceptions = [];
  let collapsedHidden = 0;
  const collapsedSamples = [];
  for (const el of document.querySelectorAll(targetSelector)) {
    if (el.closest('svg')) continue;
    const inClosedDetails = !!el.closest('details:not([open])') &&
      !el.closest('summary');
    if (!visible(el)) {
      if (inClosedDetails) {
        collapsedHidden++;
        if (collapsedSamples.length < 12) collapsedSamples.push(label(el));
      }
      continue;
    }
    if (isDisabled(el)) {
      exceptions.push({reason: 'disabled-control', ...label(el), ...sizeOf(el)});
      continue;
    }
    if (isInlineTextLink(el)) {
      exceptions.push({reason: 'inline-text-link', ...label(el), ...sizeOf(el)});
      continue;
    }
    const standalone = ['BUTTON', 'INPUT', 'SELECT', 'SUMMARY', 'A', 'TEXTAREA']
      .includes(el.tagName) || el.getAttribute('role') === 'button';
    if (!standalone) continue;
    const r = el.getBoundingClientRect();
    const size = sizeOf(el);
    const touch = matchMedia('(pointer: coarse)').matches || innerWidth <= 500;
    const below = [];
    if (r.width < 24 - 0.05) below.push('width');
    if (r.height < 24 - 0.05) below.push('height');
    if (below.length) {
      tiny.push({...label(el), ...size, below,
                  note: 'below 24px hard target floor'});
      continue;
    }
    const advisoryMin = touch ? 44 : 32;
    const advisoryBelow = [];
    if (r.width < advisoryMin - 0.05) advisoryBelow.push('width');
    if (r.height < advisoryMin - 0.05) advisoryBelow.push('height');
    if (advisoryBelow.length) {
      small.push({...label(el), ...size,
                  note: touch ? 'below 44px touch target' :
                                'below 32px target',
                  below: advisoryBelow});
    }
  }
  if (tiny.length) {
    const comps = [...new Set(tiny.map(item => item.component))];
    issues.push({kind: 'target-below-24px',
      component: comps.length === 1 ? comps[0] : 'mixed', detail: tiny});
  }
  // Minimum 8px gap between adjacent independent controls in dense action rows.
  const spacing = [];
  for (const root of document.querySelectorAll(
      '.gs-protocols, .gs-card-actions')) {
    if (!visible(root)) continue;
    const rootName = root.classList.contains('gs-protocols') ?
      'protocol-disclosure' : 'card-actions';
    const items = [...root.querySelectorAll(targetSelector)]
      .filter(visible).filter(el => !el.closest('svg'))
      .filter(el => el.tagName !== 'SUMMARY')
      .filter(el => !isDisabled(el) && !isInlineTextLink(el));
    for (let i = 0; i < items.length; i++) {
      for (let j = i + 1; j < items.length; j++) {
        const a = items[i].getBoundingClientRect();
        const b = items[j].getBoundingClientRect();
        const overlapY = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
        const overlapX = Math.min(a.right, b.right) - Math.max(a.left, b.left);
        let gap = null, axis = null;
        if (overlapY > Math.min(a.height, b.height) * 0.5) {
          const right = Math.max(a.left, b.left);
          const left = Math.min(a.right, b.right);
          if (right >= left) { gap = right - left; axis = 'horizontal'; }
        } else if (overlapX > Math.min(a.width, b.width) * 0.5) {
          const lower = Math.max(a.top, b.top);
          const upper = Math.min(a.bottom, b.bottom);
          if (lower >= upper) { gap = lower - upper; axis = 'vertical'; }
        }
        if (gap !== null && gap < 8 - 0.05) {
          spacing.push({gap: Math.round(gap * 100) / 100, axis,
            component: rootName, a: label(items[i]), b: label(items[j])});
        }
      }
    }
  }
  if (spacing.length) {
    const comps = [...new Set(spacing.map(item => item.component))];
    issues.push({kind: 'dense-target-spacing',
      component: comps.length === 1 ? comps[0] : 'mixed',
      detail: spacing.slice(0, 40)});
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
        const family = el.classList.contains('gs-btn') ? 'gs-btn' :
          (el.tagName === 'A' ? 'link' : el.tagName.toLowerCase());
        const key = Math.round(r.top / 8) + ':' + family;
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
        .filter(el => !el.closest('details:not([open])'))
        .filter(el => !(selector === '.gs-mode-card' &&
                        el.closest('.gs-protocols')));
      const cardInfo = {selector, text: (card.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 40)};
      for (const descendant of card.querySelectorAll('*')) {
        if (!visible(descendant) || descendant.closest('svg')) continue;
        if (descendant.closest('.history-table-wrap, .history-chart-wrap')) continue;
        if (cardInfo.selector === '.gs-mode-card' &&
            descendant.closest('.gs-protocols')) continue;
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
  const trainingLinksAll = [...document.querySelectorAll(
    'nav.training-entry a')];
  const trainingLinksVisible = trainingLinksAll.filter(visible);
  const ia = {
    trainingLinks: trainingLinksVisible.length,
    trainingLinksDom: trainingLinksAll.length,
    trainingLinksHidden: trainingLinksAll.length - trainingLinksVisible.length,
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
          exceptions, collapsedHidden, collapsedSamples, spacing,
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
                'target_tolerance': TARGET_TOLERANCE,
                'advisory_target': ADVISORY_TARGET,
                'touch_target': TOUCH_TARGET,
                'dense_spacing_min': DENSE_SPACING_MIN,
                'focus_outline': FOCUS_MIN_OUTLINE,
            },
            'hard_failures': [], 'advisory': [], 'exceptions': [], 'checks': {},
        }

    def fail(self, check, page, viewport, detail, *, state=None, component=None):
        entry = {
            'check': check, 'page': page, 'viewport': viewport, 'detail': detail}
        if state is not None:
            entry['state'] = state
        if component is not None:
            entry['component'] = component
        self.report['hard_failures'].append(entry)

    def advise(self, check, page, viewport, detail, *, state=None, component=None):
        entry = {
            'check': check, 'page': page, 'viewport': viewport, 'detail': detail}
        if state is not None:
            entry['state'] = state
        if component is not None:
            entry['component'] = component
        self.report['advisory'].append(entry)

    def exception(self, page, viewport, state, detail):
        self.report['exceptions'].append({
            'page': page, 'viewport': viewport, 'state': state,
            'detail': detail})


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


def check_layout(audit, page, page_name, viewport, state='default'):
    result = page.evaluate(LAYOUT_JS, [GROUP_SELECTORS, CARD_SELECTORS])
    for issue in result['issues']:
        audit.fail(issue['kind'], page_name, viewport, issue['detail'],
                   state=state, component=issue.get('component'))
    for small in result['small']:
        audit.advise('small-target', page_name, viewport, small,
                     state=state, component=small.get('component'))
    for exc in result.get('exceptions', []):
        audit.exception(page_name, viewport, state, exc)
    collapsed = result.get('collapsedHidden', 0)
    if collapsed:
        audit.exception(page_name, viewport, state, {
            'reason': 'collapsed-invisible', 'count': collapsed,
            'samples': result.get('collapsedSamples', [])})
    layout_key = (f'layout:{page_name}:{viewport}' if state == 'default'
                  else f'layout:{page_name}:{viewport}:{state}')
    target_key = (f'targets:{page_name}:{viewport}' if state == 'default'
                  else f'targets:{page_name}:{viewport}:{state}')
    if result['small']:
        audit.report['checks'].setdefault(target_key, {})[
            'below_advisory'] = len(result['small'])
    # Store compact summary to avoid huge JSON; full per-item logs stay in
    # hard_failures / advisory / exceptions.
    entry = audit.report['checks'].setdefault(layout_key, {})
    entry['state'] = state
    entry['overflow'] = result['overflow']
    entry['controls'] = result['controls']
    entry['issues'] = len(result['issues'])
    entry['targetBelowHard'] = len(result.get('tiny', []))
    entry['smallTargets'] = len(result['small'])
    entry['collapsedHidden'] = collapsed
    entry['exceptions'] = len(result.get('exceptions', []))
    entry['spacingIssues'] = len(result.get('spacing', []))
    groups = result.get('groups', [])
    entry.update({
        'cards': len(result.get('cards', [])),
        'groupCount': len(groups),
        'maxGroupHeightDiff': round(max(
            (g['heightDiff'] for g in groups), default=0), 2),
        'maxGroupCenterDiff': round(max(
            (g['centerDiff'] for g in groups), default=0), 2),
    })
    ia = result.get('ia', {})
    entry['ia'] = ia
    if ia.get('trainingLinks', 0) >= 15:
        audit.advise('link-wall', page_name, viewport, {
            'trainingLinks': ia['trainingLinks'],
            'note': 'flat link wall competes with primary actions; group or '
                    'collapse secondary entry points'},
            state=state, component='training-entry')
    if ia.get('prematureResult'):
        audit.advise('premature-result-panel', page_name, viewport, {
            'note': 'entry page renders a zero-attempt result/history block '
                    'before calibration'},
            state=state, component='session-result')
    if ia.get('duplicateClearInstructions', 0) > 1:
        audit.advise('duplicate-instructions', page_name, viewport, {
            'count': ia['duplicateClearInstructions'],
            'note': 'same instruction paragraph repeated in entry and result'},
            state=state, component='session-result')
    if ia.get('quickActions', 0) >= 5:
        audit.advise('competing-primary-actions', page_name, viewport, {
            'quickActions': ia['quickActions'],
            'note': 'first-visit box exposes 5 equal-weight chips while the '
                    'header also shows a primary button'},
            state=state, component='first-visit')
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


def check_contrast(audit, page, page_name, viewport, state='default'):
    result = page.evaluate(CONTRAST_JS)
    if result['bad']:
        audit.fail('contrast-below-threshold', page_name, viewport, result['bad'],
                   state=state, component='page-text')
    key = (f'contrast:{page_name}:{viewport}' if state == 'default'
           else f'contrast:{page_name}:{viewport}:{state}')
    audit.report['checks'].setdefault(key, {}).update(
        {'rows': result['rows'], 'failures': len(result['bad']),
         'state': state})


def navigation_focus(audit, browser, base):
    context, page, errors = new_page(browser, 1440, 900, 1)
    try:
        goto(page, base)
        start = page.get_by_role('link', name='进入单图练习')
        if start.count() == 0:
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


VISUAL_FIXTURES = FIXTURES.parent / 'visual_audit'

VISIBLE_COUNT_JS = r"""(selector) => {
  const visible = el => {
    if (!el.getClientRects().length) return false;
    const det = el.closest('details:not([open])');
    if (det && !el.closest('summary')) return false;
    const s = getComputedStyle(el);
    return s.display !== 'none' && s.visibility !== 'hidden' &&
        parseFloat(s.opacity) !== 0;
  };
  return [...document.querySelectorAll(selector)].filter(visible).length;
}"""

STATE_CONTRAST_JS = r"""(args) => {
  const [selector, wanted] = args;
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
  const visible = el => {
    if (!el.getClientRects().length) return false;
    const det = el.closest('details:not([open])');
    if (det && !el.closest('summary')) return false;
    const s = getComputedStyle(el);
    return s.display !== 'none' && s.visibility !== 'hidden' &&
        parseFloat(s.opacity) !== 0;
  };
  const els = [...document.querySelectorAll(selector)].filter(visible);
  const el = els[wanted];
  if (!el) return null;
  const s = getComputedStyle(el);
  const color = parse(s.color);
  const bg = bgOf(el);
  const value = ratio(color, bg);
  const r = el.getBoundingClientRect();
  return {text: (el.innerText || '').trim().slice(0, 40),
    color: s.color, background: `rgb(${bg[0]}, ${bg[1]}, ${bg[2]})`,
    ratio: Math.round(value * 100) / 100,
    fontSize: parseFloat(s.fontSize) || 16,
    fontWeight: parseInt(s.fontWeight) || 400,
    outline: parseFloat(s.outlineWidth) || 0, outlineStyle: s.outlineStyle,
    width: Math.round(r.width * 100) / 100,
    height: Math.round(r.height * 100) / 100};
}"""

FOCUS_STATE_CONTRAST_JS = r"""(selector) => {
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
  const visible = el => {
    if (!el.getClientRects().length) return false;
    const det = el.closest('details:not([open])');
    if (det && !el.closest('summary')) return false;
    const s = getComputedStyle(el);
    return s.display !== 'none' && s.visibility !== 'hidden' &&
        parseFloat(s.opacity) !== 0;
  };
  const el = document.activeElement;
  if (!el || el === document.body || !el.matches(selector) || !visible(el)) {
    return null;
  }
  const s = getComputedStyle(el);
  const color = parse(s.color);
  const bg = bgOf(el);
  const value = ratio(color, bg);
  const r = el.getBoundingClientRect();
  return {text: (el.innerText || '').trim().slice(0, 40),
    color: s.color, background: `rgb(${bg[0]}, ${bg[1]}, ${bg[2]})`,
    ratio: Math.round(value * 100) / 100,
    fontSize: parseFloat(s.fontSize) || 16,
    fontWeight: parseInt(s.fontWeight) || 400,
    outline: parseFloat(s.outlineWidth) || 0, outlineStyle: s.outlineStyle,
    rect: [r.left, r.top, r.width, r.height]};
}"""

FRESH_STATE_JS = r"""() => {
  const visible = el => {
    if (!el.getClientRects().length) return false;
    const det = el.closest('details:not([open])');
    if (det && !el.closest('summary')) return false;
    const s = getComputedStyle(el);
    return s.display !== 'none' && s.visibility !== 'hidden' &&
        parseFloat(s.opacity) !== 0;
  };
  const text = document.body.innerText || '';
  const results = [...document.querySelectorAll(
      '#session-result, #trial-result, .result-card')].filter(visible);
  const history = [...document.querySelectorAll(
      '#session-history, .session-history-panel')].filter(visible);
  const exports = [...document.querySelectorAll('button')].filter(visible)
    .filter(el => /导出/.test(el.innerText || '') && !el.disabled);
  const allLinks = [...document.querySelectorAll('nav.training-entry a')];
  const links = allLinks.filter(visible).map(el => ({
    text: (el.innerText || '').trim().slice(0, 40),
    href: el.getAttribute('href') || ''}));
  const phaseEl = document.querySelector('#session-phase-status');
  return {
    phase: phaseEl && visible(phaseEl) ? phaseEl.innerText.trim() : '',
    hasNotStarted: text.includes('尚未开始'),
    hasCalibrationPrompt: text.includes('全屏校准'),
    resultVisible: results.length,
    resultText: results.map(el =>
      (el.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 180)),
    historyVisible: history.length,
    exportButtons: exports.length,
    trainingLinks: links.length,
    trainingLinksDom: allLinks.length,
    trainingLinksHidden: allLinks.length - links.length,
    trainingSamples: links.slice(0, 25),
    emptyResultText: /有效\s*0\s*次|阈值缺失/.test(text),
    bodyTextSample: text.replace(/\s+/g, ' ').trim().slice(0, 220)};
}"""

STATE_SEMANTIC_JS = r"""() => {
  const visible = el => {
    if (!el.getClientRects().length) return false;
    const det = el.closest('details:not([open])');
    if (det && !el.closest('summary')) return false;
    const s = getComputedStyle(el);
    return s.display !== 'none' && s.visibility !== 'hidden' &&
        parseFloat(s.opacity) !== 0;
  };
  const text = document.body.innerText || '';
  const results = [...document.querySelectorAll(
      '#session-result, #trial-result, .result-card')].filter(visible);
  const history = [...document.querySelectorAll(
      '#session-history, .session-history-panel')].filter(visible);
  const buttons = [...document.querySelectorAll('button')].filter(visible)
    .map(el => ({text: (el.innerText || '').trim().slice(0, 40),
                 disabled: !!el.disabled}));
  const exportButtons = buttons.filter(
    item => /导出\s*(JSON|CSV)/.test(item.text));
  const phaseEl = document.querySelector('#session-phase-status');
  return {
    phase: phaseEl && visible(phaseEl) ? phaseEl.innerText.trim() : '',
    resultVisible: results.length,
    resultText: results.map(el =>
      (el.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 220)),
    historyVisible: history.length,
    historyText: history.map(el =>
      (el.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 220)),
    exportButtons,
    hasNotStarted: text.includes('尚未开始'),
    bodyText: text.replace(/\s+/g, ' ').trim().slice(0, 600)};
}"""

MENU_INFO_JS = r"""() => {
  const visible = el => {
    if (!el.getClientRects().length) return false;
    const det = el.closest('details:not([open])');
    if (det && !el.closest('summary')) return false;
    const s = getComputedStyle(el);
    return s.display !== 'none' && s.visibility !== 'hidden' &&
        parseFloat(s.opacity) !== 0;
  };
  const rect = el => { const r = el.getBoundingClientRect();
    return {width: Math.round(r.width * 100) / 100,
            height: Math.round(r.height * 100) / 100}; };
  const menu = document.querySelector('.gs-nav-menu');
  const summary = menu ? menu.querySelector('summary') : null;
  return {
    open: !!(menu && menu.open),
    summary: summary && visible(summary) ? {
      width: rect(summary).width, height: rect(summary).height,
      text: (summary.innerText || '').trim().slice(0, 40)} : null,
    links: menu ? [...menu.querySelectorAll('.gs-nav-link')].filter(visible)
      .map(el => ({text: (el.innerText || '').trim().slice(0, 40),
                   ...rect(el)})) : [],
    overflow: document.documentElement.scrollWidth - innerWidth};
}"""


def contrast_threshold(info):
    size = float(info.get('fontSize') or 16)
    weight = int(info.get('fontWeight') or 400)
    large = size >= 24 or (size >= 18.66 and weight >= 700)
    return 3.0 if large else 4.5


def check_boundary_self_test(audit, browser):
    fixture = VISUAL_FIXTURES / 'boundary-targets.html'
    non_inline = {'pill-19', 'cta-21', 'standalone-19', 'nav-first', 'nav-next'}
    expected_tiny = {
        'h-19', 'h-20', 'h-23', 'w-19', 'w-20', 'w-23',
        'summary-19', 'summary-20', 'summary-23', 'open-19', *non_inline}
    expected_small = {'h-24', 'w-24', 'summary-24'}
    expected_inline = {'inline-16', 'inline-footer-a', 'inline-footer-b'}
    expected_disabled = {'disabled-19'}
    for scheme in ('light', 'dark'):
        context = browser.new_context(
            viewport={'width': 800, 'height': 600}, color_scheme=scheme)
        page = context.new_page()
        try:
            page.set_content(
                fixture.read_text(encoding='utf-8'), wait_until='load')
            page.wait_for_timeout(30)
            result = page.evaluate(LAYOUT_JS, [GROUP_SELECTORS, CARD_SELECTORS])
            tiny_ids = {item.get('id') for item in result.get('tiny', [])}
            small_ids = {item.get('id') for item in result.get('small', [])}
            exception_reasons = {}
            for exc in result.get('exceptions', []):
                exception_reasons.setdefault(exc.get('reason'), []).append(
                    exc.get('id'))
            inline_ids = set(exception_reasons.get('inline-text-link', []))
            disabled_ids = set(exception_reasons.get('disabled-control', []))
            spacing_ids = set()
            for issue in result.get('issues', []):
                if issue.get('kind') == 'dense-target-spacing':
                    for item in issue.get('detail', []):
                        spacing_ids.add(item.get('a', {}).get('id'))
                        spacing_ids.add(item.get('b', {}).get('id'))
            collapsed_ids = {item.get('id') for item in
                             result.get('collapsedSamples', [])}
            problems = []
            if tiny_ids != expected_tiny:
                problems.append({
                    'expected_hard': sorted(expected_tiny),
                    'actual_hard': sorted(str(i) for i in tiny_ids)})
            if small_ids != expected_small:
                problems.append({
                    'expected_advisory': sorted(expected_small),
                    'actual_advisory': sorted(str(i) for i in small_ids)})
            if not expected_inline <= inline_ids:
                problems.append({
                    'inline_exception_missing': {
                        'expected': sorted(expected_inline),
                        'actual': sorted(str(i) for i in inline_ids)}})
            leaked = sorted(str(i) for i in (inline_ids & non_inline))
            if leaked:
                problems.append({'non_inline_exemption_leaked': leaked})
            if not expected_disabled <= disabled_ids:
                problems.append({
                    'disabled_exception_missing': {
                        'expected': sorted(expected_disabled),
                        'actual': sorted(str(i) for i in disabled_ids)}})
            if result.get('collapsedHidden', 0) < 1 or (
                    'collapsed-19' not in collapsed_ids):
                problems.append({
                    'collapsed_hidden': result.get('collapsedHidden'),
                    'samples': sorted(str(i) for i in collapsed_ids)})
            if spacing_ids != {'gap4a', 'gap4b'}:
                problems.append({
                    'spacing_ids': sorted(str(i) for i in spacing_ids)})
            # Open the previously collapsed details: its hidden 19px control
            # must be reclassified as a hard target immediately.
            page.evaluate(
                "() => { const s = document.getElementById('toggle-collapsed');"
                " if (s && s.parentElement) s.parentElement.open = true; }")
            page.wait_for_timeout(20)
            expanded = page.evaluate(
                LAYOUT_JS, [GROUP_SELECTORS, CARD_SELECTORS])
            expanded_tiny = {item.get('id') for item in expanded.get('tiny', [])}
            expanded_collapsed = {item.get('id') for item in
                                  expanded.get('collapsedSamples', [])}
            if 'collapsed-19' not in expanded_tiny:
                problems.append({
                    'expanded_missing_hard': sorted(
                        str(i) for i in expanded_tiny)})
            if 'collapsed-19' in expanded_collapsed:
                problems.append({
                    'expanded_still_collapsed': sorted(
                        str(i) for i in expanded_collapsed)})
            key = ('self-test:boundaries' if scheme == 'light'
                   else f'self-test:boundaries:{scheme}')
            audit.report['checks'][key] = {
                'scheme': scheme,
                'hard_ids': sorted(str(i) for i in tiny_ids),
                'advisory_ids': sorted(str(i) for i in small_ids),
                'exceptions': {k: v for k, v in exception_reasons.items()},
                'collapsedHidden': result.get('collapsedHidden'),
                'expanded': {
                    'hard_ids': sorted(str(i) for i in expanded_tiny),
                    'collapsedHidden': expanded.get('collapsedHidden'),
                    'collapsedSamples': sorted(
                        str(i) for i in expanded_collapsed)},
                'spacingIds': sorted(str(i) for i in spacing_ids),
                'problems': problems}
            if problems:
                audit.fail('gate-self-test-failed', 'fixture:boundary-targets',
                           '800x600', problems, state=f'self-test:{scheme}',
                           component='gate-fixture')
        finally:
            context.close()


def check_home_details_states(audit, browser, base):
    for label, width, height, dpr, screen in (
            ('1440x900', 1440, 900, 1, None),
            ('390x844', 390, 844, 1, None)):
        context, page, errors = new_page(
            browser, width, height, dpr, screen=screen)
        try:
            goto(page, base)
            page.wait_for_function('document.fonts.ready')
            structure = page.evaluate("""() => ({
              cards: document.querySelectorAll('.gs-mode-card').length,
              actions: document.querySelectorAll('.gs-card-actions').length,
              details: [...document.querySelectorAll(
                  '.gs-home details.gs-protocols')].map((d, i) => ({
                i,
                card: d.closest('.gs-mode-card') ?
                  (d.closest('.gs-mode-card').className || '') : '',
                summary: (d.querySelector('summary')?.innerText || '').trim()
              }))
            })""")
            audit.report['checks'][f'structure:home:{label}'] = structure
            if structure['cards'] != 5:
                audit.fail('mode-card-count-mismatch', 'home', label,
                           structure, state='default', component='mode-card')
            if structure['actions'] < 5:
                audit.fail('card-actions-missing', 'home', label,
                           structure, state='default', component='card-actions')
            details = structure['details']
            for item in details:
                page.evaluate(
                    "() => document.querySelectorAll("
                    "'.gs-home details.gs-protocols').forEach(d => d.open = false)")
                page.wait_for_timeout(20)
                idx = item['i']
                card_classes = item['card'].split()
                card_kind = next((c.replace('gs-card-', '')
                                  for c in card_classes
                                  if c.startswith('gs-card-')), 'card')
                page.locator(
                    '.gs-home details.gs-protocols > summary').nth(idx).click()
                page.wait_for_timeout(50)
                state = f'detail-open:{card_kind}:{idx}'
                result = check_layout(audit, page, 'home', label, state=state)
                link_count = page.evaluate("""idx => {
                  const d = document.querySelectorAll(
                    '.gs-home details.gs-protocols')[idx];
                  if (!d) return 0;
                  const vis = el => {
                    const r = el.getBoundingClientRect();
                    const s = getComputedStyle(el);
                    return r.width > 0 && r.height > 0 &&
                      s.display !== 'none' && s.visibility !== 'hidden';
                  };
                  return [...d.querySelectorAll('a')].filter(vis).length;
                }""", idx)
                audit.report['checks'][f'state:home:{label}:{idx}'] = {
                    'state': state, 'card': item['card'],
                    'summary': item['summary'], 'visibleLinks': link_count,
                    'targetBelowHard': len(result.get('tiny', [])),
                    'spacingIssues': len(result.get('spacing', []))}
            page.evaluate(
                "() => document.querySelectorAll("
                "'.gs-home details.gs-protocols').forEach(d => d.open = false)")
            page.wait_for_timeout(20)
            for i in range(len(details)):
                page.locator(
                    '.gs-home details.gs-protocols > summary').nth(i).click()
                page.wait_for_timeout(25)
            state = 'all-details-open'
            result = check_layout(audit, page, 'home', label, state=state)
            link_count = page.evaluate("""() => {
              const vis = el => {
                const r = el.getBoundingClientRect();
                const s = getComputedStyle(el);
                return r.width > 0 && r.height > 0 &&
                  s.display !== 'none' && s.visibility !== 'hidden';
              };
              return [...document.querySelectorAll(
                '.gs-home details.gs-protocols a')].filter(vis).length;
            }""")
            audit.report['checks'][f'state:home:{label}:all'] = {
                'state': state, 'visibleLinks': link_count,
                'targetBelowHard': len(result.get('tiny', [])),
                'spacingIssues': len(result.get('spacing', []))}
            assert not errors, errors
        finally:
            context.close()


def open_training_switch(page):
    return page.evaluate("""() => {
      const d = document.querySelector('.training-switch-details');
      if (!d) return false;
      d.open = true;
      return true;
    }""")


def tab_training_links(page, expected):
    page.evaluate("""() => {
      const a = document.activeElement;
      if (a && a.blur) a.blur();
    }""")
    seen = set()
    for _ in range(120):
        page.keyboard.press('Tab')
        item = page.evaluate("""() => {
          const a = document.activeElement;
          if (!a || !a.matches('nav.training-entry a')) return null;
          return {href: a.getAttribute('href') || '',
                  text: (a.innerText || '').trim()};
        }""")
        if item is not None:
            seen.add((item['href'], item['text']))
        if len(seen) >= expected:
            break
    return seen


def capture_single_states(browser, base):
    # Capture both sides of an interruption from the running build. The
    # archived fixtures retain their original Science keys and snapshots.
    context, page, errors = new_page(browser, 1440, 900)
    try:
        spec = modes()['single-a']
        goto(page, base.rstrip('/') + spec['url'])
        calibrate(page)
        practice(page, spec)
        activate(page, '#trial-start')
        wait_presentation(page, spec['kind'])
        key, opened = stored(page, spec['prefix'])
        assert opened['trial']['active']
        page.keyboard.press('Escape')
        expect(page.locator('#session-phase-status')).to_have_text('已中断')
        same_key, invalid = stored(page, spec['prefix'])
        assert same_key == key and not errors, errors
        return {'only-invalid': (key, invalid), 'recovered': (key, opened)}
    finally:
        context.close()


def check_training_states(audit, browser, base):
    viewports = [('1440x900', 1440, 900, 1), ('390x844', 390, 844, 1)]
    for label, width, height, dpr in viewports:
        for name, route in TRAINING_ROUTES:
            context, page, errors = new_page(browser, width, height, dpr)
            try:
                goto(page, base.rstrip('/') + route)
                page.wait_for_function('document.fonts.ready')
                check_layout(audit, page, f'training:{name}', label, state='fresh')
                check_contrast(audit, page, f'training:{name}', label, state='fresh')
                info = page.evaluate(FRESH_STATE_JS)
                audit.report['checks'][
                    f'state:training:{name}:{label}'] = info
                if (info['resultVisible'] or info['historyVisible'] or
                        info['exportButtons'] or info['emptyResultText']):
                    audit.fail('fresh-session-premature-result',
                               f'training:{name}', label, info,
                               state='fresh', component='session-result')
                if not info['hasNotStarted']:
                    audit.fail('fresh-session-status-missing',
                               f'training:{name}', label, {
                                   'phase': info['phase'],
                                   'bodyTextSample': info['bodyTextSample']},
                               state='fresh', component='session-status')
                if info['trainingLinks'] > 0:
                    audit.fail('training-cross-mode-link-wall',
                               f'training:{name}', label, {
                                   'trainingLinks': info['trainingLinks'],
                                   'samples': info['trainingSamples']},
                               state='fresh', component='training-entry')
                if open_training_switch(page):
                    page.wait_for_timeout(40)
                    expanded = check_layout(
                        audit, page, f'training:{name}', label,
                        state='expanded')
                    check_contrast(
                        audit, page, f'training:{name}', label,
                        state='expanded')
                    expanded_info = page.evaluate(FRESH_STATE_JS)
                    expanded_record = {
                        'trainingLinks': expanded_info['trainingLinks'],
                        'trainingLinksDom': expanded_info['trainingLinksDom'],
                        'tiny': len(expanded.get('tiny', [])),
                        'small': len(expanded.get('small', [])),
                        'spacing': len(expanded.get('spacing', []))}
                    if name == 'single':
                        seen = tab_training_links(
                            page, expanded_info['trainingLinksDom'])
                        expanded_record['tabReached'] = len(seen)
                        if len(seen) < expanded_info['trainingLinksDom']:
                            audit.fail(
                                'expanded-training-link-unreachable-by-tab',
                                f'training:{name}', label, {
                                    'expected':
                                        expanded_info['trainingLinksDom'],
                                    'reached': len(seen)},
                                state='expanded',
                                component='training-entry')
                    audit.report['checks'][
                        f'state:training-expanded:{name}:{label}'] = \
                        expanded_record
                    if expanded_info['trainingLinks'] < 1 or (
                            expanded_info['trainingLinks'] !=
                            expanded_info['trainingLinksDom']):
                        audit.fail(
                            'expanded-training-switch-links-missing',
                            f'training:{name}', label, {
                                'visible': expanded_info['trainingLinks'],
                                'dom': expanded_info['trainingLinksDom']},
                            state='expanded', component='training-entry')
                assert not errors, (name, label, errors)
            finally:
                context.close()
    # Dark-scheme expanded long list at both viewports.
    for label, width, height, dpr in viewports:
        context, page, errors = new_page(
            browser, width, height, dpr, scheme='dark')
        try:
            goto(page, base.rstrip('/') + '/?mode=single&session=a')
            page.wait_for_function('document.fonts.ready')
            if open_training_switch(page):
                page.wait_for_timeout(40)
                check_layout(
                    audit, page, 'training:single:expanded-dark', label,
                    state='expanded:dark')
                check_contrast(
                    audit, page, 'training:single:expanded-dark', label,
                    state='expanded:dark')
                info = page.evaluate(FRESH_STATE_JS)
                audit.report['checks'][
                    f'state:training-expanded-dark:single:{label}'] = {
                        'trainingLinks': info['trainingLinks'],
                        'trainingLinksDom': info['trainingLinksDom']}
                if info['trainingLinks'] < 1 or (
                        info['trainingLinks'] != info['trainingLinksDom']):
                    audit.fail(
                        'expanded-training-switch-links-missing',
                        'training:single:expanded-dark', label, {
                            'visible': info['trainingLinks'],
                            'dom': info['trainingLinksDom']},
                        state='expanded:dark', component='training-entry')
            assert not errors, (label, errors)
        finally:
            context.close()
    # Only-invalid and recovered states use dedicated synthetic fixtures and
    # must keep their record, reason and exports available.
    fixtures = [
        ('only-invalid', 'only-invalid-single.json', '已中断',
         '上一次尝试无效'),
        ('recovered', 'recovered-single.json', '等待恢复',
         '页面关闭或刷新')]
    current_states = capture_single_states(browser, base)
    for state_name, filename, phase_part, reason_part in fixtures:
        fixture = VISUAL_FIXTURES / filename
        payload = json.loads(fixture.read_text(encoding='utf-8'))['entries']
        key, checkpoint = current_states[state_name]
        payload[key] = json.dumps(checkpoint)
        for label, width, height, dpr in viewports:
            context, page, errors = new_page(browser, width, height, dpr)
            try:
                goto(page, base)
                page.evaluate(
                    "entries => { for (const [k, v] of Object.entries(entries))"
                    " localStorage.setItem(k, v); }", payload)
                goto(page, base.rstrip('/') + '/?mode=single&session=a')
                page.wait_for_function('document.fonts.ready')
                page.wait_for_timeout(120)
                check_layout(audit, page, f'single-entry:{state_name}',
                             label, state=state_name)
                check_contrast(audit, page, f'single-entry:{state_name}',
                               label, state=state_name)
                info = page.evaluate(STATE_SEMANTIC_JS)
                expect(page.get_by_role('link', name='查看 0.6.0 旧会话')).to_have_count(1)
                audit.report['checks'][
                    f'state:single-entry:{state_name}:{label}'] = info
                combined = ' '.join(info['resultText']) + ' ' + \
                    ' '.join(info['historyText']) + ' ' + info['bodyText']
                if (info['resultVisible'] < 1 or
                        info['historyVisible'] < 1 or
                        '有效 0 次，无效 1 次' not in combined):
                    audit.fail('nonempty-session-record-missing',
                               f'single-entry:{state_name}', label, info,
                               state=state_name, component='session-result')
                if phase_part not in info['phase'] and \
                        phase_part not in combined:
                    audit.fail('nonempty-session-phase-missing',
                               f'single-entry:{state_name}', label, info,
                               state=state_name, component='session-phase')
                if reason_part not in combined:
                    audit.fail('nonempty-session-reason-missing',
                               f'single-entry:{state_name}', label, info,
                               state=state_name, component='session-result')
                enabled = [b['text'] for b in info['exportButtons']
                           if not b['disabled']]
                if len(enabled) < 2:
                    audit.fail('nonempty-session-export-missing',
                               f'single-entry:{state_name}', label, info,
                               state=state_name, component='session-history')
                if info['hasNotStarted']:
                    audit.fail('nonempty-session-shows-not-started',
                               f'single-entry:{state_name}', label, info,
                               state=state_name, component='session-status')
                assert not errors, (state_name, label, errors)
            finally:
                context.close()


def check_header_states(audit, browser, base):
    scenarios = [
        ('home', '/', 1440, 900, 'light', 'desktop'),
        ('home', '/', 1440, 900, 'dark', 'desktop'),
        ('training', '/?mode=single&session=a', 1440, 900, 'light', 'desktop'),
        ('training', '/?mode=single&session=a', 1440, 900, 'dark', 'desktop'),
        ('home', '/', 390, 844, 'light', 'menu'),
        ('home', '/', 390, 844, 'dark', 'menu'),
        ('training', '/?mode=single&session=a', 390, 844, 'light', 'menu'),
        ('training', '/?mode=single&session=a', 390, 844, 'dark', 'menu'),
    ]
    for page_name, route, width, height, scheme, mode in scenarios:
        context, page, errors = new_page(
            browser, width, height, 1, scheme=scheme)
        viewport = f'{width}x{height}'
        selector = ('.gs-nav-menu .gs-nav-link' if mode == 'menu'
                    else '.gs-nav-desktop .gs-nav-link')
        state_prefix = f'{scheme}:{mode}'
        try:
            goto(page, base.rstrip('/') + route)
            page.wait_for_function('document.fonts.ready')
            if mode == 'menu':
                summary = page.locator('.gs-nav-menu > summary')
                if summary.count() == 0 or not summary.is_visible():
                    audit.fail('required-control-missing', page_name, viewport,
                               {'selector': '.gs-nav-menu > summary'},
                               state=state_prefix, component='site-nav-menu')
                    continue
                summary.click()
                page.wait_for_timeout(60)
            count = page.evaluate(VISIBLE_COUNT_JS, selector)
            if count == 0:
                audit.fail('required-control-missing', page_name, viewport,
                           {'selector': selector}, state=state_prefix,
                           component='site-nav-link')
                continue
            defaults = []
            for index in range(count):
                item = page.evaluate(STATE_CONTRAST_JS, [selector, index])
                if item:
                    defaults.append(item)
            bad_default = [item for item in defaults
                           if item['ratio'] < contrast_threshold(item)]
            if bad_default:
                audit.fail('contrast-default-below-threshold', page_name,
                           viewport, bad_default, state=state_prefix,
                           component='site-nav-link')
            hover_rows = []
            for index in range(count):
                page.locator(selector).nth(index).hover()
                page.wait_for_timeout(140)
                item = page.evaluate(STATE_CONTRAST_JS, [selector, index])
                if item:
                    item['state'] = 'hover'
                    hover_rows.append(item)
            bad_hover = [item for item in hover_rows
                         if item['ratio'] < contrast_threshold(item)]
            if bad_hover:
                audit.fail('contrast-hover-below-threshold', page_name,
                           viewport, bad_hover, state=f'{state_prefix}:hover',
                           component='site-nav-link')
            page.mouse.move(1, 1)
            page.wait_for_timeout(40)
            page.evaluate(
                "() => { const a = document.activeElement;"
                " if (a && a.blur) a.blur(); }")
            seen = set()
            focus_rows = []
            last_new = 0
            for step in range(90):
                page.keyboard.press('Tab')
                item = page.evaluate(FOCUS_STATE_CONTRAST_JS, selector)
                if item:
                    key = (item['text'], round(item['rect'][0], 1),
                           round(item['rect'][1], 1))
                    if key not in seen:
                        seen.add(key)
                        item['state'] = 'focus-visible'
                        focus_rows.append(item)
                        last_new = step
                if len(seen) >= count and step > count + 2:
                    break
                if step - last_new > 30 and last_new > 0:
                    break
            bad_focus = [item for item in focus_rows
                         if item['ratio'] < contrast_threshold(item)]
            if bad_focus:
                audit.fail('contrast-focus-below-threshold', page_name,
                           viewport, bad_focus,
                           state=f'{state_prefix}:focus',
                           component='site-nav-link')
            weak_focus = [item for item in focus_rows
                          if item['outline'] < FOCUS_MIN_OUTLINE or
                          item['outlineStyle'] == 'none']
            if weak_focus:
                audit.fail('focus-outline-missing', page_name, viewport,
                           weak_focus, state=f'{state_prefix}:focus',
                           component='site-nav-link')
            if len(seen) < count:
                audit.fail('header-link-unreachable-by-tab', page_name,
                           viewport, {'expected': count, 'reached': len(seen)},
                           state=state_prefix, component='site-nav-link')
            audit.report['checks'][
                f'header-states:{page_name}:{viewport}:{state_prefix}'] = {
                    'links': count,
                    'default': [{'text': r['text'], 'ratio': r['ratio']}
                                for r in defaults],
                    'hover': [{'text': r['text'], 'ratio': r['ratio']}
                              for r in hover_rows],
                    'focus': [{'text': r['text'], 'ratio': r['ratio'],
                               'outline': r['outline']}
                              for r in focus_rows]}
            assert not errors, (page_name, state_prefix, errors)
        finally:
            context.close()


def check_menu_behavior(audit, browser, base):
    scenarios = [
        ('home', '/', 'light'),
        ('home', '/', 'dark'),
        ('training', '/?mode=single&session=a', 'light'),
        ('training', '/?mode=single&session=a', 'dark'),
    ]
    for page_name, route, scheme in scenarios:
        context, page, errors = new_page(
            browser, 390, 844, 1, scheme=scheme)
        try:
            goto(page, base.rstrip('/') + route)
            page.wait_for_function('document.fonts.ready')
            summary = page.locator('.gs-nav-menu > summary')
            if summary.count() == 0 or not summary.is_visible():
                audit.fail('required-control-missing', page_name, '390x844',
                           {'selector': '.gs-nav-menu > summary'},
                           state=scheme, component='site-nav-menu')
                continue
            summary.click()
            page.wait_for_timeout(50)
            info = page.evaluate(MENU_INFO_JS)
            audit.report['checks'][
                f'menu:{page_name}:390x844:{scheme}'] = info
            if info['summary'] and (
                    info['summary']['width'] < 24 or
                    info['summary']['height'] < 24):
                audit.fail('target-below-24px', f'{page_name}:menu-summary',
                           '390x844', [info['summary']], state=f'{scheme}:menu-open',
                           component='site-nav-menu')
            small_links = [link for link in info['links']
                           if link['width'] < 24 or link['height'] < 24]
            if small_links:
                audit.fail('target-below-24px', f'{page_name}:menu-links',
                           '390x844', small_links,
                           state=f'{scheme}:menu-open',
                           component='site-nav-link')
            # Escape closes and returns focus to the menu trigger.
            page.keyboard.press('Escape')
            page.wait_for_timeout(80)
            closed = not page.evaluate(
                "() => document.querySelector('.gs-nav-menu').open")
            focused_summary = page.evaluate(
                "() => document.activeElement === "
                "document.querySelector('.gs-nav-menu > summary')")
            if not closed:
                audit.fail('menu-escape-not-closed', page_name, '390x844',
                           {'open': True}, state=f'{scheme}:menu-open',
                           component='site-nav-menu')
            elif not focused_summary:
                audit.fail('menu-escape-focus-not-returned', page_name,
                           '390x844', {'open': False},
                           state=f'{scheme}:menu-open',
                           component='site-nav-menu')
            # Re-open and click outside.
            summary.click()
            page.wait_for_timeout(50)
            page.mouse.click(10, 400)
            page.wait_for_timeout(80)
            if page.evaluate("() => document.querySelector('.gs-nav-menu').open"):
                audit.fail('menu-outside-click-not-closed', page_name,
                           '390x844', {'open': True}, state=scheme,
                           component='site-nav-menu')
            if page_name == 'home':
                # Re-open and follow the in-page #modes link.
                summary.click()
                page.wait_for_timeout(50)
                link = page.locator('.gs-nav-menu .gs-nav-link',
                                    has_text='实验大厅')
                if link.count():
                    link.first.click()
                    page.wait_for_timeout(150)
                    still_open = page.evaluate(
                        "() => document.querySelector('.gs-nav-menu').open")
                    focus_in_modes = page.evaluate("""() => {
                      const a = document.activeElement;
                      return !!a && (a.closest('#modes') !== null ||
                        a.id === 'modes');
                    }""")
                    if still_open:
                        audit.fail('menu-inpage-nav-not-closed', page_name,
                                   '390x844', {'open': True}, state=scheme,
                                   component='site-nav-menu')
                    elif not focus_in_modes:
                        audit.fail('menu-inpage-focus-not-moved', page_name,
                                   '390x844', {'activeTag':
                                       page.evaluate(
                                           "() => document.activeElement ? "
                                           "document.activeElement.tagName : ''")},
                                   state=scheme, component='site-nav-menu')
            assert not errors, (page_name, scheme, errors)
        finally:
            context.close()


def build_summary(report):
    def rows_from(collection, kind):
        rows = []
        for entry in collection:
            check = entry['check']
            page = entry['page']
            viewport = entry['viewport']
            state = entry.get('state', 'default')
            component = entry.get('component')
            detail = entry.get('detail')
            labels = []
            if isinstance(detail, list):
                for item in detail:
                    if isinstance(item, dict):
                        comp = item.get('component') or component or 'page'
                        label = item.get('text') or item.get('id') or ''
                        labels.append((comp, label))
                    else:
                        labels.append((component or 'page', str(item)))
            else:
                comp = component
                if not comp and isinstance(detail, dict):
                    comp = detail.get('component')
                if not comp:
                    comp = {
                        'link-wall': 'training-entry',
                        'premature-result-panel': 'session-result',
                        'duplicate-instructions': 'session-result',
                        'competing-primary-actions': 'first-visit',
                        'contrast-below-threshold': 'page-text',
                        'required-control-missing': 'required-control',
                    }.get(check, 'page')
                label = ''
                if isinstance(detail, dict):
                    label = detail.get('text') or detail.get('id') or ''
                labels.append((comp, label))
            for comp, label in labels:
                rows.append({
                    'kind': kind, 'check': check, 'component': comp,
                    'state': state, 'page': page, 'viewport': viewport,
                    'label': label})
        return rows

    hard_rows = rows_from(report['hard_failures'], 'hard')
    adv_rows = rows_from(report['advisory'], 'advisory')

    def group(rows):
        grouped = {}
        for row in rows:
            key = (row['kind'], row['check'], row['component'], row['state'])
            bucket = grouped.setdefault(key, {
                'kind': row['kind'], 'check': row['check'],
                'component': row['component'], 'state': row['state'],
                'occurrences': 0, 'pages': set(), 'viewports': set(),
                'sample_labels': []})
            bucket['occurrences'] += 1
            bucket['pages'].add(row['page'])
            bucket['viewports'].add(row['viewport'])
            if row['label'] and len(bucket['sample_labels']) < 3 and \
                    row['label'] not in bucket['sample_labels']:
                bucket['sample_labels'].append(row['label'])
        result = []
        for bucket in grouped.values():
            bucket['pages'] = sorted(bucket['pages'])
            bucket['viewports'] = sorted(bucket['viewports'])
            result.append(bucket)
        result.sort(key=lambda b: (0 if b['kind'] == 'hard' else 1,
                                   -b['occurrences'], b['check']))
        return result

    by_check = {}
    for row in hard_rows + adv_rows:
        key = (row['kind'], row['check'])
        by_check[key] = by_check.get(key, 0) + 1
    exception_counts = {}
    for entry in report['exceptions']:
        detail = entry['detail']
        reason = detail.get('reason', 'unknown')
        count = detail.get('count', 1) if reason == 'collapsed-invisible' else 1
        exception_counts[reason] = exception_counts.get(reason, 0) + count
    return {
        'hard_failure_entries': len(report['hard_failures']),
        'hard_failure_items': len(hard_rows),
        'advisory_entries': len(report['advisory']),
        'advisory_items': len(adv_rows),
        'exception_entries': len(report['exceptions']),
        'exception_counts': exception_counts,
        'by_check': [
            {'kind': kind, 'check': check, 'count': count}
            for (kind, check), count in sorted(by_check.items())],
        'groups': group(hard_rows + adv_rows),
        'notes': [
            'Counts are occurrences across pages, viewports and states; '
            'groups by check/component/state are the actionable units.',
            'Advisory small-target items are below 32px (44px for coarse '
            'pointer/narrow viewport) but already meet the 24px hard floor.',
            'Inline text links, disabled controls and collapsed details '
            'contents are logged as exceptions with reasons and are not '
            'counted as hard target failures.',
        ],
    }


KNOWN_SECTIONS = {
    'all', 'gates', 'layout', 'focus', 'contrast', 'navigation', 'extremes',
    'gallery', 'dark', 'states', 'interaction', 'self-test',
}
ALL_SECTIONS = {
    'layout', 'focus', 'contrast', 'navigation', 'extremes', 'gallery',
    'dark', 'states', 'interaction', 'self-test',
}


def resolve_sections(only):
    tokens = [s.strip() for s in only.split(',') if s.strip()]
    if not tokens:
        raise SystemExit(
            '--only must select at least one section; choose from: '
            + ', '.join(sorted(KNOWN_SECTIONS)))
    unknown = sorted(set(tokens) - KNOWN_SECTIONS)
    if unknown:
        raise SystemExit(
            'unknown --only section(s): ' + ', '.join(unknown)
            + '; expected: ' + ', '.join(sorted(KNOWN_SECTIONS)))
    if 'all' in tokens:
        return set(ALL_SECTIONS)
    return set(tokens)


def run(args):
    sections = resolve_sections(args.only)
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
        audit.report['sections_requested'] = sorted(sections)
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
                                    'session-a-link': 'main .tools:not(.training-entry) a[href*="session=a"]',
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

        if 'gates' in sections:
            check_boundary_self_test(audit, browser)
            check_home_details_states(audit, browser, base)
            check_training_states(audit, browser, base)
            check_header_states(audit, browser, base)
            check_menu_behavior(audit, browser, base)
        if 'layout' in sections:
            check_home_details_states(audit, browser, base)
        if 'states' in sections:
            check_training_states(audit, browser, base)
        if 'interaction' in sections:
            check_header_states(audit, browser, base)
            check_menu_behavior(audit, browser, base)
        if 'self-test' in sections:
            check_boundary_self_test(audit, browser)
        if 'extremes' in sections:
            check_extremes(audit, browser, base)
        if 'gallery' in sections:
            check_gallery(audit, browser, base)

    report = audit.report
    report['hard_failure_count'] = len(report['hard_failures'])
    report['advisory_count'] = len(report['advisory'])
    report['exception_count'] = len(report['exceptions'])
    report['checks_executed'] = len(report['checks'])
    report['summary'] = build_summary(report)
    out = dest / 'visual-audit-report.json'
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(f'report: {out}')
    print(f'hard failures: {report["hard_failure_count"]} '
          f'advisory: {report["advisory_count"]}')
    print(f'exceptions: {report["exception_count"]} '
          f'(reasons: {report["summary"]["exception_counts"]})')
    print(f'checks executed: {report["checks_executed"]} '
          f'(sections: {", ".join(report["sections_requested"])})')
    print('summary groups (hard first):')
    shown = 0
    for bucket in report['summary']['groups']:
        if bucket['kind'] != 'hard' and shown >= 12:
            break
        print(f'  [{bucket["kind"]}] {bucket["check"]} '
              f'component={bucket["component"]} state={bucket["state"]} '
              f'occurrences={bucket["occurrences"]}')
        shown += 1
    for failure in report['hard_failures'][:40]:
        detail = json.dumps(failure['detail'], ensure_ascii=False)[:220]
        print(f'FAIL [{failure["check"]}] {failure["page"]} '
              f'{failure["viewport"]} {detail}')
    if not report['checks']:
        raise SystemExit(
            'no checks were executed for requested sections: '
            + ', '.join(report['sections_requested']))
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
