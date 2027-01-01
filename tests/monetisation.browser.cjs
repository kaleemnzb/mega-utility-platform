/* No real advertising requests or partner clicks. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const vm = require('node:vm');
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
assert.equal(realConfig.enabled,true);
assert.equal(realConfig.providers.affiliate,true);
assert.equal(realConfig.providers.sponsored,false);
assert.equal(realConfig.providers.adsense,false);
assert.equal(realConfig.adsense.publisherId,'');
const approved = {
  'dyeo-foundations':'8175418265',
  'telangana-gk':'9378166326',
  'typing-keyboard':'B0DXPHG886',
  'cs-exam-guide':'9364377648',
  'cs-algorithms':'8193245288',
  'cs-database':'9390727502',
  'cs-machine-learning':'9364443535',
  'media-headphones':'B00JMEEURO'
};
const disclosure='As an Amazon Associate I earn from qualifying purchases.';
assert.deepEqual(Object.keys(realConfig.campaigns).sort(),Object.keys(approved).sort());
for (const [id,asin] of Object.entries(approved)) {
  const c=realConfig.campaigns[id], u=new URL(c.url);
  assert.equal(c.approved,true);
  assert.equal(c.mode,'affiliate');
  assert.equal(u.href,'https://www.amazon.in/dp/'+asin+'?tag=gyangem-21');
  assert.equal(c.disclosure,disclosure);
  assert.match(c.linkLabel,/paid link/i);
  assert.equal(c.allowedHosts.join(','),'www.amazon.in');
}
const placementMap={
  'dyeo-intro': {
    'education/dyeo':'dyeo-foundations',
    'education/telangana-history-geography':'telangana-gk',
    'education/computer-science':'cs-exam-guide'
  },
  'study-intro': {},
  'syllabus-after-content': {
    'education/dyeo/syllabus':'dyeo-foundations',
    'education/computer-science/syllabus':'cs-exam-guide'
  },
  'atlas-after-content':{'education/telangana-history-geography/maps/districts':'telangana-gk'},
  'tool-after-interface': {
    'utility/typing-speed-test':'typing-keyboard',
    'utility/audio-cutter':'media-headphones',
    'utility/video-cutter':'media-headphones'
  }
};
for (let n=1;n<=70;n++) if(n<=15||(n>=21&&n<=40))
  placementMap['study-intro']['education/dyeo/day-'+String(n).padStart(2,'0')]='dyeo-foundations';
for (let n=1;n<=45;n++)
  placementMap['study-intro']['education/telangana-history-geography/day-'+String(n).padStart(2,'0')]='telangana-gk';
for (let n=1;n<=60;n++) {
  let id;
  if (n<=14||(n>=26&&n<=32)||(n>=41&&n<=43)||(n>=46&&n<=50)||n===60) id='cs-exam-guide';
  else if (n>=15&&n<=20) id='cs-algorithms';
  else if (n>=21&&n<=25) id='cs-database';
  else if (n>=51&&n<=53) id='cs-machine-learning';
  if(id) placementMap['study-intro']['education/computer-science/day-'+String(n).padStart(2,'0')]=id;
}
const actualRules=Object.entries(realConfig.placements).flatMap(([slot,rules])=>
  Object.entries(rules).map(([ctx,r])=>[slot,ctx,r.mode,r.campaignId].join('|'))).sort();
const expectedRules=Object.entries(placementMap).flatMap(([slot,rules])=>
  Object.entries(rules).map(([ctx,id])=>[slot,ctx,'affiliate',id].join('|'))).sort();
assert.deepEqual(actualRules,expectedRules);
assert.equal(actualRules.length,133);
for(const name of ['privacy-policy.html','disclaimer.html']) assert(read(name).includes(disclosure),name+' missing disclosure');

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
  assert(days.length>=175, 'All published lessons must be audited');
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
  for(const [placement,rules] of Object.entries(placementMap)) {
    for(const ctx of Object.keys(rules)) {
      const pagePath=ctx.startsWith('utility/')?ctx.slice(8)+'.html':ctx+'/index.html';
      assert(pages.includes(pagePath), ctx+' is not published');
      assert(read(pagePath).includes('data-gg-ad-slot="'+placement+'"'),ctx+' missing exact candidate');
      assert(/<body\b[^>]*data-gg-ads-eligible="true"/.test(read(pagePath)),ctx+' is ineligible');
    }
  }
  console.log('Audited '+pages.length+' HTML files; '+eligible+' eligible pages; '+days.length+' day pages.');

  if (process.argv.includes('--static-only')) {
    console.log('Static affiliate configuration and page audit passed.');
    return;
  }
  const { chromium } = require('playwright');
  await new Promise(r=>server.listen(0,'127.0.0.1',r));
  const base='http://127.0.0.1:'+server.address().port;
  let browser;
  try{
    browser=await chromium.launch({headless:true,...(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH}:{})});
    const context=await browser.newContext();
    let substitute=null, requests=0, externalPromo=0, amazonRequests=0, googleResponse='filled';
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
      if(/(^|\.)amazon\.in$/.test(u.hostname))amazonRequests++;
      return r.abort(); // No third-party network calls during testing.
    });
    const page=await context.newPage();
    const visible=()=>page.locator('.gg-ad-slot:not([hidden])').count();
    async function grant(allowed=true) {
      await page.evaluate(allowed=>{window.GyanGemConsent={adsAllowed:allowed};document.dispatchEvent(new Event('gyangem:consentchange'));},allowed);
    }
    async function go(url=day){await page.goto(base+url,{waitUntil:'load'});}
    const representative = [
      ['index.html'], ['utility-tools.html'], ['brain-gym.html'], ['pdf-merger.html'],
      ['audio-cutter.html','tool-after-interface','media-headphones'], ['video-cutter.html','tool-after-interface','media-headphones'],
      ['education/dyeo/index.html','dyeo-intro','dyeo-foundations'],
      ['education/dyeo/day-01/index.html','study-intro','dyeo-foundations'],
      ['education/dyeo/day-16/index.html'],
      ['education/dyeo/day-31/index.html','study-intro','dyeo-foundations'],
      ['education/dyeo/syllabus/index.html','syllabus-after-content','dyeo-foundations'],
      ['education/telangana-history-geography/index.html','dyeo-intro','telangana-gk'],
      ['education/telangana-history-geography/day-23/index.html','study-intro','telangana-gk'],
      ['education/telangana-history-geography/maps/districts/index.html','atlas-after-content','telangana-gk'],
      ['typing-speed-test.html','tool-after-interface','typing-keyboard'],
      ['education/computer-science/index.html','dyeo-intro','cs-exam-guide'],
      ['education/computer-science/day-01/index.html','study-intro','cs-exam-guide'],
      ['education/computer-science/day-15/index.html','study-intro','cs-algorithms'],
      ['education/computer-science/day-23/index.html','study-intro','cs-database'],
      ['education/computer-science/day-30/index.html','study-intro','cs-exam-guide'],
      ['education/computer-science/day-38/index.html'],
      ['education/computer-science/day-44/index.html'],
      ['education/computer-science/day-53/index.html','study-intro','cs-machine-learning'],
      ['education/computer-science/day-59/index.html'],
      ['education/computer-science/day-60/index.html','study-intro','cs-exam-guide'],
      ['education/computer-science/syllabus/index.html','syllabus-after-content','cs-exam-guide'],
      ['privacy-policy.html'], ['disclaimer.html']
    ];
    for(const width of [375,768,1366]){
      await page.setViewportSize({width,height:900});
      for(const [p,placement,id] of representative){
        await go('/'+p);
        assert.equal(await visible(),id?1:0,p+' incorrect promotion count at '+width);
        assert(await page.locator('.gg-ad-slot[hidden]').evaluateAll(es=>es.every(e=>getComputedStyle(e).display==='none'&&e.getBoundingClientRect().height===0)),p+' has reserved space');
        if(p.includes('/day-')) assert.equal(await page.locator('main > article > [data-gg-ad-slot="study-end"]').count(),1,p);
        if(!id) continue;
        const active=page.locator('.gg-ad-slot:not([hidden])');
        assert.equal(await active.getAttribute('data-gg-ad-slot'),placement);
        assert.equal(await active.getAttribute('data-gg-ad-mode'),'affiliate');
        const link=active.locator('.gg-ad-link');
        assert.equal(await link.getAttribute('href'),realConfig.campaigns[id].url);
        assert.equal(await link.getAttribute('rel'),'sponsored noopener noreferrer');
        assert.equal(await link.getAttribute('target'),'_blank');
        assert((await active.locator('.gg-ad-disclosure').textContent()).includes(disclosure));
        assert.match(await link.textContent(),/paid link/i);
        assert.equal(await active.locator('img,iframe,script').count(),0);
        assert(await active.evaluate(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&r.left>=-1&&r.right<=innerWidth+1;}),p+' promotion outside viewport at '+width);
        if(placement==='study-intro') {
          assert.equal(await page.locator('main > article > [data-gg-ad-slot="study-intro"]:not([hidden])').count(),1);
          assert(await active.evaluate(e => {
            const first = e.parentElement.querySelector('section.source-part');
            return first && !!(e.compareDocumentPosition(first) & Node.DOCUMENT_POSITION_FOLLOWING);
          }), p+' card is not before the lesson sections');
        }
        if(placement==='dyeo-intro') {
          assert(await active.evaluate(e => {
            const dashboard=document.querySelector('.dashboard');
            return dashboard && !!(e.compareDocumentPosition(dashboard) & Node.DOCUMENT_POSITION_FOLLOWING);
          }),p+' card is not before the study dashboard');
        }
        assert(await active.locator('.gg-ad-link').evaluate(e => {
          const r=e.getBoundingClientRect();
          return r.height>=44 && r.left>=-1 && r.right<=innerWidth+1;
        }),p+' inaccessible action at '+width);
        assert(await active.evaluate(e => {
          const panel=e.querySelector('.gg-ad-promotion');
          const copy=e.querySelector('.gg-ad-copy');
          const link=e.querySelector('.gg-ad-link');
          const a=copy.getBoundingClientRect(), b=link.getBoundingClientRect();
          return panel.scrollWidth<=panel.clientWidth+1 && (a.right<=b.left+1 || a.bottom<=b.top+1);
        }),p+' card content overlaps or overflows at '+width);
        await grant();
        assert.equal(await visible(),1,p+' duplicate after consent event');
      }
    }
    // Exercise the real controls and confirm no Google consent signal is created.
    for (const width of [375, 1366]) {
      await page.setViewportSize({width,height:900});
      await go('/education/dyeo/index.html');
      assert.equal(await visible(),1);
      await page.locator('.gg-ad-privacy').click();
      assert.match(page.url(),/privacy-policy\.html#privacy-choices$/);
      await page.locator('#gg-prefs-hide').click();
      assert.equal(await page.locator('#gg-prefs-hide').getAttribute('aria-pressed'),'true');
      assert.equal(await page.evaluate(()=>window.GyanGemConsent),undefined);
      await go('/education/dyeo/index.html');
      assert.equal(await visible(),0,'Preference did not hide affiliate recommendation');
      await go('/typing-speed-test.html');
      assert.equal(await visible(),0,'Preference did not persist across pages');
      await go('/privacy-policy.html');
      await page.locator('#gg-prefs-show').click();
      assert.equal(await page.locator('#gg-prefs-show').getAttribute('aria-pressed'),'true');
      await go('/education/dyeo/index.html');
      assert.equal(await visible(),1,'Preference did not restore the approved recommendation');
    }
    console.log('PASS reversible browser-local privacy preferences at mobile and desktop widths.');
    await page.setViewportSize({width:1366,height:900});
    // Promotion labels, title and disclosure stay readable on dark pages too.
    await page.emulateMedia({colorScheme:'dark'});
    for (const p of ['typing-speed-test.html','education/telangana-history-geography/day-23/index.html']){
      await go('/'+p);
      const active=page.locator('.gg-ad-slot:not([hidden])');
      assert.equal(await active.count(),1,p);
      const colors=await active.evaluate(e=>{
        const style=selector=>getComputedStyle(e.querySelector(selector));
        return [style('.gg-ad-label').color,style('.gg-ad-label').backgroundColor,
          style('.gg-ad-promotion strong').color,style('.gg-ad-promotion').backgroundColor,
          style('.gg-ad-disclosure').color,style('.gg-ad-link').color,style('.gg-ad-link').backgroundColor];
      });
      assert.deepEqual(colors,['rgb(99, 83, 73)','rgb(255, 253, 249)','rgb(73, 51, 38)','rgb(255, 253, 249)','rgb(95, 81, 71)','rgb(255, 255, 255)','rgb(105, 71, 48)'],p+' unreadable promotion theme');
    }
    await page.emulateMedia({colorScheme:'light'});
    await go(day); // An unpublished route must not inherit a real campaign.
    assert.equal(await visible(),0);
    await grant();
    assert.equal(requests,0,'Production config called Google');
    assert.equal(externalPromo,0);
    assert.equal(amazonRequests,0,'Production config contacted Amazon before click');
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
    assert.equal(amazonRequests,0,'Test contacted Amazon');
    console.log('Passed production affiliate and disabled layouts, contextual affiliate/sponsor, approvals, consent, one mock loader, withdrawal and fallback checks.');
  }finally{if(browser)await browser.close();server.close();}
})().catch(e=>{console.error(e);process.exitCode=1;server.close();});
