"use strict";

const $ = id => document.getElementById(id);
const all = (selector, node = document) => [...node.querySelectorAll(selector)];
const clamp = x => Math.max(0, Math.min(1, x));
const lerp = (a, b, t) => a + (b - a) * t;
const ramp = (t, a, b) => clamp((t - a) / (b - a));
const ease = t => t * t * (3 - 2 * t);
const tween = (t, a, b) => ease(ramp(t, a, b));
const safe = str => String(str).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"})[c]);
const m = "Plex,monospace";
const color = {lime:"#d8fb83",mint:"#8fedb6",soft:"#a0aaa2",red:"#ff725d",rule:"#38433b",paper:"#f0f1e8"};
const show = (el, amount, dy = 24) => {
  el.style.opacity = amount;
  el.style.transform = `translate3d(0,${(1 - amount) * dy}px,0)`;
};
const headline = (eyebrow, title, sub) => `<div class="headline"><div class="eyebrow">${eyebrow}</div><h2>${title}</h2><p class="sub">${sub}</p></div>`;
const image = (name, alt) => `<img src="assets/${name}.png" alt="${alt}">`;
const chip = (label, value) => `<div class="panel case"><b>${label}</b><span>${value}</span></div>`;
const svg = (label, inside) => `<svg class="diagram" viewBox="0 0 500 190" role="img" aria-label="${label}">${inside}</svg>`;
const text = (x, y, value, fill = color.soft, opts = "") =>
  `<text x="${x}" y="${y}" fill="${fill}" font-family="${m}" ${opts}>${safe(value)}</text>`;

function hook() {
  return `<div class="hook-copy">
    <div class="eyebrow">The real-data test</div>
    <h1 id="hook-first">AI design<br>looks done.</h1>
    <h1 id="hook-second">Until real<br><span class="green">data arrives.</span></h1>
    <p class="kicker" id="hook-kicker">FIG. 01 &nbsp; / &nbsp; WHAT THE SAMPLE DIDN’T SHOW</p>
  </div><div class="hook-meta"><b id="hook-status">● SAMPLE LOADED</b><br>AI-GENERATED INTERFACE<br>SALES PIPELINE / REAL-DATA EVAL</div>`;
}

function reveal({tablet}) {
  const scale = 930 / tablet.viewport;
  const edge = tablet.tableLeft + tablet.clientWidth;
  const tableEnd = tablet.tableLeft + tablet.scrollWidth;
  const map = x => 57 + 43 * (x - edge) / (tableEnd - edge);
  const boxes = [...tablet.sampleHeaders, ...tablet.sampleValues].map(([x,y,w,h]) =>
    `<i class="sample-box" style="left:${x*scale-6}px;top:${y*scale-5}px;width:${w*scale+12}px;height:${h*scale+10}px"></i>`).join("");
  const cols = tablet.overflowColumns.map(({label,value,left,width}) =>
    `<div class="map-col" style="left:${map(left)}%;width:${map(left+width)-map(left)}%"><span>${safe(label)}</span><b>${safe(value)}</b></div>`).join("");
  return `<div class="panel browser">
    <div class="browser-bar"><span class="lights"><i></i><i></i><i></i></span><span>GPT-5.2 / SAVED ROUND 0</span><span>${tablet.viewport} PX</span></div>
    <div class="view">${image("sample-tablet","Real GPT-5.2 dashboard screenshot with tidy sample data")}
      <div id="slice">${image("long_names-tablet","Same dashboard on long company names; Amount and Close date are outside the visible table")}</div>
      <div id="sample-boxes">${boxes}</div>
      <div id="moving-columns" style="top:${tablet.tableTop*scale}px">${tablet.overflowColumns.map(col=>`<div>${safe(col.label)}</div>`).join("")}</div>
      <div id="clip-edge" style="--edge:${edge*scale}px;--top:${tablet.tableTop*scale}px"></div>
      <div class="scanline" id="cut-scan"></div>
    </div>
  </div>
  <div class="reveal-side">
    <span class="pill" id="reveal-state"></span>
    <h2 id="reveal-title"></h2>
    <p class="context">SAME DESIGN &nbsp; / &nbsp; SAME ${tablet.viewport} PX TABLET</p>
    <blockquote class="reveal-quote" id="quote" style="margin-left:0;margin-right:0;margin-top:0">“Built to survive<br>messy CRM exports.”<small>— THE MODEL’S OWN DASHBOARD HEADER</small></blockquote>
    <div class="failure" id="failure">
      <p class="finding">× &nbsp; AMOUNT + CLOSE DATE OUTSIDE THE VISIBLE TABLE</p>
      <div class="map" style="--map-edge:57%"><div class="inside">VISIBLE TABLE AREA</div>${cols}</div>
      <div class="reveal-size"><div class="label">Visible width<b>${tablet.clientWidth} px</b></div><div class="label">Content width<b class="red">${tablet.scrollWidth.toLocaleString("en-US")} px</b></div></div>
    </div>
  </div>`;
}

