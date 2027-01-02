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

    // Consistent readability for four established programmes: dashboard and
    // standalone reading, including existing Telugu translations.
    for(const width of [390,1366]){
      const ctx=await browser.newContext({viewport:{width,height:900},isMobile:width===390,hasTouch:width===390});
      await ctx.route('**/*',r=>new URL(r.request().url()).origin===base?r.continue():r.abort());
      const page=await ctx.newPage();
      for (const programme of ['hindi-sahitya','computer-science','dyeo','telangana-history-geography']) {
        await page.goto(base+'/education/'+programme+'/');
        await page.waitForFunction(()=>document.querySelector('#readingBody.reading-normalized')?.querySelector('p,li,table'));
        const dashboardSize=await page.locator('#readingBody').evaluate(e=>parseFloat(getComputedStyle(e).fontSize));
        assert(Math.abs(dashboardSize-Math.min(20,Math.max(18,width*.011+3)))<.1,programme+' dashboard text has increased by 3px');
        assert.equal(await page.locator('#readingBody').evaluate(e=>getComputedStyle(e).getPropertyValue('--education-compact-table-size').trim()),'18px',programme+' dashboard tables');
        assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),programme+' dashboard fits viewport');
      }
      for(const [route,size,table] of [
        ['/education/hindi-sahitya/day-01/',21,19],
        ['/education/hindi-sahitya/day-30/',21,19],
        ['/education/hindi-sahitya/day-60/',21,19],
        ['/education/computer-science/day-30/',21,19],
        ['/education/dyeo/day-01/',21,19],
        ['/education/dyeo/day-01/te/',21,19],
        ['/education/telangana-history-geography/day-23/',21,19],
        ['/education/telangana-history-geography/day-01/te/',21,19]
      ]){
        await page.goto(base+route);
        const part=page.locator('.source-part').first();
        assert.equal(await part.evaluate(e=>parseFloat(getComputedStyle(e).fontSize)),size,route+' reading size');
        const tbl=page.locator('.source-part table').first();
        if(await tbl.count())assert.equal(await tbl.evaluate(e=>parseFloat(getComputedStyle(e).fontSize)),table,route+' table size');
        assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),route+' fits viewport');
      }
      await ctx.close();
      console.log('PASS consistent academic reading sizes at '+width+'px');
    }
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
      assert(await page.locator('link[href="/education/shared/assets/study-navigation.css?v=20261231-5"]').count());
      assert(await page.locator('script[src="/education/shared/assets/study-navigation.js?v=20261231-3"]').count());
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),'No horizontal overflow on initial open');
      async function dayColumns(){
        const expected=await page.evaluate(()=>matchMedia('(min-width:1100px) and (hover:hover) and (pointer:fine)').matches?2:1);
        const readGeometry=()=>panel.locator('.days-list').evaluate((list,cols)=>{
          const rows=[...list.querySelectorAll('a.day-button')],rects=rows.map(row=>row.getBoundingClientRect());
          const ordered=rects.every((r,i)=>{
            const first=rects[i%cols],prevRow=i>=cols?rects[i-cols]:null;
            return Math.abs(r.x-first.x)<1&&Math.abs(r.width-first.width)<1&&(!prevRow||r.top>=prevRow.bottom-1)
              &&(i%cols===0||Math.abs(r.top-rects[i-1].top)<1&&r.left>=rects[i-1].right);
          });
          const minCardWidth=Math.min(...rects.map(r=>r.width)),study=document.querySelector('.study-panel')?.getBoundingClientRect();
          const textFits=rows.every(row=>[...row.querySelectorAll('.gg-day-number,.gg-day-topic')].every(e=>e.scrollWidth<=e.clientWidth+2));
          return {count:rows.length,ordered,cols:getComputedStyle(list).gridTemplateColumns.split(' ').length,
            verticalScroll:list.scrollHeight>list.clientHeight,overflowX:list.scrollWidth>list.clientWidth+2,
            clientWidth:list.clientWidth,scrollWidth:list.scrollWidth,minCardWidth,studyWidth:study?.width,textFits,
            firstHref:rows[0].getAttribute('href'),lastHref:rows[rows.length-1].getAttribute('href')};
        },expected);
        let geometry=await readGeometry();
        // A simulated JS clock may finish before Chromium paints the final grid track.
        for(let i=0;i<15&&(geometry.overflowX||geometry.minCardWidth<(expected===2?140:100)||!geometry.textFits);i++){
          await page.waitForTimeout(100);
          geometry=await readGeometry();
        }
        assert(geometry.count>1 && geometry.ordered && geometry.cols===expected && geometry.verticalScroll && !geometry.overflowX
          && geometry.minCardWidth>=(expected===2?140:100) && geometry.textFits && (expected===1||geometry.studyWidth>=550),
          'Study days must match the accessible desktop/touch column layout: '+JSON.stringify({expected,...geometry}));
        assert(geometry.firstHref.includes('day-01')&&geometry.lastHref.includes('day-'+String(geometry.count).padStart(2,'0')));
      }
      async function state(expanded){
        assert.equal(await toggle.getAttribute('aria-expanded'),String(expanded));
        assert.equal(await toggle.textContent(),expanded?'Hide study days':'Show study days');
        assert.equal(await panel.evaluate(e=>e.hidden),!expanded);
        if(expanded)await panel.waitFor({state:'visible',timeout:2500});
        assert.equal(await panel.isVisible(),expanded);
        assert.equal(await dashboard.evaluate(e=>e.classList.contains('gg-sidebar-hidden')),!expanded);
        assert.equal(await panel.evaluate(e=>e.inert),!expanded);
        assert.equal(await dashboard.evaluate(e=>e.classList.contains('gg-sidebar-motion')),false);
        if(expanded)await dayColumns();
      }
      async function moving(closing){
        assert.equal(await toggle.getAttribute('aria-expanded'),String(!closing));
        assert.equal(await toggle.textContent(),closing?'Show study days':'Hide study days');
        assert.equal(await panel.evaluate(e=>e.hidden),false);
        assert.equal(await panel.evaluate(e=>e.inert),closing);
        assert.equal(await dashboard.evaluate(e=>e.classList.contains('gg-sidebar-motion')),true);
        assert.equal(await dashboard.evaluate(e=>e.classList.contains('gg-sidebar-closing')),closing);
        assert.equal(await dashboard.evaluate(e=>getComputedStyle(e).transitionDuration),'1s, 1s');
      }
      await state(true);
      return {context,page,panel,toggle,dashboard,state,moving};
    }
    for(const subject of subjects){
      const {context,page,toggle,dashboard,state,moving}=await open(subject);
      assert(await page.evaluate(()=>matchMedia('(min-width:781px) and (hover:hover) and (pointer:fine)').matches));
      assert.equal(await dashboard.evaluate(e=>getComputedStyle(e).gridTemplateColumns.split(' ').length),2);
      await page.clock.fastForward(4999);await state(true);
      await page.clock.fastForward(1);await moving(true);
      await page.clock.fastForward(999);await moving(true);
      await page.clock.fastForward(1);await state(false);
      assert.equal(await dashboard.evaluate(e=>getComputedStyle(e).gridTemplateColumns.split(' ').length),1);
      assert(await toggle.evaluate(e=>{const s=getComputedStyle(e);return s.color==='rgb(17, 17, 17)'&&s.backgroundColor===(e.matches(':hover')?'rgb(255, 207, 50)':'rgb(255, 223, 87)');}), 'Collapsed toggle must have the correct yellow/black normal or hover colors');
      if(subject.includes('telangana')){
        const maps=page.locator('.gg-maps-link');assert(await maps.isVisible());
        const a=await toggle.boundingBox(),b=await maps.boundingBox();
        assert(Math.abs(a.y-b.y)<2&&Math.abs(a.height-b.height)<2&&b.x>a.x+a.width,'Maps must remain aligned directly to the right of highlighted toggle');
      }
      await toggle.click();await moving(false);
      await page.clock.fastForward(1000);await state(true);
      await page.clock.fastForward(10000);await state(true);
      const firstDay=page.locator('#gg-days-panel a.day-button[data-day="1"]');
      const secondDay=page.locator('#gg-days-panel a.day-button[data-day="2"]');
      await firstDay.focus();await page.keyboard.press('Tab');
      assert(await secondDay.evaluate(e=>document.activeElement===e),'Day links remain keyboard navigable in numerical order');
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
      {viewport:{width:1366,height:900},hasTouch:true},
      {viewport:{width:768,height:1024}}
    ]){
      const {context,page,toggle,dashboard,state,moving}=await open(subject,options);
      assert.equal(await page.evaluate(()=>matchMedia('(min-width:781px) and (hover:hover) and (pointer:fine)').matches),false);
      await page.clock.fastForward(4999);await state(true);
      await page.clock.fastForward(1);await moving(true);
      await page.clock.fastForward(999);await moving(true);
      await page.clock.fastForward(1);await state(false);
      assert(await toggle.evaluate(e=>{const s=getComputedStyle(e);return s.color==='rgb(17, 17, 17)'&&s.backgroundColor===(e.matches(':hover')?'rgb(255, 207, 50)':'rgb(255, 223, 87)');}), 'Collapsed toggle must have the correct yellow/black normal or hover colors');
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),'No horizontal overflow when collapsed');
      assert.equal(await dashboard.evaluate(e=>getComputedStyle(e).gridTemplateColumns.split(' ').length),1);
      if(subject.includes('telangana')){
        const maps=page.locator('.gg-maps-link');
        assert(await maps.isVisible());
        const a=await toggle.boundingBox(),b=await maps.boundingBox();
        assert(Math.abs(a.y-b.y)<2&&Math.abs(a.height-b.height)<2&&b.x>a.x+a.width,'Maps remain aligned beside Show study days');
      }
      await toggle.click();await moving(false);
      await page.clock.fastForward(1000);await state(true);
      await page.clock.fastForward(10000);await state(true);
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),'No horizontal overflow when reopened');
      await context.close();
      console.log('PASS touch/narrow dashboard '+subject+' at '+options.viewport.width+'px');
    }
    // Narrow desktop still needs readable one-column cards; test the PC breakpoint.
    for(const subject of subjects) for(const width of [1024,1100,1536]){
      const edge=await open(subject,{viewport:{width,height:900}});
      assert.equal(await edge.dashboard.evaluate(e=>getComputedStyle(e).gridTemplateColumns.split(' ').length),2);
      await edge.page.clock.fastForward(5000);await edge.moving(true);
      await edge.page.clock.fastForward(1000);await edge.state(false);
      await edge.toggle.click();await edge.page.clock.fastForward(1000);await edge.state(true);
      assert(await edge.page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3));
      await edge.context.close();
      console.log('PASS fine-pointer PC '+subject+' '+width+'px adaptive columns');
    }
    const resized=await open(subjects[0]);
    await resized.page.setViewportSize({width:768,height:900});
    await resized.page.clock.fastForward(5000);await resized.moving(true);
    await resized.page.clock.fastForward(1000);await resized.state(false);
    await resized.context.close();
    // Reduced-motion users retain the original instantaneous collapse/reopen.
    for(const subject of subjects){
      const reduced=await open(subject,{reducedMotion:'reduce'});
      await reduced.page.clock.fastForward(4999);await reduced.state(true);
      await reduced.page.clock.fastForward(1);await reduced.state(false);
      await reduced.toggle.click();await reduced.state(true);
      await reduced.page.clock.fastForward(10000);await reduced.state(true);
      await reduced.context.close();
    }
    const race=await open(subjects[0]);
    await race.page.clock.fastForward(5000);await race.moving(true);
    await race.page.clock.fastForward(250);
    await race.toggle.click();await race.moving(false);
    await race.page.clock.fastForward(250);
    await race.toggle.click();await race.moving(true);
    await race.page.clock.fastForward(1000);await race.state(false);
    await race.toggle.click();await race.moving(false);
    await race.page.clock.fastForward(1000);await race.state(true);
    await race.page.clock.fastForward(10000);await race.state(true);
    await race.context.close();
    const changed=await open(subjects[0]);
    await changed.page.clock.fastForward(5250);await changed.moving(true);
    await changed.page.emulateMedia({reducedMotion:'reduce'});
    await changed.panel.waitFor({state:'hidden'});await changed.state(false);
    await changed.context.close();

    // Actual elapsed-time/geometry tests for every dashboard on PC, regular phone,
    // and wide touch "desktop site" phone. No simulated CSS clock here.
    for(const subject of subjects) for(const options of [
      {viewport:{width:1366,height:900}},
      {viewport:{width:375,height:812},isMobile:true,hasTouch:true},
      {viewport:{width:980,height:768},isMobile:true,hasTouch:true}
    ]){
      const real=await open(subject,options,false);
      const {context,page,panel,toggle,state}=real;
      const desktop=await page.evaluate(()=>matchMedia('(min-width:781px) and (hover:hover) and (pointer:fine)').matches);
      const read=()=>panel.evaluate((e,isDesktop)=>{
        const r=e.getBoundingClientRect(),s=getComputedStyle(e);
        return {size:isDesktop?r.width:r.height,opacity:Number(s.opacity),hidden:e.hidden,
          time:performance.now(),overflow:document.documentElement.scrollWidth>innerWidth+3};
      },desktop);
      const before=await read();
      assert(before.size>100&&!before.overflow);
      // Detect the real start and end of the animation via the actual DOM mutations.
      await page.evaluate(()=>{
        const b=document.querySelector('#gg-sidebar-toggle'),p=document.querySelector('#gg-days-panel');
        window.__collapseStart=window.__collapseEnd=null;
        new MutationObserver(()=>{if(b.getAttribute('aria-expanded')==='false'&&window.__collapseStart===null)window.__collapseStart=performance.now();})
          .observe(b,{attributes:true,attributeFilter:['aria-expanded']});
        new MutationObserver(()=>{if(p.hidden&&window.__collapseEnd===null)window.__collapseEnd=performance.now();})
          .observe(p,{attributes:true,attributeFilter:['hidden']});
      });
      await page.getByRole('button',{name:'Show study days',exact:true}).waitFor({state:'visible',timeout:7500});
      await page.waitForTimeout(350);
      const mid=await read();
      assert(!mid.hidden && mid.size>0 && mid.size<before.size-1 && mid.opacity>0 && mid.opacity<1 && !mid.overflow,
        'Panel must be visibly partway through the slide: '+JSON.stringify({before,mid,desktop,subject}));
      await panel.waitFor({state:'hidden',timeout:2000});await state(false);
      const times=await page.evaluate(()=>[window.__collapseStart,window.__collapseEnd]);
      assert(times[0]>=4900 && times[1]-times[0]>=900 && times[1]-times[0]<=1300,
        'Real animation should start after 5 sec and last 1 sec: '+JSON.stringify(times));
      await toggle.click();
      await page.waitForTimeout(350);
      const opening=await read();
      assert(!opening.hidden && opening.size>0 && opening.size<before.size-1 && opening.opacity>0 && opening.opacity<1 && !opening.overflow,
        'Manual reopening should be visibly partway through the reverse slide: '+JSON.stringify({before,opening,desktop,subject}));
      await page.waitForTimeout(800);await state(true);
      const after=await read();
      assert(Math.abs(after.size-before.size)<3&&!after.overflow);
      if(subject.includes('telangana')){
        const maps=page.locator('.gg-maps-link'),a=await toggle.boundingBox(),b=await maps.boundingBox();
        assert(Math.abs(a.y-b.y)<2&&Math.abs(a.height-b.height)<2&&b.x>a.x+a.width);
      }
      await context.close();
      console.log('PASS real '+subject+' '+options.viewport.width+'px: start '+Math.round(times[0])+'ms, duration '+Math.round(times[1]-times[0])+'ms, midpoint/reopen geometry, no overflow');
    }
    console.log('PASS readable two-column day lists on wide PCs and single-column on narrow/touch/phone dashboards; focus, pointer, wheel, resize, preference change, rapid reversal and real elapsed-time animation.');
  }finally{if(browser)await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exitCode=1;server.close();});
