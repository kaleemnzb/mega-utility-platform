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
  const bytes=fs.readFileSync(path.join(root,url.slice(1)));
  const digest="sha256-"+crypto.createHash("sha256").update(bytes).digest("base64");
  assert.equal(options.integrity,digest,"Approved content integrity must remain enforced");
  assert.equal(options.cache,"no-store");
  if(delays.has(url))await delays.get(url).promise;
  if(failures.delete(url))return {ok:false};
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
 let allDays=0;
 for(const [folder,count] of [["dyeo",70],["telangana-history-geography",45]]){
  h=makeHarness(folder,"https://www.gyangem.com/education/"+folder+"/?day=999&section=invalid");
  await flush();expectSelection(h,1,"master-notes");
  for(let day=1;day<=count;day++){
   const data=JSON.parse(fs.readFileSync(path.join(education,folder,"content","day-"+String(day).padStart(2,"0")+".json")));
   h.day(day).click();await flush();
   expectSelection(h,day,"master-notes",data.title);
   allDays++;
  }
  h.section("mock-test").click();await flush();
  const restored=makeHarness(folder,h.url().href);await flush();
  expectSelection(restored,count,"mock-test");
  assert.equal(restored.requests.length,1);
 }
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
 console.log("Deep link integration passed:",{allDays,backForward:true,refreshShare:true,staleFetch:true,unpublishedDayGuard:true,canonicalLinks:true});
}
test().catch(error=>{console.error(error);process.exitCode=1;});
