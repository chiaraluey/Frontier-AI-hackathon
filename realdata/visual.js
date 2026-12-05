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
  const basisOf = m => [[m.m11,m.m12,m.m13], [m.m21,m.m22,m.m23], [m.m31,m.m32,m.m33]];
  const axes = m => basisOf(m).map(axis => axis.map(n => n/(Math.hypot(...axis) || 1)));
  const matrixOf = basis => new DOMMatrix([...basis.flatMap(axis => [...axis,0]), 0,0,0,1]);
  const rotationOf = m => {
    let basis = basisOf(m);
    for (let step = 0; step < 32; step++) {
      const inverse = basisOf(matrixOf(basis).inverse());
      const next = basis.map((axis,i) => axis.map((n,j) => (n + inverse[j][i])/2));
      if (!next.every(axis => axis.every(Number.isFinite))) return null;
      if (next.every((axis,i) => axis.every((n,j) => Math.abs(n-basis[i][j]) < 1e-8))) return next;
      basis = next;
    }
    return null;
  };
  const localTransform = e => {
    const s = getComputedStyle(e);
    const m = new DOMMatrix(s.transform === 'none' ? undefined : s.transform);
    m.m14 = m.m24 = m.m34 = 0;
    m.m44 = 1;
    const parts = s.rotate.split(' ');
    const value = parts.pop();
    const angle = parseFloat(value) * (value.endsWith('grad') ? 0.9
      : value.endsWith('rad') ? 180 / Math.PI : value.endsWith('turn') ? 360 : 1);
    const axis = parts.length === 3 ? parts.map(Number)
      : parts[0] === 'x' ? [1,0,0] : parts[0] === 'y' ? [0,1,0] : [0,0,1];
    const r = Number.isFinite(angle) ? new DOMMatrix().rotateAxisAngle(...axis, angle) : new DOMMatrix();
    const [x=1,y=x,z=1] = s.scale === 'none' ? [] : s.scale.split(' ').map(Number);
    return r.scale(x,y,z).multiply(m);
  };
  const isFace = (e, object) => {
    const s = getComputedStyle(e);
    return e === object || e instanceof SVGElement || e.matches('canvas,img')
      || s.backgroundImage !== 'none' || s.backgroundColor !== 'rgba(0, 0, 0, 0)'
      || ['Top','Right','Bottom','Left'].some(side => parseFloat(s['border'+side+'Width']) > 0);
  };
  const visibleFace = e => {
    if (!e.checkVisibility({opacityProperty:true, visibilityProperty:true, contentVisibilityAuto:true})) return false;
    const {width,height} = e.getBoundingClientRect();
    return width > 0.5 && height > 0.5;
  };
  const allows3D = s => [s.overflowX,s.overflowY].every(value => value === 'visible' || value === 'clip')
    && +s.opacity === 1 && s.filter === 'none' && s.clip === 'auto'
    && s.clipPath === 'none' && s.isolation === 'auto' && s.mixBlendMode === 'normal'
    && s.maskImage === 'none' && (!s.maskBorderSource || s.maskBorderSource === 'none')
    && !/\b(paint|strict|content)\b/.test(s.contain) && s.contentVisibility === 'visible';
  const pose = {};
  let depth = false;
  if (scene) {
    const cache = new WeakMap();
    const contexts = new WeakMap();
    const depthContext = parent => {
      if (!contexts.has(parent)) {
        const s = getComputedStyle(parent);
        let root = null;
        if (parent === scene || (s.perspective !== 'none' && allows3D(s))) root = parent;
        else if (s.transformStyle === 'preserve-3d' && allows3D(s)) {
          root = depthContext(parent.parentElement) || parent;
        }
        contexts.set(parent, root);
      }
      return contexts.get(parent);
    };
    const composed = e => {
      if (!cache.has(e)) {
        const local = localTransform(e);
        cache.set(e, e === scene ? local : composed(e.parentElement).multiply(local));
      }
      return cache.get(e);
    };
    for (const object of scene.querySelectorAll('[data-object-id]')) {
      const depths = new Map();
      const faces = [object, ...object.querySelectorAll('*')].filter(e =>
        e.closest('[data-object-id]') === object && !e.closest('[data-object-label]') && isFace(e, object));
      for (const [index,e] of faces.entries()) {
        if (!visibleFace(e)) continue;
        const matrix = composed(e);
        const basis = axes(matrix);
        if (basis.some(axis => !axis.some(Boolean))) continue;
        const key = JSON.stringify(e === object ? [object.dataset.objectId]
          : [object.dataset.objectId, faces.length, index, e.localName]);
        const rotation = rotationOf(matrix);
        if (rotation) pose[key] = rotation;
        const root = depthContext(e.parentElement);
        if (!root) continue;
        const inContext = root === scene ? matrix
          : composed(root.parentElement).inverse().multiply(matrix);
        const contextBasis = axes(inContext);
        const z = depths.get(root) || [];
        z.push(inContext.m43);
        depths.set(root, z);
        depth ||= [contextBasis[0][2],contextBasis[1][2],contextBasis[2][0],contextBasis[2][1]]
          .some(n => Math.abs(n) > 0.002);
      }
      for (const z of depths.values()) depth ||= Math.max(...z) - Math.min(...z) > 0.5;
    }
  }
  return {
    marks:group('data-chart-mark'), ticks:group('data-chart-tick'), values:group('data-chart-value'),
    axis:group('data-chart-zero'), origin:group('data-chart-origin'),
    scene:scene ? info(scene) : null, depth, pose,
    objects:group('data-object-id'), labels:group('data-object-label'),
  };
}
