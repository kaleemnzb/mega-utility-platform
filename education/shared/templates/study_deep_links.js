// Shared dashboard navigation. The canonical, static day pages stay separate;
// a dashboard URL encodes the reading state so refreshes and shares restore it
// without redirecting or refreshing any advertising slots.
function createStudyNavigation(browser, published, sections, firstDay, dashboardPath) {
 const sectionIds=new Set(sections.map(item=>item.id));
 const firstSection=sections[0].id;
 const isDay=day=>Number.isSafeInteger(day)&&Object.prototype.hasOwnProperty.call(published,day);
 const isSection=section=>sectionIds.has(section);
 function read(){
  const url=new URL(browser.location.href);
  const dayParam=url.searchParams.get("day");
  const sectionParam=url.searchParams.get("section");
  const parsed=dayParam!==null&&/^\d+$/.test(dayParam)?Number(dayParam):NaN;
  return {day:isDay(parsed)?parsed:firstDay,
          section:isSection(sectionParam)?sectionParam:firstSection,
          explicit:url.searchParams.has("day")||url.searchParams.has("section")};
 }
 function write(day,section,mode,explicit=true){
  if(!isDay(day)||!isSection(section)||!["push","replace"].includes(mode))return false;
  const url=new URL(browser.location.href);
  // Canonical dashboard path also normalizes a legacy /index.html address.
  // Preserve unrelated parameters (e.g. campaign attribution) and fragments.
  url.pathname=dashboardPath;
  if(explicit){
   url.searchParams.set("day",String(day));
   url.searchParams.set("section",section);
  }else{
   url.searchParams.delete("day");
   url.searchParams.delete("section");
  }
  if(url.href===browser.location.href)return true;
  try{
   // Merge existing state; do not discard state owned by other site features.
   const previous=browser.history.state;
   const state={...(previous&&typeof previous==="object"?previous:{}),ggStudy:{day,section}};
   browser.history[mode+"State"](state,"",url.href);
   return true;
  }catch(error){
   // Browser restrictions must never stop the existing local reading controls.
   return false;
  }
 }
 return {read,write,isDay,isSection};
}

const studyNavigation=createStudyNavigation(window,published,sections,firstDay,dashboardPath);
const dashboardTitle=document.title;
let pendingDay=null;
let loadSequence=0;

function revealCurrentStudyDay(day){
 const link=dayButtons.find(item=>Number(item.dataset.day)===day);
 if(!link||!daysList.clientHeight)return;
 // Scroll only the sidebar, not the entire reading page or keyboard focus.
 const panel=daysList.getBoundingClientRect(),item=link.getBoundingClientRect();
 if(item.top<panel.top)daysList.scrollTop+=item.top-panel.top;
 else if(item.bottom>panel.bottom)daysList.scrollTop+=item.bottom-panel.bottom;
}

function resolveVisibleSection(section){
 // Prefer Master Notes when present; future custom programmes fall back to
 // their first configured populated section. Do not guess while loading.
 if(!visibleSections?.length||visibleSections.includes(section))return section;
 return visibleSections.includes("master-notes")?"master-notes":visibleSections[0];
}

function navigateStudy(day,section,mode="push",explicit=true){
 if(!studyNavigation.isDay(day)||!studyNavigation.isSection(section))return;
 const dayChanged=day!==selectedDay;
 if(!dayChanged&&dayData){
  const resolved=resolveVisibleSection(section);
  // Back/forward to an obsolete empty-section URL must resolve without
  // creating an extra browser-history entry.
  if(resolved!==section&&mode==="none")mode="replace";
  section=resolved;
 }
 const changed=dayChanged||section!==selectedSection;
 if(mode!=="none"){
  // Clicking an already-selected control can make the selection shareable
  // but must not create a redundant history entry.
  studyNavigation.write(day,section,mode==="push"&&!changed?"replace":mode,explicit);
 }
 selectedSection=section;
 if(explicit){
  const label="Day "+String(day).padStart(2,"0");
  const title=published[day].title;
  const sectionLabel=sections.find(item=>item.id===section).label;
  document.title=label+(title?": "+title:"")+" — "+sectionLabel+" | "+dashboardTitle;
 }else{
  document.title=dashboardTitle;
 }
 if(dayChanged||(!dayData&&pendingDay!==day)){
  loadDay(day);
 }else{
  setActiveButtons();
  renderReading();
 }
 if(dayChanged||mode!=="push")revealCurrentStudyDay(day);
}

function restoreStudy(mode){
 const route=studyNavigation.read();
 navigateStudy(route.day,route.section,mode,route.explicit);
}

// Published days have real, server-rendered hrefs to canonical study pages.
// Intercept only ordinary same-tab activation to retain the dashboard;
// modified clicks, context menus and no-JS navigation keep native link behavior.
for(const link of daysList.querySelectorAll("a[data-day]")){
 dayButtons.push(link);
 link.addEventListener("click",event=>{
  if(event.defaultPrevented||event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
  const day=Number(link.dataset.day);
  if(!studyNavigation.isDay(day))return;
  event.preventDefault();
  navigateStudy(day,selectedSection);
 });
}
renderSectionButtons();
window.addEventListener("popstate",()=>restoreStudy("none"));
document.getElementById("year").textContent=new Date().getFullYear();
restoreStudy("replace");
