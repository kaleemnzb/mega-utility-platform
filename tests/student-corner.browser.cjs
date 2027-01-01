/* Dedicated actual-browser gate for the two-chapter school pilot.
 * Uses the already-installed standard CI Playwright Chromium; no external requests. */
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const http=require('node:http');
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
  await new Promise(r=>server.listen(0,'127.0.0.1',r));
  const base='http://127.0.0.1:'+server.address().port;
  const browserPath=chromium.executablePath();
  assert(fs.existsSync(browserPath),'Supported Playwright Chromium is not installed; browser validation must remain pending.');
  browser=await chromium.launch({headless:true,executablePath:browserPath});
  const context=await browser.newContext();
  await context.route('**/*',r=>new URL(r.request().url()).origin===base?r.continue():r.abort());
  const p=await context.newPage();
  p.setDefaultTimeout(5000);
  const label=()=>p.viewportSize().width+'×'+p.viewportSize().height+' '+new URL(p.url()).pathname;
  const overflow=async()=>{
   const sizes=await p.evaluate(()=>({document:document.documentElement.scrollWidth,viewport:innerWidth}));
   assert(sizes.document<=sizes.viewport+3,'Horizontal overflow: '+label()+' scrollWidth='+sizes.document+' viewport='+sizes.viewport);
  };
  async function focused(locator,key='Enter'){
   await locator.focus();
   assert(await locator.evaluate(e=>document.activeElement===e),'Element cannot receive keyboard focus: '+label());
   await p.keyboard.press(key);
  }
  async function checkMath(locator,kind){
   assert(await locator.count()>0,'Missing '+kind+': '+label());
   await locator.scrollIntoViewIfNeeded();
   const m=await locator.evaluate(e=>{
    const b=e.getBoundingClientRect(),style=getComputedStyle(e);
    return {namespace:e.namespaceURI,width:b.width,height:b.height,display:style.display,visibility:style.visibility,
            elements:e.querySelectorAll('mi,mn,mo,mfrac,mrow').length};
   });
   assert(m.namespace==='http://www.w3.org/1998/Math/MathML'&&m.width>0&&m.height>0&&m.display!=='none'&&m.visibility!=='hidden'&&m.elements>0,
          'Native '+kind+' not laid out: '+label()+' '+JSON.stringify(m));
  }
  const school='/education/student-corner/',maths=school+'class-7/mathematics/';
  const nativeTitles={1:'పూర్ణ సంఖ్యలు',2:'భిన్నాలు, దశాంశాలు మరియు అకరణీయ సంఖ్యలు'};
  for(const [width,height] of [[1366,768],[1024,600],[390,844],[320,640]]){
   await p.setViewportSize({width,height});
   await p.goto(base+'/');await overflow();
   await focused(p.locator('a[href="'+school+'"]'));await p.waitForURL(base+school);await overflow();
   await focused(p.locator('main a[href="'+school+'class-7/"]'));await p.waitForURL(base+school+'class-7/');await overflow();
   await focused(p.locator('main a[href="'+maths+'"]'));await p.waitForURL(base+maths);await overflow();
   for(const n of [1,2]){
    const lesson=maths+'lesson-0'+n+'/';
    await p.goto(base+maths);await focused(p.locator('main a[href="'+lesson+'"]'));await p.waitForURL(base+lesson);await overflow();
    await focused(p.locator('main a[href="'+lesson+'en/"]'));await p.waitForURL(base+lesson+'en/');
    for(const lang of ['en','te']){
     if(lang==='te'){
      const english=p.locator('.mediums a[href="'+lesson+'en/"]'),telugu=p.locator('.mediums a[href="'+lesson+'te/"]');
      await english.focus();await p.keyboard.press('Tab');
      assert(await telugu.evaluate(e=>document.activeElement===e),'Medium toggle Tab order wrong: '+label());
      await p.keyboard.press('Enter');await p.waitForURL(base+lesson+'te/');
     }
     assert.equal(await p.locator('html').getAttribute('lang'),lang,'Document language: '+label());
     assert.equal(await p.locator('.mediums [aria-current=page]').getAttribute('href'),lesson+lang+'/','Selected medium: '+label());
     await p.evaluate(()=>document.fonts.ready);
     const heading=p.locator('h1');
     assert(await heading.isVisible(),'Lesson heading hidden: '+label());
     if(lang==='te')assert((await heading.innerText()).includes(nativeTitles[n]),'Official Telugu heading missing: '+label());
     await overflow();
     await focused(p.locator('a[href="#mcq_practice"]'));
     await p.waitForURL(base+lesson+lang+'/#mcq_practice');
     const mcq=p.locator('#mcq_practice article[data-question-type=mcq]').first();
     assert.equal(await mcq.locator('.study-option').count(),4,'Four MCQ options: '+label());
     assert.equal(await mcq.locator('.study-explanation').count(),4,'Four MCQ rationales: '+label());
     assert(await mcq.locator('.study-answer strong').isVisible(),'Bold correct answer hidden: '+label());
     await checkMath(p.locator('math').first(),'MathML');
     if(n===2)await checkMath(p.locator('math:has(mfrac)').first(),'fraction MathML');
     await focused(p.locator('a[href="#lesson_test"]'));
     await p.waitForURL(base+lesson+lang+'/#lesson_test');
     const key=p.locator('.test-answer-key'),summary=key.locator('summary');
     assert.equal(await key.evaluate(e=>e.open),false,'Test key not initially collapsed: '+label());
     await focused(summary);assert.equal(await key.evaluate(e=>e.open),true,'Enter did not open test answer key: '+label());
     await focused(summary,'Space');assert.equal(await key.evaluate(e=>e.open),false,'Space did not close test answer key: '+label());
     await overflow();
    }
    console.log('PASS actual Chromium Chapter',n,'both media',width+'×'+height,'keyboard, MCQ, MathML, test key, overflow');
   }
  }
 }finally{if(browser)await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
