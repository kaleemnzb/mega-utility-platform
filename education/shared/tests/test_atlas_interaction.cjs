// Dependency-free DOM harness for map rendering and switching, using real compressed geometry.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),vm=require("node:vm");
const dir=path.resolve(__dirname,"../../telangana-history-geography/maps/districts");
class Node {
 constructor(tag){this.tagName=tag;this.children=[];this.attrs={};this.dataset={};this.style={};this.listeners={};this.textContent="";this.value="";this.checked=false;this.clientWidth=390;this.clientHeight=420;this.hidden=false;this.disabled=false;
  this.classes=new Set();this.classList={toggle:(n,v)=>v?this.classes.add(n):this.classes.delete(n),add:n=>this.classes.add(n),remove:n=>this.classes.delete(n)};}
 setAttribute(k,v){this.attrs[k]=String(v);if(k==="class")this.classes=new Set(String(v).split(" "));if(k.startsWith("data-"))this.dataset[k.slice(5)]=String(v);}
 getAttribute(k){return this.attrs[k];}
 append(...nodes){this.children.push(...nodes);}
 replaceChildren(...nodes){this.children=[...nodes];}
 addEventListener(k,fn){(this.listeners[k]??=[]).push(fn);}
 querySelectorAll(tag){return this.children.filter(n=>n.tagName===tag);}
 closest(selector){return (selector.startsWith("button")&&this.tagName==="button")||(selector==="path.district"&&this.tagName==="path")?this:null;}
 async emit(type,event={}){await Promise.all((this.listeners[type]||[]).map(fn=>fn({target:this,preventDefault(){},...event})));}
 setPointerCapture(){}
}
const ids={};const get=id=>ids[id]??=new Node("div");
const map=get("atlas-map");map.dataset.config="config.json";
for(const y of ["2014","2016","2019"]){const b=new Node("button");b.dataset.era=y;get("era-controls").append(b);}
for(const mode of ["explore","practice"]){const b=new Node("button");b.dataset.mode=mode;get("mode-controls").append(b);}
for(const id of ["label-toggle","outline-toggle","related-toggle"])get(id).checked=true;
const location={href:"https://www.gyangem.com/education/telangana-history-geography/maps/districts/?year=2016"};
const document={getElementById:get,createElement:tag=>new Node(tag),createElementNS:(_,tag)=>new Node(tag),createTextNode:t=>t};
const history={replaceState:(_,__,url)=>{location.href=url.href;},pushState:(_,__,url)=>{location.href=url.href;}};
const win=new Node("window");
const context={document,location,history,window:win,URL,TextDecoder,Response,Blob,DecompressionStream,console,fetch:async url=>new Response(fs.readFileSync(path.join(dir,url)))};
vm.createContext(context);vm.runInContext(fs.readFileSync(path.resolve(__dirname,"../atlas/atlas.js"),"utf8"),context);
async function until(fn){for(let i=0;i<300;i++){if(fn())return;await new Promise(r=>setTimeout(r,20));}throw new Error("Timed out: "+get("map-status").textContent);}
async function count(n){await until(()=>get("map-geometries").children.length===n);assert.equal(get("map-geometries").children.length,n);}
(async()=>{
 await count(31);
 assert.ok(!get("map-geometries").children.some(p=>p.dataset.name==="Mulugu"||p.dataset.name==="Narayanpet"));
 for(const [year,n] of [["2014",10],["2019",33],["2016",31],["2019",33]]){
  await get("era-controls").emit("click",{target:get("era-controls").children.find(b=>b.dataset.era===year)});
  await count(n);assert.ok(get("map-status").textContent.includes(n+" districts displayed"));
  assert.equal(get("map-outlines").children.length,year==="2014"?0:10);
 }
 // Real geometry, representative phone/desktop widths and height; ensure
 // Narayanpet can never disappear solely because a neighbouring label wins.
 for(const [width,height] of [[300,370],[320,370],[360,400],[390,420],[480,450],[768,550],[1024,650]]){
  map.clientWidth=width;map.clientHeight=height;await win.emit("resize");
  const shown=get("map-labels").children.filter(l=>l.tagName==="text"&&l.style.display!=="none");
  const names=shown.map(l=>l.dataset.name);
  console.log("Label coverage",width,height,names.length,"/33",get("map-labels").children.filter(l=>l.tagName==="text"&&l.style.display==="none").map(l=>l.dataset.name));
  assert.equal(names.length,33,"Hidden district label at "+width);
  assert.ok(names.includes("Narayanpet"),"Narayanpet missing at "+width);
  assert.ok(names.includes("Mahabubnagar"),"Neighbouring district label missing at "+width);
  assert.equal(new Set(names).size,33);
  const leaders=get("map-labels").children.filter(l=>l.tagName==="line"&&l.style.display!=="none");
  assert.ok(leaders.every(l=>names.includes(l.dataset.name)),"Leader without visible district name");
 }
 map.clientWidth=390;map.clientHeight=420;await win.emit("resize");
 get("label-toggle").checked=false;await get("label-toggle").emit("change");
 assert.ok(get("map-labels").children.every(l=>l.style.display==="none"));
 get("label-toggle").checked=true;await get("label-toggle").emit("change");
 assert.equal(get("map-labels").children.filter(l=>l.tagName==="text"&&l.style.display!=="none").length,33);
 get("district-search").value="mulugu";await get("district-search").emit("input");
 assert.equal(get("district-select").children.length,2);
 get("district-select").value="Mulugu";await get("district-select").emit("change");
 assert.ok(location.href.includes("district=mulugu"));
 assert.equal(get("district-detail").children[0].textContent,"Mulugu");
 assert.ok(get("map-geometries").children.find(a=>a.dataset.name==="Mulugu").classes.has("selected"));
 await get("reset-map").emit("click");assert.ok(!location.href.includes("district="));
 await get("mode-controls").emit("click",{target:get("mode-controls").children[1]});
 const target=get("quiz-question").textContent.replace(/^Locate /,"").replace(/ on the map\.$/,"");
 assert.ok(target);assert.ok(get("map-labels").children.every(l=>l.style.display==="none"));
 const targetPath=get("map-geometries").children.find(a=>a.dataset.name===target);
 assert.ok(targetPath);
 await map.emit("pointerdown",{target:targetPath,pointerId:1,clientX:100,clientY:100,button:0});
 await map.emit("pointerup",{target:targetPath,pointerId:1,clientX:100,clientY:100,button:0});
 assert.ok(get("quiz-feedback").textContent.startsWith("Correct!"));
 await get("quiz-next").emit("click");assert.notEqual(get("quiz-question").textContent,"Locate "+target+" on the map.");
 await get("mode-controls").emit("click",{target:get("mode-controls").children[0]});
 assert.equal(get("quiz-panel").hidden,true);
 // Popstate reloads the requested arrangement and the selected district.
 location.href="https://www.gyangem.com/education/telangana-history-geography/maps/districts/?year=2014&district=nizamabad";
 await win.emit("popstate");
 await count(10);
 assert.equal(get("district-detail").children[0].textContent,"Nizamabad");
 console.log("PASS: real compressed data; switching 10/31/33; reference overlay; search, selection, reset, practice and deep links");
})().catch(e=>{console.error(e);process.exitCode=1;});
