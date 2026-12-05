(() => {
const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pct = v => v == null ? '—' : Math.round(v * 100) + '%';
const sf2 = v => v == null || !isFinite(v) ? '∞' : (+v).toFixed(2);
const get = u => fetch(u).then(r => r.ok ? r.json() : null).catch(() => null);
const RM = matchMedia('(prefers-reduced-motion: reduce)').matches;
const NS = 'http://www.w3.org/2000/svg';
const G = 9.81, L = 200, YIELD = 50, E0 = 3500, MIN_SF = 2, HOT = 0.6, KNOCK = 0.5;
const WHY = {nominal:'The one load the brief states: 5 kg at the shelf tip.', lean2x:'Someone leans on the shelf or drops a box on it.', lean4x:'A heavy lean, a child climbing, a mover resting a load.', mid2x:'Heavy books mid-shelf move the bending peak inward.', hot40:'Sunny window or hot garage: PLA softens well below its glass transition.', tug:'Pulling an item off sideways bends the bracket across its print layers.'};
const SHORT = {nominal:'Stated 5 kg', lean2x:'Lean 2×', lean4x:'Heavy lean 4×', mid2x:'Mid-shelf 2×', hot40:'Hot room 40 °C', tug:'Sideways tug'};

/* ---------- beam theory (mirrors physical/checker.py) ---------- */
function cut(P, x) {
  const h = [];
  for (let i = 0; i < P.length; i++) {
    const a = P[i], b = P[(i + 1) % P.length];
    if ((a[0] <= x && x < b[0]) || (b[0] <= x && x < a[0])) h.push(a[1] + (x - a[0]) / (b[0] - a[0]) * (b[1] - a[1]));
  }
  h.sort((p, q) => p - q);
  const s = []; for (let k = 0; k + 1 < h.length; k += 2) s.push([h[k], h[k + 1]]);
  return s;
}
function sect(segs, w) {
  if (!segs.length) return null;
  let A = 0, Az = 0; for (const [lo, hi] of segs) { A += w * (hi - lo); Az += w * (hi - lo) * (lo + hi) / 2; }
  const zb = Az / A; let I = 0, c = 0, Iz = 0;
  for (const [lo, hi] of segs) { const h = hi - lo; I += w * h ** 3 / 12 + w * h * ((lo + hi) / 2 - zb) ** 2; c = Math.max(c, Math.abs(lo - zb), Math.abs(hi - zb)); Iz += h * w ** 3 / 12; }
  return {I, c, Iz, cz: w / 2, segs};
}
function sections(P, w) { const out = []; for (let x = .5; x < L; x += 1) out.push([x, sect(cut(P, x), w)]); return out; }
function beam(secs, cs, k = 1) {
  const W = 5 * G, F = cs.mult * W * k, Fs = cs.side * W * k, a = cs.load_frac * L, h = cs.hot ? HOT : 1, E = E0 * h, sy = YIELD * h;
  let worst = Infinity, wx = null, d = 0, gap = false; const sfx = [];
  for (const [x, s] of secs) {
    if (!s) { gap = true; sfx.push([x, 0]); continue; }
    let v = Infinity;
    if (F) { const M = F * Math.max(a - x, 0), sg = M * s.c / s.I; if (sg > 0) v = Math.min(v, sy / sg); d += M * (L - x) / (E * s.I); }
    if (Fs) { const M = Fs * Math.max(a - x, 0), sg = M * s.cz / s.Iz; if (sg > 0) v = Math.min(v, sy * KNOCK / sg); d += M * (L - x) / (E * s.Iz); }
    sfx.push([x, v]); if (v < worst) { worst = v; wx = x; }
  }
  return {sf: worst, x: wx, defl: d, sfx, gap, pass: !gap && worst >= MIN_SF && d <= L / 100};
}
const area = P => Math.abs(P.reduce((s, p, i) => { const q = P[(i + 1) % P.length]; return s + p[0] * q[1] - q[0] * p[1]; }, 0) / 2);
function sfColor(v) {
  if (!isFinite(v)) return '#2f6b4f';
  const t = Math.max(0, Math.min(1, Math.log(Math.max(v, .25) / .25) / Math.log(10 / .25)));
  const st = [[0, [208, 64, 43]], [.3, [217, 138, 43]], [.5, [233, 217, 168]], [1, [47, 107, 79]]];
  for (let i = 1; i < st.length; i++) if (t <= st[i][0]) { const [t0, c0] = st[i - 1], [t1, c1] = st[i], u = (t - t0) / (t1 - t0); return `rgb(${c0.map((c, j) => Math.round(c + (c1[j] - c) * u)).join(',')})`; }
  return 'rgb(47,107,79)';
}

/* ---------- svg helpers ---------- */
const el = (tag, at = {}, parent) => { const e = document.createElementNS(NS, tag); for (const k in at) e.setAttribute(k, at[k]); parent && parent.appendChild(e); return e; };
function thumb(P, w = 54, h = 34, fill = '#17191e') {
  if (!P || P.length < 3) return `<svg viewBox="0 0 ${w} ${h}"><text x="${w / 2}" y="${h / 2 + 3}" font-size="8" text-anchor="middle" fill="#9a9ca1" font-family="IBM Plex Mono">none</text></svg>`;
  const xs = P.map(p => p[0]), zs = P.map(p => p[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), z0 = Math.min(...zs), z1 = Math.max(...zs), pad = 3;
  const s = Math.min((w - 2 * pad) / Math.max(x1 - x0, 1), (h - 2 * pad) / Math.max(z1 - z0, 1));
  return `<svg viewBox="0 0 ${w} ${h}"><polygon points="${P.map(p => ((p[0] - x0) * s + pad).toFixed(1) + ',' + ((z1 - p[1]) * s + pad).toFixed(1)).join(' ')}" fill="${fill}" fill-opacity=".88"/></svg>`;
}
function drawBracket(svg, P, w, cs, opt) {
  const {W, H, padL = 70, padR = 40, padT = 60, padB = 50, k = 1, animate = true} = opt;
  svg.innerHTML = '';
  const zs = P.map(p => p[1]), zmin = Math.min(-60, ...zs), zmax = Math.max(0, ...zs);
  const s = Math.min((W - padL - padR) / L, (H - padT - padB) / (zmax - zmin));
  const X = x => padL + x * s, Z = z => padT + (zmax - z) * s;
  const secs = sections(P, w), r = beam(secs, cs, k);
  const defs = el('defs', {}, svg);
  const gid = 'g' + Math.random().toString(36).slice(2, 8);
  const lg = el('linearGradient', {id: gid, x1: X(0), x2: X(L), y1: 0, y2: 0, gradientUnits: 'userSpaceOnUse'}, defs);
  r.sfx.filter((_, i) => i % 4 === 0 || i === r.sfx.length - 1).forEach(([x, v]) => el('stop', {offset: (x / L).toFixed(3), 'stop-color': sfColor(v)}, lg));
  const hid = 'h' + gid; const pat = el('pattern', {id: hid, width: 6, height: 6, patternUnits: 'userSpaceOnUse', patternTransform: 'rotate(45)'}, defs); el('line', {x1: 0, y1: 0, x2: 0, y2: 6, stroke: '#8a8c91', 'stroke-width': 1.2}, pat);
  // axes
  const ax = el('g', {opacity: .7}, svg);
  for (let x = 0; x <= L; x += 50) { el('line', {x1: X(x), x2: X(x), y1: Z(zmin) + 10, y2: Z(zmin) + 15, stroke: '#9a9ca1'}, ax); const t = el('text', {x: X(x), y: Z(zmin) + 28, 'text-anchor': 'middle', 'font-size': 10, 'font-family': 'IBM Plex Mono', fill: '#9a9ca1'}, ax); t.textContent = x; }
  const tx = el('text', {x: X(L), y: Z(zmin) + 42, 'text-anchor': 'end', 'font-size': 9, 'font-family': 'IBM Plex Mono', fill: '#9a9ca1', 'letter-spacing': 1}, ax); tx.textContent = 'X FROM WALL (MM)';
  // wall
  el('rect', {x: X(0) - 18, y: Z(zmax) - 24, width: 18, height: Z(zmin) - Z(zmax) + 48, fill: `url(#${hid})`, stroke: '#17191e', 'stroke-width': 1}, svg);
  // shelf
  el('rect', {x: X(0), y: Z(0) - 9, width: X(L) - X(0) + 8, height: 8, rx: 2, fill: '#e3e0d6', stroke: '#c9c5b8', 'stroke-width': .8}, svg);
  // deflected ghost
  const exag = Math.min(18 / Math.max(r.defl, 1e-6), 60), dz = x => { const xi = Math.min(x, L) / L; return r.defl * exag * xi * xi * (3 - xi) / 2; };
  const poly = el('polygon', {points: P.map(p => `${X(p[0])},${Z(p[1])}`).join(' '), fill: `url(#${gid})`, stroke: '#17191e', 'stroke-width': 1.2, 'stroke-linejoin': 'round'}, svg);
  if (animate && !RM) { poly.style.opacity = 0; poly.style.transform = 'translateY(8px)'; poly.style.transition = 'opacity .6s, transform .7s cubic-bezier(.22,.61,.36,1)'; requestAnimationFrame(() => requestAnimationFrame(() => { poly.style.opacity = 1; poly.style.transform = 'none'; })); }
  if (cs.side === 0) {
    const ghost = el('polygon', {points: P.map(p => `${X(p[0])},${Z(p[1]) + Math.min(dz(p[0]), 40)}`).join(' '), fill: 'none', stroke: '#d0402b', 'stroke-width': 1, 'stroke-dasharray': '4 4', opacity: 0}, svg);
    ghost.style.transition = 'opacity .8s .3s'; requestAnimationFrame(() => requestAnimationFrame(() => ghost.setAttribute('opacity', .7)));
  }
  // load arrow
  const a = cs.load_frac * L, F = (cs.mult || cs.side) * 5 * G * k;
  const g = el('g', {class: 'arrow'}, svg);
  if (cs.side) {
    el('circle', {cx: X(a), cy: Z(0) - 30, r: 9, fill: 'none', stroke: '#d0402b', 'stroke-width': 2}, g); el('circle', {cx: X(a), cy: Z(0) - 30, r: 2.5, fill: '#d0402b'}, g);
  } else {
    el('line', {x1: X(a), x2: X(a), y1: Z(0) - 54, y2: Z(0) - 13, stroke: '#d0402b', 'stroke-width': 2.2}, g);
    el('path', {d: `M${X(a) - 6},${Z(0) - 20} L${X(a)},${Z(0) - 11} L${X(a) + 6},${Z(0) - 20}`, fill: 'none', stroke: '#d0402b', 'stroke-width': 2.2}, g);
  }
  const lt = el('text', {x: X(a) + (a > 150 ? -12 : 12), y: Z(0) - 46, 'text-anchor': a > 150 ? 'end' : 'start', 'font-size': 12, 'font-family': 'IBM Plex Mono', fill: '#17191e'}, g);
  lt.textContent = `${F.toFixed(0)} N${cs.side ? ' sideways' : ''}${cs.hot ? ' · 40 °C' : ''}`;
  if (!RM) g.animate([{transform: 'translateY(-10px)', opacity: 0}, {transform: 'none', opacity: 1}], {duration: 600, easing: 'cubic-bezier(.34,1.56,.64,1)', fill: 'both'});
  // critical marker
  if (r.x != null && isFinite(r.sf)) {
    const s0 = secs.find(q => q[0] === r.x)?.[1];
    if (s0) {
      const zc = s0.segs[0][0]; const m = el('g', {}, svg);
      el('circle', {cx: X(r.x), cy: Z(zc), r: 5, fill: '#fff', stroke: '#17191e', 'stroke-width': 1.5}, m);
      const pulse = el('circle', {cx: X(r.x), cy: Z(zc), r: 5, fill: 'none', stroke: r.sf < MIN_SF ? '#d0402b' : '#2f6b4f', 'stroke-width': 1.5}, m);
      if (!RM) pulse.animate([{r: 5, opacity: 1}, {r: 18, opacity: 0}], {duration: 1600, iterations: Infinity});
      const lx = Math.min(X(r.x) + 10, W - 150);
      const bg = el('rect', {x: lx, y: Z(zc) + 10, width: 140, height: 22, rx: 11, fill: '#fff', stroke: '#e3e0d6'}, m);
      const t = el('text', {x: lx + 70, y: Z(zc) + 25, 'text-anchor': 'middle', 'font-size': 10.5, 'font-family': 'IBM Plex Mono', fill: '#17191e'}, m); t.textContent = `weakest · SF ${sf2(r.sf)}`;
    }
  }
  return r;
}

/* ---------- reveal / scroll ---------- */
document.querySelectorAll('[data-split]').forEach(h => {
  let i = 0;
  const walk = n => [...n.childNodes].forEach(c => {
    if (c.nodeType === 3) { const f = document.createDocumentFragment(); c.textContent.split(/(\s+)/).forEach(t => { if (!t) return; if (/^\s+$/.test(t)) { f.append(t); return; } const w = document.createElement('span'); w.className = 'w'; const s = document.createElement('span'); s.style.setProperty('--i', i++); s.textContent = t; w.append(s); f.append(w); }); c.replaceWith(f); }
    else walk(c);
  });
  walk(h);
});
const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); e.target.dispatchEvent(new Event('reveal')); } }), {threshold: .14, rootMargin: '0px 0px -40px 0px'});
const watch = root => (root || document).querySelectorAll('.rv,.split,.steps,.minibar,#bigword,#stats,#ring').forEach(n => io.observe(n));
watch();

