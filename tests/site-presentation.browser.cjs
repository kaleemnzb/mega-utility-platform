/* Site-wide shared type and ordinary-copy deterrence. */
const {chromium}=require('playwright'),fs=require('node:fs'),path=require('node:path'),http=require('node:http'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'..');
const walk=dir=>fs.readdirSync(dir,{withFileTypes:true}).flatMap(e=>e.isDirectory()?walk(path.join(dir,e.name)):[path.join(dir,e.name)]);
const pages=[...fs.readdirSync(root).filter(f=>f.endsWith('.html')).map(f=>path.join(root,f)),...walk(path.join(root,'education')).filter(f=>f.endsWith('.html'))];
for(const file of pages){
  const head=fs.readFileSync(file,'utf8').split(/<\/head>/i)[0];
  assert.match(head,/href="\/assets\/site-brand\.css"/,file);
  if(head.includes('gg-content-protection-js')){
    assert.match(head,/id="gg-content-protection-css"/,file);
  }else{
    assert.match(head,/href="\/assets\/site-protection\.css"/,file);
    assert.match(head,/src="\/assets\/site-protection\.js"/,file);
  }
}
console.log('Protection and branding coverage: '+pages.length+' static HTML pages');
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
  for(const width of [1366,768,375]){
    await p.setViewportSize({width,height:900});
    await p.goto(base+'/index.html');
    assert.equal(await font('header .brand-name'),width<=700?20:23);
    assert.equal(await font('header .brand-tag'),width<=700?10:11);
    assert.equal(await font('#subjects .study-card h2'),18);
    assert.equal(await font('#subjects .study-card p'),12.5);
    assert.equal(await p.locator('.home-activities-head + .home-trust-message + .home-activities').count(),1);
    assert.equal(await p.locator('.home-trust-message').count(),1);
    assert.equal(await font('.home-trust-message'),13);
    await verifyProtection('#subjects .study-card h2');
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
  await p.goto(base+'/audio-cutter.html');await verifyProtection('.gg-ac-title');
  await p.goto(base+'/bring-chick-home.html');await verifyProtection('h1');
  // The contextmenu event reaches application-level game handlers, while
  // suppressing the browser's native menu; selection protection isn't a stopPropagation.
  assert(await p.evaluate(()=>{
    let ran=false;const canvas=document.querySelector('canvas');canvas.addEventListener('contextmenu',()=>{ran=true},{once:true});
    canvas.dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,cancelable:true,button:2}));return ran;
  }));
  console.log('Verified restored original card/brand text at desktop, tablet and mobile; protected static text; preserved edit and game actions.');
 }finally{if(browser)await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
