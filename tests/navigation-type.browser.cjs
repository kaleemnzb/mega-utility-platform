/* Exact +2px navigation labels across the shared site, without enlarging
   academic reading text, altering menu state, or clipping section buttons. */
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), http = require('node:http');

const root = path.resolve(__dirname, '..');
const mime = {'.html':'text/html; charset=utf-8','.css':'text/css','.js':'text/javascript',
  '.mjs':'text/javascript','.json':'application/json','.svg':'image/svg+xml',
  '.png':'image/png','.jpg':'image/jpeg','.webp':'image/webp'};
const server = http.createServer((req,res) => {
  let file;
  try {
    file=path.resolve(root,'.'+decodeURIComponent(new URL(req.url,'http://localhost').pathname));
    if(file!==root && !file.startsWith(root+path.sep))return res.writeHead(403).end();
    if(fs.existsSync(file) && fs.statSync(file).isDirectory())file=path.join(file,'index.html');
  } catch {return res.writeHead(400).end();}
  fs.readFile(file,(err,data)=>err?res.writeHead(404).end():res.writeHead(200,
    {'Content-Type':mime[path.extname(file)]||'application/octet-stream'}).end(data));
});

const dashboardRoutes=['hindi-sahitya','telangana-history-geography','computer-science','dyeo'];
const cases = [
  ['/index.html', [['header .main-nav a',()=>15]]],
  ['/utility-tools.html', [['header .main-nav a',w=>w<=700?14:15]]],
  ['/brain-gym.html', [['header .main-nav a',()=>15]]],
  ...['privacy-policy','terms-and-conditions','disclaimer'].map(page=>
    ['/'+page+'.html',[['header .main-nav a',w=>w<=390?13:w<=700?14:15]]]),
  ['/pdf-merger.html', [['.gg-utility-nav a',w=>w<=600?15:16]]],
  ['/audio-cutter.html', [['.gg-utility-nav a',w=>w<=600?15:16]]],
  ['/tic-tac-toe.html', [['.gg-game-nav a',w=>w<=739?14:15]]],
  ['/emoji-arcade.html', [['.gg-game-nav a',w=>w<=739?14:15]]],
  ['/search.html', [['header nav a',()=>17]]],
  ...dashboardRoutes.map(programme=>['/education/'+programme+'/', [
    ['header .header-links a',w=>w<=520?13:14],
    ['.section-grid .section-button',w=>w<=520?13:14]]]),
  ['/education/telangana-history-geography/maps/', [['header .header-links a',w=>w<=560?13:14]]],
  ['/education/computer-science/day-30/', [['header .nav-links a',()=>15],
    ['.toc a',()=>18],['nav[data-gg-study-search] > a',()=>18]]],
  ['/education/dyeo/day-01/te/', [['header .nav-links a',()=>15],['.toc a',()=>18]]],
  ['/education/computer-science/syllabus/', [['header nav a',()=>18]]],
  ...['en','te'].map(lang=>['/education/student-corner/class-7/mathematics/lesson-01/'+lang+'/',[
    ['header nav a',()=>lang==='te'?19:18],
    ['.school-section-select .section-button',()=>lang==='te'?17.81:16.88],
    ['.school-select .school-button',()=>lang==='te'?17.81:16.88]]])
];

(async()=>{
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  const base='http://127.0.0.1:'+server.address().port;
  let browser;
  try {
    browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_EXECUTABLE ?
      {executablePath:process.env.CHROMIUM_EXECUTABLE}: {})});
    for (const width of [390,1366,320,1171]) {
      const mobile=width<=390;
      const ctx=await browser.newContext({viewport:{width,height:900},isMobile:mobile,hasTouch:mobile,
        reducedMotion:'reduce'});
      await ctx.route('**/*',route=>new URL(route.request().url()).origin===base?route.continue():route.abort());
      const page=await ctx.newPage();
      // Broad coverage at 390/1366; narrow-phone and just-above desktop
      // navigation breakpoint use the most constrained representative layouts.
      const selected=width===320?cases.filter(([url])=>[
        '/index.html','/utility-tools.html','/privacy-policy.html','/brain-gym.html',
        '/education/hindi-sahitya/','/education/student-corner/class-7/mathematics/lesson-01/te/'
      ].includes(url)):width===1171?cases.filter(([url])=>url==='/index.html'):cases;
      for (const [url,checks] of selected) {
        await page.goto(base+url,{waitUntil:'load'});
        // Open responsive menus through their actual controls before measuring.
        const menu=page.locator('#menuToggle');
        if(await menu.count() && await menu.isVisible() && await menu.getAttribute('aria-expanded')==='false'){
          await menu.click();
        }
        for(const [sel,size] of checks){
          const loc=page.locator(sel);
          await loc.first().waitFor({state:'attached',timeout:10000});
          const measured=await loc.evaluateAll(els=>els.filter(e=>e.getClientRects().length).map(e=>{
            const rect=e.getBoundingClientRect(),style=getComputedStyle(e);
            const range=document.createRange();range.selectNodeContents(e);const textRects=[...range.getClientRects()];
            return {text:e.textContent.trim().slice(0,90),size:parseFloat(style.fontSize),
              fits:rect.left>=-1 && rect.right<=innerWidth+2 &&
                textRects.every(r=>r.left>=rect.left-2 && r.right<=rect.right+2 &&
                  r.top>=rect.top-2 && r.bottom<=rect.bottom+2)};
          }));
          assert(measured.length>0,url+' '+sel+' has no visible controls at '+width);
          for(const m of measured){
            assert(Math.abs(m.size-size(width))<.06,url+' '+sel+' '+width+'px: '+JSON.stringify(m)+' expected '+size(width)+'px');
            assert(m.fits,url+' '+sel+' label clips or overflows at '+width+'px: '+JSON.stringify(m));
          }
        }
        if(dashboardRoutes.some(p=>url==='/education/'+p+'/')){
          const reading=page.locator('#readingBody');
          assert(Math.abs(await reading.evaluate(e=>parseFloat(getComputedStyle(e).fontSize))-
            Math.min(20,Math.max(18,width*.011+3)))<.1,'Existing approved lesson reading size changed');
        }
      }
      console.log('PASS: +2px navigation and unclipped labels at '+width+'px ('+selected.length+' pages)');
      await ctx.close();
    }
  } finally {
    if(browser)await browser.close();
    server.close();
  }
})().catch(e=>{console.error(e);process.exitCode=1;});