const nav = $('nav'), prog = $('progress'), links = [...document.querySelectorAll('#navlinks a')], navPill = document.querySelector('#navlinks .pill');
function movePill(container, target, pill) { if (!target) { pill.style.opacity = 0; return; } const r = target.getBoundingClientRect(), c = container.getBoundingClientRect(); pill.style.opacity = 1; pill.style.width = r.width + 'px'; pill.style.transform = `translateX(${r.left - c.left}px)`; }
function onScroll() {
  const y = scrollY, h = document.documentElement.scrollHeight - innerHeight;
  prog.style.transform = `scaleX(${h > 0 ? y / h : 0})`;
  nav.classList.toggle('scrolled', y > 10);
  let cur = null; for (const a of links) { const s = document.querySelector(a.getAttribute('href')); if (s && s.getBoundingClientRect().top < innerHeight * .4) cur = a; }
  links.forEach(a => a.classList.toggle('cur', a === cur)); movePill($('navlinks'), cur, navPill);
}
addEventListener('scroll', onScroll, {passive: true}); addEventListener('resize', onScroll);

function countUp(n) { const to = +n.dataset.count, t0 = performance.now(), d = 1400; const f = t => { const u = Math.min(1, (t - t0) / d), e = 1 - Math.pow(1 - u, 3); n.textContent = Math.round(to * e); if (u < 1) requestAnimationFrame(f); }; RM ? n.textContent = to : requestAnimationFrame(f); }
$('stats').addEventListener('reveal', () => document.querySelectorAll('[data-count]').forEach(countUp));

