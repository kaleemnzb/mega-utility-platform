/* No real advertising requests or partner clicks. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const vm = require('node:vm');
const { chromium } = require('playwright');
const root = path.resolve(__dirname, '..');

function htmlFiles(dir) {
  return fs.readdirSync(dir, {withFileTypes: true}).flatMap(entry => {
    if (entry.name.startsWith('.') || entry.name === 'node_modules' || entry.name === 'tools') return [];
    const p = path.join(dir, entry.name);
    return entry.isDirectory() ? htmlFiles(p) : p.endsWith('.html') ? [p] : [];
  });
}
function read(p) { return fs.readFileSync(path.join(root,p),'utf8'); }
const slot = key => '<div class="gg-ad-slot" data-gg-ad-slot="' + key + '" hidden></div>';
const day = '/education/dyeo/day-99/';
const fakeHtml = eligible => '<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1">' +
  '<link rel="stylesheet" href="/ads/ads.css"><script defer src="/ads/ads-config.js"></script><script defer src="/ads/ads.js"></script>' +
  '<body data-gg-ads-eligible="' + eligible + '"><main><article><h1>Example lesson</h1>' +
  slot('study-intro') + '<section class="source-part"><h2>Real content</h2>' + slot('study-end') + '</section>' +
  slot('study-mid-content') + '<p>More content</p>' + slot('study-mid-content') + '</article></main></body>';
const host = 'merchant.example';
const campaign = (mode='affiliate') => ({
  approved: true, mode, title: '<b>Study book</b>', description:'A reviewed recommendation.',
  linkLabel:'View book', url:'https://merchant.example/book?tag=test-only',
  allowedHosts:[host]
});
const config = (rules, extra={}) => ({
  enabled:true, providers:{affiliate:true,sponsored:true,adsense:true},
  adsense:{publisherId:'ca-pub-1234567890123456',allowedPlacements:['study-end','study-mid-content']},
  placements:rules, campaigns:{book:campaign(),sponsor:campaign('sponsored')}, ...extra
});
const rule = (mode='affiliate', campaignId='book') => ({mode,campaignId});
const defaultRule = r => ({'education/dyeo':r});
const googleRule = {mode:'adsense',unitId:'1234567890'};
const production = {window:{}};
vm.runInNewContext(read('ads/ads-config.js'), production);
const realConfig = production.window.GyanGemAdsConfig;
assert.equal(realConfig.enabled,false);
assert(Object.values(realConfig.providers).every(v=>v===false));
assert(Object.values(realConfig.placements).every(v=>Object.keys(v).length===0));
assert.equal(Object.keys(realConfig.campaigns).length,0);

const server = http.createServer((req,res)=>{
  const u = new URL(req.url, 'http://localhost');
  if (u.pathname === day || u.pathname === '/education/dyeo/day-98/') {
    res.writeHead(200,{'Content-Type':'text/html'}); return res.end(fakeHtml(u.pathname===day));
  }
  let p = path.resolve(root,'.'+decodeURIComponent(u.pathname));
  if (!p.startsWith(root+path.sep) && p!==root) {res.writeHead(403);return res.end();}
  if (fs.existsSync(p)&&fs.statSync(p).isDirectory()) p=path.join(p,'index.html');
  const type={'.js':'application/javascript','.css':'text/css','.html':'text/html','.json':'application/json','.svg':'image/svg+xml','.jpg':'image/jpeg','.png':'image/png'}[path.extname(p)]||'application/octet-stream';
  if(!fs.existsSync(p)||!fs.statSync(p).isFile()){res.writeHead(404);return res.end();}
  res.writeHead(200,{'Content-Type':type});fs.createReadStream(p).pipe(res);
});
(async()=>{
  const files = htmlFiles(root);
  const pages = files.map(p=>path.relative(root,p).replaceAll(path.sep,'/'));
  const days = pages.filter(p=>/^education\/[a-z0-9-]+\/day-\d+\/index\.html$/.test(p));
  assert(days.length>=115, 'All published lessons must be audited');
  let eligible=0;
  for(const p of pages){
    const content=read(p);
    const eligiblePage=/<body\b[^>]*data-gg-ads-eligible="true"/i.test(content);
    const tags=[...content.matchAll(/<div\b[^>]*data-gg-ad-slot="[^"]+"[^>]*>/gi)].map(m=>m[0]);
    for(const tag of tags) assert(/\bhidden\b/.test(tag),p+' has a non-hidden candidate');
    assert(!/<script\b[^>]*src=["'][^"']*pagead2\.googlesyndication\.com/i.test(content),p+' directly loads Google');
    if(eligiblePage){
      eligible++;
      assert(tags.length,p+' no declared slot');
      for(const asset of ['ads.css','ads-config.js','ads.js']) assert(content.includes('/ads/'+asset),p+' missing '+asset);
    }
    if(days.includes(p)) assert(eligiblePage && content.includes('data-gg-ad-slot="study-intro"'),p);
    if(/^(?:privacy-policy|terms-and-conditions|disclaimer|index_backup|tic-tac-toe|snake-adventure|bring-chick-home|snakes-and-ladders|little-maze-adventures|number-merge-quest|memory-match|reaction-time-challenge|sudoku-master|treasure-detector|word-search-adventure)\.html$/.test(p)) assert(!eligiblePage,p+' ineligible surface exposed');
  }
  const newPages=['brain-gym.html','audio-cutter.html','video-cutter.html','education/dyeo/syllabus/index.html','education/telangana-history-geography/maps/districts/index.html'];
  for(const p of newPages) assert(/<body\b[^>]*data-gg-ads-eligible="true"/.test(read(p)),p);
  console.log('Audited '+pages.length+' HTML files; '+eligible+' eligible pages; '+days.length+' day pages.');

  await new Promise(r=>server.listen(0,'127.0.0.1',r));
  const base='http://127.0.0.1:'+server.address().port;
  let browser;
  try{
    browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{})});
    const context=await browser.newContext();
    let substitute=null, requests=0, externalPromo=0, googleResponse='filled';
    await context.route('**/*',r=>{
      const u=new URL(r.request().url());
      if(u.origin===base){
        if(u.pathname==='/ads/ads-config.js' && substitute) return r.fulfill({contentType:'application/javascript',body:'window.GyanGemAdsConfig='+JSON.stringify(substitute)});
        return r.continue();
      }
      if(u.hostname==='pagead2.googlesyndication.com'){
        requests++;
        if(googleResponse==='fail') return r.abort();
        return r.fulfill({contentType:'application/javascript',body:
          'window.mockPushes=0;window.adsbygoogle={push(){window.mockPushes++;document.querySelectorAll("ins.adsbygoogle").forEach(e=>e.setAttribute("data-ad-status",'+JSON.stringify(googleResponse)+'))}};'});
      }
      if(u.hostname===host)externalPromo++;
      return r.abort(); // No third-party network calls during testing.
    });
    const page=await context.newPage();
    const visible=()=>page.locator('.gg-ad-slot:not([hidden])').count();
    async function grant(allowed=true) {
      await page.evaluate(allowed=>{window.GyanGemConsent={adsAllowed:allowed};document.dispatchEvent(new Event('gyangem:consentchange'));},allowed);
    }
    async function go(url=day){await page.goto(base+url,{waitUntil:'load'});}
    for(const width of [375,768,1366]){
      await page.setViewportSize({width,height:900});
      for(const p of ['index.html','utility-tools.html','education/dyeo/index.html','education/telangana-history-geography/index.html','education/dyeo/day-01/index.html','education/telangana-history-geography/day-23/index.html','pdf-merger.html',...newPages]){
        await go('/'+p);
        assert.equal(await visible(),0,p+' has active ads at '+width);
        assert(await page.locator('.gg-ad-slot').evaluateAll(es=>es.every(e=>getComputedStyle(e).display==='none'&&e.getBoundingClientRect().height===0)),p+' has reserved space');
        if(p.includes('/day-')) assert.equal(await page.locator('main > article > [data-gg-ad-slot="study-end"]').count(),1,p);
      }
    }
    await grant();
    assert.equal(requests,0,'Production config called Google');
    assert.equal(externalPromo,0);
    // Exact context overrides ignore query/hashes and preserve the partner URL.
    substitute=config({'study-end':{'education/dyeo':rule(), 'education/dyeo/day-99':rule('sponsored','sponsor')},
      'study-intro':defaultRule(rule()), 'study-mid-content':defaultRule(rule())});
    await go(day+'?q=private#history');
    assert.equal(await visible(),2);
    assert.equal(await page.locator('main > article > [data-gg-ad-slot="study-end"] .gg-ad-label').textContent(),'Sponsored promotion');
    assert.equal(await page.locator('.gg-ad-promotion strong').first().textContent(),'<b>Study book</b>');
    assert.equal(await page.locator('.gg-ad-promotion b').count(),0,'Injected HTML');
    assert.equal(await page.locator('.gg-ad-link').first().getAttribute('href'),'https://merchant.example/book?tag=test-only');
    assert.equal(await page.locator('.gg-ad-link').first().getAttribute('rel'),'sponsored noopener noreferrer');
    assert.equal(await page.locator('.source-part [data-gg-ad-slot="study-end"]:not([hidden])').count(),0);
    await grant();await grant();
    assert.equal(await visible(),2);
    assert.equal(requests,0);assert.equal(externalPromo,0);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
    // Explicit hidden overrides, unknown context, invalid/missing campaigns and disabled providers.
    for(const c of [
      config({'study-end':{'education/dyeo':rule(),'education/dyeo/day-99':{mode:'hidden'}}}),
      config({'study-end':{'education/other':rule()}}),
      config({'study-end':defaultRule(rule())},{campaigns:{book:{...campaign(),approved:false}}}),
      config({'study-end':defaultRule(rule())},{campaigns:{book:{...campaign(),url:'javascript:alert(1)'}}}),
      config({'study-end':defaultRule(rule())},{campaigns:{book:{...campaign(),url:'https://other.example/book'}}}),
      config({'study-end':defaultRule(rule())},{providers:{affiliate:false}}),
      config({'study-end':defaultRule(rule())},{enabled:false})
    ]){substitute=c;await go();assert.equal(await visible(),0);}
    substitute=config({'study-end':defaultRule(rule())});await go('/education/dyeo/day-98/');
    assert.equal(await visible(),0);
    // Real network blocked. A mock Google script tests the consent/lifecycle path.
    for(const c of [
      config({'study-end':defaultRule(googleRule)},{adsense:{publisherId:'placeholder',allowedPlacements:['study-end']}}),
      config({'study-end':defaultRule({...googleRule,unitId:'bad'})}),
      config({'study-end':defaultRule(googleRule)},{providers:{adsense:false}}),
      config({'study-intro':defaultRule(googleRule)})
    ]){substitute=c;await go();await grant();assert.equal(await visible(),0);assert.equal(requests,0);}
    substitute=config({'study-end':defaultRule(googleRule),'study-mid-content':defaultRule(googleRule)});
    await go();assert.equal(requests,0);assert.equal(await visible(),0);
    await grant();
    await page.waitForFunction(()=>window.mockPushes===2);
    assert.equal(requests,1);assert.equal(await visible(),2);
    await grant();assert.equal(await page.evaluate(()=>window.mockPushes),2);
    await grant(false);assert.equal(await visible(),0);
    await grant();assert.equal(await visible(),0);assert.equal(requests,1);
    googleResponse='fail';await go();await grant();
    await page.waitForFunction(()=>!!document.querySelector('script[data-gg-ads-loader]'));
    await page.waitForTimeout(150);
    assert.equal(await visible(),0);
    googleResponse='unfilled';await go();await grant();
    await page.waitForFunction(()=>window.mockPushes===2);
    await page.waitForFunction(()=>!document.querySelector('.gg-ad-slot:not([hidden])'));
    assert.equal(await visible(),0);
    assert.equal(externalPromo,0);
    console.log('Passed disabled layouts, contextual affiliate/sponsor, approvals, consent, one mock loader, withdrawal and fallback checks.');
  }finally{if(browser)await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exitCode=1;server.close();});
