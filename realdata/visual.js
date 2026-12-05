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
    range.selectNodeContents(e);
    const text = [...range.getClientRects()].filter(r => r.width > 0.5 && r.height > 0.5)
      .map(r => ({left:r.left, right:r.right, top:r.top, bottom:r.bottom}));
    const s = getComputedStyle(e);
    const fill = e instanceof SVGElement ? s.fill : s.backgroundColor;
    const painted = !['none', 'transparent', 'rgba(0, 0, 0, 0)'].includes(fill) &&
      (!(e instanceof SVGElement) || +s.fillOpacity > 0.05);
    return {b, shown, visible, text, content: e.textContent, painted};
  };
  const group = attr => [...document.querySelectorAll('['+attr+']')].map(e => ({id:e.getAttribute(attr), ...info(e)}));
  const scene = document.querySelector('[data-scene]');
  const pose = scene && [scene, ...scene.querySelectorAll('*')].flatMap(e => {
    const transform = getComputedStyle(e).transform;
    if (!transform.startsWith('matrix3d(')) return [];
    const m = new DOMMatrixReadOnly(transform);
    return [m.m13,m.m23,m.m31,m.m32].some(n => Math.abs(n) > 0.002) ? [transform] : [];
  });
  return {
    marks:group('data-chart-mark'), ticks:group('data-chart-tick'), values:group('data-chart-value'),
    axis:group('data-chart-zero'), origin:group('data-chart-origin'),
    scene:scene ? info(scene) : null, pose,
    objects:group('data-object-id'), labels:group('data-object-label'),
  };
}
