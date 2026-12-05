() => {
  const box = e => {
    const r = e.getBoundingClientRect();
    return {left:r.left, right:r.right, top:r.top, bottom:r.bottom, width:r.width, height:r.height};
  };
  const info = e => {
    const shown = box(e);
    const b = {...shown};
    let visible = true;
    for (let p=e; p; p=p.parentElement) {
      const s = getComputedStyle(p);
      if (s.visibility !== 'visible' || s.display === 'none' || +s.opacity <= 0.05) visible = false;
      if (p === e || p === document.body || p === document.documentElement) continue;
      const r = box(p);
      if (s.overflowX !== 'visible') {
        shown.left = Math.max(shown.left, r.left); shown.right = Math.min(shown.right, r.right);
      }
      if (s.overflowY !== 'visible') {
        shown.top = Math.max(shown.top, r.top); shown.bottom = Math.min(shown.bottom, r.bottom);
      }
    }
    const range = document.createRange();
    const text = [];
    let content = '';
    const walker = document.createTreeWalker(e, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      let readable = true;
      for (let p = node.parentElement; p; p = p.parentElement) {
        const style = getComputedStyle(p);
        if (style.display === 'none' || style.visibility !== 'visible' || +style.opacity <= 0.05) readable = false;
        if (p === e) break;
      }
      if (!readable) continue;
      range.selectNodeContents(node);
      const rects = [...range.getClientRects()].filter(r => r.width > 0.5 && r.height > 0.5);
      if (!rects.length && node.textContent.trim()) continue;
      content += node.textContent;
      text.push(...rects.map(r => ({left:r.left, right:r.right, top:r.top, bottom:r.bottom})));
    }
    const s = getComputedStyle(e);
    const fill = e instanceof SVGElement ? s.fill : s.backgroundColor;
    const painted = !['none', 'transparent', 'rgba(0, 0, 0, 0)'].includes(fill) &&
      (!(e instanceof SVGElement) || +s.fillOpacity > 0.05);
    return {b, shown, visible, text, content, painted};
  };
  const group = attr => [...document.querySelectorAll('['+attr+']')].map(e => ({id:e.getAttribute(attr), ...info(e)}));
  const scene = document.querySelector('[data-scene]');
  const orientation = m => [[m.m11,m.m12,m.m13], [m.m21,m.m22,m.m23], [m.m31,m.m32,m.m33]]
    .flatMap(axis => axis.map(n => Math.round(1000*n/(Math.hypot(...axis) || 1))));
  const readOrientation = e => {
    const s = getComputedStyle(e);
    const m = new DOMMatrixReadOnly(s.transform === 'none' ? undefined : s.transform);
    const parts = s.rotate.split(' ');
    const angle = parts.pop();
    const radians = angle.endsWith('rad') ? parseFloat(angle) * 180 / Math.PI : parseFloat(angle);
    const axis = parts.length === 3 ? parts.map(Number)
      : parts[0] === 'x' ? [1,0,0] : parts[0] === 'y' ? [0,1,0] : [0,0,1];
    const r = Number.isFinite(radians) ? new DOMMatrix().rotateAxisAngle(...axis, radians) : new DOMMatrix();
    const depth = [m,r].some(q => [q.m13,q.m23,q.m31,q.m32].some(n => Math.abs(n) > 0.002));
    if (!depth || !e.checkVisibility({opacityProperty:true, visibilityProperty:true, contentVisibilityAuto:true})) return [];
    const {width,height} = e.getBoundingClientRect();
    return width > 0.5 && height > 0.5 ? [[...orientation(m), ...orientation(r)]] : [];
  };
  const pose = scene && [...scene.querySelectorAll('[data-object-id]')].flatMap(object => {
    const orientations = [];
    for (let e = object; e; e = e.parentElement) {
      orientations.push(...readOrientation(e));
      if (e === scene) break;
    }
    for (const e of object.querySelectorAll('*')) {
      if (e.closest('[data-object-id]') === object && !e.closest('[data-object-label]')) {
        orientations.push(...readOrientation(e));
      }
    }
    return orientations.length ? [[object.getAttribute('data-object-id'), orientations]] : [];
  }).sort(([a], [b]) => a.localeCompare(b));
  return {
    marks:group('data-chart-mark'), ticks:group('data-chart-tick'), values:group('data-chart-value'),
    axis:group('data-chart-zero'), origin:group('data-chart-origin'),
    scene:scene ? info(scene) : null, pose,
    objects:group('data-object-id'), labels:group('data-object-label'),
  };
}
