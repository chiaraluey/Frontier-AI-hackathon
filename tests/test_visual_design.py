import pytest
from playwright.sync_api import sync_playwright

from realdata.grader import audit_cell, grade_page
from realdata.screens import SCREENS, VIEWPORTS
from realdata.visual import LAYOUT_MEANING, TRUTH_MEANING
from run_design import brief_text, tickets


CHART = """<h1>Monthly bookings</h1><div id="chart"></div><script>
const root = document.querySelector('#chart');
const points = window.__DATA__.points;
const max = Math.max(0, ...points.map(p => p.amount));
const min = Math.min(0, ...points.map(p => p.amount));
const scale = max === min ? 0 : 210 / (max - min);
const y = 64 + max * scale;
function add(attr, id, text, css) {
  const el = document.createElement('div');
  el.setAttribute(attr, id);
  el.textContent = text;
  el.style.cssText = 'position:absolute;' + css;
  root.append(el);
}
add('data-chart-zero', '', '', `top:${y}px;width:100%;height:2px;background:#444`);
add('data-chart-origin', '', '$0', `top:${y + 4}px;left:0`);
points.forEach((p, i) => {
  const left = 100 * (i + .5) / points.length;
  const h = Math.abs(p.amount) * scale;
  const top = p.amount > 0 ? y - h : y;
  const center = `left:${left}%;transform:translateX(-50%);`;
  add('data-chart-mark', p.id, '', center + `top:${top}px;height:${h}px;width:26px;background:#165790`);
  add('data-chart-tick', p.id, p.label, center + `top:286px;width:${94 / points.length}%;text-align:center`);
  const currency = (p.amount < 0 ? '-$' : '$') + Math.abs(p.amount).toLocaleString('en-US');
  add('data-chart-value', p.id, currency, center + `top:${i % 2 ? 26 : 0}px;width:max-content;text-align:center`);
});
</script>"""

PRODUCT = """<h1>Quote preview</h1><div data-scene><div id="rig"></div></div><script>
const scene = document.querySelector('[data-scene]');
const rig = document.querySelector('#rig');
const products = window.__DATA__.products;
const scale = Math.min(1, 90 / Math.max(...products.map(p => p.width)));
for (const p of products) {
  const box = document.createElement('div');
  box.className = 'box';
  box.style.cssText = `--depth:${p.depth * scale / 2}px;--color:${p.color};width:${Math.max(44, p.width * scale)}px;height:${Math.max(45, p.height * scale)}px`;
  const face = document.createElement('div');
  face.className = 'face';
  face.dataset.objectId = p.id;
  const label = document.createElement('span');
  label.dataset.objectLabel = p.id;
  label.textContent = p.label;
  face.append(label);
  const side = document.createElement('div');
  side.className = 'side';
  box.append(face, side);
  rig.append(box);
}
let start;
scene.addEventListener('pointerdown', e => {start = e.clientX;scene.setPointerCapture(e.pointerId)});
scene.addEventListener('pointermove', e => {
  if (start === undefined) return;
  for (const box of rig.children) box.style.transform = `rotateX(-7deg) rotateY(${-23 + (e.clientX - start) / 2}deg)`;
});
scene.addEventListener('pointerup', () => {start = undefined});
</script>"""

BASE = """body{margin:16px;color:#151515;background:#fff;font:14px Arial}
h1{font-size:24px}
#chart{position:relative;width:min(650px,100%);height:340px}
[data-chart-value]{font-variant-numeric:tabular-nums}
[data-scene]{position:relative;width:min(600px,100%);height:240px;background:#e9eff3;perspective:680px;touch-action:none}
#rig{height:100%;display:flex;justify-content:space-evenly;align-items:center;transform-style:preserve-3d}
.box{position:relative;transform-style:preserve-3d;transform:rotateX(-7deg) rotateY(-23deg)}
.face,.side{position:absolute;background:var(--color);inset:0}
.face{transform:translateZ(var(--depth));display:grid;place-items:center}
.face span{background:#fff;color:#151515;padding:1px 3px;text-align:center;font-size:12px}
.side{left:auto;width:calc(2 * var(--depth));transform:translateX(50%) rotateY(90deg);filter:brightness(.65)}
"""


