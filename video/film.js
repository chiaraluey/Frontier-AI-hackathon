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
const modelName = s => ({"amazon/ergo-1.0":"Ergo 1.0","openai/gpt-5.2":"GPT-5.2"})[s] || s.split("/").pop();
const condition = s => ({tickets:"Client tickets",self:"Self-review",blind:"Blind edits"})[s] || s;

function hook({viewport}) {
  return `<div class="hero">
    <div id="hero-copy"><div class="badge mono"><i class="green"></i> Benchmarks / Design</div>
    <h1>Why do AI designs<br>fall apart<span class="question-mark">?</span></h1><div class="underline" id="underline"></div>
    <p id="hero-line">A finished design. An unfinished test.</p></div>
    <div class="visual pane paper-grid" id="hero-visual">
      <div class="pane-header"><b>Sales pipeline overview</b><span class="mono green">Sample data</span></div>
      ${camera("hook-camera",iframe("sample","hook-model"))}
      <p class="mono under">GPT-5.2 · Saved first design · ${viewport[0]} px tablet</p>
    </div>
  </div>`;
}

function demo({viewport,rule}) {
  return `<div class="demo">
    <div class="demo-side">
      ${title("01 / Load real data","Same design.<br>Same tablet.")}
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

function rounds({pilot,viewport}) {
  const muse = pilot.muse;
  return `${title("02 / Ticket → revision → retest","A ticket makes it better.","Same long-name export. Same tablet. New HTML from the model.")}
    <div class="rounds-grid">
      <div class="pane"><div class="pane-header"><b>GPT-5.2 · After one client ticket</b><span class="mono" id="repair-state">${viewport[0]} px · Scroll to Amount →</span></div>
      ${camera("repair-camera",iframe("repaired","fixed-model") + '<div class="callout good" id="fixed-box"><b>Amount visible</b></div>')}
      <div class="caption-row">The revision makes the missing columns reachable by scrolling.</div></div>
      <div class="pane round-chart"><div class="pane-header"><b>GPT-5.2</b><span class="mono">Pilot · passing views / ${pilot.gpt[0].views}</span></div>
        <svg id="rounds-chart" viewBox="0 0 485 220" role="img" aria-label="GPT-5.2 pilot survival across rounds"></svg>
        <div class="muse-cut" id="muse-cut"><div><div class="mono">Muse Spark Open · pilot</div>
          <div class="muse-scores">${muse[0].passes} → <span class="green">${count(muse.at(-1).passes,muse.at(-1).views)}</span></div><p class="mono">After two tickets</p></div>
          ${camera("muse-camera",iframe("muse","muse-model"))}</div>
      </div>
    </div>`;
}

function board({leaderboard}) {
  const rows = leaderboard.map(r => {
    const first = r.first_design_survival.mean, final = r.final_survival.mean, held = r.final_heldout_survival.mean;
    return `<tr><td><span class="vendor">${safe(r.model.split("/")[0])}</span><b>${safe(modelName(r.model))}</b></td><td>${safe(condition(r.condition))}</td><td>${r.n_runs}</td>
      <td class="num">${pct(first)}</td><td class="num"><b>${pct(final)}</b><div class="minibar"><i data-width="${final}"></i></div></td><td class="num">${pct(held)}</td></tr>`;
  }).join("");
  return `${title("03 / Benchmark results","What survives?")}
    <div class="pane leaderboard" id="board"><div class="pane-header"><b>Margin v0.1 leaderboard</b><span class="mono green">Pipeline dashboard · completed benchmark runs</span></div>
    <table><thead><tr><th>Model</th><th>Feedback</th><th>Runs</th><th>First design</th><th>Final survival</th><th>Held-out survival</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p class="board-foot">Mean across runs for each model and feedback condition. Separate from the pilot example.</p>`;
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
    return `<section class="pane"><div class="pane-header"><b>${safe(modelName(run.model).toUpperCase())} · Modal</b><span class="mono">One pilot run</span></div>
      <div class="best-rows">${rows.map(([kind,text,value,display],step)=>`<div class="best-row ${kind} ${kind==="pick"?tone:""}" data-step="${step}"><b>${text}</b><div class="bar"><i data-width="${value}"></i></div><span class="value">${display}</span></div>`).join("")}</div></section>`;
  }).join("");
  return `${title("04 / Best-of-N · Held-out survival","Mixed pilot evidence: helped 20b, hurt 120b")}
    <div class="best"><div class="best-grid">${panels}</div>
      <p class="note">The checker picked using feedback views only. These scores are from held-out views.</p></div>`;
}

function validity({validity:v}) {
  const cards = [
    ["Planted defects",count(v.caught,v.planted),`${v.falseAlarms} false alarms across ${v.cleanTests} clean-twin checks.`,"green"],
    ["Reference pages",`${pct(v.robust)} / ${pct(v.fragile)}`,"Robust vs. fragile real-data survival.",""],
    ["Blind hand labels",count(v.agreed,v.labeled),"Checker and reviewer agreed.",""],
    ["Repeat grading",count(v.same,v.regraded),"Identical verdicts on rerun.",""],
  ];
  return `${title("05 / Checker validity","Does the grader work?")}
    <div class="validity-grid">${cards.map(([k,value,note,cls])=>`<section><div class="mono">${k}</div><h3 class="${cls}">${value}</h3><p>${note}</p></section>`).join("")}</div>
    <p class="validity-note">The planted-defect test and blind audit measure different things.</p>`;
}

function end({url}) {
  return `<div class="closing" id="closing">${document.querySelector(".logo").outerHTML.replace("MARGIN","")}
    <h1>Margin<span class="red">.</span></h1><p>See what breaks before your client does.</p>
    <a class="mono" href="https://${safe(url)}">${safe(url)} ↗</a></div>`;
}

const builders = {hook,demo,rounds,board,pick,validity,end};
const tabs = {
  hook:["Benchmark","Why designs break"], demo:["Viewer","The same dashboard"],
  rounds:["Viewer","Feedback rounds"], board:["Results","Leaderboard"],
  pick:["Results","Best-of-N"], validity:["Validity","Grader checks"], end:["Benchmark","Margin"],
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

function drawRounds(gpt, local) {
  const x = i => 78+i*107;
  const y = n => 148 - n/gpt[0].views*108;
  let svg = '<path d="M33 149h420" stroke="#e3e0d6"/>';
  gpt.forEach(({passes},i) => {
    const at = [.7,4.6,6.6,8.6][i];
    const a = ease(local,at,at+.65), bar = 148-y(passes);
    const tint = i===3 ? "#d0402b" : i===0 ? "#b8b4a8" : "#2f6b4f";
    svg += `<rect x="${x(i)-23}" y="${148-bar*a}" height="${bar*a}" width="46" fill="${tint}"/>
      <text x="${x(i)}" y="${142-bar*a}" fill="${tint}" opacity="${a}" font-family="IBM Plex Mono" font-size="20" text-anchor="middle">${passes}</text>
      <text x="${x(i)}" y="176" fill="#6b6e75" font-family="IBM Plex Mono" font-size="13" text-anchor="middle">${i ? `ROUND ${i}` : "INITIAL"}</text>`;
  });
  $("rounds-chart").innerHTML = svg;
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
  place($("muse-camera"),0,-10,$("muse-camera").parentElement.clientWidth/width);
  const fixedScale = $("repair-camera").parentElement.clientWidth/width;
  const fixedY = Math.min(0, 105-measured.fixedTop*fixedScale);
  place($("repair-camera"),0,fixedY,fixedScale);
  const sceneNodes=scenes.map(({id})=>$("scene-"+id));
  const nav=all("[data-nav]");
  const boardBars=all(".minibar i"), bestRows=all(".best-row"), cards=all(".validity-grid section");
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
      fade($("hero-line"),ease(local,3.55,4.22),13);
      $("underline").style.transform=`scaleX(${ease(local,.75,1.67)})`;
    } else if(scene.id==="demo"){
      const sweep=ease(local,7.7,8.85), real=sweep>=.55;
      const zoom=ease(local,11.15,13.95), scale=mix(demoScale,demoScale+.22,zoom);
      place($("demo-camera"),-width*.22*zoom,-313*zoom,scale);
      $("wipe").style.clipPath=`inset(0 ${100*(1-sweep)}% 0 0)`;
      $("data-state").innerHTML=real?label("Real GLEIF names","red"):label("Tidy sample","green");
      $("model-tab").textContent=real?"Long names":"Sample";
      fade($("model-quote"),ease(local,1.4,2.2)*(1-ease(local,7.6,8.05)),12);
      fade($("reason"),ease(local,12,12.7),12);
      $("good-box").style.opacity=ease(local,3.4,4.45)*(1-ease(local,7.15,7.65));
      $("clip-box").style.opacity=ease(local,12.75,13.4);
    } else if(scene.id==="rounds"){
      drawRounds(data.pilot.gpt,local);
      const swipe=ease(local,5.8,7.15);
      measured.fixedWrap.scrollLeft=Math.round(measured.fixedScroll*swipe);
      $("repair-state").textContent=swipe===1?"Reached Amount + Close date":"Scroll to Amount →";
      $("repair-state").classList.toggle("green",swipe===1);
      $("fixed-box").style.opacity=ease(local,7.12,7.8);
      fade($("muse-cut"),ease(local,9.35,10.05),14);
    } else if(scene.id==="board"){
      boardBars.forEach((el,i)=>{el.style.transform=`scaleX(${Number(el.dataset.width)*ease(local,.65+i*.25,1.65+i*.25)})`;});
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
