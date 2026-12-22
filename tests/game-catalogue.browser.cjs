const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const crypto = require('node:crypto');
const root = path.resolve(__dirname, '..');
const jquery = require.resolve('jquery/dist/jquery.min.js');
const groups = {
  one: ['number-merge-quest','snake-adventure','tic-tac-toe','sudoku-master'],
  two: ['memory-match','word-search-adventure','reaction-time-challenge','treasure-detector'],
  three: ['bring-chick-home','snakes-and-ladders','little-maze-adventures']
};
const slugs = Object.values(groups).flat();
const mime = {'.html':'text/html; charset=utf-8','.js':'text/javascript','.css':'text/css','.jpg':'image/jpeg','.svg':'image/svg+xml','.png':'image/png'};
const server = http.createServer((rq,rs)=>{
  const name=path.resolve(root,'.'+decodeURIComponent(new URL(rq.url,'http://localhost').pathname));
  if(!name.startsWith(root+path.sep)){rs.writeHead(403).end();return;}
  fs.readFile(name,(err,buf)=>{if(err){rs.writeHead(404).end();return;}rs.writeHead(200,{'content-type':mime[path.extname(name)]||'application/octet-stream'}).end(buf);});
});
async function waitFor(p, selector, timeout=12000){await p.locator(selector).first().waitFor({state:'visible',timeout});}
async function snap(p, slug, selector){
  const file=path.join(root,'assets','game-previews',slug+'.jpg');
  const locator=p.locator(selector).first();
  await locator.scrollIntoViewIfNeeded();
  const buf=await locator.screenshot({type:'jpeg',quality:52,scale:'css',animations:'allow'});
  assert(buf.length>1000 && buf.length<350000,'Screenshot size');
  if(!fs.existsSync(file)){
    const sha=crypto.createHash('sha1').update('blob '+buf.length+'\0').update(buf).digest('hex');
    const pieces=buf.toString('base64').match(/.{1,1800}/g);
    console.log('GG_HASH|'+slug+'|'+sha+'|'+buf.length);
    pieces.forEach((v,i)=>console.log('GG_PREVIEW|'+slug+'|'+i+'|'+pieces.length+'|'+v));
  } else {
    const saved=fs.readFileSync(file);
    assert(saved[0]===255&&saved[1]===216&&saved.length>1000,'Committed JPEG valid');
  }
}
async function choose(p,id,val){await p.locator('#'+id).selectOption(val);}
async function click(p,id){await p.locator('#'+id).click();}
async function runGame(p, slug, preview){
  const shot=async s=>{if(preview)await snap(p,slug,s);};
  switch(slug){
    case 'number-merge-quest':{
      const board=p.locator('#gridBoard .cell-slot');await waitFor(p,'#gridBoard .tile');
      assert.equal(await board.count(),25);
      const values=(await board.allTextContents()).map(Number);
      const i=values.findIndex((v,i)=>v>0&&((i%5!==4&&v===values[i+1])||(i<20&&v===values[i+5])));
      assert(i>=0);const j=i%5!==4&&values[i]===values[i+1]?i+1:i+5;
      await board.nth(i).locator('.tile').click();await board.nth(j).locator('.tile').click();
      await p.waitForTimeout(300);
      assert.equal(Number(await p.locator('#statMoves').textContent()),1);
      await shot('#gridBoard');
      if(await p.locator('#btnUndo').isEnabled()){await click(p,'btnUndo');assert.equal(Number(await p.locator('#statMoves').textContent()),0);}
      break;
    }
    case 'snake-adventure':
      await choose(p,'modeSelect','relaxed');await click(p,'btnOverlayStart');await p.waitForFunction(()=>!document.getElementById('btnPause').disabled);
      await p.keyboard.press('ArrowDown');await shot('#gameCanvas');
      await click(p,'btnPause');await waitFor(p,'#pauseOverlay');await click(p,'btnOverlayResume');break;
    case 'tic-tac-toe':{
      await choose(p,'modeSelect','two');await choose(p,'sizeSelect','3');
      const cells=p.locator('#boardGrid .cell');assert.equal(await cells.count(),9);
      await cells.nth(0).click();await cells.nth(4).click();await cells.nth(1).click();
      await shot('#boardGrid');
      await cells.nth(3).click();await cells.nth(2).click();
      assert(await p.locator('#btnUndo').isDisabled());assert.equal(await p.locator('#boardGrid .mark-svg').count(),5);
      break;
    }
    case 'sudoku-master':{
      await waitFor(p,'#playGrid .cell.given');await p.locator('#genOverlay').waitFor({state:'hidden',timeout:20000});
      assert.equal(await p.locator('#playGrid .cell').count(),81);await shot('#playGrid');
      await choose(p,'playSize','4');await click(p,'btnNewPuzzle');
      await p.locator('#genOverlay').waitFor({state:'hidden',timeout:20000});
      assert.equal(await p.locator('#playGrid .cell').count(),16);
      const puzzle=(await p.locator('#playGrid .cell').allTextContents()).map(v=>Number(v.trim())||0);
      let solutions=0;function solve(){const i=puzzle.indexOf(0);if(i<0){solutions++;return;}const r=i>>2,c=i%4;for(let v=1;v<=4&&solutions<2;v++){if(puzzle.some((x,j)=>x===v&&((j>>2)===r||j%4===c||((j>>3)===(r>>1)&&((j%4)>>1)===(c>>1)))))continue;puzzle[i]=v;solve();puzzle[i]=0;}}solve();assert.equal(solutions,1);
      await click(p,'btnHint');await waitFor(p,'#hintBox');break;
    }
    case 'memory-match':{
      await choose(p,'optPreview','5');await click(p,'btnStartGame');await waitFor(p,'#boardGrid .memory-card.flipped');
      await shot('#boardGrid');
      await p.waitForFunction(()=>!document.querySelector('.memory-card.flipped'),{},{timeout:10000});
      const cards=p.locator('#boardGrid .memory-card');assert((await cards.count())>=4);await cards.nth(0).click();await cards.nth(1).click();assert(Number(await p.locator('#hudMoves').textContent())>=1);
      await click(p,'btnPause');await waitFor(p,'#pauseOverlay');await click(p,'btnResumeOverlay');break;
    }
    case 'word-search-adventure':
      await waitFor(p,'#gridContainer .cell');await click(p,'solutionBtn');await waitFor(p,'#gridContainer .solution-cell');await shot('#gridContainer');
      await click(p,'tabCustom');await p.locator('#customTitle').fill('<img src=x onerror="window.bad=1">');
      await p.locator('#customWordsInput').fill('APPLE, MANGO, PEAR, LIME');await click(p,'generateCustomBtn');
      assert((await p.locator('#puzzleTitleDisplay').textContent()).includes('<img'));
      await p.evaluate(()=>{window.print=()=>{};});await click(p,'printPuzzleBtn');assert.equal(await p.locator('#printArea img').count(),0);
      break;
    case 'reaction-time-challenge':
      await choose(p,'trialsSelect','5');await click(p,'startBtn');await waitFor(p,'#arena.state-waiting');await click(p,'pauseBtn');await click(p,'resumeBtn');
      await waitFor(p,'#arena.state-go',15000);assert((await p.locator('#hudTrial').textContent()).startsWith('1 /'));
      await shot('#arena');await p.locator('#arena').click();await p.waitForFunction(()=>document.getElementById('hudCorrect').textContent.trim()!=='0');break;
    case 'treasure-detector':
      await waitFor(p,'#grid .cell');await p.locator('#grid .cell').nth(0).click();await waitFor(p,'#grid .revealed');await shot('#grid');
      assert.equal(await p.locator('#grid .trap-hit').count(),0);
      if(await p.locator('#grid .cell:not(.revealed)').count()){await p.locator('#grid .cell:not(.revealed)').first().click({button:'right'});assert((await p.locator('#grid .flagged').count())>0);}
      break;
    case 'bring-chick-home':await shot('#cv');break;
    case 'snakes-and-ladders':await shot('#board');break;
    case 'little-maze-adventures':await shot('#maze');break;
  }
}
(async()=>{
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 const base='http://127.0.0.1:'+server.address().port;
 const browser=await chromium.launch({headless:true});
 const failures=[];
 try{
  for(const slug of groups[process.argv[2]]||slugs){
    for(const viewport of [{width:640,height:960},{width:375,height:812}]){
      const ctx=await browser.newContext({viewport,deviceScaleFactor:1,hasTouch:viewport.width===375,isMobile:viewport.width===375});
      const p=await ctx.newPage();const errors=[],external=[];
      p.on('pageerror',e=>errors.push(e.message));await p.route('**/*',r=>{const u=r.request().url();if(u.startsWith(base)||u.startsWith('blob:')||u.startsWith('data:'))return r.continue();external.push(u);return r.abort();});
      try{
        assert.equal((await p.goto(base+'/'+slug+'.html')).status(),200);
        await runGame(p,slug,viewport.width===640);
        assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
        assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),'Page must fit viewport');
        console.log('PASS '+slug+' '+viewport.width+'px');
      } catch(e){failures.push(slug+' '+viewport.width+': '+e.stack);console.log('FAIL '+slug+' '+viewport.width+': '+e.message);}
      await ctx.close();
    }
  }
  if(process.argv[2]==='three'||!process.argv[2]){
    const p=await browser.newPage({viewport:{width:375,height:812}});
    await p.route('https://code.jquery.com/**',r=>r.fulfill({path:jquery,contentType:'text/javascript'}));
    await p.goto(base+'/utility-tools.html');await p.locator('[data-category="games"]').first().click();
    const cards=p.locator('#toolsListGrid .game-card');assert.equal(await cards.count(),11);
    const urls=await cards.locator('a').evaluateAll(a=>a.map(x=>x.getAttribute('href')));assert.deepEqual(urls.sort(),slugs.map(x=>x+'.html').sort());
    assert.equal(await cards.locator('img.game-preview').count(),11);
    if(slugs.every(x=>fs.existsSync(path.join(root,'assets','game-previews',x+'.jpg')))){
      for(const img of await cards.locator('img').all()){await img.scrollIntoViewIfNeeded();await p.waitForFunction(e=>e.complete&&e.naturalWidth>0,await img.elementHandle());}
    }
    console.log('PASS game catalogue: 11 actual links and preview images');await p.close();
  }
 }finally{await browser.close();server.close();}
 assert.deepEqual(failures,[]);
})().catch(e=>{console.error(e);process.exitCode=1;});
