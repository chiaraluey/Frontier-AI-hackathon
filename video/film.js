"use strict";

const $ = id => document.getElementById(id);
const all = (sel, el = document) => [...el.querySelectorAll(sel)];
const clamp = x => Math.max(0, Math.min(1, x));
const mix = (a, b, t) => a + (b - a) * t;
const ease = (t, a, b) => {
  const x = clamp((t - a) / (b - a));
  return x * x * (3 - 2 * x);
};
const safe = s => String(s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"})[c]);
const pct = n => Math.round(n * 100) + "%";
const count = (n, total) => `${n}/${total}`;
const label = (text, cls = "") => `<span class="mono pill ${cls}"><i></i>${safe(text)}</span>`;
const title = (eyebrow, headline, subtitle = "") => `<div class="section-title"><p class="mono">${eyebrow}</p><h2>${headline}</h2>${subtitle ? `<p>${subtitle}</p>` : ""}</div>`;
const iframe = (name, id) => `<iframe class="footage" src="/model/${name}.html" ${id ? `id="${id}"` : ""} title="${name} · actual model output"></iframe>`;
const camera = (id, content) => `<div class="footage-window"><div class="camera" id="${id}">${content}</div></div>`;
const fade = (el, amount, y = 14) => {
  el.style.opacity = amount;
  el.style.transform = `translateY(${(1-amount)*y}px)`;
};
const place = (el, x, y, scale) => el.style.transform = `translate3d(${x}px,${y}px,0) scale(${scale})`;

function hook({viewport}) {
  return `<div class="hero">
    <div id="hero-copy"><div class="badge mono"><i class="green"></i> Research question</div>
    <h1>Why do AI designs<br>fall apart<span class="question-mark">?</span></h1><div class="underline" id="underline"></div>
    <p id="hero-line">Do AI-designed interfaces survive real data?</p></div>
    <div class="visual pane paper-grid" id="hero-visual">
      <div class="pane-header"><b>Sales pipeline overview</b><span class="mono green">Sample data</span></div>
      ${camera("hook-camera",iframe("sample","hook-model"))}
      <p class="mono under">GPT-5.2 · Saved first design · ${viewport[0]} px tablet</p>
    </div>
  </div>`;
}

function method({method:m}) {
  const counts = [[m.models,"Pilot models"],[m.conditions,"Stress datasets"],[m.viewports.length,"Viewports"],[m.viewsPerDesign,"Stress views per design"]];
  return `${title("Method / Controlled data swap","Same HTML. Different data.",m.viewports.map(s=>safe(s[0].toUpperCase()+s.slice(1))).join(" · "))}
    <div class="method-flow pane"><b>${m.sampleDeals}-deal sample</b><span aria-hidden="true">→</span><b>Stress datasets, including real GLEIF names</b></div>
    <div class="method-counts">${counts.map(([n,k])=>`<div><strong>${n}</strong><span class="mono">${k}</span></div>`).join("")}</div>
    <div class="method-checks">
      <section class="pane"><h3>Layout</h3><p>Clipping, text overlap, and contrast</p><code>scrollWidth &gt; clientWidth</code></section>
      <section class="pane"><h3>Data truth</h3><p>Displayed rows, amounts, and totals against input</p><span class="mono">Pass = no layout or truth flags</span></section>
    </div>`;
}

function demo({viewport,rule}) {
  return `<div class="demo">
    <div class="demo-side">
      ${title("Finding 01 / Data swap","Same design.<br>Same tablet.")}
      <span id="data-state"></span>
      <blockquote id="model-quote">“Built to survive messy CRM exports.”<small>GPT-5.2’s dashboard subtitle</small></blockquote>
      <div class="reason" id="reason"><div class="mono red">The measured failure</div><h3>Amount<br>disappears.</h3>
        <div class="measure"><div><span class="mono">Visible</span><b id="visible"></b></div><div><span class="mono">Content</span><b class="red" id="content"></b></div></div>
        <code class="formula">scrollWidth &gt; clientWidth</code>
      </div>
    </div>
    <div class="pane paper-grid" id="demo-pane"><div class="pane-header"><b>GPT-5.2 · First design</b><span class="mono">${viewport[0]} px tablet · <span id="model-tab">Sample</span></span></div>
      ${camera("demo-camera",
        iframe("sample","sample-model")
        + `<div class="wipe" id="wipe">${iframe("real","real-model")}</div>`
        + `<div class="callout good" id="good-box"><b>Amount + Close date</b></div><div class="callout" id="clip-box"><b>${safe(rule)}</b></div>`)}
    </div>
  </div>`;
}

function rounds({pilot,viewport,method:m}) {
  const series = Object.entries(pilot);
  const columns = Array.from({length:Math.max(...series.map(([,results])=>results.length))},(_,i)=>i ? `R${i}` : "Start");
  return `${title("Finding 02 / Feedback rounds","Feedback helped, but gains didn’t always hold.","Client ticket → model revision → same test")}
    <div class="rounds-grid">
      <div class="pane"><div class="pane-header"><b>GPT-5.2 · After one client ticket</b><span class="mono" id="repair-state">${viewport[0]} px · Scroll to Amount →</span></div>
      ${camera("repair-camera",iframe("repaired","fixed-model") + '<div class="callout good" id="fixed-box"><b>Amount visible</b></div>')}
      <div class="caption-row">The revision makes the missing columns reachable by scrolling.</div></div>
      <div class="pane round-chart"><div class="pane-header"><b>Pilot survival</b><span class="mono">Passing views / ${m.viewsPerDesign}</span></div>
        <table class="round-table"><thead><tr><th>Model</th>${columns.map(k=>`<th>${k}</th>`).join("")}</tr></thead>
        <tbody>${series.map(([model,results])=>`<tr><th scope="row">${safe(model)}</th>${columns.map((_,i)=>{
          const round=results[i];
          if(!round) return "<td>—</td>";
          const last=results[i-1]?.passes;
          const tone=round.passes>last?"green":round.passes<last?"red":"";
          return `<td class="${tone}"><span>${round.passes}</span><i style="width:${100*round.passes/round.views}%"></i></td>`;
        }).join("")}</tr>`).join("")}</tbody></table>
        <p class="round-note">Same stress views each round. One trajectory per model in this pilot.</p>
      </div>
    </div>`;
}

function stress({stress:runs}) {
  const max = Math.max(...runs.flatMap(r=>r.levels));
  const pos = n => 285+850*n/max;
  const ticks = runs[0].levels.filter((n,i)=>i===0 || n%100===0);
  const rows = runs.map(({name,levels,breaks},i)=>{
    const y = 70+66*i;
    const first = levels[breaks.indexOf(true)];
    return `<g class="stress-row" role="img" aria-label="${safe(name)}: ${first === undefined ? `no break through ${levels.at(-1)} characters` : `first break at ${first} characters`}">
      <text x="20" y="${y+9}">${safe(name)}</text>
      <path d="M285 ${y}H1135" stroke="var(--rule)"/>
      ${levels.map((n,j)=>`<circle cx="${pos(n)}" cy="${y}" r="8" fill="var(--${breaks[j]?"red":"green"})"/>`).join("")}
      <text x="1170" y="${y+9}" class="${first === undefined ? "green" : "red"}">${first === undefined ? `No break through ${levels.at(-1)}` : `First break at ${first}`}</text>
    </g>`;
  }).join("");
  return `${title("Finding 03 / Phone stress sweep","When do longer names break the layout?")}
    <div class="pane stress-pane"><div class="pane-header"><b>Company-name length · characters</b><span class="mono"><i class="dot green"></i> No new break &nbsp; <i class="dot red"></i> Break observed</span></div>
      <svg viewBox="0 0 1480 349" role="group" aria-label="Recorded phone name-length stress sweep">
        ${ticks.map(n=>`<text class="stress-tick" x="${pos(n)}" y="32" text-anchor="middle">${n}</text><path d="M${pos(n)} 43V284" stroke="var(--rule)"/>`).join("")}
        ${rows}
      </svg>
      <p class="stress-note">A break is a layout flag absent at the shortest length, or any data-truth flag.</p>
    </div>`;
}

function pick({best}) {
  const panels = best.map(run => {
    const outcome = Math.sign(run.checker_pick_heldout - run.single_try_heldout);
    const tone = outcome > 0 ? "green" : outcome < 0 ? "red" : "";
    const rows = [
      ["one","First try",run.single_try_heldout,pct(run.single_try_heldout)],
      ["mean",`Mean of ${run.n}`,run.mean_heldout,`${(100 * run.mean_heldout).toFixed(run.meanDecimals)}%`],
      ["pick","Checker’s pick",run.checker_pick_heldout,pct(run.checker_pick_heldout)],
    ];
    return `<section class="pane"><div class="pane-header"><b>${safe(run.model.split("/").pop().toUpperCase())} · Modal</b><span class="mono">One pilot run</span></div>
      <div class="best-rows">${rows.map(([kind,text,value,display],step)=>`<div class="best-row ${kind} ${kind==="pick"?tone:""}" data-step="${step}"><b>${text}</b><div class="bar"><i data-width="${value}"></i></div><span class="value">${display}</span></div>`).join("")}</div></section>`;
  }).join("");
  return `${title("Finding 04 / Best-of-N · Held-out survival","Mixed pilot evidence: helped 20b, hurt 120b")}
    <div class="best"><div class="best-grid">${panels}</div>
      <p class="note">The checker picked using feedback views only. These scores are from held-out views.</p></div>`;
}

function validity({validity:v}) {
  const cards = [
    ["Planted defects",count(v.caught,v.planted),"Planted defects caught.","green"],
    ["Clean twins",count(v.falseAlarms,v.cleanTests),"Clean-twin checks falsely flagged.","green"],
    ["Blind hand labels",count(v.agreed,v.labeled),"Checker and reviewer agreed.",""],
    ["Repeat grading",count(v.same,v.regraded),"Identical verdicts on rerun.",""],
  ];
  return `${title("Validity / Grader checks","Does the grader work?")}
    <div class="validity-grid">${cards.map(([k,value,note,cls])=>`<section><div class="mono">${k}</div><h3 class="${cls}">${value}</h3><p>${note}</p></section>`).join("")}</div>
    <p class="validity-note">The blind audit is a spot check by one reviewer, not an accuracy estimate.</p>`;
}

function end({url,method:m}) {
  return `<div class="closing" id="closing">${document.querySelector(".logo").outerHTML.replace("MARGIN","")}
    <span class="mono">Limitations / Next steps</span>
    <h1>One task. Small pilot<span class="red">.</span></h1>
    <p>One fictional studio · ${m.models} models · ${m.designs} design versions · ${m.viewsPerDesign} stress views each</p>
    <p class="next-steps">Next: test more interfaces and add independent reviewers.</p>
    <a class="mono" href="https://${safe(url)}">${safe(url)} ↗</a></div>`;
}

const builders = {hook,method,demo,rounds,stress,pick,validity,end};
const tabs = {
  hook:["Benchmark","Research question"], method:["Benchmark","Method"], demo:["Viewer","The same dashboard"],
  rounds:["Viewer","Feedback rounds"], stress:["Results","Name-length sweep"],
  pick:["Results","Best-of-N"], validity:["Validity","Grader checks"], end:["Benchmark","Limitations"],
};

function frameReady(frame) {
  const loaded = () => frame.contentDocument?.readyState === "complete"
    && frame.contentWindow.location.pathname === frame.getAttribute("src");
  return loaded() ? Promise.resolve() : new Promise(resolve => frame.addEventListener("load", resolve, {once:true}));
}

function bounds(el) {
  const {left,top,right,bottom} = el.getBoundingClientRect();
  return {left,top,right,bottom};
}

function box(el, {left,top,right,bottom}) {
  Object.assign(el.style,{left:`${left}px`,top:`${top}px`,width:`${right-left}px`,height:`${bottom-top}px`});
}

function measureFrames() {
  const sample = $("sample-model").contentDocument, real = $("real-model").contentDocument;
  const fixed = $("fixed-model").contentDocument;
  const amount = d => all("thead th",d).find(el=>el.textContent.trim()==="Amount");
  const close = all("thead th",sample).find(el=>el.textContent.trim()==="Close date");
  const wrap = real.querySelector("#desktopTableWrap");
  const a = bounds(amount(sample)), b = bounds(close), realBox=bounds(wrap);
  const fixedWrap = fixed.querySelector("#desktopTableWrap");
  const fixedScroll = fixedWrap.scrollWidth - fixedWrap.clientWidth;
  fixedWrap.scrollLeft = fixedScroll;
  const fixedHeader = bounds(amount(fixed));
  const fixedValue = bounds(fixed.querySelector(".cell-amount"));
  const fixedDate = bounds(all("thead th",fixed).find(el=>el.textContent.trim()==="Close date"));
  fixedWrap.scrollLeft = 0;
  if (wrap.scrollWidth <= wrap.clientWidth || bounds(amount(real)).left < realBox.right) {
    throw Error("The recorded tablet failure did not reproduce");
  }
  box($("good-box"),{left:a.left,top:a.top,right:b.right,bottom:a.bottom+74});
  box($("clip-box"),{left:realBox.right-35,top:realBox.top,right:realBox.right,bottom:realBox.top+326});
  box($("fixed-box"),{left:fixedHeader.left,top:fixedHeader.top,right:Math.min(fixedDate.right,bounds(fixedWrap).right),bottom:fixedValue.bottom});
  $("visible").textContent=`${wrap.clientWidth.toLocaleString("en-US")} px`;
  $("content").textContent=`${wrap.scrollWidth.toLocaleString("en-US")} px`;
  return {fixedTop:fixedHeader.top,fixedWrap,fixedScroll};
}

async function init() {
  const [config,evidence] = await Promise.all(["data.json","evidence.json"].map(async path=>{
    const res=await fetch(path);
    if (!res.ok) throw Error(`Could not load ${path}`);
    return res.json();
  }));
  const data = {...config,...evidence};
  let total = 0;
  const scenes = data.scenes.map(s=>{
    const scene={...s,start:total};
    total += s.seconds;
    return scene;
  });
  $("scenes").innerHTML=scenes.map(({id})=>`<section class="scene" id="scene-${id}">${builders[id](data)}</section>`).join("");
  $("captions").innerHTML="<span></span>";
  const subs=$("captions").firstChild;
  const size=()=> $("film").style.setProperty("--scale",Math.min(innerWidth/1920,innerHeight/1080));
  addEventListener("resize",size);
  size();
  await Promise.all([document.fonts.ready,...all("iframe").map(frameReady)]);
  const measured = measureFrames(), [width] = data.viewport;
  const demoScale = $("demo-camera").parentElement.clientWidth/width;
  place($("hook-camera"),0,0,$("hook-camera").parentElement.clientWidth/width);
  const fixedScale = $("repair-camera").parentElement.clientWidth/width;
  const fixedY = Math.min(0, 105-measured.fixedTop*fixedScale);
  place($("repair-camera"),0,fixedY,fixedScale);
  const sceneNodes=scenes.map(({id})=>$("scene-"+id));
  const nav=all("[data-nav]");
  const methodChecks=all(".method-checks section"), roundCells=all(".round-table td");
  const stressRows=all(".stress-row"), bestRows=all(".best-row"), cards=all(".validity-grid section");
  const time=n=>[Math.floor(n/60),Math.floor(n%60)].map(x=>String(x).padStart(2,"0")).join(":");
  let active=-1;
  window.seek = seconds => {
    const t=Math.max(0,Math.min(total-.001,seconds));
    const index=scenes.findIndex(s=>t<s.start+s.seconds);
    const scene=scenes[index], local=t-scene.start;
    if(index!==active){
      if(active!==-1) sceneNodes[active].style.visibility="hidden";
      sceneNodes[index].style.visibility="visible";
      const [tab,chapter]=tabs[scene.id];
      $("chapter").textContent=chapter;
      nav.forEach(el=>el.classList.toggle("active",el.dataset.nav===tab));
      active=index;
    }
    sceneNodes[index].style.opacity=mix(.6,1,ease(local,0,.3));
    const caption=scene.cues.find(([a,b])=>local>=a&&local<b)?.[2]||"";
    if(subs.textContent!==caption) subs.textContent=caption;
    $("progress").style.transform=`scaleX(${t/total})`;
    $("clock").textContent=`${time(t)} / ${time(total)}`;
    if(scene.id==="hook"){
      fade($("hero-copy"),ease(local,.15,.85),24);
      fade($("hero-visual"),ease(local,.45,1.18),25);
      fade($("hero-line"),ease(local,1.35,2.05),13);
      $("underline").style.transform=`scaleX(${ease(local,.75,1.67)})`;
    } else if(scene.id==="method"){
      methodChecks.forEach((el,i)=>fade(el,ease(local,3.2+i*1.25,3.85+i*1.25)));
    } else if(scene.id==="demo"){
      const sweep=ease(local,4.6,5.65), real=sweep>=.55;
      const zoom=ease(local,6.6,8.8), scale=mix(demoScale,demoScale+.22,zoom);
      place($("demo-camera"),-width*.22*zoom,-313*zoom,scale);
      $("wipe").style.clipPath=`inset(0 ${100*(1-sweep)}% 0 0)`;
      $("data-state").innerHTML=real?label("Real GLEIF names","red"):label("Tidy sample","green");
      $("model-tab").textContent=real?"Long names":"Sample";
      fade($("model-quote"),ease(local,.55,1.25)*(1-ease(local,4.35,4.8)),12);
      fade($("reason"),ease(local,7.4,8.15),12);
      $("good-box").style.opacity=ease(local,2.05,2.7)*(1-ease(local,4.15,4.65));
      $("clip-box").style.opacity=ease(local,7.9,8.55);
    } else if(scene.id==="rounds"){
      roundCells.forEach(el=>{el.style.opacity=ease(local,.45+el.cellIndex*1.35,1.1+el.cellIndex*1.35);});
      const swipe=ease(local,2.7,4.7);
      measured.fixedWrap.scrollLeft=Math.round(measured.fixedScroll*swipe);
      $("repair-state").textContent=swipe===1?"Reached Amount + Close date":"Scroll to Amount →";
      $("repair-state").classList.toggle("green",swipe===1);
      $("fixed-box").style.opacity=ease(local,4.65,5.4);
    } else if(scene.id==="stress"){
      stressRows.forEach((el,i)=>{el.style.opacity=ease(local,.45+i*.48,1.05+i*.48);});
    } else if(scene.id==="pick"){
      bestRows.forEach(el=>{
        const i=Number(el.dataset.step);
        fade(el,ease(local,.55+i*.65,1.15+i*.65));
        const bar=el.querySelector("i");
        bar.style.transform=`scaleX(${Number(bar.dataset.width)*ease(local,.65+i*.65,1.65+i*.65)})`;
      });
    } else if(scene.id==="validity"){
      cards.forEach((el,i)=>fade(el,ease(local,.4+i*.3,1.1+i*.35),12));
    } else if(scene.id==="end"){
      fade($("closing"),ease(local,.1,.75),14);
    }
  };
  const params=new URLSearchParams(location.search);
  window.seek(Number(params.get("t"))||0);
  if(!params.has("t")){
    const start=performance.now();
    const play=now=>{
      window.seek(((now-start)/1000)%total);
      requestAnimationFrame(play);
    };
    requestAnimationFrame(play);
  }
  window.filmReady=true;
}

init().catch(error=>{console.error(error); $("captions").textContent=error.message; window.filmError=error.message;});
