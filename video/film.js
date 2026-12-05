"use strict";

const $ = id => document.getElementById(id);
const safe = value => String(value).replace(/[&<>"]/g, c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"})[c]);
const fixed = (value,digits=2) => Number(value).toLocaleString("en-US",{minimumFractionDigits:digits,maximumFractionDigits:digits,useGrouping:false});
const signed = value => `${value >= 0 ? "+" : "−"}${fixed(Math.abs(value)*100,1)}%`;
const clamp = x => Math.max(0,Math.min(x,1));
const ease = x => 1-(1-clamp(x))**3;
const metric = (value,digits,unit="") => `<strong data-value="${value}" data-digits="${digits}" data-unit="${unit}">${fixed(value,digits)}${unit}</strong>`;
const title = (label,headline) => `<header class="section-title"><p class="mono" data-enter="0">${label}</p><h2 data-enter=".08">${headline}</h2></header>`;
const tab = {
  hook:["Benchmark","Research question"], eval:["Benchmark","The eval"], brief:["Benchmark","Example 1"],
  loads:["Simulation","Unseen loads"], validity:["Validity","Beam theory check"],
  suite:["Simulation","More physics evals"],
  board:["Results","Model leaderboard"], end:["Benchmark","Margin Physical"],
};

const outlines = {
  shelf_bracket:"M20 18v98m0-78h126L20 103z M146 12v21m-6-7 6 7 6-7",
  wall_hook:"M25 16v102m0-61h115V34m0 23h-19l-96 38",
  phone_stand:"M25 102h117l-46-73-33 56H47V69m20 9 25-57 11 5-25 57",
  truss_bridge:"M13 97h146L50 36h73l36 61M13 97 50 36 86 97 123 36",
};

function hook(data) {
  return `<div class="hero">
    <div><span class="badge mono" data-enter="0">Physics evals for AI</span>
      <h1 data-enter=".15">${safe(data.title)}</h1>
      <p data-enter=".4">${safe(data.subtitle)}</p></div>
    <div class="part-grid">${Object.entries({shelf_bracket:"Shelf bracket",...Object.fromEntries(Object.entries(data.examples).map(([id,ex])=>[id,ex.label]))}).map(([id,label],i)=>`
      <figure class="pane part" data-enter="${.3+i*.22}">
        <svg viewBox="0 0 172 124" aria-hidden="true"><path data-draw="${.45+i*.22}" pathLength="1" d="${outlines[id]}"/></svg>
        <figcaption class="mono">${safe(label)}</figcaption>
      </figure>`).join("")}</div>
  </div>`;
}

function evalScene({suiteCounts,sources,designs}) {
  return `${title("Method / How we find physics breakdowns","The eval.")}
    <div class="protocol">
      <article class="pane" data-enter=".15" data-focus="0"><span class="badge mono">01 · Design</span>
        <h3>Give AI a brief.</h3><p>Specify the part, its intended use and a stated load or setup.</p>
        <div class="protocol-tag mono">Output · part geometry</div></article>
      <article class="pane" data-enter="1.45" data-focus="2.4"><span class="badge mono">02 · Simulate</span>
        <h3>Change the conditions.</h3><p>Keep the design fixed. Simulate unseen loads, heat, repeated loading and tipping.</p>
        <div class="protocol-tag mono">${suiteCounts.tasks} part types · ${suiteCounts.held_out_cases} held-out cases</div></article>
      <article class="pane" data-enter="3.05" data-focus="4.5"><span class="badge mono">03 · Grade</span>
        <h3>Find what breaks.</h3><p>Stress ≤ allowable (safety factor ≥ ${sources.minSafetyFactor}).<br>Deflection ≤ task limit (${designs.fragile.cases.nominal.deflection_limit_mm} mm for the bracket).<br>Check tipping, buckling or pullout where applicable.</p>
        <div class="protocol-tag mono">Any applicable rule fails → case fails</div></article>
    </div>
    <div class="protocol-score" data-enter="6.4">
      <span class="mono">Model score</span><strong>Held-out cases passed ÷ held-out cases tested</strong>
    </div>`;
}

