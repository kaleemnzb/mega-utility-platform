// DOM rendering of the read-only study projection.
function studyText(parent,tag,block){
 if(!dayData.presentation?.reading){
  const node=addEmphasizedText(parent,tag,block.text||"");
  node.dataset.sourceBlock=block.id;
  return node;
 }
 const role=block.readingRole;
 if(role==="repeat")return;
 if(role==="heading"&&tag!=="li")tag="h5";
 const node=document.createElement(tag);
 if(role)node.className="study-"+role;
 node.dataset.sourceBlock=block.id;
 if(role==="answer"&&/^[A-H]$/.test(block.answerLabel||"")&&/^(?:in)?correct\s*[–—:-]\s*\S/i.test(block.text||"")){
  const feedback=block.text.replace(/^(?:in)?correct\s*[–—:-]\s*/i,"");
  const explanation=feedback.replace(new RegExp("^answer\\s*[:：]\\s*"+block.answerLabel+"\\s*","i"),"");
  node.append("Correct answer: "+block.answerLabel+". "+explanation);
  parent.appendChild(node);
  return node;
 }
 if(role==="option"&&/^[A-H]$/.test(block.optionLabel||""))node.append(block.optionLabel+". ");
 // Python offsets count Unicode code points, not UTF-16 code units.
 const text=Array.from(block.text||"");
 let cursor=0;
 for(const [start,end,kind] of block.emphasis||[]){
  if(!["strong","mark"].includes(kind)||start<cursor||end<=start||end>text.length)continue;
  node.append(text.slice(cursor,start).join(""));
  addText(node,kind,text.slice(start,end).join(""));
  cursor=end;
 }
 node.append(text.slice(cursor).join(""));
 parent.appendChild(node);
 return node;
}

function applySourceListMetadata(list,block){
 const meta=block.list||{};
 list.className=meta.literal?"source-list literal":"source-list";
 if(list.tagName==="OL"){
  const start=meta.ordinal??meta.start;
  if(Number.isInteger(start)&&start>=0)list.setAttribute("start",String(start));
  const type={decimal:"1",upperRoman:"I",lowerRoman:"i",upperLetter:"A",lowerLetter:"a"}[meta.format];
  if(type)list.setAttribute("type",type);
 }
}

function compatibleList(first,next){
 const a=first.list||{},b=next?.list||{};
 return next?.type==="listItem"&&!next.questionGroup&&a.listId!==undefined&&
  a.listId===b.listId&&a.format===b.format&&a.level===b.level&&!!a.literal===!!b.literal;
}

function renderStudyList(parent,blocks){
 const block=blocks[0];
 const list=document.createElement(block.list&&block.list.format!=="bullet"?"ol":"ul");
 applySourceListMetadata(list,block);
 if(block.questionType)list.dataset.questionType=block.questionType;
 for(const item of blocks){
  const li=studyText(list,"li",item);
  if(!li)continue;
  // Retain the source ordinal on every item, including restarts and gaps.
  // One native list per contiguous Word list also prevents repeated "1.".
  const ordinal=item.list?.ordinal??item.list?.start;
  if(list.tagName==="OL"&&Number.isInteger(ordinal)&&ordinal>=0)li.setAttribute("value",String(ordinal));
  if(item.list?.level)li.style.marginLeft=(item.list.level*18)+"px";
 }
 if(list.childNodes.length)parent.appendChild(list);
}

function renderSourceBlock(parent,block){
 if(block.studentFacing===false||block.type==="sourceSpacing"||block.readingRole==="repeat")return;
 if(block.type==="heading"){
  studyText(parent,"h6",block);return;
 }
 if(block.type==="paragraph"){
  const p=studyText(parent,"p",block);
  if(p)p.style.whiteSpace="pre-wrap";
  return;
 }
 if(block.type==="listItem"){
  renderStudyList(parent,[block]);return;
 }
 if(block.type==="table"){
  const wrap=document.createElement("div");wrap.className="source-table-wrap";
  wrap.dataset.sourceBlock=block.id;
  const table=document.createElement("table");table.className="source-table";
  const body=document.createElement("tbody");
  (block.rows||[]).forEach((row,rowIndex)=>{
   const tr=document.createElement("tr");
   row.forEach(cell=>{
    const td=document.createElement(rowIndex===0?"th":"td");
    if(rowIndex===0)td.scope="col";
    td.style.whiteSpace="pre-wrap";addEmphasizedText(td,"span",cell||"");tr.appendChild(td);
   });
   body.appendChild(tr);
  });
  table.appendChild(body);wrap.appendChild(table);parent.appendChild(wrap);
 }
}

function renderQuestionChildren(parent,blocks) {
 for(let i=0;i<blocks.length;i++){
  const block=blocks[i];
  if(block.type==="listItem"){
   const items=[block];
   while(compatibleList(block,blocks[i+1]))items.push(blocks[++i]);
   renderStudyList(parent,items);
  }else renderSourceBlock(parent,block);
 }
}

function renderDayBlocks(parent,refs,byId){
 const used=new Set(),selected=new Set(refs);
 let lastPart=null,lastSub=null;
 const presentationBlock=block=>{
  if(!readingProjection?.detached.has(block.id)||block.readingRole==="repeat")return block;
  if(readingProjection.falseGroups.has(block.id))block={...block,questionGroup:undefined,readingRole:"heading"};
  const section=readingProjection.boundary.get(block.id);
  if(section)return {...block,readingRole:"heading"};
  // Detached notes in a non-question section should not appear as the
  // preceding question's explanation. Preserve roles in question sections.
  if(["master-notes","revision-points","practice-recall"].includes(selectedSection)&&["explanation","option"].includes(block.readingRole))
   return {...block,readingRole:undefined};
  return block;
 };
 for(let i=0;i<refs.length;i++){
  const ref=refs[i],found=byId.get(ref);
  if(used.has(ref)||!found||found.block.studentFacing===false)continue;
  const {part,sub}=found,block=presentationBlock(found.block);
  if(part.id!==lastPart){addText(parent,"h4",part.title);lastPart=part.id;lastSub=null;}
  if(sub.id!==lastSub&&sub.number){addText(parent,"h5",sub.title||("Part "+sub.number));lastSub=sub.id;}
  if(block.questionGroup&&typeof block.questionGroup==="object"){
   const article=document.createElement("article");article.className="question-item";article.dataset.questionType=block.questionGroup.questionType||"question";
   const children=[];
   for(const childRef of readingProjection?.groupRefs.get(ref)||block.questionGroup.sourceBlockRefs||[ref]){
    const child=byId.get(childRef)?.block;
    if(!child||!selected.has(childRef)||used.has(childRef)||child.studentFacing===false)continue;
    used.add(childRef);children.push(child);
   }
   renderQuestionChildren(article,children);
   if(article.childNodes.length)parent.appendChild(article);
   continue;
  }
  used.add(ref);
  if(block.type==="listItem"){
   const items=[block];
   while(i+1<refs.length){
    const next=byId.get(refs[i+1]);
    if(!next||used.has(next.block.id)||next.part.id!==part.id||next.sub.id!==sub.id||
       !compatibleList(block,next.block))break;
    i++;used.add(next.block.id);items.push(presentationBlock(next.block));
   }
   renderStudyList(parent,items);
  }else renderSourceBlock(parent,block);
 }
}