def page(screen, css="", mutation=""):
    body = CHART if screen == "bookings_chart" else PRODUCT
    return ('<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width, initial-scale=1"><style>{BASE}{css}</style></head>'
            f'<body>{body}<script>{mutation}</script></body></html>')


def problems(browser, screen, viewport, css="", mutation=""):
    seen = audit_cell(browser, page(screen, css, mutation), SCREENS[screen]["datasets"]()["sample"],
                      VIEWPORTS[viewport], screen=screen)
    return {d["rule"] for d in seen["defects"]} | set(seen.get("truth", {}))


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        yield browser
        browser.close()


CHART_TWINS = {
    "chart-missing-mark": ('[data-chart-mark="M1"]{display:none}', ""),
    "chart-wrong-scale": ('[data-chart-mark="M1"]{transform:translate(-50%,9px)!important}', ""),
    "chart-wrong-order": ('[data-chart-mark="M1"]{left:65%!important}', ""),
    "chart-wrong-label": ("", "document.querySelector('[data-chart-value]').textContent='$1';"),
    "visual-label-layout": ('[data-chart-value="M2"]{top:0!important;left:12.5%!important}', ""),
}
PRODUCT_TWINS = {
    "scene-out-of-bounds": ('[data-scene]{height:1500px}', ""),
    "scene-no-depth": ('.box,.face,.side{transform:none!important}', ""),
    "scene-blank": ('[data-scene]{background:#fff}#rig{opacity:0}', ""),
    "scene-no-rotation": ('.box{transform:rotateY(-23deg)!important}', ""),
    "scene-wrong-object": ("", "document.querySelector('[data-object-label]').textContent='Wrong';"),
    "visual-label-layout": ('.face span{overflow:hidden;white-space:nowrap;width:5px}', ""),
    "script-error": ("", "document.querySelector('[data-scene]').addEventListener('pointerup',()=>console.error('broken'))"),
}
CASES = [(screen, rule, css, mutation) for screen, twins in
         (("bookings_chart", CHART_TWINS), ("product_3d", PRODUCT_TWINS))
         for rule, (css, mutation) in twins.items()]

TAG_PRODUCT_WRAPPER = """for (const box of rig.children) {
  const face = box.querySelector('[data-object-id]');
  box.dataset.objectId = face.dataset.objectId;
  delete face.dataset.objectId;
}"""


@pytest.mark.parametrize("screen,rule,css,mutation", CASES)
def test_visual_planted_defect_and_clean_twin(browser, screen, rule, css, mutation):
    for viewport in ("desktop", "phone"):
        assert rule not in problems(browser, screen, viewport)
        assert rule in problems(browser, screen, viewport, css, mutation)


def test_visual_rule_coverage():
    assert (set(LAYOUT_MEANING) | set(TRUTH_MEANING)) <= (CHART_TWINS.keys() | PRODUCT_TWINS.keys())


def test_rotation_uses_orientation_not_translation(browser):
    css = ".box{transform:none!important;rotate:y -23deg}"
    rotate = """scene.addEventListener('pointermove', () => {
      for (const box of rig.children) box.style.rotate = 'y 17deg';
    });"""
    move = """scene.addEventListener('pointermove', () => {
      for (const box of rig.children) box.style.transform = 'translateX(22px) rotateX(-7deg) rotateY(-23deg)';
    });"""
    assert not {"scene-no-depth", "scene-no-rotation"} & problems(browser, "product_3d", "desktop", css, rotate)
    assert "scene-no-rotation" in problems(browser, "product_3d", "desktop", mutation=move)


