const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const vm = require('node:vm');
const {execFileSync} = require('node:child_process');
const root = path.resolve(__dirname, '..');
const expected = [
  "passport-photo-studio.html",
  "photo-signature-resizer.html",
  "image-compressor.html",
  "image-format-converter.html",
  "photo-collage-maker.html",
  "photo-background-changer.html",
  "image-cropper.html",
  "image-resizer.html",
  "image-rotator-flipper.html",
  "photo-contact-sheet-maker.html",
  "pdf-merger.html",
  "pdf-splitter.html",
  "pdf-page-rotator.html",
  "pdf-page-reorderer.html",
  "pdf-page-deleter.html",
  "pdf-to-image-converter.html",
  "image-to-pdf-converter.html",
  "pdf-page-extractor.html",
  "pdf-metadata-viewer.html",
  "age-calculator.html",
  "percentage-calculator.html",
  "emi-calculator.html",
  "gst-calculator.html",
  "discount-calculator.html",
  "date-difference-calculator.html",
  "unit-converter.html",
  "land-measurement-converter.html",
  "salary-calculator.html",
  "compound-interest-calculator.html",
  "word-counter.html",
  "case-converter.html",
  "qr-code-generator.html",
  "typing-speed-test.html",
  "number-to-words-converter.html",
  "roman-numeral-converter.html",
  "binary-decimal-converter.html",
  "graph-paper-generator.html",
  "calendar-generator.html",
  "random-number-generator.html",
  "stopwatch-countdown-timer.html",
  "colour-picker-palette-generator.html",
  "audio-cutter.html",
  "video-cutter.html"
];
const read = f => fs.readFileSync(path.join(root,f),'utf8');
const scripts = s => [...s.matchAll(/<script\b[\s\S]*?<\/script>/gi)].map(m=>m[0]);
const ids = s => [...s.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]).sort();
// The individual tools' JavaScript and IDs must remain unchanged by this presentation-only update.
for (const f of expected) {
  const html = read(f);
  assert(html.includes('href="assets/utility-design.css"'),f);
  assert(html.includes('href="utility-tools.html"'),f);
  assert(!/<script[^>]+src=[\"']https?:/i.test(html),f+' scripts must be local');
  if(process.env.BASE_SHA) {
    const old = execFileSync('git',['show',process.env.BASE_SHA+':'+f],{encoding:'utf8'});
    assert.deepEqual(scripts(html),scripts(old),f+' script preservation');
    assert.deepEqual(ids(html),ids(old),f+' ID preservation');
  }
  for(const m of html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)){
    if(!/\bsrc=|application\/ld\+json/.test(m[1]))new vm.Script(m[2],{filename:f});
  }
}
const mime={'.html':'text/html; charset=utf-8','.css':'text/css','.js':'text/javascript','.png':'image/png','.jpg':'image/jpeg','.svg':'image/svg+xml'};
const server = http.createServer((req,res)=>{
  const name = path.resolve(root,'.'+decodeURIComponent(new URL(req.url,'http://localhost').pathname));
  if(!name.startsWith(root+path.sep))return res.writeHead(403).end();
  fs.readFile(name,(err,bytes)=>{
    if(err)return res.writeHead(404).end();
    res.writeHead(200,{'content-type':mime[path.extname(name)]||'application/octet-stream'}).end(bytes);
  });
});
const sizes=[{width:1366,height:768},{width:768,height:1024},{width:375,height:812}];
async function checkWithin(p,sel,label){
  const broken=await p.locator(sel).evaluateAll(nodes=>nodes.filter(e=>{
    const r=e.getBoundingClientRect();return r.width>0&&(r.left < -1 || r.right > innerWidth+1);
  }).map(e=>e.className));
  assert.deepEqual(broken,[],label);
}
(async()=>{
  await new Promise(r=>server.listen(0,'127.0.0.1',r));
  const origin='http://127.0.0.1:'+server.address().port;
  let browser;
  try{
    browser=await chromium.launch({headless:true});
    const context=await browser.newContext({colorScheme:'light',viewport:sizes[0]});
    await context.route('**/*',async r=>{
      const u=new URL(r.request().url());
      if(u.origin===origin && !u.pathname.startsWith('/ads/'))return r.continue();
      return r.abort();
    });
    const p=await context.newPage();
    const errors=[];
    p.on('pageerror',e=>errors.push(e.message));
    if(process.env.CAPTURE_PREVIEWS==='1'){
      await require('./capture-utility-previews.cjs')(p,origin,expected,root);
      errors.length=0;
    }
    for(const f of expected){
      const file=path.join(root,'assets','utility-previews',f.replace(/\.html$/,'.jpg'));
      assert(fs.existsSync(file),f+' committed preview');
      const data=fs.readFileSync(file);assert(data[0]===255&&data[1]===216&&data.length>1800&&data.length<100000,f+' valid lightweight JPEG');
    }
    await p.goto(origin+'/utility-tools.html',{waitUntil:'domcontentloaded'});
    await p.locator('.tool-card').first().waitFor();
    const hrefs=await p.locator('a.tool-card').evaluateAll(a=>a.map(x=>x.getAttribute('href')));
    assert.deepEqual(hrefs.sort(),expected.slice().sort());
    assert.equal(await p.locator('#toolsListGrid .tool-status,#toolsListGrid .tool-launch-btn,#toolsListGrid .tool-card button,#toolsListGrid .tool-card a').count(),0);
    assert.equal(await p.locator('a.tool-card img.tool-preview').count(),43);
    for(const img of await p.locator('.tool-preview').all()){
      await img.scrollIntoViewIfNeeded();
      await p.waitForFunction(e=>e.complete&&e.naturalWidth===480,await img.elementHandle());
    }
    for(const size of sizes){
      await p.setViewportSize(size);
      await checkWithin(p,'.tool-card,.category-card,.tool-preview','catalogue '+size.width);
      assert(await p.locator('a.tool-card').first().isVisible());
      const boxes=await p.locator('a.tool-card').evaluateAll(es=>es.map(e=>{
        const b=e.getBoundingClientRect();const i=e.querySelector('img').getBoundingClientRect();
        return {width:b.width,height:b.height,imageWidth:i.width,imageHeight:i.height};
      }));
      assert(boxes.every(b=>Math.abs(b.width-b.height)<2&&b.imageWidth>0&&b.imageHeight>0),'Square preview cards '+size.width);
      const cols=await p.locator('.tools-category-grid').first().evaluate(e=>getComputedStyle(e).gridTemplateColumns.split(' ').length);
      assert.equal(cols,size.width>1024?4:size.width>800?3:2,'Responsive column count');
    }
    await p.locator('#directorySearch').fill('audio cutter');
    assert.equal(await p.locator('.tool-card').count(),1);
    assert.equal(await p.locator('a.tool-card').getAttribute('href'),'audio-cutter.html');
    await p.locator('#directorySearch').fill('');
    await p.locator('#categoryFilter').selectOption('pdf');
    assert.equal(await p.locator('.tool-card').count(),9);
    await p.locator('#categoryFilter').selectOption('all');
    assert.equal(await p.locator('.tool-card').count(),43);
    assert.deepEqual(errors,[],'catalogue JS errors');
    // Actual pointer navigation from a preview and native keyboard navigation from a card.
    await p.locator('a.tool-card[href="photo-signature-resizer.html"] img').click();
    await p.waitForURL('**/photo-signature-resizer.html');
    await p.goto(origin+'/utility-tools.html');
    await p.locator('a.tool-card[href="age-calculator.html"]').focus();
    await p.keyboard.press('Enter');await p.waitForURL('**/age-calculator.html');
    let count=0;
    for(const slug of expected){
      errors.length=0;
      await p.setViewportSize(sizes[0]);
      const response=await p.goto(origin+'/'+slug,{waitUntil:'domcontentloaded'});
      assert.equal(response.status(),200,slug);
      await p.locator('.gg-utility-nav').waitFor();
      assert.equal(await p.locator('.gg-utility-nav a').count(),2,slug);
      assert.equal(await p.locator('.gg-utility-nav a').nth(0).getAttribute('href'),'index.html');
      assert.equal(await p.locator('.gg-utility-nav a').nth(1).getAttribute('href'),'utility-tools.html');
      assert.equal(await p.locator('body').evaluate(e=>getComputedStyle(e).backgroundColor),'rgb(250, 246, 240)',slug);
      const panel=p.locator('.card,.gg-ac-card,.gg-vc-card').filter({visible:true}).first();
      await panel.waitFor();
      assert.equal(await panel.evaluate(e=>getComputedStyle(e).borderTopLeftRadius),'14px',slug);
      for(const size of sizes){
        await p.setViewportSize(size);
        await checkWithin(p,'.gg-utility-header,.gg-utility-nav a',slug+' navigation '+size.width);
        // Test the initially visible workspace panels, not intentionally scrollable previews or output canvases.
        await checkWithin(p,'.card:visible,.gg-ac-card:visible,.gg-vc-card:visible',slug+' panels '+size.width);
        count++;
      }
      assert.deepEqual(errors,[],slug+' JS errors');
      console.log('PASS '+slug+' (3 viewports)');
    }
    await p.goto(origin+'/age-calculator.html');
    await p.locator('#dobInput').fill('2000-01-01');
    await p.locator('#asOfInput').fill('2025-01-01');
    await p.locator('#calcAgeBtn').click();
    assert.match(await p.locator('#exactAgeOut').textContent(),/25/);
    await p.goto(origin+'/word-counter.html');
    await p.locator('#textInput').fill('Three little words');
    assert.equal((await p.locator('#wordCountOut').textContent()).trim(),'3');
    // Real local PDF and QR dependencies work with the network blocked.
    const {PDFDocument,rgb}=require(path.join(root,'libs/vendor/pdf-lib-1.17.1.min.js'));
    const pdf=await PDFDocument.create();pdf.addPage([120,160]).drawRectangle({x:10,y:10,width:40,height:40,color:rgb(0,0,0)});
    const fixture=Buffer.from(await pdf.save());
    await p.goto(origin+'/pdf-merger.html');
    await p.locator('#fileInput').setInputFiles([{name:'one.pdf',mimeType:'application/pdf',buffer:fixture},{name:'two.pdf',mimeType:'application/pdf',buffer:fixture}]);
    await p.waitForFunction(()=>!document.querySelector('#mergeBtn').disabled);
    const [merged]=await Promise.all([p.waitForEvent('download'),p.locator('#mergeBtn').click()]);
    assert.equal((await PDFDocument.load(fs.readFileSync(await merged.path()))).getPageCount(),2,'Local PDF merge output');
    await p.goto(origin+'/pdf-to-image-converter.html');
    await p.locator('#fileInput').setInputFiles({name:'sample.pdf',mimeType:'application/pdf',buffer:fixture});
    await p.waitForFunction(()=>document.querySelector('#imgDimText').textContent.includes('Page 1'));
    assert.equal((await p.locator('#docPages').textContent()).trim(),'1');
    const [converted]=await Promise.all([p.waitForEvent('download'),p.locator('#convertSelectedBtn').click()]);
    const image=fs.readFileSync(await converted.path());
    assert(image.length>100 && (image[0]===0x89||image[0]===0xff),'Local PDF worker renders a real image');
    await p.goto(origin+'/qr-code-generator.html');
    await p.locator('#qrRawInput').fill('https://www.gyangem.com/');
    await p.waitForFunction(()=>document.querySelector('#qrPayloadPreview').textContent.includes('www.gyangem.com'));
    const [qr]=await Promise.all([p.waitForEvent('download'),p.locator('#downloadQrBtn').click()]);
    const qrBytes=fs.readFileSync(await qr.path());assert(qrBytes[0]===0x89&&qrBytes.length>100,'Local QR PNG output');
    console.log('PASS local pinned PDF merge, PDF image worker, and QR generation');
    await p.goto(origin+'/number-to-words-converter.html');
    await p.locator('#numberInput').fill('42');
    assert.match(await p.locator('#wordsOutput').textContent(),/forty.two/i);
    await p.locator('#themeBtn').click();
    assert.equal(await p.locator('html').getAttribute('data-theme'),'dark');
    // The existing theme toggle animates the background for 200ms.
    await p.waitForFunction(()=>getComputedStyle(document.body).backgroundColor==='rgb(33, 27, 24)');
    await p.emulateMedia({colorScheme:'dark'});
    await p.goto(origin+'/age-calculator.html');
    assert.equal(await p.locator('body').evaluate(e=>getComputedStyle(e).backgroundColor),'rgb(33, 27, 24)');
    await p.locator('.gg-utility-nav a').nth(1).click();
    await p.waitForURL('**/utility-tools.html');
    console.log('PASS '+count+' utility viewport checks, 43 catalogue links, filtering, themes, and representative interactions.');
  }finally{if(browser)await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
