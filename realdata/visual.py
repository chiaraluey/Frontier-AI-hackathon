"""Browser geometry and interaction checks for the visual design tasks."""

import base64
import math
import time
from collections import Counter
from pathlib import Path

from .screens import money, norm

AUDIT = (Path(__file__).parent / "visual.js").read_text()
PIXELS = """async images => {
  const pixels = async image => {
    const bytes = Uint8Array.from(atob(image), c => c.charCodeAt(0));
    const bitmap = await createImageBitmap(new Blob([bytes], {type:'image/png'}));
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 96;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(bitmap, 0, 0, 96, 96);
    const data = ctx.getImageData(0, 0, 96, 96).data;
    bitmap.close();
    return data;
  };
  const [a,b] = await Promise.all(images.map(pixels));
  const n = a.length/4;
  const sums = [0,0,0], squares = [0,0,0];
  let changed = 0;
  for (let i=0;i<a.length;i+=4) {
    for (let j=0;j<3;j++) {
      sums[j] += a[i+j];
      squares[j] += a[i+j]**2;
    }
    if (b && [0,1,2].some(j => Math.abs(a[i+j]-b[i+j]) >= 16)) changed++;
  }
  return {variance:squares.reduce((v,s,j) => v+s/n-(sums[j]/n)**2,0)/3, changed:changed/n};
}"""

LAYOUT_MEANING = {
    "visual-label-layout": "a required visual label is clipped, out of bounds or overlaps another",
    "scene-out-of-bounds": "the scene or an object leaves the viewport",
    "scene-blank": "the scene screenshot has too little spatial pixel variance",
    "scene-no-depth": "the starter pose has no non-flat CSS 3D transform",
    "scene-no-rotation": "a centered drag does not visibly rotate the scene",
}
TRUTH_MEANING = {
    "chart-missing-mark": "not exactly one visible bar exists for each input point",
    "chart-wrong-scale": "bar height or sign does not match the shared linear scale",
    "chart-wrong-order": "bar centers are not in chronological order",
    "chart-wrong-label": "a tick, amount label or zero-axis label is missing or incorrect",
    "scene-wrong-object": "a product or the full label attached to it is missing or incorrect",
}


def _inside(box, bounds, tolerance=1):
    return (box["left"] >= bounds["left"] - tolerance and box["right"] <= bounds["right"] + tolerance
            and box["top"] >= bounds["top"] - tolerance and box["bottom"] <= bounds["bottom"] + tolerance)


def _intersects(a, b):
    return (min(a["right"], b["right"]) - max(a["left"], b["left"]) > 2
            and min(a["bottom"], b["bottom"]) - max(a["top"], b["top"]) > 2)


def _center(box, start, end):
    return (box[start] + box[end]) / 2


def _visible_box(item, bounds, allow_flat=False):
    b = item["b"]
    return (item["visible"] and b["width"] > 0.5 and (allow_flat or b["height"] > 0.5)
            and _inside(b, bounds) and _inside(b, item["shown"]))


def _labels_fit(labels, bounds):
    drawn = []
    for label in labels:
        text = label["text"]
        if (not _visible_box(label, bounds) or not text
                or any(not _inside(rect, bounds) or not _inside(rect, label["shown"]) for rect in text)
                or any(_intersects(a, b) for a in text for b in drawn)):
            return False
        drawn.extend(text)
    return True


def _indexed(items, ids):
    return {item["id"]: item for item in items} if Counter(item["id"] for item in items) == Counter(ids) else {}


def _dollars(text, amount):
    expected = money(amount)
    spellings = {expected}
    if amount < 0:
        spellings.update({"−" + expected[1:], f"({expected[1:]})"})
    spellings |= {s[:-1] + ".00)" if s.endswith(")") else s + ".00" for s in spellings}
    return norm(text) in spellings


