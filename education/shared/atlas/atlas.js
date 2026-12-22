/* Data-driven, local-only vector atlas. No map tiles, tracking or external libraries. */
(() => {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const svg = document.getElementById("atlas-map");
  if (!svg) return;
  const $ = id => document.getElementById(id);
  const el = (tag, attrs = {}) => {
    const n = document.createElementNS(NS, tag);
    for (const [key, value] of Object.entries(attrs)) n.setAttribute(key, String(value));
    return n;
  };
  const node = (tag, text, className) => {
    const n = document.createElement(tag);
    if (text) n.textContent = text;
    if (className) n.className = className;
    return n;
  };
  const normalize = s => String(s).toLowerCase().replace(/[^a-z0-9]/g, "");
  const slug = s => String(s).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  const featuresBySource = new Map(), eraCache = new Map();
  let config, current, reference, allLatest, camera, initial, transform, selected = null, seq = 0;
  let pathNodes = [], labelNodes = [], mode = "explore", quiz = null, drag = null;
  const pointers = new Map();
  const geom = $("map-geometries"), outlines = $("map-outlines"), labels = $("map-labels");
  const status = $("map-status"), search = $("district-search"), select = $("district-select");
  function report(message) { status.textContent = message; }
  async function load(url, compressed = false) {
    const response = await fetch(url, {credentials:"same-origin"});
    if (!response.ok) throw new Error("Boundary data could not be loaded.");
    if (!compressed) return response.json();
    const bytes = await response.arrayBuffer();
    // Some static hosts automatically decompress .gz; detect instead of decompressing twice.
    const header = new Uint8Array(bytes, 0, Math.min(bytes.byteLength, 2));
    if (header[0] !== 31 || header[1] !== 139) return JSON.parse(new TextDecoder().decode(bytes));
    if (!globalThis.DecompressionStream) throw new Error("This browser cannot decode the map dataset. Please update your browser; the study table below remains available.");
    return JSON.parse(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).text());
  }
  async function source(url) {
    if (!featuresBySource.has(url)) {
      const promise = load(url, url.endsWith(".gz")).then(data => {
        if (data.type !== "FeatureCollection" || !Array.isArray(data.features)) throw new Error("Invalid map dataset.");
        return data.features;
      }).catch(e => {featuresBySource.delete(url);throw e;});
      featuresBySource.set(url, promise);
    }
    return featuresBySource.get(url);
  }
  async function eraData(era) {
    if (eraCache.has(era.id)) return eraCache.get(era.id);
    const base = await source(era.source);
    const remove = new Set(era.omit || []);
    const replacements = era.replacementSource ? await source(era.replacementSource) : [];
    const replace = new Map(replacements.map(f => [f.properties.name, f]));
    const fs = base.filter(f => !remove.has(f.properties.name)).map(f => replace.get(f.properties.name) || f);
    if (fs.length !== era.count || new Set(fs.map(f => f.properties.name)).size !== era.count) {
      throw new Error("District count validation failed.");
    }
    if (replacements.some(f => !base.some(b => b.properties.name === f.properties.name))) throw new Error("Missing replacement district.");
    const result = {...era,features:fs};
    eraCache.set(era.id,result);
    return result;
  }
  function polygons(f) {
    const g = f.geometry;
    if (g.type === "Polygon") return [g.coordinates];
    if (g.type === "MultiPolygon") return g.coordinates;
    throw new Error("Unsupported feature geometry.");
  }
  function boxFor(fs) {
    const b = [Infinity,Infinity,-Infinity,-Infinity];
    for (const f of fs) for (const poly of polygons(f)) for (const ring of poly) for (const p of ring) {
      b[0]=Math.min(b[0],p[0]); b[1]=Math.min(b[1],p[1]); b[2]=Math.max(b[2],p[0]); b[3]=Math.max(b[3],p[1]);
    }
    return b;
  }
  function project(p) {return [(p[0]-transform.lon)*transform.scale*transform.cos,(transform.lat-p[1])*transform.scale];}
  function setTransform(fs) {
    const b = boxFor(fs);
    transform = {lon:b[0],lat:b[3],cos:Math.cos((b[1]+b[3])/2*Math.PI/180),scale:200};
    const a = project([b[0],b[3]]), z = project([b[2],b[1]]);
    initial = {x:a[0]-30,y:a[1]-30,w:z[0]-a[0]+60,h:z[1]-a[1]+60};
    camera = {...initial};
  }
  function pathFor(f) {
    // Three decimal projected pixels preserve the sub-pixel precision of the input.
    return polygons(f).map(poly => poly.map(ring => ring.map((p,i) => {
      const [x,y] = project(p);
      return (i?"L":"M")+x.toFixed(3)+","+y.toFixed(3);
    }).join("")+"Z").join("")).join("");
  }
  function fill(f) {return config.palette[f.properties.parents?.[0]] || "#ded8c9";}
  function parentNames(f) {return f.properties.parents || [];}
  function adjustLabels() {
    if (!camera || !current) return;
    // Keep geographic anchors unchanged and place names in free space when
    // necessary. Short leaders tie displaced names to the correct polygon.
    const ratio = Math.max(camera.w / Math.max(svg.clientWidth,1),camera.h / Math.max(svg.clientHeight,1));
    const font = ratio*(svg.clientWidth < 350 ? 10 : svg.clientWidth < 520 ? 11 : 12);
    const enabled = mode!=="practice" && $("label-toggle").checked;
    if(!enabled) {
      for(const {t,line} of labelNodes){t.style.display="none";line.style.display="none";}
      return;
    }
    const within = (b, margin=0) => b[0]>=camera.x+margin && b[1]>=camera.y+margin &&
      b[2]<=camera.x+camera.w-margin && b[3]<=camera.y+camera.h-margin;
    const bounds=(x,y,w,h)=>[x-w/2,y-h/2,x+w/2,y+h/2];
    const overlaps=(a,b)=>a[0]<b[2]&&a[2]>b[0]&&a[1]<b[3]&&a[3]>b[1];
    // Prefer positions near the anchor. Angular sampling and multi-line
    // labels make crowded mobile maps substantially easier to read.
    const offsets=[[0,0]];
    for(let radius=.75;radius<=7;radius+=.5)
      for(let i=0;i<16;i++){const a=i*Math.PI/8;offsets.push([Math.cos(a)*radius,Math.sin(a)*radius]);}
    const active=[];
    for(const item of labelNodes) {
      const {f,t,line,x,y}=item;
      t.setAttribute("font-size",font);
      t.setAttribute("stroke-width",font*.30);
      line.style.display="none";
      if(!within([x,y,x,y])){t.style.display="none";continue;}
      const parts=[];
      for(const word of f.properties.name.split(" ")){
        if(parts.length && (parts[parts.length-1]+" "+word).length<=14)
          parts[parts.length-1]+=" "+word;
        else parts.push(word);
      }
      // Only wrap longer names, to keep compact names on a single line.
      const words=f.properties.name.length<=16?[f.properties.name]:parts;
      // Cache glyph measurements and tspans; panning does not rebuild labels
      // or force synchronous text measurement on every pointer movement.
      if(!item.spans){
        item.spans=words.map(word=>{const span=el("tspan",{x,y});span.textContent=word;return span;});
        t.replaceChildren(...item.spans);
        t.style.display="";
        item.widthFactors=item.spans.map((span,i)=>{
          const measured=typeof span.getComputedTextLength==="function"?span.getComputedTextLength():0;
          return measured?measured/font:words[i].length*.62;
        });
      }
      const spans=item.spans;
      const w=(Math.max(...item.widthFactors)+.42)*font,h=font*(spans.length*1.05+.18);
      t.style.display="none";
      const candidates=[];
      for(const [dx,dy] of offsets){
        // Clamp at map edges so western/eastern districts can still place
        // their names without clipping outside the SVG.
        const xx=Math.max(camera.x+w/2+font*.1,Math.min(camera.x+camera.w-w/2-font*.1,x+dx*font));
        const yy=Math.max(camera.y+h/2+font*.1,Math.min(camera.y+camera.h-h/2-font*.1,y+dy*font));
        const b=bounds(xx,yy,w,h);
        if(within(b)&&Math.hypot(xx-x,yy-y)<=7.5*font)candidates.push({xx,yy,b,distance:Math.hypot(xx-x,yy-y)});
      }
      // Selected district always receives first priority; constrained edge and
      // large labels then compete fairly before unconstrained names.
      candidates.sort((a,b)=>a.distance-b.distance);
      active.push({...item,spans,w,h,candidates});
    }
    // Deduplicate clamped positions and rank by available alternatives. Penalise
    // covering another district's anchor so callouts stay geographically clear.
    for(const item of active) {
      const seen=new Set();
      item.candidates=item.candidates.filter(c=>{const key=c.xx.toFixed(2)+","+c.yy.toFixed(2);if(seen.has(key))return false;seen.add(key);return true;});
      for(const c of item.candidates) {
        c.cost=c.distance+font*.9*active.filter(other=>other!==item&&overlaps(c.b,[other.x-font*.1,other.y-font*.1,other.x+font*.1,other.y+font*.1])).length;
      }
      item.candidates.sort((a,b)=>a.cost-b.cost);
    }
    // If the preferred packing cannot fit every onscreen name, try a few
    // deterministic orders before hiding anything. The real geometry test
    // covers all 33 labels on small as well as desktop map viewports.
    const priority=(a,b)=>(b.f===selected?1:0)-(a.f===selected?1:0);
    const orderings=[
      (a,b)=>a.candidates.length-b.candidates.length||b.w*b.h-a.w*a.h,
      (a,b)=>b.w*b.h-a.w*a.h||a.candidates.length-b.candidates.length,
      (a,b)=>a.x-b.x||a.y-b.y,
      (a,b)=>b.x-a.x||a.y-b.y,
      (a,b)=>a.y-b.y||a.x-b.x,
      (a,b)=>b.y-a.y||a.x-b.x
    ];
    let best=[],bestCost=Infinity;
    for(const order of orderings) {
      const occupied=[],placed=[];
      let cost=0;
      for(const item of [...active].sort((a,b)=>priority(a,b)||order(a,b)||a.f.properties.name.localeCompare(b.f.properties.name))){
        let place=item.candidates.find(c=>!occupied.some(o=>overlaps(c.b,o)));
        if(!place&&item.f===selected)place=item.candidates[0];
        if(!place)continue;
        occupied.push(place.b);placed.push({item,place});cost+=place.cost;
      }
      if(placed.length>best.length||(placed.length===best.length&&cost<bestCost)){best=placed;bestCost=cost;}
      if(best.length===active.length)break;
    }
    for(const {item:{t,line,x,y,spans},place} of best){
      t.setAttribute("x",place.xx);t.setAttribute("y",place.yy);
      for(let i=0;i<spans.length;i++){
        spans[i].setAttribute("x",place.xx);
        spans[i].setAttribute("y",place.yy+(i-(spans.length-1)/2)*font*1.05);
      }
      t.style.display="";
      if(place.distance>font*.45){
        // Stop the connector at the closest edge of the label box.
        line.setAttribute("x1",x);line.setAttribute("y1",y);
        line.setAttribute("x2",Math.max(place.b[0],Math.min(place.b[2],x)));
        line.setAttribute("y2",Math.max(place.b[1],Math.min(place.b[3],y)));
        line.style.display="";
      }
    }
  }
  function showCamera() {
    if (!camera) return;
    svg.setAttribute("viewBox", [camera.x,camera.y,camera.w,camera.h].join(" "));
    adjustLabels();
  }
  function fitFeature(f) {
    const b=boxFor([f]),a=project([b[0],b[3]]),z=project([b[2],b[1]]);
    const width=Math.max((z[0]-a[0])*1.45,initial.w/9),
          height=Math.max((z[1]-a[1])*1.45,initial.h/9);
    const factor=Math.min(1,Math.max(width/initial.w,height/initial.h));
    camera={x:(a[0]+z[0])/2-initial.w*factor/2,y:(a[1]+z[1])/2-initial.h*factor/2,w:initial.w*factor,h:initial.h*factor};
    showCamera();
  }
  function updateStyles() {
    const parents = selected ? parentNames(selected) : [];
    for (const {f,p} of pathNodes) {
      const related = mode==="explore" && selected && parentNames(f).some(n=>parents.includes(n));
      p.classList.toggle("selected", f===selected);
      p.classList.toggle("related", !!related && f!==selected && $("related-toggle").checked);
      p.classList.toggle("dim", !!selected && f!==selected && $("related-toggle").checked && !related && mode==="explore");
      p.setAttribute("fill",mode==="practice" ? "#e5dfd1":fill(f));
      p.setAttribute("aria-label",mode==="practice"?"District boundary":f.properties.name);
    }
    adjustLabels();
  }
  function detail(f) {
    const panel=$("district-detail");
    panel.replaceChildren(node("h2","District information"));
    if (!f) {
      panel.append(node("p","Select a district or use the district search to see its historical relationships."));
      return;
    }
    panel.replaceChildren(node("h2",f.properties.name));
    const dl=node("dl");
    function item(k,v) {dl.append(node("dt",k),node("dd",v));}
    item("Displayed arrangement",current.title);
    item("2014 geographic overlap",parentNames(f).join(", ") || "Not available");
    const later=allLatest.features.filter(next=>parentNames(next).some(p=>parentNames(f).includes(p))).map(x=>x.properties.name).sort();
    item("2019 districts overlapping these original districts",later.join(", ") || "None");
    if (f.properties.stage==="2019")item("District stage","New district established in 2019");
    else if (f.properties.stage==="2016")item("District stage","Present in the 31-district arrangement");
    else item("District stage","Name present in the original ten-district arrangement");
    panel.append(dl);
    const note=config.splitNotes?.[f.properties.name];
    if (note) panel.append(node("p",note));
    panel.append(node("p","Relationships are geographic overlaps, not a complete legal mandal genealogy.","intro"));
  }
  function urlState(replace=false) {
    const url=new URL(location.href); url.searchParams.set("year",current.id);
    if (selected && mode==="explore") url.searchParams.set("district",slug(selected.properties.name)); else url.searchParams.delete("district");
    if (url.href!==location.href) history[replace?"replaceState":"pushState"]({}, "", url);
  }
  function selectFeature(f, zoom=false, write=true) {
    if (mode==="practice") {answer(f);return;}
    selected=f;detail(f);search.value="";populateSelect();select.value=f.properties.name;
    if(zoom)fitFeature(f);
    updateStyles();if(write)urlState();
  }
  function populateSelect() {
    const q=normalize(search.value);
    const matches=current.features.filter(f=>{
      const n=f.properties.name;
      return !q || [n,...(config.aliases?.[n]||[])].some(a=>normalize(a).includes(q));
    }).sort((a,b)=>a.properties.name.localeCompare(b.properties.name));
    const placeholder=node("option",q?(matches.length?matches.length+" matching district(s)":"No matching districts"):"Choose a district");
    placeholder.value="";select.replaceChildren(placeholder);
    for(const f of matches){const opt=node("option",f.properties.name);opt.value=f.properties.name;select.append(opt);}
    if(selected && matches.includes(selected))select.value=selected.properties.name;
    return matches;
  }
  function render() {
    geom.replaceChildren();outlines.replaceChildren();labels.replaceChildren();pathNodes=[];labelNodes=[];
    for (const f of current.features) {
      const p=el("path",{d:pathFor(f),fill:fill(f),"fill-rule":"evenodd",class:"district"+(current.id===config.referenceEra?" era-old":""),"data-name":f.properties.name});
      const title=el("title");title.textContent=mode==="practice"?"District boundary":f.properties.name;p.append(title);
      p.setAttribute("aria-label",title.textContent);
      geom.append(p);pathNodes.push({f,p});
      const [x,y]=project(f.properties.label);
      const t=el("text",{x,y,class:"map-label","data-name":f.properties.name});
      const line=el("line",{class:"map-label-leader","data-name":f.properties.name});
      t.textContent=f.properties.name;line.style.display="none";
      labelNodes.push({f,t,line,x,y});
    }
    // Leaders sit underneath all names and never intercept map clicks.
    for(const {line} of labelNodes)labels.append(line);
    for(const {t} of labelNodes)labels.append(t);
    if(current.id!==config.referenceEra && $("outline-toggle").checked && mode==="explore"){
      for(const f of reference.features)outlines.append(el("path",{d:pathFor(f),class:"parent-outline","fill-rule":"evenodd"}));
    }
    updateStyles();
  }
  async function switchEra(id, fromUrl=false) {
    const era=config.eras.find(a=>a.id===id)||config.eras.find(a=>a.id===config.defaultEra);
    const token=++seq;
    $("era-controls").setAttribute("aria-busy","true");
    report("Loading "+era.title+"…");
    try {
      const d=await eraData(era);
      if(token!==seq)return;
      current=d;selected=null;search.value="";quiz=null;
      for(const b of $("era-controls").querySelectorAll("button"))b.setAttribute("aria-pressed",String(b.dataset.era===d.id));
      $("outline-toggle").disabled=d.id===config.referenceEra || mode==="practice";
      $("era-description").textContent=d.description;
      report(d.count+" districts displayed · "+d.id);
      populateSelect();detail(null);render();showCamera();
      if(mode==="practice")nextQuestion();
      else if(fromUrl){
        const name=new URL(location.href).searchParams.get("district");
        const f=d.features.find(x=>slug(x.properties.name)===name);
        if(f)selectFeature(f,false,false);
        urlState(true);
      } else urlState();
    } catch(e) {
      if(token===seq)report(e.message+" Select the year again to retry.");
    } finally {if(token===seq)$("era-controls").setAttribute("aria-busy","false");}
  }
  function nextQuestion() {
    const pool=current.features.filter(f=>f!==quiz?.target);
    quiz={target:pool[Math.floor(Math.random()*pool.length)],answered:false};
    selected=null;$("quiz-question").textContent="Locate "+quiz.target.properties.name+" on the map.";
    $("quiz-feedback").textContent="";$("quiz-feedback").className="quiz-result";
    $("quiz-next").disabled=true;updateStyles();
  }
  function answer(f) {
    if(!quiz || quiz.answered)return;
    quiz.answered=true;selected=quiz.target;
    const correct=f===quiz.target;
    $("quiz-feedback").textContent=correct?"Correct! "+f.properties.name+" is highlighted.":"You selected "+f.properties.name+". The correct district is "+quiz.target.properties.name+", highlighted on the map.";
    $("quiz-feedback").className="quiz-result "+(correct?"feedback-good":"feedback-bad");
    $("quiz-next").disabled=false;updateStyles();
  }
  function setMode(next, write=true) {
    mode=next;selected=null;search.value="";
    for(const b of $("mode-controls").querySelectorAll("button"))b.setAttribute("aria-pressed",String(b.dataset.mode===mode));
    $("quiz-panel").hidden=mode!=="practice";
    $("search-controls").hidden=mode==="practice";
    $("district-detail").hidden=mode==="practice";
    $("color-panel").hidden=mode==="practice";
    for(const id of ["label-toggle","related-toggle"])$(id).disabled=mode==="practice";
    $("outline-toggle").disabled=mode==="practice" || current.id===config.referenceEra;
    render();populateSelect();detail(null);
    if(mode==="practice") nextQuestion();
    if(write)urlState(true);
  }
  function constrainCamera() {
    camera.x=Math.max(initial.x-camera.w*.75, Math.min(initial.x+initial.w-camera.w*.25,camera.x));
    camera.y=Math.max(initial.y-camera.h*.75, Math.min(initial.y+initial.h-camera.h*.25,camera.y));
  }
  function zoom(factor, point) {
    if(!camera)return;
    const w=Math.max(initial.w/12,Math.min(initial.w*1.5,camera.w*factor)),r=w/camera.w;
    const center=point||[camera.x+camera.w/2,camera.y+camera.h/2];
    camera={x:center[0]+(camera.x-center[0])*r,y:center[1]+(camera.y-center[1])*r,w,h:camera.h*r};
    constrainCamera();showCamera();
  }
  function localPoint(x,y) {
    const p=svg.createSVGPoint();p.x=x;p.y=y;
    const v=p.matrixTransform(svg.getScreenCTM().inverse());return [v.x,v.y];
  }
  function pointerDistance() {
    const [a,b]=[...pointers.values()];return b?Math.hypot(a.x-b.x,a.y-b.y):0;
  }
  svg.addEventListener("pointerdown",e=>{
    if(!camera || e.button!==0)return;
    pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
    if(pointers.size===1)drag={x:e.clientX,y:e.clientY,startX:e.clientX,startY:e.clientY,moved:false,target:e.target.closest("path.district")};
    else if(drag){drag.moved=true;drag.distance=pointerDistance();}
    svg.setPointerCapture(e.pointerId);
  });
  svg.addEventListener("pointermove",e=>{
    if(!drag||!pointers.has(e.pointerId))return;
    const oldDistance=pointerDistance();
    pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});
    if(pointers.size>1){
      const [a,b]=[...pointers.values()], dist=pointerDistance();
      if(oldDistance>0 && dist>0)zoom(oldDistance/dist,localPoint((a.x+b.x)/2,(a.y+b.y)/2));
      drag.moved=true;return;
    }
    if(Math.hypot(e.clientX-drag.startX,e.clientY-drag.startY)>6)drag.moved=true;
    if(drag.moved){
      svg.classList.add("dragging");
      const a=localPoint(drag.x,drag.y),b=localPoint(e.clientX,e.clientY);
      camera.x+=a[0]-b[0];camera.y+=a[1]-b[1];constrainCamera();showCamera();
    }
    drag.x=e.clientX;drag.y=e.clientY;
  });
  function finishPointer(e,cancel=false){
    if(!pointers.has(e.pointerId))return;
    pointers.delete(e.pointerId);
    if(pointers.size){const p=[...pointers.values()][0];if(drag){drag.x=p.x;drag.y=p.y;drag.moved=true;}return;}
    if(!cancel && drag && !drag.moved && drag.target){
      const f=current.features.find(f=>f.properties.name===drag.target.dataset.name);
      if(f)selectFeature(f);
    }
    drag=null;svg.classList.remove("dragging");
  }
  svg.addEventListener("pointerup",e=>finishPointer(e));
  svg.addEventListener("pointercancel",e=>finishPointer(e,true));
  svg.addEventListener("wheel",e=>{if(e.ctrlKey||document.activeElement===svg){e.preventDefault();zoom(e.deltaY>0?1.2:.83,localPoint(e.clientX,e.clientY));}},{passive:false});
  svg.addEventListener("keydown",e=>{
    if(!camera)return;
    if(["+","=","-","ArrowUp","ArrowDown","ArrowLeft","ArrowRight"].includes(e.key)){
      e.preventDefault();
      if(e.key==="+"||e.key==="=")zoom(.8);else if(e.key==="-")zoom(1.25);
      else {camera.x+=(e.key==="ArrowRight"?1:e.key==="ArrowLeft"?-1:0)*camera.w*.09;camera.y+=(e.key==="ArrowDown"?1:e.key==="ArrowUp"?-1:0)*camera.h*.09;constrainCamera();showCamera();}
    }
  });
  $("zoom-in").addEventListener("click",()=>zoom(.8));
  $("zoom-out").addEventListener("click",()=>zoom(1.25));
  $("reset-map").addEventListener("click",()=>{
    if(!current)return;camera={...initial};selected=null;search.value="";populateSelect();detail(null);
    if(mode==="practice")nextQuestion();updateStyles();showCamera();urlState();
  });
  $("label-toggle").addEventListener("change",adjustLabels);
  $("outline-toggle").addEventListener("change",()=>{if(current){render();showCamera();}});
  $("related-toggle").addEventListener("change",updateStyles);
  search.addEventListener("input",()=>{if(current)populateSelect();});
  search.addEventListener("keydown",e=>{if(e.key==="Enter"&&current){e.preventDefault();const fs=populateSelect();if(fs.length)selectFeature(fs[0],true);}});
  select.addEventListener("change",()=>{const f=current?.features.find(f=>f.properties.name===select.value);if(f)selectFeature(f,true);});
  $("quiz-next").addEventListener("click",nextQuestion);
  $("mode-controls").addEventListener("click",e=>{const b=e.target.closest("button[data-mode]");if(b&&current)setMode(b.dataset.mode);});
  $("era-controls").addEventListener("click",e=>{const b=e.target.closest("button[data-era]");if(b&&config&&current)switchEra(b.dataset.era);});
  window.addEventListener("popstate",()=>{if(config&&current){if(mode!=="explore")setMode("explore",false);switchEra(new URL(location.href).searchParams.get("year"),true);}});
  window.addEventListener("resize",adjustLabels);
  async function init(){
    try {
      config=await load(svg.dataset.config);
      reference=await eraData(config.eras.find(a=>a.id===config.referenceEra));
      allLatest=await eraData(config.eras.find(a=>a.id===config.defaultEra));
      setTransform([...reference.features,...allLatest.features]);
      for(const [name,color] of Object.entries(config.palette)){
        const item=node("span"),swatch=node("i",null,"swatch");swatch.style.background=color;item.append(swatch,document.createTextNode(name));$("color-key").append(item);
      }
      const url=new URL(location.href);
      await switchEra(url.searchParams.get("year")||config.defaultEra,true);
      if(current)$("atlas-controls").disabled=false;else $("retry-map").hidden=false;
    } catch(e){report(e.message+" The history table and study links below are still available.");$("retry-map").hidden=false;}
  }
  $("retry-map").addEventListener("click",()=>{location.reload();});
  init();
})();
