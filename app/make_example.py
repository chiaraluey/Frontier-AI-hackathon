#!/usr/bin/env python3
"""Render the front-page example: one saved model design on sample vs real data, with measured problems boxed in red."""
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from realdata.grader import inject  # noqa: E402
from realdata.screens import SCREENS, VIEWPORTS  # noqa: E402

MARK = """details => {
  const leaves = [...document.querySelectorAll('body *')].filter(e => [...e.childNodes].some(n => n.nodeType === 3 && n.nodeValue.trim()));
  let n = 0;
  for (const d of details) for (const e of leaves) {
    const t = e.textContent.trim();
    if (t && d && (t === d.trim() || (d.length > 30 && t.startsWith(d.slice(0, 30))))) { e.style.outline = '3px solid #e03131'; e.style.outlineOffset = '1px'; n++; }
  }
  const m = {}; document.querySelectorAll('[data-metric]').forEach(e => m[e.getAttribute('data-metric')] = e.innerText.trim());
  return {marked: n, metrics: m};
}"""


def shot(browser, html, dataset, device, details, out):
    w, h = VIEWPORTS[device]
    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=2)
    page = ctx.new_page()
    page.set_content(inject(html, SCREENS["pipeline"]["datasets"]()[dataset]))
    page.wait_for_timeout(300)
    info = page.evaluate(MARK, details)
    page.screenshot(path=str(out))
    ctx.close()
    return info


if __name__ == "__main__":
    design, rnd, dataset, device = sys.argv[1:5]
    d = ROOT / "results" / design
    html = (d / f"round_{rnd}.html").read_text()
    res = json.loads((d / f"round_{rnd}.json").read_text())
    cell = {(c["dataset"], c["device"]): c for c in res["cells"]}
    with sync_playwright() as p:
        b = p.chromium.launch()
        for ds in ("sample", dataset):
            c = cell[(ds, device)]
            info = shot(b, html, ds, device, [x["detail"] for x in c["examples"]], ROOT / "app" / "assets" / f"example_{ds}.png")
            print(ds, device, "layout", list(c["layout"]), "truth", c["truth"], info)
        b.close()
