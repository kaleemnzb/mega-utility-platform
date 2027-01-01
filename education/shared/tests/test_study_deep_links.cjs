// Dependency-free integration tests of the actual generated dashboard scripts.
// Run from any directory: node education/shared/tests/test_study_deep_links.cjs
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),vm=require("node:vm"),crypto=require("node:crypto");
const education=path.resolve(__dirname,"../.."),root=path.dirname(education);
class Element {
 constructor(tag){this.tagName=tag.toUpperCase();this.childNodes=[];this.dataset={};this.style={};this.attributes={};this.valueText="";this.className="";this.parentElement=null;this.listeners={};}
 get children(){return this.childNodes.filter(n=>n.tagName!=="#TEXT");}
 get classList(){return {contains:name=>this.className.split(/\s+/).includes(name),add:name=>{if(!this.classList.contains(name))this.className=(this.className+" "+name).trim();},remove:name=>{this.className=this.className.split(/\s+/).filter(x=>x!==name).join(" ");},toggle:(name,on)=>{if(on===undefined)on=!this.classList.contains(name);on?this.classList.add(name):this.classList.remove(name);return on;}};}
 get nextElementSibling(){const items=this.parentElement?.children||[];return items[items.indexOf(this)+1]||null;}
 get previousElementSibling(){const items=this.parentElement?.children||[];return items[items.indexOf(this)-1]||null;}
 remove(){if(this.parentElement){const nodes=this.parentElement.childNodes;nodes.splice(nodes.indexOf(this),1);this.parentElement=null;}}
 appendChild(node){return this.insertBefore(node,null);}
 insertBefore(node,anchor){node.remove();const index=anchor===null?this.childNodes.length:this.childNodes.indexOf(anchor);assert(index>=0);this.childNodes.splice(index,0,node);node.parentElement=this;return node;}
 append(...nodes){for(const n of nodes)this.appendChild(typeof n==="string"?new Text(n):n);}
 replaceChildren(...nodes){for(const n of this.childNodes)n.parentElement=null;this.childNodes=[];this.valueText="";this.append(...nodes);}
 setAttribute(key,value){this.attributes[key]=String(value);}
 getAttribute(key){return this.attributes[key]??null;}
 removeAttribute(key){delete this.attributes[key];}
 set textContent(value){this.replaceChildren();this.valueText=String(value);}
 get textContent(){return this.valueText+this.childNodes.map(n=>n.textContent).join("");}
 querySelectorAll(selector){
  if(selector==="a[data-day]")return descendants(this).filter(n=>n.tagName==="A"&&n.dataset.day);
  return descendants(this).filter(n=>n.tagName===selector.toUpperCase());
 }
 querySelector(selector){return this.querySelectorAll(selector)[0]||null;}
 addEventListener(type,fn){(this.listeners[type]??=[]).push(fn);}
 click(props={}){
  const event={button:0,defaultPrevented:false,preventDefault(){this.defaultPrevented=true;},...props};
  for(const fn of this.listeners.click||[])fn(event);
  return event;
 }
}
class Text extends Element{constructor(t){super("#text");this.valueText=t;}}
function descendants(node){return [node,...node.childNodes.flatMap(descendants)];}
function extractScript(html){
 const marker=html.indexOf(" const {sections,published");
 assert(marker!==-1,"Missing generated dashboard code");
 return html.slice(html.lastIndexOf("<script>",marker)+8,html.indexOf("</script>",marker));
}
function browserAt(address){
 let entries=[{url:address,state:{retained:true}}],index=0;
 const listeners={};
 const browser={
  location:{get href(){return entries[index].url;}},
  history:{
   get state(){return entries[index].state;},get length(){return entries.length;},
   pushState(state,title,url){entries=entries.slice(0,index+1);entries.push({url:String(url),state});index++;},
   replaceState(state,title,url){entries[index]={url:String(url),state};},
   back(){if(index>0){index--;browser.emit("popstate");}},
   forward(){if(index+1<entries.length){index++;browser.emit("popstate");}}
  },
  addEventListener(type,fn){(listeners[type]??=[]).push(fn);},
  emit(type){for(const fn of listeners[type]||[])fn({state:browser.history.state});}
 };
 return browser;
}
function makeHarness(folder,address){
 const html=fs.readFileSync(path.join(education,folder,"index.html"),"utf8");
 const ids=Object.fromEntries(["daysList","sectionList","currentTopic","dayEyebrow","daySummary","readingKicker","readingTitle","readingBody","dayPageLink","year"].map(id=>[id,new Element(id==="dayPageLink"?"a":"div")]));
 for(const match of html.matchAll(/<a class="day-button" data-day="(\d+)" href="([^"]+)"[^>]*>/g)){
  const link=new Element("a");link.dataset.day=match[1];link.href=match[2];ids.daysList.appendChild(link);
 }
 const document={getElementById:id=>ids[id]||null,title:/<title>(.*?)<\/title>/.exec(html)[1],createElement:tag=>new Element(tag),createTextNode:text=>new Text(text),querySelectorAll:()=>[]};
 const browser=browserAt(address),requests=[],delays=new Map(),failures=new Set();
 async function fetchSource(url,options){
  requests.push({url,options});
  const requested=new URL(url,browser.location.href),sourcePath=requested.pathname;
  const bytes=fs.readFileSync(path.join(root,sourcePath.slice(1)));
  const digest="sha256-"+crypto.createHash("sha256").update(bytes).digest("base64");
  assert.equal(options.integrity,digest,"Approved content integrity must remain enforced");
  assert.equal(options.cache,"default");
  assert.equal(requested.searchParams.get("v"),digest,"A changed digest must change the cache URL");
  if(delays.has(sourcePath))await delays.get(sourcePath).promise;
  if(failures.delete(sourcePath))return {ok:false};
  return {ok:true,json:async()=>JSON.parse(bytes.toString("utf8"))};
 }
 const sandbox={window:browser,document,URL,fetch:fetchSource,MutationObserver:class{observe(){}},console};
 vm.createContext(sandbox);vm.runInContext(extractScript(html),sandbox);
 return {
  ids,document,browser,requests,
  day:n=>ids.daysList.children.find(el=>Number(el.dataset.day)===n),
  section:id=>ids.sectionList.children.find(el=>el.dataset.section===id),
  url:()=>new URL(browser.location.href),
  defer(day){
   const url=new URL("content/day-"+String(day).padStart(2,"0")+".json",new URL(browser.location.href)).pathname;
   let release;const promise=new Promise(resolve=>{release=resolve;});
   delays.set(url,{promise});return ()=>{delays.delete(url);release();};
  },
  fail(day){const url="/education/"+folder+"/content/day-"+String(day).padStart(2,"0")+".json";failures.add(url);}
 };
}
const flush=()=>new Promise(resolve=>setImmediate(resolve));
function expectSelection(h,day,section,topic){
 assert.equal(h.url().searchParams.get("day"),String(day));
 assert.equal(h.url().searchParams.get("section"),section);
 assert.equal(h.day(day).getAttribute("aria-current"),"page");
 assert.equal(h.ids.daysList.children.filter(n=>n.getAttribute("aria-current")==="page").length,1);
 assert.equal(h.section(section).getAttribute("aria-pressed"),"true");
 if(topic)assert.equal(h.ids.currentTopic.textContent,topic);
 assert.equal(h.ids.dayPageLink.hidden,false);
 assert.match(h.ids.dayPageLink.href,new RegExp("day-"+String(day).padStart(2,"0")+"/$"));
}
async function test(){
 let h=makeHarness("dyeo","https://gyangem.com/education/dyeo/index.html?utm_source=test");
 await flush();
 assert.equal(h.url().pathname,"/education/dyeo/");
 assert.equal(h.url().searchParams.get("day"),null,"Default dashboard remains the base URL");
 assert.equal(h.url().searchParams.get("utm_source"),"test");
 assert.equal(h.browser.history.length,1);
 assert.equal(h.day(22).href,"/education/dyeo/day-22/");
 assert.equal(h.day(22).click({ctrlKey:true}).defaultPrevented,false);
 assert.equal(h.day(22).click({metaKey:true}).defaultPrevented,false);
 assert.equal(h.day(22).click({button:1}).defaultPrevented,false);
 assert.equal(h.requests.length,1);
 assert.equal(h.day(22).click().defaultPrevented,true);await flush();
 expectSelection(h,22,"master-notes","Swami Vivekananda");
 assert.equal(h.browser.history.length,2);
 assert.equal(h.browser.history.state.retained,true);
 assert.equal(h.url().searchParams.get("utm_source"),"test");
 h.section("mcq-practice").click();await flush();
 expectSelection(h,22,"mcq-practice","Swami Vivekananda");
 assert.equal(h.requests.length,2,"Switching sections must not refetch the day");
 assert.equal(h.browser.history.length,3);
 h.section("mcq-practice").click();
 assert.equal(h.browser.history.length,3,"Same selected section must not add history");
 h.browser.history.back();await flush();expectSelection(h,22,"master-notes","Swami Vivekananda");
 h.browser.history.back();await flush();assert.equal(h.url().searchParams.get("day"),null);
 assert.equal(h.day(1).getAttribute("aria-current"),"page");
 h.browser.history.forward();await flush();expectSelection(h,22,"master-notes","Swami Vivekananda");
 h.browser.history.forward();await flush();expectSelection(h,22,"mcq-practice","Swami Vivekananda");
 const shared=h.url().href;
 h=makeHarness("dyeo",shared);await flush();
 expectSelection(h,22,"mcq-practice","Swami Vivekananda");
 assert.equal(h.browser.history.length,1);assert.equal(h.requests.length,1);
 // A fast click and a stale completion must not change the selected day.
 const release=h.defer(23);
 h.day(23).click();h.day(24).click();await flush();
 expectSelection(h,24,"mcq-practice","Rabindranath Tagore");
 release();await flush();expectSelection(h,24,"mcq-practice","Rabindranath Tagore");
 h.fail(23);h.day(23).click();await flush();
 assert.match(h.ids.readingBody.textContent,/Could not load/);
 assert.equal(h.ids.dayPageLink.hidden,false,"Full-day fallback must remain usable");
 h.day(23).click();await flush();expectSelection(h,23,"mcq-practice","Mahatma Gandhi");
 assert(!h.ids.readingBody.textContent.includes("Could not load"));
 // Validate every published day directly through the real generated dashboard.
 // Compute availability independently from the projected, approved source
 // blocks rather than hard-coding today's empty-day inventory. Adding real
 // PYQs or tests in future must not require changing these expectations.
 const auditContext={};vm.createContext(auditContext);
 for(const file of ["assets/study-assertion-rules.js","templates/study_projection.js"])
  vm.runInContext(fs.readFileSync(path.join(education,"shared",file),"utf8"),auditContext);
 const daysAvailable={};
 let allDays=0,hiddenSlots=0;
 for(const [folder,count] of [["dyeo",70],["telangana-history-geography",45]]){
  h=makeHarness(folder,"https://www.gyangem.com/education/"+folder+"/?day=999&section=invalid");
  await flush();expectSelection(h,1,"master-notes");
  for(let day=1;day<=count;day++){
   const data=JSON.parse(fs.readFileSync(path.join(education,folder,"content","day-"+String(day).padStart(2,"0")+".json")));
   h.day(day).click();await flush();
   expectSelection(h,day,"master-notes",data.title);
   const config=JSON.parse(fs.readFileSync(path.join(education,folder,"config.json")));
   const byId=new Map(data.parts.flatMap(p=>p.subsections.flatMap(sub=>sub.blocks.map(b=>[b.id,b]))));
   const projection=auditContext.projectStudyDay(data);
   const expected=config.navigation.studyTabs.filter(tab=>(projection.tabs[tab.id]||[]).some(id=>{
    const b=byId.get(id);
    return b&&b.studentFacing!==false&&b.type!=="sourceSpacing"&&b.readingRole!=="repeat"&&
     (b.type==="table"?b.rows.some(row=>row.some(cell=>String(cell??"").trim())):
      ["paragraph","heading","listItem"].includes(b.type)?String(b.text??"").trim():true);
   })).map(tab=>tab.id);
   (daysAvailable[folder]??={})[day]=expected;
   const displayed=h.ids.sectionList.children.map(button=>button.dataset.section);
   assert.deepEqual(displayed,expected,folder+" Day "+day+" exactly populated study sections");
   hiddenSlots+=config.navigation.studyTabs.length-displayed.length;
   allDays++;
  }
  const lastSection=daysAvailable[folder][count].find(id=>id==="mock-test")||daysAvailable[folder][count][0];
  h.section(lastSection).click();await flush();
  const restored=makeHarness(folder,h.url().href);await flush();
  expectSelection(restored,count,lastSection);
  assert.equal(restored.requests.length,1);
 }
 // Deep links to hidden sections restore real content without adding history.
 const telDays=daysAvailable["telangana-history-geography"];
 const emptyPYQ=Object.keys(telDays).map(Number).find(day=>!telDays[day].includes("pyqs"));
 if(emptyPYQ){
  h=makeHarness("telangana-history-geography","https://www.gyangem.com/education/telangana-history-geography/?day="+emptyPYQ+"&section=pyqs&utm_source=test");
  await flush();expectSelection(h,emptyPYQ,"master-notes");assert.equal(h.browser.history.length,1);
  assert.equal(h.url().searchParams.get("utm_source"),"test");assert(!h.section("pyqs"));
 }
 for(const [folder,available] of Object.entries(daysAvailable)){
  // Find a real populated and adjacent empty mock test in either direction.
  const from=Object.keys(available).map(Number).find(day=>available[day].includes("mock-test")&&
   [day+1,day-1].some(other=>available[other]&&!available[other].includes("mock-test")));
  if(!from)continue;
  const to=[from+1,from-1].find(other=>available[other]&&!available[other].includes("mock-test"));
  h=makeHarness(folder,"https://www.gyangem.com/education/"+folder+"/?day="+from+"&section=mock-test");
  await flush();expectSelection(h,from,"mock-test");
  const pending=h.defer(to);
  h.day(to).click();
  assert.equal(h.ids.sectionList.children.length,0,"Never show the previous day's buttons during loading");
  pending();await flush();expectSelection(h,to,"master-notes");
  assert(!h.section("mock-test"));assert.equal(h.browser.history.length,2);
  h.browser.history.back();await flush();expectSelection(h,from,"mock-test");
  h.browser.history.forward();await flush();expectSelection(h,to,"master-notes");
  h.day(from).click();await flush();assert(h.section("mock-test"),"Populated mock test must reappear");
  h.section("mock-test").click();expectSelection(h,from,"mock-test");
 }

 // Future-programme availability uses the same projection, not today's day
 // numbers. Preserve real text/tables, ignore only invisible/blank blocks.
 const projectionCode=fs.readFileSync(path.join(education,"shared/templates/study_projection.js"),"utf8");
 const futureContext={};vm.createContext(futureContext);vm.runInContext(projectionCode,futureContext);
 const futureData={parts:[{id:"p",title:"Future",subsections:[{id:"s",blocks:[
  {id:"hidden",type:"paragraph",text:"Excluded interface text",studentFacing:false},
  {id:"spacer",type:"sourceSpacing"},
  {id:"repeat",type:"heading",readingRole:"repeat",text:"Repeated heading"},
  {id:"blank",type:"paragraph",text:"   "},
  {id:"emptytable",type:"table",rows:[[""," "]]},
  {id:"pyq",type:"paragraph",text:"Verified future PYQ"},
  {id:"mock",type:"table",rows:[["Test","Answer"],["1","A"]]},
  {id:"custom",type:"listItem",text:"Future Hindi Sahitya learning material",list:{format:"bullet"}}
 ]}]}],tabs:{
  "master-notes":{blockRefs:["hidden","spacer","repeat","blank","emptytable"]},
  "pyqs":{blockRefs:["pyq"]},"mock-test":{blockRefs:["mock"]},
  "custom":{blockRefs:["custom"]},"empty":{blockRefs:[]}
 }};
 const futureTabs=Object.keys(futureData.tabs).map(id=>({id}));
 const original=JSON.stringify(futureData);
 const futureProjection=futureContext.projectStudyDay(futureData);
 assert.deepEqual(Array.from(futureContext.availableStudySections(futureData,futureProjection,futureTabs)),["pyqs","mock-test","custom"]);
 assert.equal(JSON.stringify(futureData),original,"Availability must never change source data");
 // First populated custom section is preferred if Master Notes is absent.
 const resolveCode=fs.readFileSync(path.join(education,"shared/templates/study_deep_links.js"),"utf8").split("function resolveVisibleSection(")[1].split("function navigateStudy(")[0];
 const resolveContext={visibleSections:["custom","pyqs"]};vm.createContext(resolveContext);vm.runInContext("function resolveVisibleSection("+resolveCode,resolveContext);
 assert.equal(resolveContext.resolveVisibleSection("empty"),"custom");
 assert.equal(resolveContext.resolveVisibleSection("pyqs"),"pyqs");
 // Sparse publication and custom sections for future subjects.
 const helpers=fs.readFileSync(path.join(education,"shared/templates/study_deep_links.js"),"utf8").split("const studyNavigation=")[0];
 const ctx={URL};vm.createContext(ctx);vm.runInContext(helpers,ctx);
 const sparse=browserAt("https://gyangem.com/education/art/index.html?day=3&section=unknown");
 const route=ctx.createStudyNavigation(sparse,{2:{},4:{}},[{id:"study"},{id:"recall"}],2,"/education/art/");
 assert.equal(route.read().day,2);assert.equal(route.read().section,"study");
 assert.equal(route.write(3,"study","push"),false);
 assert.equal(route.write(4,"recall","replace"),true);
 assert.equal(new URL(sparse.location.href).pathname,"/education/art/");
 assert.equal(route.read().day,4);assert.equal(route.read().section,"recall");
 console.log("Deep link integration passed:",{allDays,hiddenSlots,backForward:true,refreshShare:true,staleFetch:true,unpublishedDayGuard:true,canonicalLinks:true,futureSectionAvailability:true});
}
test().catch(error=>{console.error(error);process.exitCode=1;});