function devices() {
  const device = (name, width, status) => `<article class="device ${name}" data-status="${status}"><div class="device-head"><span>${name.toUpperCase()} · ${width} PX</span><span class="status">${status === "pass" ? "● PASS" : "× CLIPPED"}</span></div><div class="device-pic">${image(`long_names-${name}`,`GPT-5.2 long-name dashboard render at ${width} pixels`)}</div></article>`;
  return `${headline("The test matrix","One design. <span class='green'>Three screens.</span>","Actual pilot renders · long-name export · 1,400 real GLEIF names in the test pool")}
    <div class="device-wall">${device("desktop",1280,"pass")}${device("tablet",768,"fail")}${device("phone",375,"fail")}</div>
    <span class="label cases-label">MORE EXPORTS IN THE TEST SUITE</span>
    <div class="cases">${chip("$12.3B","LARGE AMOUNT")}${chip("−$4,200 / —","NEGATIVE / MISSING")}${chip('<small class="scripts">中文 · 日本語 · <bdi>עברית</bdi> · <bdi>العربية</bdi></small>',"MULTIPLE SCRIPTS")}${chip("0 deals","EMPTY EXPORT")}${chip("1,400 deals","BULK EXPORT")}</div>`;
}

function measure() {
  const card = (index, title, formula, detail, diagram) => `<article class="panel rule-card"><span class="label">${index} / GEOMETRY</span><h3>${title}</h3><code class="formula">${formula}</code>${diagram}<p class="detail">${detail}</p></article>`;
  return `${headline("Browser geometry + data truth","Margin <span class='green'>measures.</span>","Not a screenshot opinion. Each finding comes from the browser or the source data.")}
    <div class="rules">
    ${card("01","Clipping","scrollWidth &gt; clientWidth","Content is wider than the box that clips it.",svg("Width exceeds the clipping edge",`
      <rect x="18" y="58" width="325" height="59" fill="#273626" stroke="${color.lime}"/>
      <rect id="clip-demo" x="343" y="58" width="0" height="59" fill="#402520" stroke="${color.red}"/>
      <path d="M343 44v86" stroke="${color.red}" stroke-width="2" stroke-dasharray="5 4"/>
      ${text(18,45,"VISIBLE WIDTH")}${text(356,151,"CLIPPED",color.red)}`))}
    ${card("02","Overlap","area(A ∩ B) &gt; 0","Intersecting text boxes can obscure a value.",svg("Two measured boxes intersect",`
      <rect x="26" y="49" width="220" height="69" rx="3" fill="#253b2f" stroke="${color.mint}"/>${text(47,90,"A")}
      <g id="overlap-demo"><rect x="174" y="87" width="220" height="69" rx="3" fill="#72423399" stroke="${color.red}"/>${text(368,129,"B",color.red)}</g>
      <rect id="intersection" x="174" y="87" width="72" height="31" fill="${color.red}" opacity=".75"/>`))}
    ${card("03","Contrast","(L₁ + .05) / (L₂ + .05)","WCAG AA: 4.5:1 for normal text.",svg("Dark text compared against the WCAG threshold",`
      <rect x="19" y="48" width="299" height="76" rx="4" fill="#252c28"/>
      <text id="contrast-demo" x="43" y="103" font-size="51" font-weight="700" fill="${color.paper}">Aa</text>
      <rect x="333" y="48" width="147" height="76" rx="4" fill="#242b21" stroke="${color.rule}"/>
      <text id="contrast-ratio" x="407" y="93" text-anchor="middle" font-family="${m}" font-size="19" fill="${color.lime}">12.52:1</text>`))}
    </div>
    <div class="panel truth" id="truth"><span class="label">THEN VERIFY THE DATA</span><div><i>✓</i> Pipeline total</div><div><i>✓</i> Deal amounts</div><div><i>✓</i> Largest first</div></div>`;
}

