// Read-only study-tab projection. Source JSON and approval hashes stay intact.
function assessmentHeading(text){
 return /^(?:\d+[.)]\s*)?(?:(?:day \d+\s*[–—:-]\s*|final day \d+\s+)?(?:final (?:examination )?)?self[- ]assessment|test your understanding|(?:quick |day \d+ )?knowledge (?:test|check))$/i.test((text||"").trim());
}
// Match complete, recognizable study-section labels, never topic keywords in prose.
function studySection(text) {
 const label=(text||"").trim().replace(/[:.]+$/,"")
  .replace(/^(?:section\s+[a-z0-9]+\s*[:–—.-]\s*|(?:\d+|[ivx]+|[a-z])\s*[.)]\s*)/i,"")
  .replace(/^\d+\s+(?=[a-z])/i,"");
 if(!label||label.length>115||/[?\n·]/.test(label))return null;
 if(/^(?:concept(?:ual)?\s+(?:interlinking|linking|connections|integration|interconnections)|interlinking with other (?:dyeo syllabus |educational |education )?areas|educational and dyeo applications|essential frameworks and models|important scholars and their contributions|high[- ]probability examination traps|common examination traps|(?:\d+\s+)?high[- ]yield scholar[–—-]concept associations|confusion traps|examiners?[’']?[- ]favou?rite (?:areas|models)|(?:(?:part\s+\d+|day\s+\d+)\s*[:–—-]?\s*|final\s+|supplementary\s+)*(?:(?:day topic\s+)?coverage (?:audit|check)|(?:scholar completeness|scholar|completion) audit)|(?:part\s+\d+\s+)?completion check|(?:important |recommended )?source (?:references|and accuracy notes)|sources and further reading)(?:\b|$)/i.test(label))return "master-notes";
 if(/^(?:(?:one[- ]page|high[- ]yield|final|master|comprehensive|consolidated|quick|rapid|last[- ]minute|ultimate|24[- ]hour|(?:\d+[- ]minute))\s+)*(?:(?:(?:rapid\s+)?revision(?:\s+(?:table|sheet|notes|points|list|summary|checklist|capsule|chart|map|bullets|bullet points)|(?=$|\s*\())|frequently asked areas(?: with answers)?|quick revision formula|one[- ]page memory sheet|(?:final\s+)?supplementary recall table)|(?:master\s+)?bullet points|revision checklist)(?:\b|$)/i.test(label))return "revision-points";
 if(/^(?:(?:ultimate|quick|final|high[- ]yield)\s+)?(?:memory (?:tricks|links|map|aids)|mnemonics|(?:active[- ]?)?recall (?:questions|drill|practice)|fill[- ]in[- ]the[- ]blanks|frequently asked questions|self[- ]assessment(?: checklist| questions| test)?)(?:\b|$)/i.test(label))return "practice-recall";
 if(/^(?:analytical|descriptive|high[- ]probability(?: examination)?)\s+questions(?:\b|$)/i.test(label))return "analytical-questions";
 // "PYQ-style" is practice, not authenticated previous-year questions.
 if(/^(?:pyq[- ]style\s+(?:mcqs?|multiple[- ]choice questions|questions)|(?:(?:exactly|high[- ]yield|high[- ]quality|master(?:[- ]level)?|practice|statement[- ]based|assertion[- –—]reason|match[- ]the[- ]following|\d+)\s+)*(?:mcqs?|multiple[- ]choice questions)|statement[- ]based\s+(?:questions|(?:mcq\s+)?traps)|assertion[- –—]reason\s+(?:questions|traps|mcqs?)|match[- ]the[- ]following\s+(?:questions|traps|mcqs?))(?:\b|$)/i.test(label))return "mcq-practice";
 if(/^(?:dyeo\s+)?(?:master|mock)\s+test(?:\s*[:–—-]\s*\d+\s+mcqs?)?$/i.test(label))return "mock-test";
 return null;
}

function projectStudyDay(data) {
 const tabIds=Object.keys(data.tabs||{});
 const original=new Map();
 for(const [tab,section] of Object.entries(data.tabs||{})){
  for(const ref of section.blockRefs||[]){
   if(!original.has(ref))original.set(ref,new Set());
   original.get(ref).add(tab);
  }
 }
 const standard=["master-notes","pyqs","analytical-questions","mcq-practice","revision-points","mock-test","practice-recall"];
 const enabled=standard.every(tab=>tabIds.includes(tab));
 const blocks=[], context=new Map(), boundary=new Map(), byId=new Map(), foundationDefaults=new Set(), falseGroups=new Set();
 // Recognize a mislabeled question anchor only when it is a clear non-MCQ
 // learning-section title with a missing/absent answer and no answer-role
 // children. Keep its source group metadata, but render those notes normally.
 for(const part of data.parts||[])for(const sub of part.subsections||[])for(const b of sub.blocks||[])byId.set(b.id,b);
 if(enabled)for(const b of byId.values()){
  const g=b.questionGroup,section=studySection(b.text);
  if(g?.questionType==="mcq"&&g.answerStatus==="missing"&&["master-notes","revision-points","practice-recall"].includes(section)){
   const children=(g.sourceBlockRefs||[]).map(ref=>byId.get(ref)).filter(Boolean);
   if(children.some(x=>x.type==="table")&&!children.some(x=>x.readingRole==="answer"))falseGroups.add(b.id);
  }
 }
 for(const part of data.parts||[]){
  const title=part.title||"";
  const mock=/\b(?:master|mock)\s+test\b/i.test(title);
  const foundation=/\b(?:foundation notes|detailed explanation|comprehensive textbook learning)\b/i.test(title);
  // Mixed part titles are not section boundaries. A clearly named revision
  // part starts in revision; actual later question headings can override it.
  let current=enabled?(mock?"mock-test":foundation?"master-notes":/\bpart\s+\d+\s*[:–—-]\s*(?:final\s+)?(?:consolidated\s+)?revision\b/i.test(title)?"revision-points":null):null;
  let explicit=false;
  for(const sub of part.subsections||[]){
   for(const block of sub.blocks||[]){
    blocks.push(block);byId.set(block.id,block);
    if(!original.has(block.id)||block.studentFacing===false)continue;
    let section=enabled&&(!block.questionGroup||falseGroups.has(block.id))&&(!["option","answer","prompt"].includes(block.readingRole)||falseGroups.has(block.id))
      &&["heading","paragraph"].includes(block.type)?studySection(block.text):null;
    // A complete source question or an explicit option must never be parsed as a heading.
    if(section && block.type!=="heading"&&!["heading","subheading"].includes(block.readingRole)&& /^(?:[a-d][.)]\s+)(?!exactly\s+\d+\s+|\d+\s+|high[- ]yield\s+|analytical\s+|descriptive\s+|active[- ]recall\s+|fill[- ]in)/i.test((block.text||"").trim()))section=null;
    // In a textbook part, explicitly numbered topic headings reset a
    // prior exercise/revision subsection to the underlying lesson.
    if(!section&&enabled&&foundation&&current!=="master-notes"&&
       !block.questionGroup&&["heading","subheading"].includes(block.readingRole)&&
       /^\d+(?:\.\d+)*[.)]?\s+\D/.test((block.text||"").trim()))section="master-notes";
    if(section){
     if(mock&&["mcq-practice","analytical-questions"].includes(section))section="mock-test";
     current=section;explicit=true;boundary.set(block.id,section);
    }
    context.set(block.id,current);
    if(foundation&&!explicit&&current==="master-notes")foundationDefaults.add(block.id);
   }
  }
 }
 // A heading saying only "PYQ-style questions" can describe short-answer
 // revision rather than multiple-choice practice. Move the complete section
 // only when the approved contents have question anchors and no choice evidence.
 for(let i=0;i<blocks.length;i++){
  const heading=blocks[i];
  if(boundary.get(heading.id)!=="mcq-practice"||
     !/\bpyq[- ]style questions\b/i.test(heading.text||""))continue;
  const range=[heading];
  for(let j=i+1;j<blocks.length&&!boundary.has(blocks[j].id)&&
      (context.get(blocks[j].id)==="mcq-practice"||blocks[j].type==="sourceSpacing"||blocks[j].studentFacing===false);j++)range.push(blocks[j]);
  const questions=range.filter(b=>b.questionGroup);
  if(questions.length&&questions.every(b=>b.questionGroup.questionType==="question")&&
     !range.some(b=>b.readingRole==="option"||/^\s*[A-D][.):]\s+/m.test(b.text||""))){
   boundary.set(heading.id,"practice-recall");
   for(const b of range)context.set(b.id,"practice-recall");
  }
 }
 const assignments=new Map(), groupRefs=new Map(), detached=new Set(), owned=new Set();
 if(!enabled){
  for(const block of blocks)if(block.questionGroup)groupRefs.set(block.id,(block.questionGroup.sourceBlockRefs||[block.id]).filter(ref=>byId.get(ref)?.studentFacing!==false));
  return {falseGroups,tabs:Object.fromEntries(tabIds.map(tab=>[tab,(data.tabs[tab].blockRefs||[]).filter(ref=>byId.get(ref)?.studentFacing!==false)])),groupRefs,detached,boundary};
 }
 for(const block of blocks){
  if(!original.has(block.id)||block.studentFacing===false)continue;
  let tabs=new Set(original.get(block.id));
  const section=context.get(block.id);
  // Keep authenticated PYQs and custom tabs unchanged. Only a clear source
  // heading can reclassify loosely assigned surrounding learning material.
  if(enabled&&section&&!tabs.has("pyqs")&&
     !(foundationDefaults.has(block.id)&&!tabs.has("mcq-practice"))&&
     // A practice heading must not drag unrelated later master notes into
     // MCQ Practice merely because the importer grouped them nearby.
     !(section==="mcq-practice"&&tabs.has("master-notes")&&!boundary.has(block.id)&&!block.questionGroup)){
   tabs=new Set([...tabs].filter(tab=>!standard.includes(tab)));
   tabs.add(section);
  }
  assignments.set(block.id,tabs);
 }
 // An actual MCQ assessment belongs with its heading and short quiz
 // instructions, not with the preceding revision topic. Require a nearby
 // confirmed MCQ; never classify a short-answer self-assessment as an MCQ.
 for(let i=0;i<blocks.length;i++){
  const heading=blocks[i];
  if(!assignments.has(heading.id)||!assessmentHeading(heading.text)||heading.questionGroup)continue;
  const intro=[heading];
  for(let j=i+1;j<Math.min(i+9,blocks.length);j++){
   const next=blocks[j];
   if(next.type==="sourceSpacing"||next.studentFacing===false)continue;
   if(!assignments.has(next.id))break;
   if(next.questionGroup){
    if(next.questionGroup.questionType==="mcq"&&!assignments.get(next.id).has("mock-test")&&!assignments.get(next.id).has("pyqs")){
     for(const item of intro){
      const keep=[...assignments.get(item.id)].filter(tab=>tab==="pyqs"||!standard.includes(tab));
      assignments.set(item.id,new Set(["mcq-practice",...keep]));
     }
    }
    break;
   }
   if(next.questionGroup||!(assessmentHeading(next.text)||/^(?:\d+ questions?|test your (?:day \d+ preparation|recall without referring to the notes\.?)|attempt without looking at the notes\. select one answer per question\.?)$/i.test((next.text||"").trim())))break;
   intro.push(next);
  }
 }
 for(const block of blocks){
  const group=block.questionGroup;
  if(!group||!assignments.has(block.id))continue;
  if(falseGroups.has(block.id)){
   for(const ref of group.sourceBlockRefs||[])detached.add(ref);
   continue;
  }
  const refs=[];let pastBoundary=false;
  for(const ref of group.sourceBlockRefs||[block.id]){
   if(ref!==block.id&&boundary.has(ref)){
    // Never cut off an unresolved MCQ before its options/explicit answer.
    const prefix=refs.map(id=>byId.get(id));
    const hasOptions=prefix.some(b=>b.readingRole==="option");
    const hasAnswer=prefix.some(b=>b.readingRole==="answer");
    if(group.questionType!=="mcq"||((hasOptions||hasAnswer)&&
       (group.answerStatus!=="explicit"||hasAnswer)))pastBoundary=true;
   }
   if(pastBoundary){detached.add(ref);continue;}
   if(assignments.has(ref))refs.push(ref);
  }
  // The anchor must remain a member, and no approved visible child is dropped.
  if(!refs.includes(block.id))refs.unshift(block.id);
  groupRefs.set(block.id,refs);
  const tabs=new Set(assignments.get(block.id));
  if(enabled&&group.questionType==="mcq"&& !tabs.has("mock-test")&&!tabs.has("pyqs")){
   for(const tab of standard)tabs.delete(tab);
   tabs.add("mcq-practice");
  }
  for(const ref of refs){
   if(owned.has(ref))continue;
   owned.add(ref);
   const old=assignments.get(ref);
   // Preserve explicit previous-year/custom cross-references where present.
   const keep=[...old].filter(tab=>tab==="pyqs"||!standard.includes(tab));
   assignments.set(ref,new Set([...tabs,...keep]));
  }
 }
 // Where a day has no ordinary MCQ group in MCQ Practice, expose the verified
 // MCQs from its mock test as practice as well, without moving the mock test.
 if(enabled&&!blocks.some(b=>b.questionGroup?.questionType==="mcq"&&assignments.get(b.id)?.has("mcq-practice"))){
  for(const b of blocks){
   if(b.questionGroup?.questionType==="mcq"&&assignments.get(b.id)?.has("mock-test")){
    for(const ref of groupRefs.get(b.id)||[])assignments.get(ref).add("mcq-practice");
   }
  }
 }
 // Keep an explicit shared answer-code legend with the immediately
 // following assertion–reason question set (including question tables).
 // This fixes sources where the heading/questions were assigned to MCQ
 // Practice but the directions remained in Master Notes.
 if(globalThis.GyanGemAssertionRules){
  const rules=globalThis.GyanGemAssertionRules;
  for(const part of data.parts||[]){
   const units=(part.subsections||[]).flatMap(sub=>sub.blocks||[])
    .filter(b=>assignments.has(b.id)&&b.type!=="sourceSpacing"&&b.readingRole!=="repeat")
    .map(b=>({
     id:b.id,text:(b.text||"").trim().split(/\r?\n/).map(t=>t.trim()).filter(Boolean),
     barrier:b.type==="table",assertionTable:b.type==="table"&&rules.isAssertionTable(b.rows?.[0]||[])
    }));
   for(const run of rules.findAssertionRuleRuns(units)){
    const target=assignments.get(units[run.following].id);
    if(!target?.size)continue;
    const start=run.headingIndex>=0?run.headingIndex:run.start;
    for(const unit of units.slice(start,run.end+1)){
     const old=assignments.get(unit.id);
     if(!old)continue;
     const keep=[...old].filter(tab=>tab==="pyqs"||!standard.includes(tab));
     assignments.set(unit.id,new Set([...target,...keep]));
    }
   }
  }
 }
 const tabs=Object.fromEntries(tabIds.map(tab=>[tab,[]]));
 for(const block of blocks){
  for(const tab of assignments.get(block.id)||[])tabs[tab]?.push(block.id);
 }
 // A detached block is still ordinary approved study content, not part of
 // the preceding question's answer/explanation styling.
 return {tabs,groupRefs,detached,boundary,falseGroups};
}


// Availability is determined from what students can actually read after
// projection, not from the raw tab mappings or fixed programme-specific rules.
// Keep the original tabs, references and every approved source block intact.
function availableStudySections(data,projection,configuredSections){
 const blocks=new Map();
 for(const part of data.parts||[])for(const sub of part.subsections||[])
  for(const b of sub.blocks||[])blocks.set(b.id,b);
 const readable=ref=>{
  const b=blocks.get(ref);
  if(!b||b.studentFacing===false||b.type==="sourceSpacing"||b.readingRole==="repeat")return false;
  if(b.type==="table")return (b.rows||[]).some(row=>row.some(cell=>String(cell??"").trim()!==""));
  // For possible future structured content, be conservative: keep a populated
  // approved block visible rather than hiding a section we do not understand.
  if(!["paragraph","heading","listItem"].includes(b.type))return true;
  return String(b.text??"").trim()!=="";
 };
 return configuredSections.filter(section=>(projection.tabs[section.id]||[]).some(readable)).map(section=>section.id);
}
