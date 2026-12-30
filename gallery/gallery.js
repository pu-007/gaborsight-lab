/* GaborSight Visual Gallery — minimal, dependency-free browser interactions:
   - accessible image lightbox (dialog, keyboard navigation, focus restore)
   - reduced-motion toggle persisted locally (no network, no tracking) */
(() => {
  'use strict';

  const root = document.documentElement;
  const motionToggle = document.getElementById('motion-toggle');
  const motionQuery = window.matchMedia
    ? window.matchMedia('(prefers-reduced-motion: reduce)')
    : null;
  const motionKey = 'gabor-sight-gallery:motion';

  const readMotion = () => {
    try {
      return window.localStorage.getItem(motionKey);
    } catch (_) {
      return null;
    }
  };

  const applyMotion = (reduced) => {
    root.dataset.motion = reduced ? 'reduced' : 'full';
    if (motionToggle) {
      motionToggle.setAttribute('aria-pressed', reduced ? 'true' : 'false');
      motionToggle.title = reduced
        ? '当前为减少动态效果；点击恢复标准效果'
        : '当前为标准效果；点击减少动态效果';
    }
  };

  const storedMotion = readMotion();
  const initialReduced = storedMotion === 'reduced'
    ? true
    : storedMotion === 'full'
      ? false
      : Boolean(motionQuery && motionQuery.matches);
  applyMotion(initialReduced);

  if (motionToggle) {
    motionToggle.addEventListener('click', () => {
      const nextReduced = root.dataset.motion !== 'reduced';
      applyMotion(nextReduced);
      try {
        window.localStorage.setItem(motionKey, nextReduced ? 'reduced' : 'full');
      } catch (_) {
        /* Storage may be unavailable in private or locked-down contexts. */
      }
    });
  }

  if (motionQuery) {
    const onChange = (event) => {
      if (readMotion() === null) applyMotion(event.matches);
    };
    if (typeof motionQuery.addEventListener === 'function') {
      motionQuery.addEventListener('change', onChange);
    } else if (typeof motionQuery.addListener === 'function') {
      motionQuery.addListener(onChange);
    }
  }

  const dialog = document.getElementById('lightbox');
  if (!dialog) return;

  const triggers = Array.from(document.querySelectorAll('[data-lightbox]'));
  if (!triggers.length) return;

  const imageWrap = document.getElementById('lightbox-image-wrap');
  const image = document.getElementById('lightbox-image');
  const caption = dialog.querySelector('.lightbox-caption');
  const title = document.getElementById('lightbox-title');
  const description = document.getElementById('lightbox-desc');
  const counter = document.getElementById('lightbox-counter');
  const closeButton = document.getElementById('lightbox-close');
  const prevButton = document.getElementById('lightbox-prev');
  const nextButton = document.getElementById('lightbox-next');
  const fitButton = document.getElementById('lightbox-zoom-fit');
  const actualButton = document.getElementById('lightbox-zoom-actual');
  const topButton = document.getElementById('lightbox-top');
  const originalLink = document.getElementById('lightbox-original');
  const downloadLink = document.getElementById('lightbox-download');
  const scrollHint = document.getElementById('lightbox-scroll-hint');

  let group = [];
  let index = 0;
  let lastTrigger = null;
  let restoreFocus = true;

  const resetScroll = () => {
    if (imageWrap) {
      imageWrap.scrollTop = 0;
      imageWrap.scrollLeft = 0;
    }
    if (caption) {
      caption.scrollTop = 0;
      caption.scrollLeft = 0;
    }
  };

  const hasHorizontalOverflow = () => Boolean(
    imageWrap && imageWrap.scrollWidth > imageWrap.clientWidth + 1,
  );

  const updateOverflowState = () => {
    const overflowing = hasHorizontalOverflow();
    if (scrollHint) scrollHint.hidden = !overflowing;
    if (imageWrap) {
      if (overflowing) {
        imageWrap.setAttribute('aria-describedby', 'lightbox-scroll-hint');
      } else {
        imageWrap.removeAttribute('aria-describedby');
      }
    }
  };

  const defaultZoom = () => (
    window.matchMedia && window.matchMedia('(max-width: 900px)').matches
      ? 'actual'
      : 'fit'
  );

  const setZoom = (mode, reset = true) => {
    const next = mode === 'actual' ? 'actual' : 'fit';
    dialog.dataset.zoom = next;
    if (fitButton) {
      fitButton.setAttribute('aria-pressed', next === 'fit' ? 'true' : 'false');
    }
    if (actualButton) {
      actualButton.setAttribute('aria-pressed', next === 'actual' ? 'true' : 'false');
    }
    if (reset) resetScroll();
    updateOverflowState();
  };

  const show = (position) => {
    const trigger = group[position];
    if (!trigger) return;
    const focusWasInCaption = Boolean(
      caption && document.activeElement && caption.contains(document.activeElement)
        && document.activeElement !== caption
        && document.activeElement !== title,
    );
    index = position;
    const data = trigger.dataset;
    image.src = data.src || '';
    image.alt = data.alt || '';
    title.textContent = data.title || '';
    description.textContent = data.desc || '';
    counter.textContent = `${position + 1} / ${group.length}`;

    const original = data.original || data.src || '';
    originalLink.href = original;
    originalLink.hidden = !original;

    if (data.download && data.filename) {
      downloadLink.href = data.download;
      downloadLink.setAttribute('download', data.filename);
      downloadLink.textContent = data.filename.toLowerCase().endsWith('.png')
        ? '下载 PNG'
        : '下载原文件';
      downloadLink.hidden = false;
    } else {
      downloadLink.hidden = true;
    }

    const multiple = group.length > 1;
    prevButton.hidden = !multiple;
    nextButton.hidden = !multiple;
    resetScroll();
    if (typeof window.requestAnimationFrame === 'function') {
      window.requestAnimationFrame(() => {
        resetScroll();
        updateOverflowState();
      });
    } else {
      updateOverflowState();
    }
    if (focusWasInCaption && title && typeof title.focus === 'function') {
      title.focus({ preventScroll: true });
    }
  };

  const focusables = () => Array.from(
    dialog.querySelectorAll(
      'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])',
    ),
  ).filter((el) => !el.hidden && el.getClientRects().length > 0);

  const open = (trigger) => {
    lastTrigger = trigger;
    restoreFocus = true;
    const groupName = trigger.dataset.group || '';
    group = triggers.filter((item) => (item.dataset.group || '') === groupName);
    if (!group.includes(trigger)) group = [trigger];
    setZoom(defaultZoom(), false);
    show(Math.max(0, group.indexOf(trigger)));
    if (typeof dialog.showModal === 'function') {
      if (!dialog.open) dialog.showModal();
    } else {
      dialog.setAttribute('open', '');
      dialog.setAttribute('role', 'dialog');
      dialog.setAttribute('aria-modal', 'true');
    }
    root.classList.add('lightbox-open');
    updateOverflowState();
    closeButton.focus();
    if (typeof window.requestAnimationFrame === 'function') {
      window.requestAnimationFrame(() => {
        resetScroll();
        updateOverflowState();
      });
    } else {
      updateOverflowState();
    }
  };

  const alignTop = () => {
    const focusInCaption = Boolean(
      caption && document.activeElement && caption.contains(document.activeElement)
        && document.activeElement !== caption
        && document.activeElement !== title,
    );
    resetScroll();
    if (focusInCaption && title && typeof title.focus === 'function') {
      title.focus({ preventScroll: true });
    }
    updateOverflowState();
  };

  const close = () => {
    if (dialog.open) {
      if (typeof dialog.close === 'function') dialog.close();
      else dialog.removeAttribute('open');
    }
    root.classList.remove('lightbox-open');
    const target = lastTrigger;
    lastTrigger = null;
    if (restoreFocus && target && typeof target.focus === 'function') {
      target.focus({ preventScroll: false });
    }
  };

  const step = (delta) => {
    if (group.length < 2) return;
    const next = (index + delta + group.length) % group.length;
    show(next);
  };

  triggers.forEach((trigger) => {
    trigger.addEventListener('click', () => open(trigger));
  });

  closeButton.addEventListener('click', close);
  prevButton.addEventListener('click', () => step(-1));
  nextButton.addEventListener('click', () => step(1));
  if (fitButton) fitButton.addEventListener('click', () => setZoom('fit'));
  if (actualButton) actualButton.addEventListener('click', () => setZoom('actual'));
  if (topButton) topButton.addEventListener('click', alignTop);
  image.addEventListener('load', updateOverflowState);
  window.addEventListener('resize', updateOverflowState);

  dialog.addEventListener('cancel', (event) => {
    event.preventDefault();
    close();
  });

  dialog.addEventListener('click', (event) => {
    if (event.target === dialog) close();
  });

  dialog.addEventListener('close', () => {
    root.classList.remove('lightbox-open');
    const target = lastTrigger;
    lastTrigger = null;
    if (restoreFocus && target && typeof target.focus === 'function') {
      target.focus({ preventScroll: false });
    }
  });

  dialog.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      event.preventDefault();
      close();
      return;
    }
    if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
      const target = event.target;
      const canvasHasFocus = Boolean(
        imageWrap && (target === imageWrap || imageWrap.contains(target)),
      );
      if (canvasHasFocus && hasHorizontalOverflow()) {
        return;
      }
      event.preventDefault();
      step(event.key === 'ArrowLeft' ? -1 : 1);
      return;
    }
    if (event.key === 'Home' || event.key === 'End') {
      const target = event.target;
      if (imageWrap && (target === imageWrap || imageWrap.contains(target))) {
        event.preventDefault();
        imageWrap.scrollTop = event.key === 'Home' ? 0 : imageWrap.scrollHeight;
        return;
      }
    }
    if (event.key !== 'Tab') return;
    const items = focusables();
    if (!items.length) return;
    const first = items[0];
    const last = items[items.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  });
})();