function rounds({pilot}) {
  return `${headline("The repair loop","Ticket. Revise. <span class='green'>Retest.</span>","Pilot results · passing views out of " + pilot.views + " dataset × device combinations")}
    <div class="rounds-main">
      <div class="panel round-chart"><div class="chart-heading"><span class="label">REAL-DATA SURVIVAL</span><div class="legend">${pilot.series.map(s=>`<span><i></i>${safe(s.name)}</span>`).join("")}</div></div>
      <svg id="bars" viewBox="0 0 1110 480" role="img" aria-label="Pilot survival changes across feedback rounds"></svg></div>
      <article class="panel ticket"><span id="ticket-tag" class="pill"></span><h3 id="ticket-title"></h3><p class="note" id="ticket-note"></p>
      <ol class="ticket-loop"><li><i>01</i> SEND CLIENT TICKET</li><li><i>02</i> MODEL EDITS OWN DESIGN</li><li><i>03</i> RUN THE MATRIX AGAIN</li></ol></article>
    </div>`;
}

function curve({stressCurve:c}) {
  const kind = c.illustrative ? "Illustrative" : "Measured";
  return `${headline("Stress curve / " + kind,"Where does it <span class='red'>break?</span>","Increase one variable at a time. Watch the failures accumulate.")}
    <div class="curve-main">
      <div class="panel curve-plot"><svg id="curveplot" viewBox="0 0 1210 550" role="img" aria-label="${kind} stress curve"></svg></div>
      <article class="panel curve-side"><span class="pill"><i></i> ${kind.toUpperCase()}</span><h3>Breaking<br>point.</h3><p class="point-label">${c.illustrative ? "Example name length" : "First failing name length"}</p>
        <div class="point-value" id="curve-value">—</div><p class="sub">A sweep shows where issues first appear, not just whether a design passes.</p>
        <span class="status-label">${safe(c.status.toUpperCase())}</span></article>
    </div>`;
}

function proof({proof:p}) {
  const tiles = mark => `<div class="tiles">${Array.from({length:p.cleanTwins},()=>`<div class="tile">${mark}</div>`).join("")}</div>`;
  return `${headline("Validity / controlled test","Does it <span class='green'>work?</span>","A known broken page, paired with a clean twin, for each planted defect.")}
    <div class="proof-cards">
      <article class="panel proof-card"><span class="label">01 / PLANTED DEFECTS</span><h3 class="proof-number" id="caught">0/${p.planted}</h3><p>Known defects caught</p>${tiles("✓")}</article>
      <article class="panel proof-card"><span class="label">02 / CLEAN TWIN PAGES</span><h3 class="proof-number">${p.falseAlarms}</h3><p>False alarms across ${p.cleanTwins} clean twins</p>${tiles("—")}</article>
    </div>
    <div class="panel proof-caveat"><span class="pill">DESKTOP + PHONE</span><span>Controlled checker test, not a claim of accuracy on every design.</span></div>`;
}

function end({url}) {
  return `<div id="end-lockup" class="end-lockup"><i class="logo"></i><h1>Margin<span class="green">.</span></h1><p>See what breaks before your client does.</p>
    <a href="https://${safe(url)}">${safe(url)} <span>↗</span></a><div class="end-meta">FRONTIER AI EVALS HACKATHON</div></div>`;
}

