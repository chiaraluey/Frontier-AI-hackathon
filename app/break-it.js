"use strict";

const $ = id => document.getElementById(id);
const axes = ["name", "amount", "count", "width"];
const start = {name: null, amount: null, count: 8, width: 1280};
const sliders = {name: 10, amount: 5, count: 8, width: 1280};
const sweep = [
  ["width", [1280, 1024, 900, 768, 600, 480, 414, 375, 320]],
  ["name", [10, 20, 40, 80, 140, 200, 300]],
  ["amount", [3, 6, 9, 12, 15]],
  ["count", [1, 8, 20, 50, 200, 1000, 5000]],
].flatMap(([axis, values]) => values.map(value => [axis, value]));
const units = {name:"chars", amount:"digits", count:"deals", width:"px"};
const axisName = {name:"Company name", amount:"Amount size", count:"Deal count", width:"Viewport width"};
const money = n => "$" + n.toLocaleString("en-US");
const norm = value => (value || "").replace(/\s+/g, " ").trim();
let fixtures, load = {...start}, cards = [], renderTimer, player = false, generation = 0;

function pipelineTruth(seen, deals) {
  const order = [...deals].sort((a,b) => b.amount - a.amount || a.id.localeCompare(b.id));
  const expected = new Map(order.map(d => [d.id, d]));
  const present = new Map();
  for (const row of seen.items) if (expected.has(row.id) && !present.has(row.id)) present.set(row.id, row.text);
  const containsAmount = (text, value) => new RegExp(
    "(?<![0-9,.$−-])" + value.replace("$", "\\$") + "(?![0-9]|,[0-9])"
  ).test(text || "");
  const datePatterns = new Map();
  const containsDate = (text, value) => {
    if (!value) return true;
    if (!datePatterns.has(value)) {
      const date = new Date(value + "T00:00:00Z");
      const day = date.getUTCDate();
      const year = date.getUTCFullYear();
      const names = ["short", "long"].map(month => date.toLocaleDateString("en-US", {month, timeZone:"UTC"}));
      const named = "(?:" + names.join("|") + ") 0?" + day + ",? " + year;
      datePatterns.set(value, new RegExp("\\b(?:" + value + "|" + named + ")\\b", "i"));
    }
    return datePatterns.get(value).test(text);
  };
  const required = deals.length <= 60 ? order : order.slice(0, 20);
  const missing = required.filter(row => !present.has(row.id));
  let wrong = 0;
  for (const [id, text] of present) {
    const d = expected.get(id);
    if (!text.includes(norm(d.company)) || (d.owner && !text.includes(norm(d.owner)))
        || !containsAmount(text, money(d.amount)) || !containsDate(text, d.close_date)) wrong++;
  }
  const total = deals.reduce((sum,d) => sum + d.amount, 0);
  const m = seen.metrics;
  const summary = Number(!containsAmount(m.total_pipeline, money(total)))
    + Number(![String(deals.length), deals.length.toLocaleString("en-US")].some(v => containsAmount(m.deal_count, v)))
    + Number(!m.largest_deal?.includes(norm(order[0].company)));
  const truth = {};
  if (missing.length) truth["missing-row"] = missing.length;
  if (wrong) truth["wrong-or-hidden-value"] = wrong;
  if ([...present.keys()].some((id,i) => id !== order[i].id)) truth["wrong-order"] = 1;
  if (summary) truth["wrong-summary-number"] = summary;
  if (seen.pwned) truth["markup-injected"] = 1;
  return truth;
}