def _chart(seen, data, bounds):
    layout, truth = {}, {}
    points = data["points"]
    ids = [p["id"] for p in points]
    marks = _indexed(seen["marks"], ids)
    good_marks = marks and all(_visible_box(marks[p["id"]], bounds, allow_flat=p["amount"] == 0)
                               and (p["amount"] == 0 or marks[p["id"]]["painted"]) for p in points)
    if not good_marks:
        truth["chart-missing-mark"] = 1
    axis = seen["axis"]
    if not (len(axis) == 1 and _visible_box(axis[0], bounds, allow_flat=True)):
        truth["chart-wrong-scale"] = 1
    elif good_marks:
        zero = axis[0]["b"]
        y = _center(zero, "top", "bottom")
        if zero["height"] > 4 or any(not zero["left"] - 1 <= _center(mark["b"], "left", "right")
                                     <= zero["right"] + 1 for mark in marks.values()):
            truth["chart-wrong-scale"] = 1
        anchor = max(points, key=lambda p: abs(p["amount"]))
        scale = marks[anchor["id"]]["b"]["height"] / abs(anchor["amount"]) if anchor["amount"] else 0
        for p in points:
            b, value = marks[p["id"]]["b"], p["amount"]
            edge = b["bottom"] if value > 0 else b["top"] if value < 0 else _center(b, "top", "bottom")
            expected = abs(value) * scale
            if abs(edge - y) > 2 or abs(b["height"] - expected) > max(2, 0.08 * expected):
                truth["chart-wrong-scale"] = 1
                break
    if good_marks:
        positions = [_center(marks[i]["b"], "left", "right") for i in ids]
        if any(b - a <= 1 for a, b in zip(positions, positions[1:])):
            truth["chart-wrong-order"] = 1
    ticks, values, origin = _indexed(seen["ticks"], ids), _indexed(seen["values"], ids), seen["origin"]
    if (not ticks or not values or len(origin) != 1 or not _dollars(origin[0]["content"], 0)
            or any(norm(ticks[p["id"]]["content"]) != norm(p["label"])
                   or not _dollars(values[p["id"]]["content"], p["amount"]) for p in points)):
        truth["chart-wrong-label"] = 1
    elif good_marks and any(
        abs(_center(ticks[i]["b"], "left", "right") - _center(marks[i]["b"], "left", "right"))
        > max(6, marks[i]["b"]["width"] / 2) or ticks[i]["b"]["top"] < marks[i]["b"]["bottom"] - 2 for i in ids
    ):
        truth["chart-wrong-label"] = 1
    if not _labels_fit(seen["ticks"] + seen["values"] + origin, bounds):
        layout["visual-label-layout"] = 1
    return layout, truth


def _product_pose(seen, data, bounds, layout, truth):
    scene = seen["scene"]
    ids = [p["id"] for p in data["products"]]
    objects, labels = _indexed(seen["objects"], ids), _indexed(seen["labels"], ids)
    if (not objects or not labels or any(
        norm(labels[p["id"]]["content"]) != norm(p["label"])
        or not _intersects(labels[p["id"]]["b"], objects[p["id"]]["b"]) for p in data["products"]
    )):
        truth["scene-wrong-object"] = 1
    if not scene or not _visible_box(scene, bounds):
        layout["scene-out-of-bounds"] = 1
        return None
    if any(not _visible_box(obj, scene["b"]) for obj in seen["objects"]):
        layout["scene-out-of-bounds"] = 1
    if not _labels_fit(seen["labels"], scene["b"]):
        layout["visual-label-layout"] = 1
    return scene["b"]


def _product(page, seen, data, bounds, slow_ms):
    layout, truth = {}, {}
    scene = _product_pose(seen, data, bounds, layout, truth)
    if not seen["depth"]:
        layout["scene-no-depth"] = 1
    if not scene:
        return layout, truth
    clip = {"x": max(0, scene["left"]), "y": max(0, scene["top"]),
            "width": min(bounds["right"] - max(0, scene["left"]), scene["width"]),
            "height": min(bounds["bottom"] - max(0, scene["top"]), scene["height"])}
    def image():
        return base64.b64encode(page.screenshot(clip=clip, animations="disabled", timeout=slow_ms)).decode("ascii")
    first = image()
    x, y = _center(scene, "left", "right"), _center(scene, "top", "bottom")
    start = time.perf_counter()
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + min(70, scene["width"] * 0.3), y, steps=6)
    page.mouse.up()
    stalled = page.evaluate("""ms => new Promise(resolve => {
      const id = setTimeout(() => resolve(true), ms);
      requestAnimationFrame(() => requestAnimationFrame(() => {clearTimeout(id); resolve(false);}));
    })""", slow_ms)
    if stalled or (time.perf_counter() - start) * 1000 > slow_ms:
        layout["too-slow"] = 1
    after = page.evaluate(AUDIT)
    _product_pose(after, data, bounds, layout, truth)
    pixels = page.evaluate(PIXELS, [first, image()])
    if pixels["variance"] < 20:
        layout["scene-blank"] = 1
    if pixels["changed"] < 0.02 or not _rotated_face(seen["pose"], after["pose"]):
        layout["scene-no-rotation"] = 1
    return layout, truth


def _rotated_face(before, after):
    threshold = 1 + 2 * math.cos(math.radians(1))
    return any(
        sum(x * y for a, b in zip(before[key], after[key]) for x, y in zip(a, b)) < threshold
        for key in before.keys() & after.keys()
    )


def visual_problems(page, screen, data, size, slow_ms):
    bounds = {"left": 0, "top": 0, "right": size[0], "bottom": size[1]}
    seen = page.evaluate(AUDIT)
    if screen == "bookings_chart":
        return _chart(seen, data, bounds)
    return _product(page, seen, data, bounds, slow_ms)