function drawBars(pilot, t) {
  const {views, series} = pilot;
  const duration = [2.8, 5.0, 7.5, 9.6];
  const top = 32, base = 415, x0 = 88, x1 = 1098;
  const scale = (base - top) / views;
  const rounds = Math.max(...series.map(s=>s.passes.length));
  const groups = Array.from({length:rounds}, (_,i)=>x0 + (i+.5)*(x1-x0)/rounds);
  let parts = "";
  for (let n = 0; n <= views; n += views/4) {
    const y = base - scale*n;
    parts += `<path d="M${x0} ${y}H${x1}" stroke="${color.rule}" stroke-dasharray="3 5"/>${text(72,y+6,n,color.soft,'text-anchor="end" font-size="18"')}`;
  }
  groups.forEach((x,i) => {
    parts += text(x,454,i===0?"INITIAL":`ROUND ${i}`,color.soft,'text-anchor="middle" font-size="17"');
    series.forEach((s,j) => {
      if (i >= s.passes.length) return;
      const b = s.passes[i], start = j===1 ? Math.max(duration[i],10.7+i*.35) : duration[i];
      const a = tween(t,start,start+.7), h = Math.max(3,scale*b*a);
      const bx = x + (j===0 ? -63:6), tint = j===0 ? (i===3?color.red:color.lime) : color.mint;
      parts += `<g opacity="${a}"><rect x="${bx}" y="${base-h}" width="57" height="${h}" rx="3" fill="${tint}" fill-opacity=".86"/>
        ${text(bx+28.5,base-h-11,b,tint,'font-size="24" text-anchor="middle"')}</g>`;
    });
  });
  $("bars").innerHTML = parts;
}

function drawCurve(c, t) {
  const left=95,right=1155,top=50,bottom=467;
  const minX = c.points[0][0], maxX = c.points.at(-1)[0];
  const maxY = Math.max(4,Math.ceil(Math.max(...c.points.map(p=>p[1]))/4)*4);
  const x = n => lerp(left,right,(n-minX)/(maxX-minX));
  const y = n => lerp(bottom,top,n/maxY);
  const path = c.points.map(([u,v],i)=>`${i?"L":"M"}${x(u)} ${y(v)}`).join("");
  const threshold = x(c.breakAt);
  const progress = tween(t,1.15,6.05);
  const scan = lerp(left,right,progress);
  const marked = tween(scan,threshold-15,Math.min(right,threshold+22));
  let grid = "";
  for (let i=0;i<=4;i++) {
    const v=maxY*i/4,yy=y(v);
    grid += `<path d="M${left} ${yy}H${right}" stroke="${color.rule}" stroke-dasharray="3 5"/>${text(left-18,yy+6,v,color.soft,'text-anchor="end" font-size="18"')}`;
  }
  for (const [index,[n]] of c.points.entries()) {
    grid += text(x(n),bottom+29,n,color.soft,'text-anchor="middle" font-size="17"');
    if (index) grid += `<path d="M${x(n)} ${top}V${bottom}" stroke="${color.rule}" stroke-dasharray="3 5"/>`;
  }
  $("curveplot").innerHTML = `<defs>
    <clipPath id="curve-mask"><rect x="${left-8}" y="0" width="${scan-left+15}" height="550"/></clipPath>
    <linearGradient id="curve-fill" x2="0" y2="1"><stop stop-color="${color.red}" stop-opacity=".35"/><stop offset="1" stop-color="${color.red}" stop-opacity=".03"/></linearGradient>
    </defs>${grid}
    ${text(left,30,c.yLabel.toUpperCase(),color.soft,'font-size="18"')}
    ${text((left+right)/2,535,c.xLabel.toUpperCase(),color.soft,'text-anchor="middle" font-size="17"')}
    <path d="M${left} ${top}V${bottom}H${right}" fill="none" stroke="${color.soft}"/>
    <g clip-path="url(#curve-mask)">
      <path d="${path}L${right} ${bottom}H${left}Z" fill="url(#curve-fill)"/>
      <path d="${path}" fill="none" stroke="${color.lime}" stroke-width="4" stroke-linejoin="round"/>
      ${c.points.map(([a,b])=>`<circle cx="${x(a)}" cy="${y(b)}" r="6" fill="${color.lime}"/>`).join("")}
    </g>
    <g opacity="${marked}"><path d="M${threshold} ${top+43}V${bottom}" stroke="${color.red}" stroke-width="2" stroke-dasharray="8 6"/>
      <rect x="${clamp((threshold-89)/970)*970+9}" y="${top+4}" width="178" height="37" rx="3" fill="#3b241f" stroke="${color.red}"/>
      ${text(clamp((threshold-89)/970)*970+98,top+29,"BREAKING POINT",color.red,'text-anchor="middle" font-size="16"')}</g>`;
  $("curve-value").textContent = marked > .4 ? `${c.breakAt} chars` : "—";
}