function instrumentFrame(audit, frameConfig) {
  const errors = [];
  window.addEventListener("error", event => {
    if (event.message && errors.length < 3) errors.push({rule:"script-error",detail:event.message.slice(0,90)});
  });
  window.addEventListener("load", async () => {
    await document.fonts.ready;
    const seen = audit({trace: true, viewportWidth: frameConfig.width});
    const {items, metrics, pwned, defects} = seen;
    defects.push(...errors);
    parent.postMessage({run: frameConfig.run, items, metrics, pwned,
                        defects: defects.map(({rule,detail}) => ({rule,detail}))}, "*");

    const canvas = document.createElement("canvas");
    canvas.style.cssText = "position:fixed;inset:0;z-index:2147483647;pointer-events:none;width:100%;height:100%";
    const context = canvas.getContext("2d");
    document.body.append(canvas);
    const offset = [scrollX, scrollY];
    const draw = () => {
      canvas.width = innerWidth;
      canvas.height = innerHeight;
      context.translate(offset[0] - scrollX, offset[1] - scrollY);
      const paint = (b, color, fill) => {
        if (!b || b.right <= b.left || b.bottom <= b.top) return;
        context.strokeStyle = color;
        if (fill) {
          context.fillStyle = fill;
          context.fillRect(b.left,b.top,b.right-b.left,b.bottom-b.top);
        }
        context.strokeRect(b.left,b.top,b.right-b.left,b.bottom-b.top);
      };
      for (const box of seen.boxes) paint(box, "#39bdf56a");
      for (const {geometry,rule} of defects) {
        if (!geometry) continue;
        const {box,region} = geometry;
        const color = rule === "low-contrast" ? "#ca8200" : "#eb3e50";
        if (rule === "text-overlaps") paint(region, color, "#eb3e50aa");
        else if (region) {
          paint(region, "#39bdf5");
          paint({...box,right:Math.min(box.right,region.left)}, color, "#eb3e5070");
          paint({...box,left:Math.max(box.left,region.right)}, color, "#eb3e5070");
          paint({...box,left:Math.max(box.left,region.left),right:Math.min(box.right,region.right),
                 bottom:Math.min(box.bottom,region.top)}, color, "#eb3e5070");
          paint({...box,left:Math.max(box.left,region.left),right:Math.min(box.right,region.right),
                 top:Math.max(box.top,region.bottom)}, color, "#eb3e5070");
        } else paint(box, color, color + "31");
      }
    };
    canvas.hidden = !frameConfig.overlay;
    let raf;
    window.addEventListener("scroll", () => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(draw);
    }, {passive:true});
    window.addEventListener("message", event => {
      if (event.source === parent && typeof event.data?.overlay === "boolean") canvas.hidden = !event.data.overlay;
    });
    draw();
  });
}

function frameDocument(html, deals, run) {
  const js = value => JSON.stringify(value).replace(/</g, "\\u003c");
  const head = '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; img-src data:; font-src data:; form-action \'none\'; base-uri \'none\'">'
    + '<script>window.__DATA__=' + js({deals}) + ';(' + instrumentFrame.toString() + ')('
    + fixtures.audit + ',' + js({run, width:load.width, overlay:$("overlay").checked}) + ');</script>';
  const tag = /<head(?:\s[^>]*)?>/i;
  return tag.test(html) ? html.replace(tag, match => match + head) : head + html;
}

function cases() {
  const deals = (load.count === 8 ? fixtures.sample : fixtures.pool.slice(0, load.count)).map(d => ({...d}));
  if (load.name !== null) deals[0].company = fixtures.names[load.name - 10];
  if (load.amount !== null) deals[0].amount = Number("123456789012345".slice(0, load.amount));
  return deals;
}

function setFrameSize(card) {
  const width = card.width || load.width;
  const scale = Math.min(1, card.stage.clientWidth / width);
  if (!scale) return;
  card.frame.style.cssText = `width:${width}px;height:${Math.ceil(card.stage.clientHeight / scale)}px;--scale:${scale}`;
}

function label(axis) {
  return load[axis] === null ? "Sample" : `${load[axis].toLocaleString("en-US")} ${units[axis]}`;
}

function render(axis, progress = 0) {
  const deals = cases();
  const run = ++generation;
  $("phase").textContent = axis ? `${axisName[axis]} / ${label(axis)}` : "Sample / baseline";
  for (const card of cards) {
    clearTimeout(card.timeout);
    card.current = {run, axis, label:axis ? label(axis) : "sample", deals};
    card.width = load.width;
    if (!card.firstBreak) card.el.style.setProperty("--progress", progress + "%");
    setFrameSize(card);
    card.frame.srcdoc = frameDocument(fixtures.designs[card.select.value].html, deals, run);
    card.timeout = setTimeout(() => {
      card.score.textContent = "—";
      card.findings.replaceChildren(Object.assign(document.createElement("li"), {textContent:"No checker response"}));
    }, 2500);
  }
}

function setOutputs() {
  for (const axis of axes) {
    const el = $(axis);
    el.value = load[axis] ?? sliders[axis];
    el.parentElement.querySelector("output").textContent = label(axis);
  }
}

function reset() {
  clearTimeout(renderTimer);
  load = {...start};
  setOutputs();
  for (const card of cards) {
    card.baseline = null; card.firstBreak = null; card.breakAt.textContent = "—";
    card.el.classList.remove("broken");
  }
  render(null);
}

