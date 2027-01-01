/* Site-wide shared type and ordinary-copy deterrence. */
const {chromium}=require('playwright'),fs=require('node:fs'),path=require('node:path'),http=require('node:http'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..');
const walk=dir=>fs.readdirSync(dir,{withFileTypes:true}).flatMap(e=>e.isDirectory()?walk(path.join(dir,e.name)):[path.join(dir,e.name)]);
const pages=[...fs.readdirSync(root).filter(f=>f.endsWith('.html')).map(f=>path.join(root,f)),...walk(path.join(root,'education')).filter(f=>f.endsWith('.html'))];
for(const file of pages){
  const html=fs.readFileSync(file,'utf8');
  const head=html.split(/<\/head>/i)[0];
  // The retired homepage is a redirect, not a content page. Keep its destination
  // and indexing policy explicitly tested instead of loading unnecessary assets.
  if(file===path.join(root,'index_backup.html')){
    assert.match(head,/<meta name="robots" content="noindex,follow">/);
    assert.match(head,/<link rel="canonical" href="https:\/\/www\.gyangem\.com\/">/);
    assert.match(head,/<meta http-equiv="refresh" content="0;url=\/">/);
    assert.match(html,/<a href="\/">/);
    continue;
  }
  assert.match(head,/href="\/assets\/site-brand\.css"/,file);
  if(head.includes('gg-content-protection-js')){
    assert.match(head,/id="gg-content-protection-css"/,file);
  }else{
    assert.match(head,/href="\/assets\/site-protection\.css"/,file);
    assert.match(head,/src="\/assets\/site-protection\.js"/,file);
  }
}
console.log('Protection and branding coverage: '+(pages.length-1)+' static content pages; verified retired homepage redirect.');
const mime={'.html':'text/html; charset=utf-8','.css':'text/css','.js':'text/javascript','.json':'application/json','.jpg':'image/jpeg','.png':'image/png','.svg':'image/svg+xml'};
const server=http.createServer((req,res)=>{
  let file=path.resolve(root,'.'+decodeURIComponent(new URL(req.url,'http://localhost').pathname));
  if(!file.startsWith(root+path.sep))return res.writeHead(403).end();
  if(fs.existsSync(file)&&fs.statSync(file).isDirectory())file=path.join(file,'index.html');
  fs.readFile(file,(err,buffer)=>err?res.writeHead(404).end():res.writeHead(200,{'content-type':mime[path.extname(file)]||'application/octet-stream'}).end(buffer));
});
(async()=>{
 await new Promise(r=>server.listen(0,'127.0.0.1',r));
 const base='http://127.0.0.1:'+server.address().port;
 let browser;
 try{
  browser=await chromium.launch({headless:true});
  const context=await browser.newContext({viewport:{width:1366,height:768},colorScheme:'light'});
  await context.route('**/*',r=>{
    const url=new URL(r.request().url());
    if(url.origin===base)return r.continue();
    if(/jquery[-.]?[\d.]*\.min\.js/i.test(url.pathname))return r.fulfill({path:require.resolve('jquery/dist/jquery.min.js'),contentType:'application/javascript'});
    return r.abort();
  });
  const p=await context.newPage();
  const font=async(sel)=>p.locator(sel).first().evaluate(e=>parseFloat(getComputedStyle(e).fontSize));
  async function verifyProtection(selector){
    const result=await p.locator(selector).first().evaluate(e=>{
      const make=t=>new Event(t,{bubbles:true,cancelable:true});
      const events=['contextmenu','selectstart','copy'].map(t=>!e.dispatchEvent(make(t)));
      const input=document.createElement('textarea');input.value='Editable utility text';document.body.appendChild(input);
      input.focus();input.select();
      const editable=['contextmenu','selectstart','copy'].map(t=>input.dispatchEvent(make(t)));
      const select=getComputedStyle(e).userSelect,editSelect=getComputedStyle(input).userSelect;
      input.remove();return {events,editable,select,editSelect};
    });
    assert.deepEqual(result.events,[true,true,true],selector);
    assert.deepEqual(result.editable,[true,true,true],selector);
    assert.equal(result.select,'none',selector);
    assert.equal(result.editSelect,'text',selector);
  }
  const clamp=(min,value,max)=>Math.min(max,Math.max(min,value));
  async function fontNear(selector,expected){
    const actual=await font(selector);
    assert(Math.abs(actual-expected)<0.05,selector+' font expected '+expected+'px, got '+actual+'px');
  }
  for(const width of [1366,1024,980,768,375]){
    await p.setViewportSize({width,height:900});
    await p.goto(base+'/index.html');
    // Approved homepage-only responsive type and distinct subject/activity layout.
    await fontNear('header .brand-name',clamp(21,width*.02,28));
    await fontNear('header .brand-tag',10);
    await fontNear('#subjects .study-card h3',width<=480?22:clamp(18,width*.0155,25));
    await fontNear('#subjects .study-card p',clamp(14,width*.0115,17));
    await fontNear('#subjects .programme-label',11);
    await fontNear('.activity-copy h3',clamp(17,width*.0175,24));
    await fontNear('.activity-copy p',12);
    assert(await p.locator('link[href="/assets/homepage.css?v=20270101-1"]').count());
    const cardGeometry=await p.locator('#subjects .programme-card').evaluateAll(cards=>cards.map(card=>{
      const r=card.getBoundingClientRect(),h=card.querySelector('h3'),para=card.querySelector('p'),end=card.querySelector('.programme-end');
      const textContained=[h,para,end].every(e=>{const x=e.getBoundingClientRect();return x.left>=r.left-1&&x.right<=r.right+1&&x.bottom<=r.bottom+1&&e.scrollWidth<=e.clientWidth+2});
      return {x:r.x,y:r.y,w:r.width,textContained,title:parseFloat(getComputedStyle(h).fontSize),description:parseFloat(getComputedStyle(para).fontSize)};
    }));
    assert(cardGeometry.every(c=>c.textContained&&c.title>=(width<=480?22:18)&&c.description>=14),'All subject card text remains readable and contained');
    if(width>1170){
      assert(cardGeometry.every(c=>Math.abs(c.y-cardGeometry[0].y)<1&&Math.abs(c.w-cardGeometry[0].w)<1),'All six subject cards stay in the same horizontal row');
    }
    assert.equal(await p.locator('#subjects .programme-grid .programme-card').count(),6);
    assert.equal(await p.locator('.home-activities-section > .activity-grid > .activity-card').count(),2);
    assert.equal(await p.locator('.home-activities-section > .activity-grid + .home-trust-message').count(),1);
    assert.equal(await p.locator('.home-trust-message').count(),1);
    await fontNear('.home-trust-message',12);
    const columns=async selector=>p.locator(selector).evaluate(e=>getComputedStyle(e).gridTemplateColumns.split(' ').length);
    assert.equal(await columns('.programme-grid'),width<=480?1:width<=700?2:width<=1170?3:6);
    assert.equal(await columns('.activity-grid'),width<=700?1:2);
    const theme=await p.evaluate(()=>({body:getComputedStyle(document.body).backgroundColor,header:getComputedStyle(document.querySelector('.site-header')).backgroundColor,utility:getComputedStyle(document.querySelector('.utility-subject-card')).backgroundColor}));
    assert.deepEqual(theme,{body:'rgb(250, 246, 240)',header:'rgb(73, 51, 38)',utility:'rgb(232, 239, 226)'});
    await verifyProtection('#subjects .study-card h3');
    await verifyProtection('.activity-card h3');
    await verifyProtection('.marquee-tool');
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),'Home overflow '+width);
    await p.goto(base+'/brain-gym.html');
    assert.equal(await font('.game-info h2'),16);
    assert.equal(await font('.game-info p'),13);
    await verifyProtection('.game-info h2');
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),'Brain Gym overflow '+width);
    await p.goto(base+'/utility-tools.html');
    await p.locator('.tool-card').first().waitFor();
    assert.equal(await font('.tool-card h3'),width<=600?13:16);
    assert.equal(await font('.tool-card p'),12);
    await verifyProtection('.tool-card h3');
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),'Utility overflow '+width);
    await p.goto(base+'/education/telangana-history-geography/maps/index.html');
    assert.equal(await font('.catalog h2'),22);
    await verifyProtection('.catalog h2');
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),'Atlas overflow '+width);
    await p.goto(base+'/education/dyeo/day-01/index.html');
    assert.equal(await font('header .gg-brand-name'),20);
    await verifyProtection('header .gg-brand-name');
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),'Study page overflow '+width);
  }
  // Moving utility strip must remain navigable and respect reduced motion.
  await p.setViewportSize({width:768,height:900});
  await p.goto(base+'/index.html');
  const track=p.locator('#toolMarquee'),toggle=p.locator('#marqueeToggle'),next=p.locator('#marqueeNext'),previous=p.locator('#marqueePrev');
  const links=await track.locator('a.marquee-tool').evaluateAll(es=>es.map(e=>e.getAttribute('href')));
  assert.deepEqual(links,['pdf-merger.html','pdf-splitter.html','passport-photo-studio.html','qr-code-generator.html','emi-calculator.html','image-resizer.html','audio-cutter.html','video-cutter.html','image-compressor.html','age-calculator.html','word-counter.html','unit-converter.html']);
  assert(links.every(link=>fs.existsSync(path.join(root,link))));
  await track.scrollIntoViewIfNeeded();
  await p.mouse.move(0,0);
  await p.waitForFunction(()=>document.querySelector('#toolMarquee').scrollLeft>3);
  assert.equal(await toggle.getAttribute('aria-label'),'Pause automatic tool scrolling');
  await toggle.click();
  assert.equal(await toggle.textContent(),'Play');
  await p.mouse.move(0,0);await toggle.blur();
  const position=()=>track.evaluate(e=>e.scrollLeft);
  const pausedAt=await position();await p.waitForTimeout(350);assert.equal(await position(),pausedAt,'Paused marquee should stop');
  await toggle.click();await toggle.blur();await p.mouse.move(0,0);
  await p.waitForFunction(start=>document.querySelector('#toolMarquee').scrollLeft>start+3,pausedAt);
  // Reduced-motion users start paused; arrows still expose and navigate the tools.
  await p.emulateMedia({reducedMotion:'reduce'});
  await p.goto(base+'/index.html');
  await track.scrollIntoViewIfNeeded();
  assert.equal(await toggle.textContent(),'Play');
  await p.waitForTimeout(350);
  assert.equal(await position(),0,'Reduced-motion marquee must not start moving');
  assert(await next.isVisible()&&await previous.isVisible());
  await next.click();assert(await position()>0,'Next arrow should scroll the tools');
  await previous.click();assert.equal(await position(),0,'Previous arrow should scroll back');
  await p.emulateMedia({reducedMotion:'no-preference'});
  await p.goto(base+'/audio-cutter.html');await verifyProtection('.gg-ac-title');
  await p.goto(base+'/bring-chick-home.html');await verifyProtection('h1');
  // The contextmenu event reaches application-level game handlers, while
  // suppressing the browser's native menu; selection protection isn't a stopPropagation.
  assert(await p.evaluate(()=>{
    let ran=false;const canvas=document.querySelector('canvas');canvas.addEventListener('contextmenu',()=>{ran=true},{once:true});
    canvas.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,cancelable:true,button:2}));return ran;
  }));
  console.log('Verified responsive homepage and original tool/game/study typography at desktop, tablet and mobile; marquee motion/accessibility; protected static text; preserved edit and game actions.');
 }finally{if(browser)await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