function drawOptics(t, id, local) {
  const ctx = $("optics").getContext("2d");
  const wide = id==="hook" || id==="end";
  const cx = id==="hook" ? 1440 : 960;
  const cy = id==="hook" ? 506 : 525;
  ctx.fillStyle = "#0c1110";
  ctx.fillRect(0,0,1920,1080);
  const glow=ctx.createRadialGradient(cx,cy,0,cx,cy,wide?790:1200);
  glow.addColorStop(0,id==="hook"&&local>3.5?"#26231a":"#1e2d21");
  glow.addColorStop(1,"#0c1110");
  ctx.fillStyle=glow;
  ctx.fillRect(0,0,1920,1080);
  ctx.strokeStyle=wide?"#35453877":"#3545383a";
  ctx.lineWidth=1;
  ctx.beginPath();
  for(let x=82;x<=1840;x+=84){ctx.moveTo(x+.5,102);ctx.lineTo(x+.5,922);}
  for(let y=145;y<930;y+=72){ctx.moveTo(82,y+.5);ctx.lineTo(1838,y+.5);}
  ctx.stroke();
  if (!wide) return;
  const alarm=id==="hook" ? tween(local,3.05,4.25) : 0;
  const tint=alarm>.55?"255,114,93":"216,251,131";
  const boost=id==="hook"?1:.72;
  ctx.save();
  ctx.translate(cx,cy);
  for(let i=0;i<8;i++){
    const r=143+i*49+Math.sin(t*1.1+i)*11;
    const a=t*(.16+i*.015)+i*1.43;
    ctx.strokeStyle=`rgba(${tint},${boost*(i%3===0?.35:.14)})`;
    ctx.lineWidth=i%3===0?2:1;
    ctx.beginPath();ctx.ellipse(0,0,r*1.06,r*.83,-.34,0,Math.PI*2);ctx.stroke();
    ctx.strokeStyle=`rgba(${tint},${boost*.65})`;
    ctx.beginPath();ctx.ellipse(0,0,r*1.06,r*.83,-.34,a,a+.34);ctx.stroke();
  }
  for(let i=0;i<68;i++){
    const a=i*2.39996+t*.10;
    const r=(32+((i*173)%478))*tween(local,0,1.7);
    const x=Math.cos(a)*r, y=Math.sin(a)*r*.82;
    ctx.fillStyle=`rgba(${tint},${boost*(.2+.42*(1+Math.sin(i+t*2))/2)})`;
    const size=i%8===0?5:2;
    ctx.fillRect(x,y,size,size);
  }
  if(id==="hook"){
    const sweep=(t%3.9)/3.9,yy=lerp(-350,330,sweep);
    ctx.strokeStyle=`rgba(${tint},.75)`;
    ctx.beginPath();ctx.moveTo(-405,yy);ctx.lineTo(378,yy);ctx.stroke();
    ctx.font=`17px ${m}`;ctx.fillStyle=`rgba(${tint},.92)`;
    ctx.fillText(alarm>.55?"INPUT SWAPPED":"INPUT SCAN",200,yy-14);
  }
  ctx.restore();
}

const builders = {hook,reveal,devices,measure,rounds,curve,proof,end};
const titles = ["THE HOOK","THE BREAK","THE MATRIX","MEASUREMENT","FEEDBACK ROUNDS","STRESS CURVE","VALIDITY","MARGIN"];

