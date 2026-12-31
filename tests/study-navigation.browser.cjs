/* Exercise the shared day-list navigation on the real dashboard entry points.
 * All non-local requests are blocked: no advertising/affiliate calls. */
const { chromium }=require('playwright');
const fs=require('node:fs'),path=require('node:path'),http=require('node:http'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..');
const mime={'.html':'text/html; charset=utf-8','.css':'text/css','.js':'text/javascript','.json':'application/json','.webp':'image/webp','.jpg':'image/jpeg','.png':'image/png','.svg':'image/svg+xml'};
const server=http.createServer((req,res)=>{
  let file=path.resolve(root,'.'+decodeURIComponent(new URL(req.url,'http://localhost').pathname));
  if(!file.startsWith(root+path.sep))return res.writeHead(403).end();
  if(fs.existsSync(file)&&fs.statSync(file).isDirectory())file=path.join(file,'index.html');
  fs.readFile(file,(err,buffer)=>err?res.writeHead(404).end():res.writeHead(200,{'content-type':mime[path.extname(file)]||'application/octet-stream'}).end(buffer));
});
const subjects=['/education/telangana-history-geography/','/education/computer-science/','education/dyeo/index.html'];
(async()=>{
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  const base='http://127.0.0.1:'+server.address().port;
  let browser;
  try{
    browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_EXECUTABLE ? {executablePath:process.env.CHROMIUM_EXECUTABLE} : {})});
    async function open(subject,options={},controlled=true){
      const context=await browser.newContext({viewport:{width:1366,height:900},...options});
      await context.route('**/*',r=>new URL(r.request().url()).origin===base?r.continue():r.abort());
      const page=await context.newPage();
      await page.goto(base+'/index.html');
      if(controlled){
        const start=new Date('2026-01-01T00:00:00Z');
        await page.clock.install({time:start});
        await page.clock.pauseAt(new Date(start.getTime()+1000));
      }
      const anchor=page.locator('#subjects a.programme-card[href="'+subject+'"]');
      await anchor.click();
      await page.waitForURL(base+'/'+subject.replace(/^\//,''));
      const panel=page.locator('#gg-days-panel'),toggle=page.locator('#gg-sidebar-toggle'),dashboard=page.locator('.dashboard');
      await toggle.waitFor();
      assert(await page.locator('link[href="/education/shared/assets/study-navigation.css?v=20261231-2"]').count());
      assert(await page.locator('script[src="/education/shared/assets/study-navigation.js?v=20261231-2"]').count());
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),'No horizontal overflow on initial open');
      async function state(expanded){
        assert.equal(await toggle.getAttribute('aria-expanded'),String(expanded));
        assert.equal(await toggle.textContent(),expanded?'Hide study days':'Show study days');
        assert.equal(await panel.isVisible(),expanded);
        assert.equal(await dashboard.evaluate(e=>e.classList.contains('gg-sidebar-hidden')),!expanded);
      }
      await state(true);
      return {context,page,panel,toggle,dashboard,state};
    }
    for(const subject of subjects){
      const {context,page,toggle,dashboard,state}=await open(subject);
      assert(await page.evaluate(()=>matchMedia('(min-width:781px) and (hover:hover) and (pointer:fine)').matches));
      assert.equal(await dashboard.evaluate(e=>getComputedStyle(e).gridTemplateColumns.split(' ').length),2);
      await page.clock.fastForward(4999);await state(true);
      await page.clock.fastForward(1);await state(false);
      assert.equal(await dashboard.evaluate(e=>getComputedStyle(e).gridTemplateColumns.split(' ').length),1);
      assert.deepEqual(await toggle.evaluate(e=>{const s=getComputedStyle(e);return [s.backgroundColor,s.color]}),['rgb(255, 223, 87)','rgb(17, 17, 17)']);
      if(subject.includes('telangana')){
        const maps=page.locator('.gg-maps-link');assert(await maps.isVisible());
        const a=await toggle.boundingBox(),b=await maps.boundingBox();
        assert(Math.abs(a.y-b.y)<2&&Math.abs(a.height-b.height)<2&&b.x>a.x+a.width,'Maps must remain aligned directly to the right of highlighted toggle');
      }
      await toggle.click();await state(true);
      await page.clock.fastForward(10000);await state(true);
      // A real day link is still usable after reopening.
      const day=page.locator('#gg-days-panel a.day-button[data-day="2"]');
      const target=await day.evaluate(e=>e.href);await day.click();
      assert.equal(await day.getAttribute('aria-current'),'page');
      const fullPage=page.locator('#dayPageLink');
      assert.equal(await fullPage.evaluate(e=>e.href),target);
      await fullPage.click();
      await page.waitForURL(target);
      assert.equal(await page.locator('main h1').count(),1);
      await context.close();
      console.log('PASS desktop dashboard: '+subject+' initial open, 5 seconds, yellow/black, reopened, day link');
    }
    // A focused, clicked/pressed or scrolled day list must never close under the reader.
    for(const action of ['focus','pointer','wheel']){
      const {context,page,panel,state}=await open(subjects[0]);
      const day=panel.locator('a.day-button').first();
      await day.scrollIntoViewIfNeeded();
      const event={focus:'focusin',pointer:'pointerdown',wheel:'wheel'}[action];
      await panel.evaluate((el,type)=>el.addEventListener(type,()=>{window.__studyInteraction=type},{once:true}),event);
      if(action==='focus')await day.focus();
      else if(action==='pointer'){
        const r=await day.boundingBox();await page.mouse.move(r.x+r.width/2,r.y+r.height/2);await page.mouse.down();
      }else{
        const r=await day.boundingBox();await page.mouse.move(r.x+r.width/2,r.y+r.height/2);await page.mouse.wheel(0,80);
      }
      await page.waitForTimeout(100); // Wheel events are dispatched asynchronously by Chromium.
      assert.equal(await page.evaluate(()=>window.__studyInteraction),event,action+' interaction must reach the day panel');
      await page.clock.fastForward(5000);await state(true);
      console.log('PASS interaction: '+action);
      if(action==='pointer')await page.mouse.up();
      await context.close();
    }
    for(const subject of subjects) for(const options of [
      {viewport:{width:375,height:812},isMobile:true,hasTouch:true},
      {viewport:{width:980,height:768},isMobile:true,hasTouch:true},
      {viewport:{width:1024,height:768},hasTouch:true},
      {viewport:{width:768,height:1024}}
    ]){
      const {context,page,toggle,dashboard,state}=await open(subject,options);
      assert.equal(await page.evaluate(()=>matchMedia('(min-width:781px) and (hover:hover) and (pointer:fine)').matches),false);
      await page.clock.fastForward(4999);await state(true);
      await page.clock.fastForward(1);await state(false);
      assert.deepEqual(await toggle.evaluate(e=>{const s=getComputedStyle(e);return [s.backgroundColor,s.color]}),['rgb(255, 223, 87)','rgb(17, 17, 17)']);
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),'No horizontal overflow when collapsed');
      assert.equal(await dashboard.evaluate(e=>getComputedStyle(e).gridTemplateColumns.split(' ').length),1);
      if(subject.includes('telangana')){
        const maps=page.locator('.gg-maps-link');
        assert(await maps.isVisible());
        const a=await toggle.boundingBox(),b=await maps.boundingBox();
        assert(Math.abs(a.y-b.y)<2&&Math.abs(a.height-b.height)<2&&b.x>a.x+a.width,'Maps remain aligned beside Show study days');
      }
      await toggle.click();await state(true);
      await page.clock.fastForward(10000);await state(true);
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),'No horizontal overflow when reopened');
      await context.close();
      console.log('PASS touch/narrow dashboard '+subject+' at '+options.viewport.width+'px');
    }
    const resized=await open(subjects[0]);
    await resized.page.setViewportSize({width:768,height:900});
    await resized.page.clock.fastForward(5000);await resized.state(false);
    await resized.context.close();
    // Real elapsed-time smoke test, in addition to deterministic boundary checks.
    const real=await open(subjects[0],{},false);
    await real.panel.waitFor({state:'hidden',timeout:7500});await real.state(false);
    await real.context.close();
    console.log('PASS focus, pointer, wheel, phone, touch tablet, narrow desktop, resize and real elapsed timer.');
  }finally{if(browser)await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exitCode=1;server.close();});