def test_dismissing_drag_hint_is_not_product_rotation(browser):
    hint = """const hint = document.createElement('aside');
      hint.style.cssText = 'position:absolute;inset:0 0 auto;height:48px;background:#792597;pointer-events:none';
      scene.prepend(hint);
      scene.addEventListener('pointermove', () => hint.remove());"""
    still = ".box{transform:rotateX(-7deg) rotateY(-23deg)!important}"
    assert "scene-no-rotation" not in problems(browser, "product_3d", "desktop", mutation=hint)
    assert "scene-no-rotation" in problems(browser, "product_3d", "desktop", still, hint)


def test_product_wrapper_can_contain_the_rotating_geometry(browser):
    css = ".box{transform:none!important}.face{transform:rotateY(-23deg)}.side{transform:none}"
    rotate = """scene.addEventListener('pointermove', () => {
      for (const face of rig.querySelectorAll('.face')) face.style.transform = 'rotateY(17deg)';
    });"""
    assert not {"scene-no-depth", "scene-no-rotation"} & problems(
        browser, "product_3d", "desktop", css, TAG_PRODUCT_WRAPPER + rotate)
    assert "scene-no-rotation" in problems(browser, "product_3d", "desktop", css, TAG_PRODUCT_WRAPPER)


@pytest.mark.parametrize("hidden", ["display:none", "visibility:hidden", "opacity:0", "width:0;height:0"])
def test_hidden_face_does_not_supply_depth(browser, hidden):
    css = ".box,.face{transform:none!important}.side{transform:rotateY(35deg)}"
    assert "scene-no-depth" not in problems(browser, "product_3d", "phone", css, TAG_PRODUCT_WRAPPER)
    assert "scene-no-depth" in problems(browser, "product_3d", "phone", css + f".side{{{hidden}}}", TAG_PRODUCT_WRAPPER)


def test_zero_size_parent_can_rotate_visible_faces(browser):
    css = """.box{transform:none!important}.side{display:none}
      .face{transform:none;width:55px;height:52px}
      .pivot{position:relative;width:0;height:0;transform-style:preserve-3d;transform:rotateY(-23deg)}"""
    pivot = """for (const box of rig.children) {
      const pivot = document.createElement('div');
      pivot.className = 'pivot';
      pivot.append(...box.children);
      box.append(pivot);
    }"""
    rotate = """scene.addEventListener('pointermove', () => {
      for (const pivot of rig.querySelectorAll('.pivot')) pivot.style.transform = 'rotateY(17deg)';
    });"""
    assert not {"scene-no-depth", "scene-no-rotation"} & problems(browser, "product_3d", "desktop", css, pivot + rotate)
    assert "scene-no-rotation" in problems(browser, "product_3d", "desktop", css, pivot)


def test_disappearing_tilted_face_is_not_rotation(browser):
    hide = """scene.addEventListener('pointermove', () => {
      for (const side of rig.querySelectorAll('.side')) side.style.display = 'none';
    });"""
    css = ".side{transform:rotateY(35deg)}"
    flat = ".box{transform:none!important}.face{transform:none}"
    assert "scene-no-rotation" not in problems(browser, "product_3d", "desktop", css, TAG_PRODUCT_WRAPPER + hide)
    result = problems(browser, "product_3d", "desktop", css + flat, TAG_PRODUCT_WRAPPER + hide)
    assert "scene-no-depth" not in result
    assert "scene-no-rotation" in result


def test_rerendered_faces_keep_their_identity_during_rotation(browser):
    rerender = """scene.addEventListener('pointermove', () => {
      rig.replaceChildren(...[...rig.children].map(box => box.cloneNode(true)));
    });"""
    still = ".box{transform:rotateX(-7deg) rotateY(-23deg)!important}"
    assert "scene-no-rotation" not in problems(browser, "product_3d", "desktop", mutation=rerender)
    assert "scene-no-rotation" in problems(browser, "product_3d", "desktop", still, rerender)