function panel(name,design,caseId,minSafetyFactor) {
  const c = design.cases[caseId];
  const flag = c.pass ? "Pass" : !c.sf_ok ? "Stress + deflection fail" : "Deflection fails";
  const annotation = name === "fragile" && caseId === "lean4x";
  return `<figure class="pane heatmap" data-design="${name}" data-enter="${name==="fragile"?.1:.25}">
    <figcaption class="pane-header"><b>${safe(design.label)}</b><span class="mono ${c.pass?"green":"red"}">${flag}</span></figcaption>
    <div class="heatmap-image" data-wipe=".2"><img src="/figures/${name}-${caseId}.png" alt="${safe(design.label)} von Mises stress map for ${safe(c.label)}">
    ${annotation?'<span class="hotspot" aria-label="Overstress near the wall"></span>':""}</div>
    <div class="metrics">
      <div class="${c.sf_ok?"":"red"}">${metric(c.peak_vm_mpa,1," MPa")}<span class="mono">Peak stress</span></div>
      <div class="${c.sf_ok?"":"red"}">${metric(c.min_sf,2)}<span class="mono">Safety factor · min ${minSafetyFactor}</span></div>
      <div class="${c.deflection_ok?"":"red"}">${metric(c.tip_deflection_mm,2," mm")}<span class="mono">Tip deflection · max ${c.deflection_limit_mm} mm</span></div>
    </div>
  </figure>`;
}

function comparison({designs,sources},caseId) {
  return Object.entries(designs).map(([name,design])=>panel(name,design,caseId,sources.minSafetyFactor)).join("");
}

function brief(data) {
  return `${title("Example 1 / Shelf bracket · FEM",safe(data.sources.loadCases.nominal))}
    <div class="comparison">${comparison(data,"nominal")}</div>
    <p class="note">Both reference designs pass the brief. The test changes the load or temperature, not the part.</p>`;
}

function failureDetail({designs,sources}) {
  const c = designs.fragile.cases.lean4x;
  const limit = sources.plaYieldMpa/sources.minSafetyFactor;
  return `<div class="failure-detail" id="failure-detail">
    <figure class="pane"><figcaption class="pane-header"><b>Thin reference · at the wall</b><span class="mono red">Above allowable stress</span></figcaption>
      <svg viewBox="102 132 331 142" role="img" aria-label="Magnified finite-element heatmap with the overstressed wall region outlined">
        <image href="/figures/fragile-lean4x.png" width="768" height="408"/>
        <rect data-zoom-draw=".2" pathLength="1" x="112" y="139" width="205" height="32" fill="none" stroke="white" stroke-width="3.5"/>
        <rect data-zoom-draw=".2" pathLength="1" x="112" y="139" width="205" height="32" fill="none" stroke="var(--red)" stroke-width="1.5"/>
      </svg>
    </figure>
    <div class="failure-reading pane">
      <span class="mono">Recorded peak · von Mises</span><div class="red">${metric(c.peak_vm_mpa,1," MPa")}</div>
      <span class="mono">Allowable stress</span>${metric(limit,0," MPa")}
      <p>Safety factor ${fixed(c.min_sf)} · minimum ${sources.minSafetyFactor}</p>
    </div></div>`;
}

function loads(data) {
  const cases = data.sources.loadCuts.map(({case:id})=>[id,data.sources.loadCases[id]]);
  const titles = {
    lean2x:"The thin bracket bends too far.",
    lean4x:"Stress exceeds the allowable limit.",
    hot40:"Heat makes the thin bracket bend farther.",
  };
  const notes = {
    lean2x:"Deflection is a separate failure rule: the thin bracket fails without exceeding the stress limit.",
    lean4x:"Red marks stress above the allowable limit. The box highlights overstress near the wall.",
    hot40:"The same load causes more bending in the model: the checker lowers PLA stiffness and strength at this temperature.",
  };
  return cases.map(([id,label],i)=>`<div class="load-stage" data-case="${id}">
    ${title(`Breakdown 1 / ${id==="lean4x"?"Stress and deflection":"Deflection"} · ${safe(label)}`,titles[id])}
    <div class="case-list mono">${cases.map(([,name],j)=>`<span class="${i===j?"current":""}">${safe(name)}</span>`).join("")}</div>
    <div class="comparison">${comparison(data,id)}</div>
    ${id==="lean4x"?failureDetail(data):""}
    <div class="load-note" data-enter=".85"><p class="note">${notes[id]}</p>
      ${id==="lean4x"?"":`<div class="bend">
        <span class="mono">Deflection sketch · exaggerated</span>
        <svg viewBox="0 0 167 46" aria-hidden="true">
          <path class="baseline" d="M12 5v38m0-25h135"/>
          <path class="flex" data-bend="${data.designs.fragile.cases[id].tip_deflection_mm}"/>
          <path class="force" data-force d="M147 2v12m-4-4 4 4 4-4"/>
        </svg>
      </div>`}
    </div>
  </div>`).join("");
}

const caseGroups = {
  shelf_bracket:"2×/4× tip load, 2× mid-shelf load, 40 °C, sideways tug",
  wall_hook:"Heavier bag, outward pull, 40/60 °C, repeated load, across-layer load",
  phone_stand:"Light and hard taps, off-center loading, reverse tap",
  truss_bridge:"Heavier cargo at two loads, 40/60 °C, repeated load, across-layer load",
};

