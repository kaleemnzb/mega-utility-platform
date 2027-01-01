// Native MathML generated at the private content-preparation stage. Reject
// foreign elements and attributes; never interpret arbitrary source HTML.
const ggMathNS="http://www.w3.org/1998/Math/MathML";
const ggMathTags=new Set("math semantics annotation mrow mi mn mo mtext mspace mfrac msqrt mroot msub msup msubsup munder mover munderover mtable mtr mtd mstyle menclose mphantom mpadded".split(" "));
const ggMathAttrs=new Set("display encoding stretchy notation scriptlevel displaystyle mathvariant lspace rspace fence rowspacing columnalign columnspacing separator width accent linethickness height depth voffset columnspan rowspan".split(" "));
function studyMath(node){
 const formulas=dayData.presentation?.mathML;
 if(!formulas)return node;
 const matches=Array.from(node.textContent.matchAll(/\\\[[\s\S]*?\\\]|\\\([\s\S]*?\\\)/g)).reverse();
 for(const match of matches){
  if(!Object.prototype.hasOwnProperty.call(formulas,match[0]))continue;
  const markup=formulas[match[0]];
  if(typeof markup!=="string"||/<[!?]/.test(markup))continue;
  const parsed=new DOMParser().parseFromString(markup,"application/xml"),math=parsed.documentElement;
  if(math.localName!=="math"||math.namespaceURI!==ggMathNS)continue;
  if([math,...math.querySelectorAll("*")].some(el=>el.namespaceURI!==ggMathNS||!ggMathTags.has(el.localName)||[...el.attributes].some(a=>a.name!=="xmlns"&&!ggMathAttrs.has(a.name))))continue;
  const walker=document.createTreeWalker(node,NodeFilter.SHOW_TEXT,{acceptNode:n=>n.parentElement.closest("math")?NodeFilter.FILTER_REJECT:NodeFilter.FILTER_ACCEPT});
  let pos=0,start=null,end=null,t;
  while(t=walker.nextNode()){
   const next=pos+t.length;
   if(!start&&match.index>=pos&&match.index<next)start=[t,match.index-pos];
   if(start&&match.index+match[0].length<=next){end=[t,match.index+match[0].length-pos];break;}
   pos=next;
  }
  if(start&&end){const range=document.createRange();range.setStart(...start);range.setEnd(...end);range.deleteContents();const result=document.importNode(math,true);if(math.getAttribute("display")==="block"){const wrapper=document.createElement("span");wrapper.className="study-math-display";wrapper.appendChild(result);range.insertNode(wrapper);}else{range.insertNode(result);}}
 }
 return node;
}
function studyIllustration(parent,block){
 const item=dayData.presentation?.illustrations?.[block.id];
 if(!item||!/^data:image\/svg\+xml;base64,[A-Za-z0-9+/]+={0,2}$/.test(item.data||""))return;
 const fig=document.createElement("figure");fig.className="study-illustration";
 const img=document.createElement("img");img.src=item.data;img.alt=item.caption||"";img.loading="lazy";
 const caption=document.createElement("figcaption");caption.textContent=(item.caption||"")+" — Original GyanGem diagram";
 fig.append(img,caption);parent.appendChild(fig);
}
// Decorate the shared renderer rather than maintaining a second renderer.
const ggOriginalStudyText=studyText;
studyText=function(parent,tag,block){
 if(dayData.presentation?.richStudyContent&&block.readingRole==="answer"&&/^[A-H]$/.test(block.answerLabel||"")&&/^(?:in)?correct\s*[–—:-]\s*\S/i.test(block.text||"")){
  const feedback=block.text.replace(/^(?:in)?correct\s*[–—:-]\s*/i,"");
  const explanation=feedback.replace(new RegExp("^answer\\s*[:：]\\s*"+block.answerLabel+"\\s*","i"),"");
  block={...block,text:"Correct answer: "+block.answerLabel+". "+explanation,answerLabel:undefined,emphasis:[]};
 }
 const node=ggOriginalStudyText(parent,tag,block);
 if(node)studyMath(node);
 return node;
};
const ggOriginalSourceBlock=renderSourceBlock;
renderSourceBlock=function(parent,block){
 ggOriginalSourceBlock(parent,block);
 if(block.studentFacing===false||block.readingRole==="repeat")return;
 if(block.type==="table"){
  const table=parent.lastElementChild;
  if(table&&table.dataset.sourceBlock===block.id)for(const cell of table.querySelectorAll("th,td"))studyMath(cell);
 }
 if(block.type==="heading"||block.type==="paragraph")studyIllustration(parent,block);
};