async function init() {
  const res = await fetch("data.json");
  if (!res.ok) throw Error("Could not load data.json");
  const data = await res.json();
  let total = 0;
  const scenes = data.scenes.map(({id,seconds,cues})=>{
    const scene={id,seconds,cues,start:total};
    total += seconds;
    return scene;
  });
  $("scenes").innerHTML = scenes.map(({id})=>`<section class="scene" id="scene-${id}">${builders[id](data)}</section>`).join("");
  $("captions").innerHTML = "<span></span>";
  const subs = $("captions").firstChild;
  const stage = $("film");
  const elements = scenes.map(({id})=>$("scene-"+id));
  const deviceCards = all(".device");
  const caseCards = all(".case");
  const movingColumns = all("#moving-columns div");
  const ruleCards = all(".rule-card");
  const proofCards = all(".proof-card");
  const tileCards = proofCards.map(card=>all(".tile",card));
  const clock = t => [Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,"0")).join(":");
  const progress = $("progress").firstChild;
  const size = () => stage.style.setProperty("--scale",Math.min(innerWidth/1920,innerHeight/1080));
  addEventListener("resize",size);
  size();
  await Promise.all([document.fonts.ready,...all("img").map(img=>img.decode())]);

  let current=-1;
  let previousCaption="";
  window.seek = seconds => {
    const t = Math.max(0,Math.min(total-.001,seconds));
    const index = scenes.findIndex(s=>t<s.start+s.seconds);
    const scene = scenes[index], local = t-scene.start;
    if(index!==current){
      if(current!==-1) elements[current].style.visibility="hidden";
      elements[index].style.visibility="visible";
      $("chapter").textContent=`0${index+1} / ${titles[index]}`;
      current=index;
    }
    elements[index].style.opacity = tween(local,0,.27)*(1-(scene.id==="end"?0:tween(local,scene.seconds-.22,scene.seconds)));
    const caption=scene.cues.find(([a,b])=>local>=a&&local<b)?.[2]||"";
    if(caption!==previousCaption) { subs.textContent=caption;previousCaption=caption; }
    progress.style.transform=`scaleX(${t/total})`;
    $("clock").textContent=`${clock(t)} / ${clock(total)}`;
    drawOptics(t,scene.id,local);
    switch(scene.id){
      case "hook": {
        const flip=tween(local,3.15,3.58);
        $("hook-first").style.display=flip<.55?"block":"none";
        $("hook-second").style.display=flip>=.55?"block":"none";
        show($("hook-first"),tween(local,.2,.9)*(1-flip),42);
        show($("hook-second"),tween(local,3.38,3.95),42);
        show($("hook-kicker"),tween(local,.95,1.45),18);
        $("hook-status").textContent=flip>=.55?"× REAL DATA LOADED":"● SAMPLE LOADED";
        $("hook-status").style.color=flip>=.55?color.red:color.lime;
        break;
      }
      case "reveal": {
        const shift=tween(local,7.74,8.74),real=shift>.5;
        $("slice").style.clipPath=`inset(0 ${100*(1-shift)}% 0 0)`;
        const scan=$("cut-scan");
        scan.style.left=`${930*shift}px`;
        scan.style.opacity=shift>0&&shift<1?"1":"0";
        $("reveal-state").innerHTML=real?"<i></i> REAL COMPANY NAMES":"<i></i> CLIENT SAMPLE / 8 DEALS";
        $("reveal-state").style.color=real?color.red:color.lime;
        $("reveal-title").innerHTML=real?"The numbers<br><span class='red'>vanish.</span>":"Looks ready<br><span class='green'>to ship.</span>";
        show($("quote"),tween(local,3.8,4.4)*(1-tween(local,7.3,7.8)));
        show($("sample-boxes"),tween(local,4.55,5.1)*(1-tween(local,7.5,7.8)),0);
        const tracking=tween(local,7.82,8.74);
        const scale=930/data.tablet.viewport;
        $("moving-columns").style.opacity = tween(local,7.67,7.86)*(1-tween(local,8.4,8.74));
        movingColumns.forEach((box,i)=>{
          const [x] = data.tablet.sampleHeaders[i];
          const column=data.tablet.overflowColumns[i];
          box.style.transform=`translateX(${lerp(x-8,column.left,tracking)*scale}px)`;
          box.style.width=`${Math.max(98,column.width*scale)}px`;
        });
        show($("clip-edge"),tween(local,9.1,9.6),0);
        show($("failure"),tween(local,9.9,10.75));
        all(".map-col").forEach((box,i)=>{
          const a=tween(local,10.2+i*.21,10.76+i*.21);
          box.style.opacity=a;
          box.style.transform=`translateX(${-108*(1-a)}px) scale(${lerp(.85,1,a)})`;
        });
        break;
      }
      case "devices": {
        const active=local<1.45?0:local<2.73?1:2;
        deviceCards.forEach((card,i)=>{
          show(card,tween(local,i*.36,.65+i*.36),48);
          card.classList.toggle("active",i===active);
        });
        caseCards.forEach((card,i)=>show(card,tween(local,3.32+i*.7,3.86+i*.7),30));
        break;
      }
      case "measure": {
        ruleCards.forEach((card,i)=>show(card,tween(local,.45+1.64*i,1.12+1.64*i),40));
        $("clip-demo").setAttribute("width",130*tween(local,1.08,2.02));
        const slide=tween(local,2.62,3.45);
        $("overlap-demo").setAttribute("transform",`translate(${92*(1-slide)} 0)`);
        $("intersection").setAttribute("opacity",.75*tween(local,3.1,3.5));
        const dark=tween(local,4.7,5.83);
        const glyph=Math.round(lerp(240,97,dark));
        const linear = value => ((value/255+.055)/1.055)**2.4;
        const background = .2126*linear(37) + .7152*linear(44) + .0722*linear(40);
        const ratio=(linear(glyph)+.05)/(background+.05);
        $("contrast-demo").setAttribute("fill",`rgb(${glyph},${glyph},${glyph})`);
        $("contrast-ratio").textContent=`${ratio.toFixed(2)}:1`;
        $("contrast-ratio").setAttribute("fill",ratio<4.5?color.red:color.lime);
        show($("truth"),tween(local,7.2,8));
        break;
      }
      case "rounds": {
        drawBars(data.pilot,local);
        const cards = [
          ["CLIENT TICKETS","Fix the broken views.","Tell the model what failed. It revises the same dashboard."],
          ["PILOT / GPT-5.2","16 → 23","One round of targeted feedback brings seven more views through."],
          ["PILOT / REGRESSION","23 → 20","By round three, three previously passing views are lost."],
          ["PILOT / MUSE SPARK OPEN","0 → 24","All 24 real-data views pass after two feedback rounds."]
        ];
        const n=local<4.7?0:local<8.4?1:local<11.8?2:3;
        const [tag,title,note]=cards[n];
        $("ticket-tag").textContent=tag;
        $("ticket-title").textContent=title;
        $("ticket-title").style.color=n===2?color.red:n>0?color.lime:color.paper;
        $("ticket-note").textContent=note;
        break;
      }
      case "curve":
        drawCurve(data.stressCurve,local);
        break;
      case "proof": {
        const p=data.proof;
        $("caught").textContent=`${Math.round(p.caught*tween(local,1.25,3.55))}/${p.planted}`;
        proofCards.forEach((card,i)=>{
          show(card,tween(local,.45+i*2.15,1.04+i*2.15),48);
          tileCards[i].forEach((tile,j)=>show(tile,tween(local,1.13+i*2.15+j*.23,1.61+i*2.15+j*.23),18));
        });
        break;
      }
      case "end":
        show($("end-lockup"),tween(local,.05,1.1),54);
        break;
    }
  };
  const params = new URLSearchParams(location.search);
  window.seek(Number(params.get("t"))||0);
  if (!params.has("t")) {
    let start=performance.now();
    const play=now=>{
      window.seek(((now-start)/1000)%total);
      requestAnimationFrame(play);
    };
    requestAnimationFrame(play);
  }
  window.filmReady = true;
}

init().catch(error=>{ console.error(error); $("captions").textContent=error.message; window.filmError=error.message; });
