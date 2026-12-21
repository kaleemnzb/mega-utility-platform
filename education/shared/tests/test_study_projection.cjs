// Run with Node (no packages): node education/shared/tests/test_study_projection.cjs
// Exercise the actual shared JS and all published lessons, not synthetic copies.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),vm=require("node:vm"),crypto=require("node:crypto");
const education=path.resolve(__dirname,"../.."), templates=path.join(education,"shared/templates");
class Node {
 constructor(tag){this.tagName=tag.toUpperCase();this.childNodes=[];this.dataset={};this.style={};this.attributes={};this.valueText="";}
 appendChild(node){this.childNodes.push(node);return node;}
 append(...nodes){for(const n of nodes)this.appendChild(typeof n==="string"?new Text(n):n);}
 setAttribute(name,value){this.attributes[name]=String(value);}
 set textContent(value){this.childNodes=[];this.valueText=String(value);}
 get textContent(){return this.valueText+this.childNodes.map(n=>n.textContent).join("");}
}
class Text extends Node {constructor(value){super("#text");this.textContent=value;}}
const document={createElement:tag=>new Node(tag),createTextNode:value=>new Text(value)};
function addText(parent,tag,text){const node=document.createElement(tag);node.textContent=text;return parent.appendChild(node);}
function addEmphasizedText(parent,tag,text){return addText(parent,tag,text);}
const sandbox={document,addText,addEmphasizedText};
vm.createContext(sandbox);
for(const name of ["study_projection.js","study_rendering.js"])vm.runInContext(fs.readFileSync(path.join(templates,name),"utf8"),sandbox);
const project=sandbox.projectStudyDay;
function descendants(node){return [node,...node.childNodes.flatMap(descendants)];}
function orderedNodes(node){return descendants(node).filter(n=>n.dataset.sourceBlock);}
function flatten(data){return data.parts.flatMap(part=>part.subsections.flatMap(sub=>sub.blocks.map(block=>({block,part,sub}))));}
function hash(text){return crypto.createHash("sha256").update(text).digest("hex");}
function render(data,projection,section){
 sandbox.dayData=data;sandbox.readingProjection=projection;sandbox.selectedSection=section;
 const root=new Node("div");
 // Map must be passed as ordinary JS objects, not duplicated source text.
 sandbox.renderDayBlocks(root,projection.tabs[section],new Map(flatten(data).map(x=>[x.block.id,x])));
 return root;
}
function same(a,b,message){assert.equal(JSON.stringify(a),JSON.stringify(b),message);}
const totals={days:0,sections:0,visible:0,groups:0,tables:0,ordinals:0,changedTabs:0};
for(const folder of ["dyeo","telangana-history-geography"]){
 const base=path.join(education,folder), config=JSON.parse(fs.readFileSync(path.join(base,"config.json")));
 for(const day of config.navigation.publishedDays){
  const filename=path.join(base,"content",`day-${String(day).padStart(2,"0")}.json`),data=JSON.parse(fs.readFileSync(filename,"utf8"));
  const snapshot=hash(JSON.stringify(data)), projection=project(data), rows=flatten(data), byId=new Map(rows.map(r=>[r.block.id,r.block]));
  const original=new Set(Object.values(data.tabs).flatMap(t=>t.blockRefs).filter(id=>byId.get(id)?.studentFacing!==false));
  const union=new Set(Object.values(projection.tabs).flat());
  same([...union].sort(),[...original].sort(),folder+" Day "+day+" exact approved block coverage");
  assert.equal(hash(JSON.stringify(data)),snapshot,"Projection changed approved data");
  totals.days++;totals.visible+=union.size;totals.groups+=projection.groupRefs.size;
  const renderedUnion=new Set();
  for(const section of Object.keys(projection.tabs)){
   const refs=projection.tabs[section],root=render(data,projection,section),nodes=orderedNodes(root);
   const expected=refs.filter(id=>{const b=byId.get(id);return b.type!=="sourceSpacing"&&b.readingRole!=="repeat";});
   const actual=nodes.map(n=>n.dataset.sourceBlock);
   same(actual,[...new Set(actual)],folder+" Day "+day+" duplicate rendered block "+section);
   same([...actual].sort(),Array.from(expected).sort(),folder+" Day "+day+" missing/unexpected block "+section);
   // Rendering order must be the approved source order, including when an
   // overlong question group is clipped at a later learning-section heading.
   same(actual,Array.from(expected),folder+" Day "+day+" changed reading order "+section);
   for(const node of nodes){
    const b=byId.get(node.dataset.sourceBlock);renderedUnion.add(b.id);
    if(b.type==="table"){
     const cells=descendants(node).filter(n=>["TH","TD"].includes(n.tagName)).map(n=>n.textContent);
     same(cells,b.rows.flat(),folder+" Day "+day+" table cells changed "+b.id);totals.tables++;
    }else{
     assert.equal(node.textContent,b.text||"",folder+" Day "+day+" text altered "+b.id);
     if(b.type==="listItem"&&b.list?.format!=="bullet"&&Number.isInteger(b.list?.ordinal)){
      assert.equal(node.tagName,"LI");assert.equal(node.attributes.value,String(b.list.ordinal),folder+" Day "+day+" incorrect list value "+b.id);totals.ordinals++;
     }
    }
   }
   if(JSON.stringify(refs)!==JSON.stringify(data.tabs[section].blockRefs.filter(id=>byId.get(id)?.studentFacing!==false)))totals.changedTabs++;
   totals.sections++;
  }
  for(const id of original){const b=byId.get(id);if(b.type!=="sourceSpacing"&&b.readingRole!=="repeat")assert(renderedUnion.has(id),folder+" Day "+day+" lost "+id);}
  if(folder==="dyeo"&&day===1){
   assert(projection.tabs["master-notes"].includes("d1-b429"),"Day 1 concept table must be in Master Notes");
   assert(!projection.tabs["mcq-practice"].includes("d1-b429"));
   assert(projection.tabs["revision-points"].includes("d1-b447"),"Day 1 revision table must be in Revision Points");
   assert(projection.tabs["practice-recall"].includes("d1-b508"),"Day 1 short-answer practice belongs in Practice & Recall");
   assert(!projection.tabs["mcq-practice"].includes("d1-b508"));
   assert(projection.tabs["practice-recall"].includes("d1-b453"),"Day 1 mnemonic table must be in Practice & Recall");
   assert(projection.tabs["mcq-practice"].includes("d1-b416"),"Day 1 matching question table must remain in MCQ Practice");
   assert(projection.tabs["mcq-practice"].includes("d1-b731"),"Day 1 MCQ Practice must expose actual MCQs");
   assert(projection.tabs["mock-test"].includes("d1-b731"),"Day 1 original mock questions remain available");
  }
  if(folder==="dyeo"&&day===43){
   for(const id of ["d43-b1130","d43-b1178"])assert(projection.falseGroups.has(id),"Revision heading falsely recognized as MCQ: "+id);
   assert(!projection.tabs["mcq-practice"].includes("d43-b1144"));
   assert(!projection.tabs["mcq-practice"].includes("d43-b1180"));
  }
  if(folder==="telangana-history-geography"&&day===1){
   assert(projection.tabs["revision-points"].includes("d1-b965"),"Telangana master revision must not inherit MCQ scope");
   assert(!projection.tabs["mcq-practice"].includes("d1-b965"));
  }
  assert(rows.some(({block})=>block.questionGroup?.questionType==="mcq"&&!projection.falseGroups.has(block.id)&&projection.tabs["mcq-practice"].includes(block.id)),folder+" Day "+day+" no MCQ group in practice");
  if(folder==="dyeo"&&day===4){
   const root=render(data,projection,"mcq-practice");
   const list=descendants(root).find(n=>n.tagName==="OL"&&n.childNodes.some(li=>li.dataset.sourceBlock==="d4-b475"));
   assert(list,"Day 4 statement list not found");
   same(list.childNodes.map(li=>li.attributes.value),["1","2","3"],"Day 4 statement numbering");
  }
 }
}
console.log("All published study sections passed:",totals);