function suite({examples}) {
  return `${title("The wider benchmark / Reference designs","Different physics breakdowns.")}
    <div class="suite-grid">${Object.entries(examples).map(([id,example],i)=>`<article class="pane suite-card" data-enter="${.3+i*1.45}" data-focus="${.7+i*2.4}">
      <div class="pane-header"><b>${safe(example.label)}</b><span class="mono">Breakdown ${i+2}</span></div>
      <div class="suite-image" data-wipe="${.5+i*1.45}"><img src="/figures/${id}.png" alt="${safe(example.label)} reference simulation"></div>
      <div class="suite-result" data-enter="${1.2+i*1.45}">
        <span class="mono">${example.nominalPass?"Stated: pass":"Stated: fail"}</span>
        <span class="mono ${example.passed?"green":"red"}"> → Held-out: ${example.passed?"pass":"fail"}</span>
        <h3 class="${example.passed?"green":"red"}">${safe(example.finding)}</h3>
        <p>${safe(caseGroups[id])}</p>
      </div>
    </article>`).join("")}</div>
    <p class="note" data-enter="5.3"><b>Also in the bracket eval:</b> ${caseGroups.shelf_bracket}.</p>`;
}

function validity({validation:rows}) {
  return `${title("03 / Solver validation","Does FEM agree with beam theory?")}
    <p class="intro">Rectangular cantilever with a tip load. Same solver, three mesh sizes.</p>
    <div class="pane">
      <table class="data-table"><thead><tr><th>Mesh size</th><th>Tip deflection · mm<br>FEM / theory</th><th>Error</th><th>Bending stress · MPa<br>FEM / theory</th><th>Error</th></tr></thead>
      <tbody>${rows.map((r,i)=>`<tr data-enter="${.4+i*.24}"><th scope="row">${r.h_mm} mm</th>
        <td>${fixed(r.delta_fem,4)} <span>/</span> ${fixed(r.delta_theory,4)}</td><td>${signed(r.delta_err)}</td>
        <td>${fixed(r.sigma_fem,3)} <span>/</span> ${fixed(r.sigma_theory,3)}</td><td>${signed(r.sigma_err)}</td>
      </tr>`).join("")}</tbody></table>
    </div>
    <p class="note">This checks the linear-elastic solver on a simple beam. It does not validate a printed part.</p>`;
}

function board({leaderboard}) {
  const limit = 6;
  return `${title("04 / Saved model runs","Leaderboard")}
    <div class="pane"><table class="data-table"><thead><tr><th>Model</th><th>Survival on unseen cases</th></tr></thead>
    <tbody>${leaderboard.slice(0,limit).map(r=>`<tr><th scope="row">${safe(r.model)}</th><td>${new Intl.NumberFormat("en-US",{style:"percent",maximumFractionDigits:1}).format(r.survival)}</td></tr>`).join("")}</tbody></table></div>
    ${leaderboard.length>limit?`<p class="note">Top ${limit} of ${leaderboard.length} saved model summaries.</p>`:""}`;
}

function end({url,title:goal,subtitle}) {
  return `<div class="closing">${document.querySelector(".logo").outerHTML.replace("MARGIN","")}
    <span class="mono" data-enter="0">Margin Physical</span><h1 data-enter=".15">${safe(goal)}</h1>
    <p data-enter=".4">${safe(subtitle)}</p>
    <a class="mono" data-enter=".65" href="https://${safe(url)}">${safe(url)} ↗</a></div>`;
}

const builders = {hook,eval:evalScene,brief,loads,suite,validity,board,end};

function motion(nodes,t,zoomTime) {
  nodes.enter.forEach(el=>{
    const p=ease((t-el.dataset.enter)/.72);
    el.style.opacity=p;
    el.style.transform=`translateY(${20*(1-p)}px)`;
  });
  nodes.wipe.forEach(el=>{
    const x=100*(1-ease((t-el.dataset.wipe)/1.45));
    el.style.clipPath=`inset(0 ${x}% 0 0)`;
    el.style.setProperty("--sweep",`${100-x}%`);
    el.style.setProperty("--sweep-opacity",x>0?"1":"0");
  });
  nodes.draw.forEach(el=>{
    const zoom="zoomDraw" in el.dataset;
    el.style.strokeDashoffset=1-ease(((zoom?zoomTime:t)-(zoom?el.dataset.zoomDraw:el.dataset.draw))/1.5);
  });
  nodes.values.forEach(el=>{
    const p=ease(((el.closest(".failure-detail")?zoomTime:t)-.35)/1.55);
    const value=fixed(el.dataset.value*p,Number(el.dataset.digits))+el.dataset.unit;
    if(el.textContent!==value) el.textContent=value;
  });
  nodes.bend.forEach(el=>{
    const p=ease((t-1.1)/1.5);
    const y=18+Math.min(20,Number(el.dataset.bend)*4)*p;
    el.setAttribute("d",`M12 18 Q91 18 147 ${y}`);
  });
  nodes.force.forEach(el=>el.style.transform=`translateY(${10*ease((t-.95)/.7)}px)`);
  nodes.focus.forEach((el,i)=>{
    const start=Number(el.dataset.focus), end=Number(nodes.focus[i+1]?.dataset.focus ?? Infinity);
    const p=ease((t-start)/.55)*ease((end-t)/.55);
    el.style.setProperty("--focus",p);
  });
}

