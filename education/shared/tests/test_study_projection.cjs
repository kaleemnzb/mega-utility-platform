// Run with Node (no packages): node education/shared/tests/test_study_projection.cjs
// Exercise the actual shared JS and all published lessons, not synthetic copies.
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path"),vm=require("node:vm"),crypto=require("node:crypto");
const education=path.resolve(__dirname,"../.."), templates=path.join(education,"shared/templates");
class Node {
 constructor(tag){this.tagName=tag.toUpperCase();this.childNodes=[];this.dataset={};this.style={};this.attributes={};this.valueText="";this.className="";this.parentElement=null;}
 get children(){return this.childNodes.filter(n=>n.tagName!=="#TEXT");}
 querySelector(tag){return descendants(this).find(n=>n.tagName===tag.toUpperCase())||null;}
 get classList(){return {contains:name=>this.className.split(/\s+/).includes(name),add:name=>{if(!this.classList.contains(name))this.className=(this.className+" "+name).trim();}};}
 get nextElementSibling(){const items=this.parentElement?.children||[];return items[items.indexOf(this)+1]||null;}
 get previousElementSibling(){const items=this.parentElement?.children||[];return items[items.indexOf(this)-1]||null;}
 remove(){if(this.parentElement){const nodes=this.parentElement.childNodes;nodes.splice(nodes.indexOf(this),1);this.parentElement=null;}}
 appendChild(node){return this.insertBefore(node,null);}
 insertBefore(node,anchor){node.remove();const index=anchor===null?this.childNodes.length:this.childNodes.indexOf(anchor);assert(index>=0);this.childNodes.splice(index,0,node);node.parentElement=this;return node;}
 append(...nodes){for(const n of nodes)this.appendChild(typeof n==="string"?new Text(n):n);}
 setAttribute(name,value){this.attributes[name]=String(value);}
 set textContent(value){this.childNodes=[];this.valueText=String(value);}
 get textContent(){return this.valueText+this.childNodes.map(n=>n.textContent).join("");}
}
class Text extends Node {constructor(value){super("#text");this.textContent=value;}}
const document={createElement:tag=>new Node(tag),createTextNode:value=>new Text(value)};
function addText(parent,tag,text){const node=document.createElement(tag);node.textContent=text;return parent.appendChild(node);}
function addEmphasizedText(parent,tag,text){return addText(parent,tag,text);}
const {highlightAssertionRules,findAssertionRuleRuns,isAssertionTable}=require(path.join(education,"shared/assets/study-assertion-rules.js"));
global.document=document;
const sandbox={document,addText,addEmphasizedText};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(education,"shared/assets/study-assertion-rules.js"),"utf8"),sandbox);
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
const totals={days:0,sections:0,visible:0,groups:0,tables:0,ordinals:0,changedTabs:0,assertionRuleBoxes:0};
const highlightedDays=new Set();
for(const folder of ["dyeo","telangana-history-geography","hindi-sahitya"]){
 const base=path.join(education,folder), config=JSON.parse(fs.readFileSync(path.join(base,"config.json")));
 for(const day of config.navigation.publishedDays){
  const filename=path.join(base,"content",`day-${String(day).padStart(2,"0")}.json`),data=JSON.parse(fs.readFileSync(filename,"utf8"));
  const snapshot=hash(JSON.stringify(data)), projection=project(data), rows=flatten(data), byId=new Map(rows.map(r=>[r.block.id,r.block]));
  const original=new Set(Object.values(data.tabs).flatMap(t=>t.blockRefs).filter(id=>byId.get(id)?.studentFacing!==false));
  const union=new Set(Object.values(projection.tabs).flat());
  same([...union].sort(),[...original].sort(),folder+" Day "+day+" exact approved block coverage");
  assert.equal(hash(JSON.stringify(data)),snapshot,"Projection changed approved data");
  totals.days++;totals.visible+=union.size;totals.groups+=projection.groupRefs.size;
  const renderedUnion=new Set(), renderedRuleStarts=new Set();
  const expectedRuleStarts=[];
  for(const part of data.parts){
   const units=part.subsections.flatMap(sub=>sub.blocks)
    .filter(b=>original.has(b.id)&&b.readingRole!=="repeat"&&b.type!=="sourceSpacing")
    .map(b=>({id:b.id,text:(b.text||"").trim().split(/\r?\n/).map(t=>t.trim()).filter(Boolean),barrier:b.type==="table",assertionTable:b.type==="table"&&isAssertionTable(b.rows?.[0]||[])}));
   for(const run of findAssertionRuleRuns(units))expectedRuleStarts.push(units[run.start].id);
  }
  for(const section of Object.keys(projection.tabs)){
   const refs=projection.tabs[section],root=render(data,projection,section);
   const before=orderedNodes(root).map(n=>n.dataset.sourceBlock);
   const count=highlightAssertionRules(root);
   totals.assertionRuleBoxes+=count;
   if(count){
    highlightedDays.add(folder+":"+day);
    for(const box of descendants(root).filter(n=>n.classList.contains("gg-assertion-rules"))){
     const first=orderedNodes(box)[0];
     assert(first,"Empty assertion–reason rules box");
     renderedRuleStarts.add(first.dataset.sourceBlock);
    }
   }
   assert.equal(highlightAssertionRules(root),0,"Answer code highlighting must be idempotent");
   const nodes=orderedNodes(root);
   same(nodes.map(n=>n.dataset.sourceBlock),before,folder+" Day "+day+" answer-code highlighting altered source order");
   if(folder==="dyeo"&&day===23&&section==="mcq-practice"){
    const target=descendants(root).find(n=>n.classList.contains("gg-assertion-rules")&&orderedNodes(n).some(x=>x.dataset.sourceBlock==="d23-b397"));
    assert(target,"Day 23 shared standard options not highlighted");
    same(orderedNodes(target).map(n=>n.dataset.sourceBlock),["d23-b397","d23-b398","d23-b399","d23-b400","d23-b401"],"Day 23 must preserve every code in source order");
    assert(!target.parentElement.classList.contains("question-item"),"Day 23 directions must not be inside the previous question");
    assert(target.nextElementSibling?.classList.contains("question-item"),"Day 23 directions must immediately precede assertion–reason question");
   }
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
     const expectedText=b.readingRole==="option"&&b.optionLabel?b.optionLabel+". "+b.text:
      b.readingRole==="answer"&&b.answerLabel?"Correct answer: "+b.answerLabel+". "+b.text.replace(/^correct\s*[–—:-]\s*/i,""):b.text||"";
     assert.equal(node.textContent,expectedText,folder+" Day "+day+" text altered "+b.id);
     if(b.type==="listItem"&&b.list?.format!=="bullet"&&Number.isInteger(b.list?.ordinal)){
      assert.equal(node.tagName,"LI");assert.equal(node.attributes.value,String(b.list.ordinal),folder+" Day "+day+" incorrect list value "+b.id);totals.ordinals++;
     }
    }
   }
   if(JSON.stringify(refs)!==JSON.stringify(data.tabs[section].blockRefs.filter(id=>byId.get(id)?.studentFacing!==false)))totals.changedTabs++;
   totals.sections++;
  }
  for(const id of expectedRuleStarts)assert(renderedRuleStarts.has(id),folder+" Day "+day+" shared answer codes not highlighted "+id);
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
  if(folder==="telangana-history-geography"){
   const recovered={1:{990:"B",997:"B",1004:"C",1011:"A",1018:"D"},
    8:{924:"B",929:"C",934:"B"},10:{875:"B",882:"C",889:"C",896:"B",903:"C"},
    12:{934:"A",939:"B",944:"C",949:"B",954:"C"},18:{780:"A",785:"B",790:"C",795:"B",800:"C"},
    20:{745:"A",750:"A",755:"A",760:"A",765:"A",770:"A"}}[day]||{};
   for(const [number,key] of Object.entries(recovered)){
    const id="d"+day+"-b"+number,group=byId.get(id).questionGroup;
    assert.equal(group.questionType,"mcq");
    assert(["explicit","reviewed"].includes(group.answerStatus));
    const refs=projection.groupRefs.get(id);
    const options=refs.map(ref=>byId.get(ref)).filter(b=>b.readingRole==="option");
    assert.equal(options.length,[8,12].includes(day)?3:4);
    assert(options.every((b,i)=>(b.optionLabel||b.text[0])==="ABCD"[i]));
    const answer=refs.map(ref=>byId.get(ref)).find(b=>b.readingRole==="answer");
    assert(answer&&(answer.answerLabel===key||answer.text.startsWith("Correct answer: "+key+".")));
    assert(refs.some(ref=>byId.get(ref).readingRole==="explanation"));
    for(const ref of refs){
     assert(projection.tabs["mcq-practice"].includes(ref));
     for(const tab of ["master-notes","revision-points","practice-recall"])assert(!projection.tabs[tab].includes(ref));
    }
    const root=render(data,projection,"mcq-practice");
    const article=descendants(root).find(n=>n.classList.contains("question-item")&&n.children.some(x=>x.dataset.sourceBlock===id));
    assert(article,"Assessment must render as a single MCQ item");
    assert.equal(article.children.filter(x=>x.classList.contains("study-option")).length,options.length);
   }
  }
  if(folder==="telangana-history-geography"&&day===19){
   for(const id of ["d19-b30","d19-b31"]){
    assert.equal(byId.get(id).studentFacing,false,"Image-search remnant must stay hidden");
    assert(!Object.values(projection.tabs).flat().includes(id),"Hidden remnant leaked into study tabs");
   }
   for(const id of ["d19-b29","d19-b32","d19-b33"]){
    assert(projection.tabs["master-notes"].includes(id),"Genuine Jai Andhra Movement material lost: "+id);
   }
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
// Local options must stay inside their individual question. A genuinely
// different shared mapping must be moved verbatim, never normalized.
const sample=new Node("div");
const local=new Node("article");local.className="question-item";sample.appendChild(local);
for(const line of ["Assertion: Example statement.","Reason: Example reason.","Choose the correct option:","A. Both are true and R explains A.","B. Both are true but R does not explain A.","C. A is false, R is true.","D. Both are false.","Correct answer: D"])addText(local,"p",line);
assert.equal(highlightAssertionRules(sample),0,"Local answer choices must remain inside the question");
const shared=new Node("div");
for(const line of ["Use the following codes:","A. Both are true and R explains A.","B. Both are true but R does not explain A.","C. A is false, R is true.","D. Both are false.","Question 1","Assertion: Example statement.","Reason: Example reason.","Correct answer: D"])addText(shared,"p",line);
const sourceText=shared.textContent;
assert.equal(highlightAssertionRules(shared),1);
assert.equal(shared.textContent,sourceText);
assert.equal(highlightAssertionRules(shared),0);
console.log("All published study sections passed:",{...totals,highlightedDays:highlightedDays.size});