def test_replaced_product_nodes_with_extra_markup_can_rotate(browser):
    rerender = """scene.addEventListener('pointermove', () => {
      rig.replaceChildren(...[...rig.children].map(box => {
        const next = box.cloneNode(true);
        next.prepend(document.createElement('div'));
        return next;
      }));
    });"""
    still = ".box{transform:rotateX(-7deg) rotateY(-23deg)!important}"
    mutation = TAG_PRODUCT_WRAPPER + rerender
    assert "scene-no-rotation" not in problems(browser, "product_3d", "desktop", mutation=mutation)
    assert "scene-no-rotation" in problems(browser, "product_3d", "desktop", still, mutation)


def test_parent_stretch_does_not_count_as_rotation(browser):
    stretch = "scene.addEventListener('pointermove', () => rig.style.scale='1.4 1 1');"
    still = ".box{transform:rotateX(-7deg) rotateY(-23deg)!important}"
    assert "scene-no-rotation" not in problems(browser, "product_3d", "desktop", mutation=stretch)
    assert "scene-no-rotation" in problems(browser, "product_3d", "desktop", still, stretch)


@pytest.mark.parametrize("flatten", ["transform-style:flat", "overflow:hidden", "opacity:.9", "filter:brightness(.9)"])
def test_flattening_wrapper_does_not_supply_depth(browser, flatten):
    css = ".box{transform:none!important}.face{transform:translateZ(24px)}.side{transform:none}"
    assert "scene-no-depth" not in problems(browser, "product_3d", "desktop", css, TAG_PRODUCT_WRAPPER)
    assert "scene-no-depth" in problems(
        browser, "product_3d", "desktop", css + f".box{{{flatten}}}", TAG_PRODUCT_WRAPPER)


@pytest.mark.parametrize("context", ["perspective:680px", "transform:rotateY(8deg)"])
def test_3d_context_inside_flat_layout_wrapper(browser, context):
    wrap = """const stage = document.createElement('div');
      scene.append(stage);
      stage.append(rig);"""
    css = "[data-scene]>div{height:100%}" + f"#rig{{{context}}}"
    assert "scene-no-depth" not in problems(browser, "product_3d", "desktop", css, wrap)
    assert "scene-no-depth" in problems(browser, "product_3d", "desktop", css + ".box{overflow:hidden}", wrap)


@pytest.mark.parametrize("style", ["display:none", "visibility:hidden", "opacity:0"])
def test_hidden_label_suffix_is_not_readable(browser, style):
    suffix = f'Cou<span style="{style}">nter</span>'
    mutation = f"document.querySelector('[data-object-label]').innerHTML={suffix!r}"
    assert "scene-wrong-object" not in problems(browser, "product_3d", "desktop")
    assert "scene-wrong-object" in problems(browser, "product_3d", "desktop", mutation=mutation)


@pytest.mark.parametrize("attr,amount", [("value", "($12,000)"), ("value", "$12,000.50"), ("origin", "$0.50")])
def test_chart_currency_is_exact(browser, attr, amount):
    mutation = f"document.querySelector('[data-chart-{attr}]').textContent={amount!r}"
    assert "chart-wrong-label" not in problems(browser, "bookings_chart", "desktop")
    assert "chart-wrong-label" in problems(browser, "bookings_chart", "desktop", mutation=mutation)


def test_chart_currency_accepts_exact_zero_cents(browser):
    mutation = """document.querySelector('[data-chart-value]').textContent='$12,000.00';
                  document.querySelector('[data-chart-origin]').textContent='$0.00';"""
    assert "chart-wrong-label" not in problems(browser, "bookings_chart", "desktop", mutation=mutation)


@pytest.mark.parametrize("screen", ["bookings_chart", "product_3d"])
def test_stress_cases_and_model_brief(browser, screen):
    assert "data-item-id" not in brief_text(screen)
    grade = grade_page(page(screen), screen, browser)
    assert len(grade["cells"]) == len(VIEWPORTS) * len(SCREENS[screen]["datasets"]())
    assert grade["demo_clean"], grade["cells"][0]
    assert all(not c["truth"] for c in grade["cells"]), grade["cells"]
    assert tickets(grade, screen=screen) is not None