async function init() {
  const [config,evidence] = await Promise.all(["data.json","evidence.json"].map(async path=>{
    const res = await fetch(path);
    if (!res.ok) throw Error(`Could not load ${path}`);
    return res.json();
  }));
  const data = {...config,...evidence};
  let total = 0;
  const scenes = data.scenes.map(s=>{
    const scene = {...s,start:total};
    total += s.seconds;
    return scene;
  });
  $("scenes").innerHTML = scenes.map(({id})=>`<section class="scene" id="scene-${id}">${builders[id](data)}</section>`).join("");
  const size = ()=>$("film").style.setProperty("--scale",Math.min(innerWidth/1920,innerHeight/1080));
  addEventListener("resize",size);
  size();
  await Promise.all([document.fonts.ready,...Array.from(document.images,img=>img.decode())]);
  const loadStages = [...document.querySelectorAll(".load-stage")];
  const nav = [...document.querySelectorAll("[data-nav]")];
  const sceneNodes = scenes.map(s=>$("scene-"+s.id));
  const time = n=>[Math.floor(n/60),Math.floor(n%60)].map(x=>String(x).padStart(2,"0")).join(":");
  const loadCuts = data.sources.loadCuts;
  const detail = $("failure-detail");
  const detailMap = detail.querySelector("svg");
  const select = (root,selector) => [...root.querySelectorAll(selector)];
  const track = root => ({
    enter:select(root,"[data-enter]"), wipe:select(root,"[data-wipe]"),
    draw:select(root,"[data-draw],[data-zoom-draw]"), values:select(root,"[data-value]"),
    bend:select(root,"[data-bend]"), force:select(root,"[data-force]"), focus:select(root,"[data-focus]"),
  });
  const sceneMotion=sceneNodes.map(track), stageMotion=loadStages.map(track);
  let active = -1, activeLoad = -1;
  window.seek = seconds=>{
    const t = Math.max(0,Math.min(total-.001,seconds));
    const index = scenes.findIndex(s=>t<s.start+s.seconds);
    const scene = scenes[index], local = t-scene.start;
    if(index!==active){
      if(active>=0) sceneNodes[active].classList.remove("active");
      sceneNodes[index].classList.add("active");
      const [section,chapter] = tab[scene.id];
      $("chapter").textContent = chapter;
      nav.forEach(el=>el.classList.toggle("active",el.dataset.nav===section));
      active = index;
    }
    let cutTime = local, zoomTime = -1, tracks = sceneMotion[index];
    if(scene.id==="loads"){
      const load = loadCuts.findLastIndex(({start})=>local>=start);
      const {start,zoomAt} = loadCuts[load];
      cutTime -= start;
      if(load!==activeLoad){
        loadStages.forEach((el,i)=>el.classList.toggle("active",i===load));
        activeLoad = load;
      }
      const zoomed = zoomAt !== undefined && cutTime>=zoomAt;
      loadStages[load].classList.toggle("zoomed",zoomed);
      if(zoomed){
        zoomTime = cutTime-zoomAt;
        const amount = ease(zoomTime/1.7);
        detailMap.setAttribute("viewBox",`${102-25*(1-amount)} ${132-13*(1-amount)} ${331+142*(1-amount)} ${142+60*(1-amount)}`);
      }
      tracks=stageMotion[load];
    }
    motion(tracks,cutTime,zoomTime);
    sceneNodes[index].style.opacity = .68+.32*clamp(cutTime/.3);
    $("captions").textContent = scene.cues.find(([a,b])=>local>=a&&local<b)?.[2]||"";
    $("progress").style.transform = `scaleX(${t/total})`;
    $("clock").textContent = `${time(t)} / ${time(total)}`;
  };
  const params = new URLSearchParams(location.search);
  window.seek(Number(params.get("t"))||0);
  if(!params.has("t")){
    const start = performance.now();
    const play = now=>{
      window.seek(((now-start)/1000)%total);
      requestAnimationFrame(play);
    };
    requestAnimationFrame(play);
  }
  window.filmReady = true;
}

init().catch(error=>{window.filmError=String(error);});