function play(active) {
  player = active;
  $("play").textContent = active ? "Ⅱ  Pause sweep" : "▶  Run stress sweep";
}

window.addEventListener("message", event => {
  const card = cards.find(c => c.frame.contentWindow === event.source);
  const seen = event.data;
  if (!card?.current || seen?.run !== card.current.run || !Array.isArray(seen.items) || !Array.isArray(seen.defects)) return;
  clearTimeout(card.timeout);
  const truth = pipelineTruth(seen, card.current.deals);
  const findings = new Map();
  for (const {rule,detail} of seen.defects) {
    const entry = findings.get(rule) || {count:0, detail};
    entry.count++;
    findings.set(rule, entry);
  }
  if (!card.current.axis || card.baseline === null) card.baseline = new Set(findings.keys());
  const broken = Object.keys(truth).length || [...findings.keys()].some(rule => !card.baseline.has(rule));
  if (broken && !card.firstBreak) {
    card.firstBreak = card.current.axis ? `${axisName[card.current.axis]} · ${card.current.label}` : "Sample";
    card.breakAt.textContent = card.firstBreak;
  }
  card.el.classList.toggle("broken", Boolean(broken));
  for (const [rule,count] of Object.entries(truth)) findings.set(rule,{count, truth:true});
  card.score.textContent = [...findings.values()].reduce((sum,r) => sum + r.count, 0);
  card.findings.replaceChildren(...[...findings].map(([rule,r]) => {
    const li = document.createElement("li");
    li.textContent = `${rule} × ${r.count}`;
    if (r.truth) li.dataset.truth = "";
    if (r.detail) {
      li.title = r.detail;
      if (rule === "low-contrast" || rule === "text-cut-off") li.textContent += " · " + r.detail.split(" ").slice(0, rule === "low-contrast" ? 1 : 3).join(" ");
    }
    return li;
  }));
});

async function init() {
  const response = await fetch("break-it-data.json");
  if (!response.ok) throw Error("Fixtures unavailable");
  fixtures = await response.json();
  cards = ["fragile","robust"].map((id,index) => {
    const el = $("card").content.firstElementChild.cloneNode(true);
    const select = el.querySelector("select");
    select.setAttribute("aria-label", `Design ${index ? "B" : "A"}`);
    el.querySelector(".lane").textContent = index ? "DESIGN B" : "DESIGN A";
    for (const [key,design] of Object.entries(fixtures.designs)) select.add(new Option(design.label,key,key === id,key === id));
    const card = {el,select,frame:el.querySelector("iframe"),stage:el.querySelector(".stage"),
                  score:el.querySelector(".score strong"),breakAt:el.querySelector(".meter strong"),findings:el.querySelector(".findings")};
    card.frame.title = `Design ${index ? "B" : "A"} dashboard`;
    $("cards").append(el);
    new ResizeObserver(() => setFrameSize(card)).observe(card.stage);
    select.addEventListener("change", () => { play(false); reset(); });
    return card;
  });
  for (const axis of axes) {
    const slider = $(axis);
    slider.disabled = false;
    slider.addEventListener("input", () => {
      play(false);
      load[axis] = Number(slider.value);
      setOutputs();
      const progress = axis === "width" ? (1280 - load.width) / 960 * 100 : 100 * (load[axis] - slider.min) / (slider.max - slider.min);
      clearTimeout(renderTimer);
      renderTimer = setTimeout(() => render(axis,progress),95);
    });
  }
  $("reset").disabled = $("play").disabled = false;
  $("reset").addEventListener("click", () => { play(false); reset(); });
  $("overlay").addEventListener("change", event => {
    for (const card of cards) card.frame.contentWindow.postMessage({overlay:event.target.checked},"*");
  });
  $("play").addEventListener("click", async () => {
    if (player) return play(false);
    play(true);
    reset();
    const run = generation;
    for (const [index,[axis,value]] of sweep.entries()) {
      await new Promise(resolve => setTimeout(resolve,550));
      if (!player || generation !== run + index) return;
      if (index && sweep[index-1][0] !== axis) load = {...start};
      load[axis] = value;
      setOutputs();
      render(axis, 100 * (index + 1) / sweep.length);
    }
    play(false);
  });
  reset();
}

init().catch(() => { $("phase").textContent = "Could not load the demo fixtures."; });
