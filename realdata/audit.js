// Runs inside the page. Returns layout defects and what is actually readable on screen.
options => {
  const {trace = false, viewportWidth = screen.width} = options || {};
  // layout viewport: on a phone that zooms out to fit overflow, innerWidth grows but this stays the device width
  const vw = document.documentElement.clientWidth || window.innerWidth, out = [];
  const rect = r => ({left:r.left, top:r.top, right:r.right, bottom:r.bottom});
  const add = (rule, el, detail, box, region) => {
    const defect = {rule, detail: (detail || '').slice(0, 90),
      el: el ? (el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/)[0] : '')) : ''};
    if (trace && el) defect.geometry = {box: rect(box || el.getBoundingClientRect()), region};
    out.push(defect);
  };
  const vis = el => { const s = getComputedStyle(el), r = el.getBoundingClientRect();
    return s.visibility !== 'hidden' && s.display !== 'none' && parseFloat(s.opacity) > 0.05 && r.width > 0 && r.height > 0; };
  const visuallyHidden = el => {
    const s = getComputedStyle(el), rect = s.clip.match(/^rect\(([^)]+)\)$/i);
    const clipRect = rect && rect[1].split(/[,\s]+/).filter(Boolean).length === 4 &&
      rect[1].split(/[,\s]+/).filter(Boolean).every(value => parseFloat(value) === 0);
    const inset = s.clipPath.match(/^inset\(([^)]*)\)/i);
    let clipPath = false;
    if (inset) {
      const values = inset[1].split(/\s+round\s+/i)[0].trim().split(/\s+/);
      if (values.length > 0 && values.length <= 4 && values.every(value => value.endsWith('%'))) {
        const n = values.map(parseFloat);
        const [top, right, bottom, left] = n.length === 1 ? [n[0], n[0], n[0], n[0]]
          : n.length === 2 ? [n[0], n[1], n[0], n[1]]
            : n.length === 3 ? [n[0], n[1], n[2], n[1]] : n;
        clipPath = top + bottom >= 100 && right + left >= 100;
      }
    }
    const box = el.getBoundingClientRect();
    const clippedBox = (box.width <= 1 || box.height <= 1) && (s.overflowX === 'hidden' || s.overflowY === 'hidden');
    return clipRect || clipPath || clippedBox;
  };
  const hiddenUp = el => { for (let e = el; e && e !== document.documentElement; e = e.parentElement) {
    const s = getComputedStyle(e); if (s.display === 'none' || s.visibility === 'hidden' || parseFloat(s.opacity) <= 0.05 || visuallyHidden(e)) return true; } return false; };
  const rgba = c => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null;
    const p = m[1].split(/[, /]+/).filter(Boolean).map(Number); return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; };
  const lum = c => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const bgOf = el => { for (let e = el; e; e = e.parentElement) { const s = getComputedStyle(e);
      if (s.backgroundImage && s.backgroundImage !== 'none') return null;
      const c = rgba(s.backgroundColor); if (c && c[3] >= 0.99) return c; if (c && c[3] > 0.01) return null; }
    return [255, 255, 255, 1]; };

  if (vw > viewportWidth + 1)
    add('page-shrunk-to-fit', document.documentElement, 'laid out ' + vw + 'px wide on a ' + viewportWidth + 'px screen');
  if (document.documentElement.scrollWidth > vw + 1)
    add('page-scrolls-sideways', document.documentElement, 'page is ' + document.documentElement.scrollWidth + 'px wide in a ' + vw + 'px window');

  // text leaves: elements that directly contain non-empty text
  const leaves = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const seen = new Set();
  while (walker.nextNode()) {
    const t = walker.currentNode, el = t.parentElement;
    if (!t.nodeValue.trim() || !el || seen.has(el) || ['SCRIPT', 'STYLE', 'NOSCRIPT', 'OPTION'].includes(el.tagName)) continue;
    seen.add(el);
    if (hiddenUp(el)) continue;
    const range = document.createRange(); range.selectNodeContents(el);
    const rects = [...range.getClientRects()].filter(r => r.width > 0.5 && r.height > 0.5);
    if (!rects.length) continue;
    const box = {left: Math.min(...rects.map(r => r.left)), right: Math.max(...rects.map(r => r.right)),
                 top: Math.min(...rects.map(r => r.top)), bottom: Math.max(...rects.map(r => r.bottom))};
    // what is actually painted: the text box cut down by any ancestor that clips
    const shown = {...box};
    for (let e = el, depth = 0; e && e !== document.body && depth < 8; e = e.parentElement, depth++) {
      const cs = getComputedStyle(e), r = e.getBoundingClientRect();
      if (cs.overflowX !== 'visible') { shown.left = Math.max(shown.left, r.left); shown.right = Math.min(shown.right, r.right); }
      if (cs.overflowY !== 'visible') { shown.top = Math.max(shown.top, r.top); shown.bottom = Math.min(shown.bottom, r.bottom); }
    }
    leaves.push({el, box, shown, text: el.textContent.trim()});
    if (leaves.length > 6000) break;
  }
  const flagged = new Set();
  for (const {el, box, shown, text} of leaves) {
    const s = getComputedStyle(el);
    // clipped: some ancestor (or itself) cuts the text off
    for (let e = el, depth = 0; e && e !== document.body && depth < 6; e = e.parentElement, depth++) {
      const cs = getComputedStyle(e);
      const cx = cs.overflowX !== 'visible' && cs.overflowX !== 'auto' && cs.overflowX !== 'scroll';
      const cy = cs.overflowY !== 'visible' && cs.overflowY !== 'auto' && cs.overflowY !== 'scroll';
      if ((cx && e.scrollWidth > e.clientWidth + 1) || (cy && e.scrollHeight > e.clientHeight + 1)) {
        const r = e.getBoundingClientRect();
        if (box.right > r.right + 1 || box.bottom > r.bottom + 1 || e === el) {
          const full = (el.getAttribute('title') || e.getAttribute('title') || '').trim();
          if (!(full && full.includes(text.slice(0, 200))) && !flagged.has(el)) {
            flagged.add(el);
            add('text-cut-off', el, trace ? `${e.scrollWidth}/${e.clientWidth}px wide · ${e.scrollHeight}/${e.clientHeight}px high · ${text}` : text,
              box, trace ? rect(r) : undefined);
          }
        }
        break;
      }
    }
    // spills out of the nearest painted box
    for (let e = el.parentElement, depth = 0; e && e !== document.body && depth < 5; e = e.parentElement, depth++) {
      const cs = getComputedStyle(e), bg = rgba(cs.backgroundColor);
      const painted = (bg && bg[3] > 0.01) || parseFloat(cs.borderLeftWidth) + parseFloat(cs.borderRightWidth) > 0 || cs.boxShadow !== 'none';
      if (!painted) continue;
      const r = e.getBoundingClientRect();
      if (r.width > 0 && (shown.right > r.right + 2 || shown.left < r.left - 2) && !flagged.has(el)) {
        flagged.add(el); add('text-spills-out-of-box', el, text, box, trace ? rect(r) : undefined);
      }
      break;
    }
    if ((shown.right > vw + 2 || shown.left < -2) && shown.right - shown.left > 1 && !flagged.has(el)) {
      let scroller = false;
      for (let e = el.parentElement; e && e !== document.body; e = e.parentElement) {
        const ox = getComputedStyle(e).overflowX; if ((ox === 'auto' || ox === 'scroll') && e.scrollWidth > e.clientWidth) { scroller = true; break; } }
      if (!scroller) {
        flagged.add(el); add('text-off-screen', el, text, box, trace ? {left:0, right:vw, top:box.top, bottom:box.bottom} : undefined);
      }
    }
    const fs = parseFloat(s.fontSize);
    if (fs < 11) add('text-too-small', el, fs + 'px: ' + text);
    const fg = rgba(s.color), bg = bgOf(el);
    if (fg && bg && fg[3] >= 0.99) {
      const a = lum(fg), b = lum(bg), ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
      const large = fs >= 24 || (fs >= 18.66 && parseInt(s.fontWeight) >= 700);
      if (ratio < (large ? 3 : 4.5)) add('low-contrast', el, ratio.toFixed(2) + ':1 ' + text, box);
    }
    if (/\b(undefined|NaN|Invalid Date)\b|\[object Object\]|(^|[\s:])null($|[\s,])/.test(text)) add('broken-value-shown', el, text);
  }
  // overlapping text
  const sorted = leaves.filter(l => l.shown.right - l.shown.left > 1 && l.shown.bottom - l.shown.top > 1)
    .map(l => ({el: l.el, box: l.shown, text: l.text})).sort((a, b) => a.box.top - b.box.top);
  let overlaps = 0;
  for (let i = 0; i < sorted.length && overlaps < 25; i++) {
    const a = sorted[i];
    for (let j = i + 1; j < sorted.length && sorted[j].box.top < a.box.bottom - 3; j++) {
      const b = sorted[j];
      if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
      const w = Math.min(a.box.right, b.box.right) - Math.max(a.box.left, b.box.left);
      const h = Math.min(a.box.bottom, b.box.bottom) - Math.max(a.box.top, b.box.top);
      if (w > 4 && h > 4) {
        overlaps++;
        add('text-overlaps', a.el, a.text.slice(0, 40) + ' / ' + b.text.slice(0, 40), a.box,
          trace ? {left:Math.max(a.box.left,b.box.left), right:Math.min(a.box.right,b.box.right),
            top:Math.max(a.box.top,b.box.top), bottom:Math.min(a.box.bottom,b.box.bottom)} : undefined);
        break;
      }
    }
  }
  const inlineLinkHasOtherText = link => {
    let parent = link.parentElement;
    while (parent && parent !== document.body && getComputedStyle(parent).display === 'inline')
      parent = parent.parentElement;
    if (!parent) return false;
    const walker = document.createTreeWalker(parent, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      if (!node.nodeValue.trim() || link.contains(node) || node.parentElement.closest('a[href]')) continue;
      return true;
    }
    return false;
  };
  if (vw < 1024) {
    document.querySelectorAll('button,a[href],input,select,[role="button"]').forEach(el => {
      if (!vis(el) || hiddenUp(el) || (el.matches('a[href]') && inlineLinkHasOtherText(el))) return;
      const r = el.getBoundingClientRect();
      if (r.width < 24 || r.height < 24)
        add('tap-target-too-small', el, Math.round(r.width) + '×' + Math.round(r.height) + ' CSS px');
    });
  }
  const hasAccessibleName = el => {
    if ((el.getAttribute('aria-label') || '').trim() || (el.getAttribute('title') || '').trim()) return true;
    const labelledby = (el.getAttribute('aria-labelledby') || '').split(/\s+/).filter(Boolean);
    if (labelledby.some(id => (document.getElementById(id)?.textContent || '').trim())) return true;
    if (el.tagName === 'INPUT' && (el.getAttribute('placeholder') || '').trim()) return true;
    if ((el.textContent || '').trim()) return true;
    return [...document.querySelectorAll('label')].some(label => label.control === el && label.textContent.trim());
  };
  document.querySelectorAll('button,[role="button"],input,select').forEach(el => {
    if (vis(el) && !hiddenUp(el) && !hasAccessibleName(el))
      add('missing-accessible-name', el, 'visible control has no accessible name');
  });
  const norm = s => s.replace(/\s+/g, ' ').trim();
  // a value scrolled or clipped out of its box sideways (e.g. a money column behind a table's inner scroll) is not readable
  const clippers = [...document.body.querySelectorAll('*')].filter(e => getComputedStyle(e).overflowX !== 'visible' && e.scrollWidth > e.clientWidth + 1);
  const shownText = item => {
    if (!clippers.some(c => c.contains(item) || item.contains(c))) return norm(item.innerText || '');
    const parts = [], w = document.createTreeWalker(item, NodeFilter.SHOW_TEXT), range = document.createRange();
    while (w.nextNode()) {
      const t = w.currentNode, el = t.parentElement;
      if (!t.nodeValue.trim() || !el || ['SCRIPT', 'STYLE', 'NOSCRIPT'].includes(el.tagName)) continue;
      if (!el.checkVisibility({opacityProperty: true, visibilityProperty: true})) continue;
      range.selectNodeContents(t);
      const rects = [...range.getClientRects()].filter(r => r.width > 0.5 && r.height > 0.5);
      if (!rects.length) continue;
      let left = Math.min(...rects.map(r => r.left)), right = Math.max(...rects.map(r => r.right));
      for (let e = el; e && e !== document.body; e = e.parentElement)
        if (getComputedStyle(e).overflowX !== 'visible') { const r = e.getBoundingClientRect(); left = Math.max(left, r.left); right = Math.min(right, r.right); }
      if (right - left > 1) parts.push(t.nodeValue);
    }
    return norm(parts.join(' '));
  };
  const items = [...document.querySelectorAll('[data-item-id]')].filter(vis)
    .map(e => ({id: e.getAttribute('data-item-id'), text: shownText(e), top: e.getBoundingClientRect().top}));
  const metrics = {};
  document.querySelectorAll('[data-metric]').forEach(e => { if (vis(e)) metrics[e.getAttribute('data-metric')] = norm(e.innerText || ''); });
  const empty = [...document.querySelectorAll('[data-role="empty-state"]')].some(vis);
  return {defects: out, items, metrics, empty, pwned: !!window.__PWNED, nodes: document.getElementsByTagName('*').length,
    ...(trace ? {boxes: leaves.slice(0, 250).map(l => l.box)} : {}),
    devicePixelRatio: window.devicePixelRatio, innerWidth: window.innerWidth};
}