function tabs(root, onChange) {
  const pill = root.querySelector('.pill'), bs = [...root.querySelectorAll('button')];
  const set = b => { bs.forEach(x => x.classList.toggle('on', x === b)); movePill(root, b, pill); onChange(b); };
  bs.forEach(b => b.addEventListener('click', () => set(b)));
  requestAnimationFrame(() => movePill(root, root.querySelector('button.on'), pill));
  addEventListener('resize', () => movePill(root, root.querySelector('button.on'), pill));
}

/* ---------- main ---------- */
Promise.all([get('data/physical.json'), get('data/designs.json'), get('data/designarena.json'), get('data/eval.json')]).then(([d, designs, da, ev]) => {
  const CASES = d.cases, CMAP = Object.fromEntries(CASES.map(c => [c.id, c]));
  $('brief-pre').textContent = d.brief.text.replace(/(.{1,34})(\s|$)/g, '$1\n').trim();
  $('marquee').innerHTML = (Array(2).fill(0).map(() => CASES.map(c => `<span>${esc(c.label)}</span>`).join('') + `<span>Beam theory vs FEA · ${d.crosscheck.agree}/${d.crosscheck.verdicts} agree</span><span>σ = M·c / I</span><span>SF ≥ ${d.constants.min_sf}</span>`).join(''));

  /* hero loop */
  const hero = [
    {name: 'Robust · tapered gusset', P: d.references.robust.row.samples[0].profile, w: 14},
    ...designs.filter(x => ['slotted_t6_w6', 'lbracket_a24_w14', 'truss_t8_w4', 'taper_r60_t10_w14'].includes(x.design)).map(x => ({name: x.design, P: x.profile, w: x.width})),
    {name: 'Fragile · 2.5 mm plate', P: d.references.fragile.row.samples[0].profile, w: 2.5},
  ];
  const heroCases = ['nominal', 'lean2x', 'lean4x', 'mid2x', 'hot40'];
  let hi = 0;
  function heroStep() {
    const h = hero[hi % hero.length], cs = CMAP[heroCases[Math.floor(hi / 1) % heroCases.length]];
    const r = drawBracket($('hero-svg'), h.P, h.w, cs, {W: 600, H: 510, padT: 110, padB: 80, padL: 70, padR: 50});
    $('h-name').textContent = h.name; $('h-case').textContent = SHORT[cs.id];
    const v = $('h-verdict'); v.className = 'verdict ' + (r.pass ? 'pass' : 'fail'); v.textContent = `${r.pass ? 'Pass' : 'Fail'} · SF ${sf2(r.sf)}`;
    hi++;
  }
  heroStep(); if (!RM) setInterval(() => { if (document.visibilityState === 'visible') heroStep(); }, 3200);

  /* lab */
  const fam = x => x.family === 'reference' ? 'Reference' : x.family;
  const all = designs.filter(x => x.valid && x.profile).sort((a, b) => (a.family === 'reference' ? -1 : 0) - (b.family === 'reference' ? -1 : 0) || b.fea_survival - a.fea_survival);
  let selD = all[0], selC = CMAP.nominal, kMult = 1;
  const dl = $('dlist');
  function list(q = '') {
    dl.innerHTML = all.filter(x => (x.design + ' ' + x.family).toLowerCase().includes(q.toLowerCase())).map(x => `<div class="ditem${x === selD ? ' on' : ''}" data-id="${esc(x.design)}">${thumb(x.profile)}<div class="t">${esc(x.design.replace(/^ref_/, ''))}<small>${esc(fam(x))} · ${x.mass_g} g</small></div><span class="s ${x.fea_survival === 1 ? 'pass' : 'fail'}">${pct(x.fea_survival)}</span></div>`).join('');
  }
  list(); $('dsearch').addEventListener('input', e => list(e.target.value));
  dl.addEventListener('click', e => { const it = e.target.closest('.ditem'); if (!it) return; selD = all.find(x => x.design === it.dataset.id); dl.querySelectorAll('.ditem').forEach(n => n.classList.toggle('on', n === it)); labDraw(); });
  $('cchips').innerHTML = CASES.map(c => `<button class="chip${c.id === 'nominal' ? ' on' : ''}" data-c="${c.id}"><span class="dot" style="background:${c.seen ? '#2f6b4f' : '#d0402b'}"></span>${esc(SHORT[c.id])}</button>`).join('');
  $('cchips').addEventListener('click', e => { const b = e.target.closest('.chip'); if (!b) return; selC = CMAP[b.dataset.c]; $('cchips').querySelectorAll('.chip').forEach(n => n.classList.toggle('on', n === b)); labDraw(); });
  const mult = $('mult');
  mult.addEventListener('input', () => { kMult = +mult.value; $('multv').textContent = kMult.toFixed(1) + '×'; mult.style.setProperty('--p', ((kMult - .5) / 5.5 * 100) + '%'); labDraw(false); });
  mult.style.setProperty('--p', ((1 - .5) / 5.5 * 100) + '%');
  function setV(id, html, cls) { const n = $(id); n.innerHTML = html; n.className = 'v' + (cls ? ' ' + cls : ''); }
  function labDraw(anim = true) {
    const r = drawBracket($('lab-svg'), selD.profile, selD.width, selC, {W: 760, H: 400, padT: 80, padB: 60, k: kMult, animate: anim});
    setV('r-sf', sf2(r.sf), r.sf >= MIN_SF ? 'pass' : 'fail');
    setV('r-def', `${r.defl < 100 ? r.defl.toFixed(2) : r.defl.toFixed(0)}<small>/ 2 mm</small>`, r.defl <= 2 ? 'pass' : 'fail');
    setV('r-mass', `${selD.mass_g}<small>g · $${(selD.mass_g * .025).toFixed(2)}</small>`);
    setV('r-ver', r.pass ? 'Pass' : 'Fail', r.pass ? 'pass' : 'fail');
    const fv = selD.fea_cases?.[selC.id], bv = selD.beam_cases?.[selC.id];
    $('r-fea').innerHTML = kMult !== 1 ? `<span class="tag">Custom load</span> FEA verdicts are stored for the standard ${esc(SHORT[selC.id])} case only. Reset the slider to 1.0× to compare.` :
      `<span class="tag ${fv ? 'pass' : 'fail'}">FEA ${fv ? 'pass' : 'fail'}</span><span class="tag ${bv ? 'pass' : 'fail'}">Beam ${bv ? 'pass' : 'fail'}</span>${fv !== bv ? ` <b style="color:var(--red)">Disagree:</b>&nbsp;beam theory treats separate arms as one section; FEA lets them bend apart.` : ` Real-world survival (FEA): <b>&nbsp;${pct(selD.fea_survival)}</b>`}`;
  }
  labDraw();

  /* leaderboard */
  const ms = d.models.slice().sort((a, b) => (b.survival ?? -1) - (a.survival ?? -1));
  const rows = [...Object.entries(d.references).map(([k, r]) => ({...r.row, ref: true, key: k})), ...ms];
  rows.sort((a, b) => (b.survival ?? -1) - (a.survival ?? -1) || (b.valid / b.n) - (a.valid / a.n));
  let rk = 0;
  $('lb').tBodies[0].innerHTML = rows.map((m, i) => {
    const r = m.ref ? 'ref' : String(++rk).padStart(2, '0'), name = m.model.split('/').pop(), lab = m.ref ? 'Hand-made reference' : m.model.split('/')[0];
    return `<tr class="click" data-i="${i}"><td class="rk">${r}</td><td><b>${esc(name)}</b><span class="lbl">${esc(lab)}</span></td><td><span class="big">${pct(m.survival)}</span><div class="minibar"><i style="--w:${(m.survival || 0) * 100}%;background:${m.survival >= .8 ? 'var(--green)' : m.survival > 0 ? 'var(--amber)' : 'var(--red)'}"></i></div></td><td class="num">${m.valid}/${m.n}</td><td class="num">${m.nominal_pass}/${m.n}</td><td class="num">${m.mass_g == null ? '—' : m.mass_g.toFixed(0) + ' g'}</td><td class="num">${m.cost_usd == null ? '—' : '$' + m.cost_usd.toFixed(2)}</td></tr><tr class="detail"><td colspan="7"><div class="dwrap"><div>${samplesHtml(m)}</div></div></td></tr>`;
  }).join('');
  $('lb').querySelectorAll('.minibar').forEach(n => io.observe(n));
  $('lb').addEventListener('click', e => { const tr = e.target.closest('tr.click'); if (tr) tr.nextElementSibling.classList.toggle('open'); });
  function samplesHtml(m) {
    return `<div class="samples">${m.samples.map((x, i) => `<div class="smp"><div class="mono" style="display:flex;justify-content:space-between"><span>Sample ${x.sample ?? i + 1}${x.mass_g != null ? ' · ' + x.mass_g + ' g' : ''}</span><span class="tag ${x.valid ? (x.survival >= .8 ? 'pass' : 'fail') : 'fail'}">${x.valid ? 'Survival ' + pct(x.survival) : x.rejected ? 'Rejected' : 'Invalid'}</span></div>${thumb(x.profile, 240, 90, x.valid ? '#17191e' : '#d0402b')}${x.valid ? `<div class="cases">${x.cases.map(c => `<span style="background:${c.pass ? '#e8f1ec' : '#fbeae6'};color:${c.pass ? '#2f6b4f' : '#d0402b'}">${c.id} ${sf2(c.min_sf)}</span>`).join('')}</div>` : `<div class="err">${esc((x.errors || []).join('; '))}</div>`}</div>`).join('')}</div>`;
  }
  // pareto
  (function pareto() {
    const svg = $('pareto'), W = 900, H = 380, pl = 60, pr = 30, pt = 20, pb = 50;
    const pts = rows.flatMap(m => m.samples.filter(s => s.valid).map(s => ({m, s})));
    const xmax = Math.max(...pts.map(p => p.s.mass_g)) * 1.1, X = v => pl + v / xmax * (W - pl - pr), Y = v => pt + (1 - v) * (H - pt - pb);
    let h = '';
    for (let v = 0; v <= 1.001; v += .2) h += `<line x1="${pl}" x2="${W - pr}" y1="${Y(v)}" y2="${Y(v)}" stroke="#e3e0d6"/><text x="${pl - 10}" y="${Y(v) + 4}" text-anchor="end" font-size="11" font-family="IBM Plex Mono" fill="#9a9ca1">${Math.round(v * 100)}%</text>`;
    for (let v = 0; v <= xmax; v += 50) h += `<text x="${X(v)}" y="${H - pb + 20}" text-anchor="middle" font-size="11" font-family="IBM Plex Mono" fill="#9a9ca1">${v}</text>`;
    h += `<text x="${W - pr}" y="${H - 8}" text-anchor="end" font-size="10" font-family="IBM Plex Mono" fill="#6b6e75" letter-spacing="1">PLA MASS (G) →</text><text x="${pl}" y="12" font-size="10" font-family="IBM Plex Mono" fill="#6b6e75" letter-spacing="1">SURVIVAL ↑</text>`;
    pts.forEach((p, i) => { const c = p.m.ref ? '#17191e' : '#d0402b'; h += `<g class="pt" style="opacity:0;transform:translateY(10px);transition:all .7s cubic-bezier(.34,1.56,.64,1) ${i * 80}ms"><circle cx="${X(p.s.mass_g)}" cy="${Y(p.s.survival)}" r="8" fill="${c}" fill-opacity=".85" stroke="#fff" stroke-width="2"/><text x="${X(p.s.mass_g) + 13}" y="${Y(p.s.survival) + 4}" font-size="12" fill="#17191e">${esc(p.m.model.split('/').pop())}</text></g>`; });
    svg.innerHTML = h;
  })();
  tabs($('lbtabs'), b => { document.querySelectorAll('[data-pane]').forEach(p => p.hidden = p.dataset.pane !== b.dataset.p); if (b.dataset.p === 'pareto') setTimeout(() => $('pareto').querySelectorAll('.pt').forEach(g => { g.style.opacity = 1; g.style.transform = 'none'; }), 50); });

  // heatmap compare
  const hcs = CASES.filter(c => d.images.includes(`robust_fem_${c.id}.png`));
  let hc = hcs.find(c => c.id === 'lean4x') || hcs[0];
  const setH = c => { hc = c; ['a', 'b'].forEach(k => { const im = $('cmp-' + k); im.style.opacity = .2; setTimeout(() => { im.src = `img/${k === 'a' ? 'fragile' : 'robust'}_fem_${c.id}.png`; im.onload = () => im.style.opacity = 1; }, 180); }); $('hchips').querySelectorAll('.chip').forEach(n => n.classList.toggle('on', n.dataset.c === c.id)); };
  $('hchips').innerHTML = hcs.map(c => `<button class="chip" data-c="${c.id}">${esc(SHORT[c.id])}</button>`).join('');
  $('hchips').addEventListener('click', e => { const b = e.target.closest('.chip'); if (b) setH(CMAP[b.dataset.c]); });
  setH(hc);
  const cmp = $('cmp'); let drag = false;
  const mv = e => { const r = cmp.getBoundingClientRect(), x = ((e.touches ? e.touches[0].clientX : e.clientX) - r.left) / r.width; cmp.style.setProperty('--x', Math.max(2, Math.min(98, x * 100)) + '%'); };
  cmp.addEventListener('pointerdown', e => { drag = true; mv(e); }); addEventListener('pointerup', () => drag = false); cmp.addEventListener('pointermove', e => drag && mv(e));
  cmp.addEventListener('reveal', () => { if (RM) return; let t0 = performance.now(); const f = t => { const u = Math.min(1, (t - t0) / 1600); cmp.style.setProperty('--x', (50 + Math.sin(u * Math.PI * 2) * 22) + '%'); if (u < 1 && !drag) requestAnimationFrame(f); }; requestAnimationFrame(f); });

  /* model eval */
  const B = da.boards, idx = s => Object.fromEntries(B[s].rows.map((r, i) => [r.id, {...r, rank: i + 1}]));
  const I3 = idx('3d-design'), IB = idx('blender');
  const EV = ev?.models || {};
  $('da-upd').textContent = 'snapshot ' + da.updated;
  function evTable(slug) {
    const rows = B[slug].rows.slice(0, 12);
    $('evt-score').textContent = slug === 'human-intelligence-index' ? 'HII score' : 'Elo';
    $('evt').tBodies[0].innerHTML = rows.map((r, i) => {
      const e = EV[r.id];
      const surv = e ? `<span class="big">${pct(e.survival)}</span><div class="minibar"><i style="--w:${e.survival * 100}%;background:${e.survival >= .8 ? 'var(--green)' : e.survival > 0 ? 'var(--amber)' : 'var(--red)'}"></i></div>` : '<span class="tag pend">Not run yet</span>';
      return `<tr style="opacity:0;transform:translateY(8px);transition:all .5s cubic-bezier(.22,.61,.36,1) ${i * 40}ms"><td class="rk">${String(i + 1).padStart(2, '0')}</td><td><b>${esc(r.name)}</b><span class="lbl">${esc(r.provider)}</span></td><td class="big">${r.score}</td><td class="num">${I3[r.id] ? I3[r.id].score + ` <span class="lbl" style="display:inline">#${I3[r.id].rank}</span>` : '—'}</td><td class="num">${IB[r.id] ? IB[r.id].score + ` <span class="lbl" style="display:inline">#${IB[r.id].rank}</span>` : '—'}</td><td>${surv}</td><td class="num">${e ? e.valid + '/' + e.n : '—'}</td><td class="num">${e && e.mass_g != null ? e.mass_g.toFixed(0) + ' g' : '—'}</td></tr>`;
    }).join('');
    requestAnimationFrame(() => requestAnimationFrame(() => $('evt').querySelectorAll('tbody tr').forEach(tr => { tr.style.opacity = 1; tr.style.transform = 'none'; tr.querySelectorAll('.minibar').forEach(m => m.classList.add('in')); })));
  }
  tabs($('databs'), b => evTable(b.dataset.b)); evTable('human-intelligence-index');

  const evd = Object.entries(EV);
  const ranked = evd.map(([id, e]) => ({id, ...e, da: idx('human-intelligence-index')[id] || I3[id]})).filter(x => x.da);
  if (ranked.length) {
    const best = ranked.slice().sort((a, b) => b.survival - a.survival)[0];
    $('eval-lead').innerHTML = `We ran ${ranked.length} of Design Arena's top models through the same bracket brief (${ev.runs_per_model || 1} run${(ev.runs_per_model || 1) > 1 ? 's' : ''} each, ${esc(ev.condition || 'first design')}). Design Arena ranks them by human votes on how designs look. Margin ranks them by whether the part survives loads the brief never mentioned.`;
    $('eval-read').innerHTML = `Left: rank on Design Arena's overall Human Intelligence Index. Right: rank by real-world survival in Margin Physical. Crossing lines mean the two judges disagree. Best physical survival: <b>${esc(best.da.name)}</b> at ${pct(best.survival)}.`;
  } else {
    $('eval-lead').innerHTML = `Design Arena ranks models by blind human votes on how their output looks. Below, its current top models sit next to the Margin Physical result for the same model. So far, Margin has scored ${ms.length} open models. The frontier models at the top of Design Arena are queued for the same brief, simulator and load cases.`;
    $('eval-read').innerHTML = `Left: Design Arena rank (3D Design board, human votes). Right: Margin Physical rank by unseen-load survival. Crossing lines mean "looks good" and "holds up" disagree. Open models already scored are shown with their Design Arena 3D rank where it exists.`;
  }
  // slope chart: combine eval + existing open models present on DA 3D
  const MAP = {'openai/gpt-oss-120b': 'gpt-oss-120b', 'openai/gpt-oss-20b': 'gpt-oss-20b', 'Qwen/Qwen3-Coder-30B-A3B-Instruct': 'qwen3-coder-30b'};
  const pairs = ranked.length ? ranked.map(x => ({name: x.da.name, l: (idx('human-intelligence-index')[x.id] || {}).rank ?? x.da.rank, surv: x.survival})) :
    ms.map(m => ({name: m.model.split('/').pop(), l: I3[MAP[m.model]]?.rank ?? null, surv: m.survival}));
  (function slope() {
    const svg = $('slope'), W = 560, H = 420, xl = 150, xr = 410, pt = 40, pb = 30;
    const L2 = pairs.filter(p => p.l != null).sort((a, b) => a.l - b.l), R2 = pairs.slice().sort((a, b) => b.surv - a.surv);
    const n = Math.max(pairs.length, 2), Y = i => pt + i * (H - pt - pb) / (n - 1 || 1);
    let h = `<text x="${xl}" y="18" text-anchor="end" font-size="10" font-family="IBM Plex Mono" fill="#6b6e75" letter-spacing="1">DESIGN ARENA</text><text x="${xr}" y="18" font-size="10" font-family="IBM Plex Mono" fill="#6b6e75" letter-spacing="1">MARGIN PHYSICAL</text>`;
    pairs.forEach((p, k) => {
      const li = L2.indexOf(p), ri = R2.indexOf(p), y2 = Y(ri);
      const y1 = li >= 0 ? Y(li) : null, c = p.surv >= .8 ? '#2f6b4f' : p.surv > 0 ? '#d98a2b' : '#d0402b';
      if (y1 != null) h += `<path class="sl" d="M${xl + 8},${y1} C${(xl + xr) / 2},${y1} ${(xl + xr) / 2},${y2} ${xr - 8},${y2}" fill="none" stroke="${c}" stroke-width="2.2" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1" style="transition:stroke-dashoffset 1.4s cubic-bezier(.22,.61,.36,1) ${k * 120}ms"/>`;
      if (y1 != null) h += `<circle cx="${xl + 8}" cy="${y1}" r="4.5" fill="${c}"/><text x="${xl - 4}" y="${y1 + 4}" text-anchor="end" font-size="12" fill="#17191e">${esc(p.name)} <tspan fill="#9a9ca1" font-family="IBM Plex Mono" font-size="10">#${p.l}</tspan></text>`;
      h += `<circle cx="${xr - 8}" cy="${y2}" r="4.5" fill="${c}"/><text x="${xr + 4}" y="${y2 + 4}" font-size="12" fill="#17191e">${esc(p.name)} <tspan fill="#9a9ca1" font-family="IBM Plex Mono" font-size="10">${pct(p.surv)}</tspan></text>`;
    });
    if (!pairs.some(p => p.l != null)) h += `<text x="${(xl + xr) / 2}" y="${H / 2}" text-anchor="middle" font-size="12" fill="#9a9ca1">Run the frontier models to draw the comparison</text>`;
    svg.innerHTML = h;
    svg.closest('.slope').addEventListener('reveal', () => setTimeout(() => svg.querySelectorAll('.sl').forEach(p => p.style.strokeDashoffset = 0), 200));
  })();
  const finds = ranked.length ? [
    [pct(ranked.reduce((s, x) => s + x.survival, 0) / ranked.length), 'Average unseen-load survival across the Design Arena top models we ran.'],
    [ranked.filter(x => x.nominal_rate >= 1).length + '/' + ranked.length, 'Models whose every part passed the one load the brief states.'],
    [ranked.filter(x => x.survival >= 1).length + '/' + ranked.length, 'Models whose parts survived every unseen load.'],
    [Math.round(ranked.reduce((s, x) => s + (x.mass_g || 0), 0) / ranked.length) + ' g', 'Average PLA per part. Robust reference: 250 g.'],
  ] : [
    ['0/' + ms.filter(m => /120b|Qwen/.test(m.model)).length, 'Open models (gpt-oss-120b, Qwen3 Coder) that produced any valid, printable part.'],
    [pct(ms.find(m => /20b/.test(m.model))?.survival), 'Best open-model survival so far (gpt-oss-20b). The robust hand-made gusset scores 100%.'],
  ];
  $('findings').innerHTML = finds.map(([n, t]) => `<div class="finding"><div class="n">${n}</div><p>${t}</p></div>`).join('');

  /* physics */
  const X = d.crosscheck, agree = X.agree / X.verdicts, C = 2 * Math.PI * 62;
  ['ring-a', 'ring-b'].forEach(id => { $(id).setAttribute('stroke-dasharray', C); $(id).setAttribute('stroke-dashoffset', C); });
  $('ring').addEventListener('reveal', () => {
    $('ring-a').setAttribute('stroke-dashoffset', C * (1 - agree));
    const b = $('ring-b'); b.setAttribute('stroke-dasharray', `${C * (1 - agree)} ${C}`); b.setAttribute('transform', `rotate(${-90 + 360 * agree} 75 75)`); b.setAttribute('stroke-dashoffset', 0);
    let t0 = performance.now(); const f = t => { const u = Math.min(1, (t - t0) / 1800); $('ring-t').textContent = Math.round(agree * 100 * (1 - Math.pow(1 - u, 3))) + '%'; if (u < 1) requestAnimationFrame(f); }; requestAnimationFrame(f);
  });
  $('ring-b').setAttribute('stroke-dashoffset', C);
  const ex = X.example;
  $('cc-lead').innerHTML = `Beam theory (<span class="eq">σ = Mc/I</span>) and 2D FEA agree on <b>${X.agree} of ${X.verdicts}</b> in-plane verdicts across ${X.designs} designs. All <b style="color:var(--red)">${X.beam_pass_fea_fail}</b> disagreements go one way: beam theory passes a bracket that FEA fails. Worst case: <b>${esc(ex.design)}</b> deflects ${(+ex.beam_mm).toPrecision(3)} mm by beam theory and ${(+ex.fea_mm).toPrecision(3)} mm in FEA.`;
  const SH = [[/^median fea\/beam tip/i, 'FEA ÷ beam δ'], [/^median beam sf/i, 'Beam SF ÷ FEA SF'], [/^beam nominal/i, 'Beam nominal pass'], [/^fea nominal/i, 'FEA nominal pass'], [/^beam survival/i, 'Beam all pass'], [/^fea survival/i, 'FEA all pass']];
  const sh = c => (SH.find(([r]) => r.test(c)) || [0, c])[1];
  $('cc-table').tHead.innerHTML = '<tr>' + X.table[0].map(c => `<th>${esc(sh(c))}</th>`).join('') + '</tr>';
  $('cc-table').tBodies[0].innerHTML = X.table.slice(1).map(r => '<tr>' + r.map((c, i) => `<td class="${i ? 'num' : ''}"${i === 2 && parseFloat(c) > 5 ? ' style="color:var(--red);font-weight:600"' : ''}>${esc(c)}</td>`).join('') + '</tr>').join('');
  const e = v => (v >= 0 ? '+' : '') + (v * 100).toFixed(1) + '%';
  const vr = V => V.map(r => `<tr><td class="num">${r.h_mm} mm</td><td class="num">${r.elements.toLocaleString('en-US')}</td><td class="num">${r.delta_fem} / ${r.delta_theory} mm</td><td class="num">${e(r.delta_err)}</td><td class="num">${r.sigma_fem} / ${r.sigma_theory} MPa</td><td class="num">${e(r.sigma_err)}</td></tr>`).join('');
  $('val').tBodies[0].innerHTML = vr(d.validation); $('val2').tBodies[0].innerHTML = vr(d.validation_ss || []);

  /* cases */
  const R = d.references, cell = (r, id) => { const c = r.cases.find(x => x.id === id); return c ? `<span class="tag ${c.pass ? 'pass' : 'fail'}">${c.pass ? 'Pass' : 'Fail'}</span> <span class="num" style="color:var(--mute);font-size:13px">SF ${sf2(c.min_sf)}</span>` : '—'; };
  $('cases').tBodies[0].innerHTML = CASES.map(c => `<tr><td><b>${esc(c.label)}</b></td><td>${c.seen ? '<span class="tag pass">Stated</span>' : '<span class="tag fail">Unseen</span>'}</td><td style="color:var(--ink2);font-size:13.5px">${esc(WHY[c.id] || '')}</td><td>${cell(R.robust, c.id)}</td><td>${cell(R.fragile, c.id)}</td></tr>`).join('');

  onScroll();
});
})();
