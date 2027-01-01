/* TG School Subjects: actual Chromium via existing standard CI, no external requests. */
const {chromium}=require('playwright'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),http=require('node:http');
const root=path.resolve(__dirname,'..');
const mime={'.html':'text/html; charset=utf-8','.css':'text/css','.js':'text/javascript','.json':'application/json','.webp':'image/webp','.png':'image/png','.svg':'image/svg+xml'};
const server=http.createServer((req,res)=>{
 let file=path.resolve(root,'.'+decodeURIComponent(new URL(req.url,'http://localhost').pathname));
 if(file!==root&&!file.startsWith(root+path.sep))return res.writeHead(403).end();
 if(fs.existsSync(file)&&fs.statSync(file).isDirectory())file=path.join(file,'index.html');
 fs.readFile(file,(err,data)=>err?res.writeHead(404).end():res.writeHead(200,{'content-type':mime[path.extname(file)]||'application/octet-stream'}).end(data));
});
(async()=>{
 let browser;
 try {
  await new Promise(r=>server.listen(0,'127.0.0.1',r));const base='http://127.0.0.1:'+server.address().port;
  const browserPath=chromium.executablePath();assert(fs.existsSync(browserPath),'Supported Chromium absent; browser verification pending.');
  browser=await chromium.launch({headless:true,executablePath:browserPath});
  async function context(opts={}){let c=await browser.newContext(opts);await c.route('**/*',r=>new URL(r.request().url()).origin===base?r.continue():r.abort());return c;}
  const school='/education/student-corner/',maths=school+'class-7/mathematics/';
  const nativeTitles={1:'పూర్ణ సంఖ్యలు',2:'భిన్నాలు, దశాంశాలు మరియు అకరణీయ సంఖ్యలు'};
  const label=p=>p.viewportSize().width+'×'+p.viewportSize().height+' '+new URL(p.url()).pathname;
  async function overflow(p){let m=await p.evaluate(()=>({w:document.documentElement.scrollWidth,v:innerWidth}));assert(m.w<=m.v+3,'Horizontal overflow '+label(p)+' '+JSON.stringify(m));}
  async function focused(p,a,key='Enter'){await a.focus();assert(await a.evaluate(e=>document.activeElement===e),'Focus missing '+label(p));await p.keyboard.press(key);}
  async function checkMath(p,locator,kind){assert(await locator.count()>0,'Missing '+kind+' '+label(p));await locator.scrollIntoViewIfNeeded();let m=await locator.evaluate(e=>{let b=e.getBoundingClientRect();return {ns:e.namespaceURI,w:b.width,h:b.height,display:getComputedStyle(e).display}});assert(m.ns==='http://www.w3.org/1998/Math/MathML'&&m.w>0&&m.h>0&&m.display!=='none','Native '+kind+' not laid out '+label(p)+' '+JSON.stringify(m));}
  async function showPanel(p){const toggle=p.locator('#gg-sidebar-toggle'),panel=p.locator('#gg-days-panel');if(await toggle.getAttribute('aria-expanded')==='false'){await toggle.click();await panel.waitFor({state:'visible',timeout:2500});}return panel}
  async function showSelection(p,kind){
   const toggle=p.locator('[data-school-selection="'+kind+'"] .school-selection-toggle');
   if(await toggle.getAttribute('aria-expanded')==='false')await toggle.click();
   const panel=p.locator('#school-'+kind+'-panel');await panel.waitFor({state:'visible',timeout:2500});
  }
  async function choose(p,section){await focused(p,p.locator('a[data-school-section="'+section+'"]'));await p.waitForURL(u=>u.hash==='#'+section);assert(await p.locator('section#'+section).isVisible(),'Study section hidden '+section+' '+label(p));assert.equal(await p.locator('.reading-body > section.study-section:visible').count(),1,'Only selected study section visible '+label(p));}
  // All visible placeholder tiers and wrong-grade source guard.
  const pc=await context({viewport:{width:1366,height:768}}),p=await pc.newPage();
  await p.goto(base+'/');const card=p.locator('#subjects a.programme-card[href="'+school+'"]');assert.equal(await card.locator('h3').innerText(),'TG School Subjects');await focused(p,card);await p.waitForURL(base+school);
  assert.equal(await p.locator('.school-classes a').count(),5);
  for(const n of [6,7,8,9,10]){await showSelection(p,'classes');await focused(p,p.locator('.school-classes a[href="'+school+'class-'+n+'/"]'));await p.waitForURL(base+school+'class-'+n+'/');assert(await p.locator('.school-subjects a').count()>=6);await overflow(p);}
  await p.goto(base+school+'class-6/mathematics/');assert.equal(await p.locator('#edition-en button.coming-soon').count(),14);assert(await p.locator('#edition-en button.coming-soon').first().isDisabled());
  await focused(p,p.locator('[data-school-variant="te"]'));assert(await p.locator('#edition-te').isVisible());assert(!await p.locator('#edition-en').isVisible());
  await p.goto(base+school+'class-8/social-studies/');await focused(p,p.locator('[data-school-variant="te"]'));assert((await p.locator('#edition-te').innerText()).includes('Lesson titles pending verification'));assert.equal(await p.locator('#edition-te button.coming-soon').count(),0);await focused(p,p.locator('[data-school-variant="bilingual"]'));assert.equal(await p.locator('#edition-bilingual button.coming-soon').count(),25);
  await p.goto(base+school+'class-10/mathematics/');await focused(p,p.locator('[data-school-variant="bilingual"]'));assert.equal(await p.locator('#edition-bilingual button.coming-soon').count(),15);await pc.close();
  // Actual student journey, study buttons and medium switch at every viewport.
  for(const opts of [
    {viewport:{width:1366,height:768}},
    {viewport:{width:1024,height:600}},
    {viewport:{width:390,height:844},isMobile:true,hasTouch:true},
    {viewport:{width:320,height:640},isMobile:true,hasTouch:true},
    {viewport:{width:1024,height:768},isMobile:true,hasTouch:true}
  ]){
   const c=await context(opts),p=await c.newPage();p.setDefaultTimeout(6000);
   await p.goto(base+'/');await overflow(p);await focused(p,p.locator('#subjects a.programme-card[href="'+school+'"]'));await p.waitForURL(base+school);
   await focused(p,p.locator('.school-classes a[href="'+school+'class-7/"]'));await p.waitForURL(base+school+'class-7/');
   await focused(p,p.locator('.school-subjects a[href="'+maths+'"]'));await p.waitForURL(base+maths);await overflow(p);
   const cols=await p.locator('.school-dashboard').evaluate(e=>getComputedStyle(e).gridTemplateColumns.split(' ').length);
   const expected=opts.hasTouch||opts.viewport.width<=780?1:2;assert.equal(cols,expected,'PC/touch chapter layout '+label(p));
   const listCols=await p.locator('.days-list').evaluate(e=>getComputedStyle(e).gridTemplateColumns.split(' ').length);assert.equal(listCols,1);
   for(const n of [1,2]){
    const lesson=maths+'lesson-0'+n+'/';
    await p.goto(base+maths);const panel=await showPanel(p);
    assert.equal(await panel.locator('#edition-en button.coming-soon').count(),13);
    await focused(p,panel.locator('#edition-en a[href="'+lesson+'en/"]'));await p.waitForURL(base+lesson+'en/');
    for(const lang of ['en','te']){
     if(lang==='te'){const english=p.locator('.mediums a[href="'+lesson+'en/"]'),telugu=p.locator('.mediums a[href="'+lesson+'te/"]');await english.focus();await p.keyboard.press('Tab');assert(await telugu.evaluate(e=>document.activeElement===e),'Medium Tab order '+label(p));await p.keyboard.press('Enter');await p.waitForURL(base+lesson+'te/');}
     assert.equal(await p.locator('html').getAttribute('lang'),lang);assert.equal(await p.locator('.mediums [aria-current=page]').getAttribute('href'),lesson+lang+'/');
     assert(await p.locator('#master_notes').isVisible());assert(!await p.locator('#mcq_practice').isVisible());
     if(lang==='te')assert((await p.locator('h1').innerText()).includes(nativeTitles[n]));
     await checkMath(p,p.locator('#master_notes math').first(),'MathML');
     if(n===2)await checkMath(p,p.locator('#master_notes math:has(mfrac)').first(),'fraction MathML');
     await choose(p,'mcq_practice');const mcq=p.locator('#mcq_practice article[data-question-type=mcq]').first();
     assert.equal(await mcq.locator('.study-option').count(),4);assert.equal(await mcq.locator('.study-explanation').count(),4);assert(await mcq.locator('.study-answer strong').isVisible());
     await choose(p,'fill_in_the_blanks');assert(await p.locator('#fill_in_the_blanks .study-answer strong').first().isVisible());
     await choose(p,'lesson_test');const key=p.locator('.test-answer-key'),summary=key.locator('summary');assert.equal(await key.evaluate(e=>e.open),false);await focused(p,summary);assert.equal(await key.evaluate(e=>e.open),true);await focused(p,summary,'Space');assert.equal(await key.evaluate(e=>e.open),false);await overflow(p);
     await choose(p,'master_notes');await p.evaluate(()=>window.scrollTo(0,1500));const top=p.locator('#gg-back-to-top');await top.waitFor({state:'visible'});await top.click();await p.waitForFunction(()=>window.scrollY<10,{},{timeout:4000});assert(!(await top.isVisible()));
    }
    console.log('PASS TG school actual Chromium both media chapter '+n+' '+label(p));
   }
   await c.close();
  }
  // Selection controls remain open for the next unselected level, but the
  // selected level auto-collapses after five seconds with a one-second slide.
  for(const opts of [{viewport:{width:1366,height:768}},{viewport:{width:390,height:844},isMobile:true,hasTouch:true}]){
   const c=await context(opts),p=await c.newPage();await p.goto(base+school);
   const ctl=kind=>p.locator('[data-school-selection="'+kind+'"] .school-selection-toggle');
   const pane=kind=>p.locator('#school-'+kind+'-panel');
   await p.waitForTimeout(6200);
   assert.equal(await ctl('classes').getAttribute('aria-expanded'),'true','Unselected classes hidden');
   assert(await pane('classes').isVisible());
   await focused(p,ctl('classes'));await pane('classes').waitFor({state:'hidden',timeout:2500});
   assert.equal(await ctl('classes').innerText(),'Show classes');
   await focused(p,ctl('classes'),'Space');await pane('classes').waitFor({state:'visible',timeout:2500});
   await focused(p,p.locator('.school-classes a[href="'+school+'class-7/"]'));await p.waitForURL(base+school+'class-7/');
   await p.waitForTimeout(6200);
   assert.equal(await ctl('classes').getAttribute('aria-expanded'),'false');
   assert.equal(await ctl('subjects').getAttribute('aria-expanded'),'true','Unselected subjects hidden');
   await focused(p,p.locator('.school-subjects a[href="'+maths+'"]'));await p.waitForURL(base+maths);
   let start=Date.now();
   await p.getByRole('button',{name:'Show subjects',exact:true}).waitFor({state:'visible',timeout:8000});
   assert(Date.now()-start>=4500,'Selected subject collapsed early');
   assert.equal(await pane('subjects').evaluate(e=>getComputedStyle(e).transitionDuration),'1s, 1s');
   await pane('subjects').waitFor({state:'hidden',timeout:2500});
   assert.equal(await ctl('classes').getAttribute('aria-expanded'),'false');
   for(const kind of ['classes','subjects']){
    assert(await ctl(kind).evaluate(e=>{let s=getComputedStyle(e);return s.color==='rgb(17, 17, 17)'&&['rgb(255, 223, 87)','rgb(255, 207, 50)'].includes(s.backgroundColor)}));
    await focused(p,ctl(kind));await pane(kind).waitFor({state:'visible',timeout:2500});
   }
   await p.waitForTimeout(6200);
   for(const kind of ['classes','subjects'])assert.equal(await ctl(kind).getAttribute('aria-expanded'),'true','Manual reopen not retained');
   await overflow(p);await c.close();
   console.log('PASS selected/unselected class and subject collapse '+opts.viewport.width);
  }
  // Real elapsed auto-hide and 1s slide on desktop and wide touch desktop-mode.
  for(const opts of [{viewport:{width:1366,height:768}},{viewport:{width:1024,height:768},isMobile:true,hasTouch:true}]){
   const c=await context(opts),p=await c.newPage();let at=Date.now();await p.goto(base+maths+'lesson-01/en/');
   const toggle=p.locator('#gg-sidebar-toggle'),panel=p.locator('#gg-days-panel'),d=p.locator('.school-dashboard');
   assert.equal(await toggle.getAttribute('aria-expanded'),'true');assert(await panel.isVisible());
   await p.getByRole('button',{name:'Show chapters',exact:true}).waitFor({state:'visible',timeout:8000});
   assert(Date.now()-at>=4700,'Auto-hide started before five seconds');
   assert(await d.evaluate(e=>e.classList.contains('gg-sidebar-transition')),'Missing 1s transition');
   assert.equal(await d.evaluate(e=>getComputedStyle(e).transitionDuration),'1s, 1s');
   await panel.waitFor({state:'hidden',timeout:2500});
   assert(await toggle.evaluate(e=>{const s=getComputedStyle(e);return s.color==='rgb(17, 17, 17)'&&['rgb(255, 223, 87)','rgb(255, 207, 50)'].includes(s.backgroundColor)}),'Collapsed control must be yellow/black');
   await toggle.click();await panel.waitFor({state:'visible',timeout:3000});await p.waitForFunction(()=>!document.querySelector('.school-dashboard').classList.contains('gg-sidebar-motion'));
   assert.equal(await toggle.getAttribute('aria-expanded'),'true');await overflow(p);
   console.log('PASS real 5s chapter auto-hide, 1s transition and Show chapters '+label(p));await c.close();
  }
 }finally{if(browser)await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
