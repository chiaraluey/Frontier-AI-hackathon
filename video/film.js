"use strict";

const $ = id => document.getElementById(id);
const safe = value => String(value).replace(/[&<>"]/g, c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"})[c]);
const fixed = (value,digits=2) => Number(value).toLocaleString("en-US",{minimumFractionDigits:digits,maximumFractionDigits:digits,useGrouping:false});
const signed = value => `${value >= 0 ? "+" : "−"}${fixed(Math.abs(value)*100,1)}%`;
const clamp = x => Math.max(0,Math.min(x,1));
const title = (label,headline) => `<header class="section-title"><p class="mono">${label}</p><h2>${headline}</h2></header>`;
const tab = {
  hook:["Benchmark","Research question"], brief:["Benchmark","Stated load"],
  loads:["Simulation","Unseen loads"], validity:["Validity","Beam theory check"],
  board:["Results","Model leaderboard"], end:["Benchmark","Margin Physical"],
};

function hook(data) {
  return `<div class="hero">
    <div><span class="badge mono">Physics benchmark</span>
      <h1>${safe(data.title)}</h1>
      <p>${safe(data.subtitle)}</p></div>
    <figure class="pane"><figcaption class="pane-header"><b>PLA shelf bracket</b><span class="mono">Reference geometry</span></figcaption>
      <div class="geometry"><img src="/figures/geometry.png" alt="Rendered geometry of the thin reference bracket"></div>
    </figure>
  </div>`;
}

function panel(name,design,caseId,minSafetyFactor) {
  const c = design.cases[caseId];
  const flag = c.pass ? "Pass" : !c.sf_ok ? "Stress + deflection fail" : "Deflection fails";
  const annotation = name === "fragile" && caseId === "lean4x";
  return `<figure class="pane heatmap" data-design="${name}">
    <figcaption class="pane-header"><b>${safe(design.label)}</b><span class="mono ${c.pass?"green":"red"}">${flag}</span></figcaption>
    <div class="heatmap-image"><img src="/figures/${name}-${caseId}.png" alt="${safe(design.label)} von Mises stress map for ${safe(c.label)}">
    ${annotation?'<span class="hotspot" aria-label="Overstress near the wall"></span>':""}</div>
    <div class="metrics">
      <div class="${c.sf_ok?"":"red"}"><strong>${fixed(c.peak_vm_mpa,1)} MPa</strong><span class="mono">Peak stress</span></div>
      <div class="${c.sf_ok?"":"red"}"><strong>${fixed(c.min_sf)}</strong><span class="mono">Safety factor · min ${minSafetyFactor}</span></div>
      <div class="${c.deflection_ok?"":"red"}"><strong>${fixed(c.tip_deflection_mm)} mm</strong><span class="mono">Tip deflection · max ${c.deflection_limit_mm} mm</span></div>
    </div>
  </figure>`;
}

function comparison({designs,sources},caseId) {
  return Object.entries(designs).map(([name,design])=>panel(name,design,caseId,sources.minSafetyFactor)).join("");
}

function brief(data) {
  return `${title("01 / Stated brief · FEM",safe(data.sources.loadCases.nominal))}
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
        <rect x="112" y="139" width="205" height="32" fill="none" stroke="white" stroke-width="3.5"/>
        <rect x="112" y="139" width="205" height="32" fill="none" stroke="var(--red)" stroke-width="1.5"/>
      </svg>
    </figure>
    <div class="failure-reading pane">
      <span class="mono">Recorded peak · von Mises</span><strong class="red">${fixed(c.peak_vm_mpa,1)} MPa</strong>
      <span class="mono">Allowable stress</span><strong>${limit} MPa</strong>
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
    ${title(`02 / Unseen cases · ${safe(label)}`,titles[id])}
    <div class="case-list mono">${cases.map(([,name],j)=>`<span class="${i===j?"current":""}">${safe(name)}</span>`).join("")}</div>
    <div class="comparison">${comparison(data,id)}</div>
    ${id==="lean4x"?failureDetail(data):""}
    <p class="note">${notes[id]}</p>
  </div>`).join("");
}

function validity({validation:rows}) {
  return `${title("03 / Solver validation","Does FEM agree with beam theory?")}
    <p class="intro">Rectangular cantilever with a tip load. Same solver, three mesh sizes.</p>
    <div class="pane">
      <table class="data-table"><thead><tr><th>Mesh size</th><th>Tip deflection · mm<br>FEM / theory</th><th>Error</th><th>Bending stress · MPa<br>FEM / theory</th><th>Error</th></tr></thead>
      <tbody>${rows.map(r=>`<tr><th scope="row">${r.h_mm} mm</th>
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
    <span class="mono">Margin Physical</span><h1>${safe(goal)}</h1>
    <p>${safe(subtitle)}</p>
    <a class="mono" href="https://${safe(url)}">${safe(url)} ↗</a></div>`;
}

const builders = {hook,brief,loads,validity,board,end};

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
    let cutTime = local;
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
        const amount = clamp((cutTime-zoomAt)/.45);
        detail.style.transform = `scale(${.96+.04*amount})`;
      }
    }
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
