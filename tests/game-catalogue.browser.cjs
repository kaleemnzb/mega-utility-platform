const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const root = path.resolve(__dirname, '..');
const jquery = require.resolve('jquery/dist/jquery.min.js');
const groups = {
  one: ['number-merge-quest','snake-adventure','tic-tac-toe','sudoku-master'],
  two: ['memory-match','word-search-adventure','reaction-time-challenge','treasure-detector'],
  three: ['bring-chick-home','snakes-and-ladders','little-maze-adventures','emoji-arcade']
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
  assert(fs.existsSync(file), 'Missing committed gameplay preview: '+slug);
  const saved=fs.readFileSync(file);
  assert(saved[0]===255&&saved[1]===216&&saved.length>1000,'Committed JPEG valid');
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
    case 'emoji-arcade': {
      await waitFor(p,'#mem-board button');await choose(p,'category-filter','faces');
      const cards=p.locator('#mem-board button');
      assert.equal(await cards.count(),16);
      const values=await cards.evaluateAll(xs=>xs.map(x=>x.dataset.emoji));
      assert.equal(new Set(values).size,8);
      const pair=values.map((v,i)=>v===values[0]?i:-1).filter(i=>i>=0);
      await cards.nth(pair[0]).click();await cards.nth(pair[1]).click();
      assert.equal(await p.locator('#mem-pairs').textContent(),'1 / 8');assert.equal(await p.locator('#global-score').textContent(),'15');
      await shot('#mem-board');await p.locator('.mem-grid-btn[data-grid="4x5"]').click();assert.equal(await cards.count(),20);
      await p.locator('[data-tab="odd"]').click();await click(p,'odd-start-btn');
      const odd=p.locator('#odd-board button'),emojis=await odd.allTextContents();
      const different=emojis.findIndex(x=>emojis.filter(y=>y===x).length===1);assert(different>=0);await odd.nth(different).click();
      await p.waitForFunction(()=>document.querySelector('#odd-round').textContent==='2');
      assert.equal(await p.locator('#global-score').textContent(),'27');
      await p.locator('[data-tab="quiz"]').click();const paused=await p.locator('#odd-time-text').textContent();await p.waitForTimeout(300);
      assert.equal(await p.locator('#odd-time-text').textContent(),paused);await click(p,'quiz-hint-btn');
      assert((await p.locator('#quiz-hint-text').textContent()).startsWith('Hint:'));assert.equal(await p.locator('#quiz-options button').count(),4);
      await p.locator('#quiz-options button').first().click();await click(p,'quiz-next-btn');assert.equal(await p.locator('#quiz-round').textContent(),'2');
      await p.locator('[data-tab="odd"]').click();await p.waitForFunction(v=>document.querySelector('#odd-time-text').textContent!==v,paused);break;
    }
  }
}

// The whole default board and the controls used to start/play must be in the initial
// viewport on normal desktop and tablet sizes. Instructions/records may remain below.
const fitSelectors={
 'bring-chick-home':['#cv','#tray','#rot','#pause','#rst','#mu'],
 'snakes-and-ladders':['#board','#go','#die','#modes'],
 'little-maze-adventures':['#maze','.levels','#newmaze','#hint','#download','.controls','#status'],
 'number-merge-quest':['#gridBoard','.difficulty-group','#btnUndo','#btnHint','#btnNewGame'],
 'snake-adventure':['#canvasWrapper','#modeSelect','#diffSelect','#themeSelect','#btnStart','#btnPause','.dpad'],
 'tic-tac-toe':['#boardGrid','#modeSelect','#sizeSelect','#diffSelect','#p1NameInput','#p2NameInput','#btnNewGame'],
 'sudoku-master':['#playGrid','#playSize','#btnNewPuzzle','#playNumpad','#btnHint','#btnRestart'],
 'memory-match':['#boardGrid','#btnHint','#btnPause','#btnNewGame'],
 'word-search-adventure':['#gridContainer','#langSelect','#categorySelect','#difficultySelect','#generateStandardBtn','#hintBtn','#pauseBtn','#newPuzzleBtn','.wordlist-panel'],
 'reaction-time-challenge':['#arena','#modeGrid','#difficultySelect','#trialsSelect','#startBtn','#pauseBtn','#restartBtn'],
 'treasure-detector':['#grid','#diffSelect','#modeSelect','#envSelect','#newGameBtn','#actionModeBtn','#hintBtn','#pauseBtn'],
 'emoji-arcade':['#mem-board','#mem-restart-btn','#category-filter','[data-tab=memory]']
};
async function verifyFit(p,slug,viewport){
 await p.evaluate(()=>window.scrollTo(0,0));
 const nav=p.locator('nav.gg-game-nav');assert.equal(await nav.count(),1);
 assert.deepEqual(await nav.locator('a').allTextContents(),['← GyanGem Home','← Brain Gym']);
 assert.deepEqual(await nav.locator('a').evaluateAll(x=>x.map(a=>a.getAttribute('href'))),['index.html','brain-gym.html']);
 assert.equal(await p.locator('link[href="assets/brain-gym-games.css"]').count(),1);
 assert(['flex','inline-flex'].includes(await nav.locator('a').first().evaluate(e=>getComputedStyle(e).display)),'Shared button style is applied');
 if(slug==='memory-match'){
  await check(['#modeGrid','#catGrid','#diffGrid','#optPlayers','#optPreview','#optTimed','#btnStartGame']);
  await click(p,'btnStartGame');await waitFor(p,'#boardGrid .memory-card');
 }
 if(slug==='sudoku-master')await p.locator('#genOverlay').waitFor({state:'hidden',timeout:20000});
 await check(['nav.gg-game-nav',...fitSelectors[slug]]);
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),'Page must fit viewport horizontally');
 async function check(selectors){
  const boxes=await p.evaluate(selectors=>selectors.map(sel=>{const e=document.querySelector(sel),r=e?.getBoundingClientRect();return {sel,rect:r?{x:r.x,y:r.y,w:r.width,h:r.height,bottom:r.bottom,right:r.right}:null}}),selectors);
  for(const {sel,rect:r} of boxes){
   assert(r&&r.w>0&&r.h>0,slug+' missing visible '+sel);
   assert(r.x>=-2&&r.y>=-2&&r.right<=viewport.width+3&&r.bottom<=viewport.height+3,slug+' '+viewport.width+'x'+viewport.height+' '+sel+' outside screen '+JSON.stringify(r));
  }
 }
}

(async()=>{
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 const base='http://127.0.0.1:'+server.address().port;
 const browser=await chromium.launch({headless:true});
 const failures=[];
 try{
  for(const slug of groups[process.argv[2]]||slugs){
    for(const viewport of [{width:1200,height:900},{width:640,height:960},{width:375,height:812}]){
      const ctx=await browser.newContext({viewport,deviceScaleFactor:1,hasTouch:viewport.width===375,isMobile:viewport.width===375});
      const p=await ctx.newPage();const errors=[],external=[];
      p.on('pageerror',e=>errors.push(e.message));await p.route('**/*',r=>{const u=r.request().url();if(u.startsWith(base)||u.startsWith('blob:')||u.startsWith('data:'))return r.continue();external.push(u);return r.abort();});
      try{
        assert.equal((await p.goto(base+'/'+slug+'.html')).status(),200);
        assert.equal(await p.locator('nav[aria-label="GyanGem navigation"] a[href="brain-gym.html"]').count(),1,'Game returns to Brain Gym');
        await runGame(p,slug,viewport.width===640);
        assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
        assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),'Page must fit viewport');
        console.log('PASS '+slug+' '+viewport.width+'px');
      } catch(e){failures.push(slug+' '+viewport.width+': '+e.stack);console.log('FAIL '+slug+' '+viewport.width+': '+e.message);}
      await ctx.close();
    }
  }
  for(const slug of groups[process.argv[2]]||slugs){
    for(const viewport of [{width:1366,height:650},{width:1024,height:768},{width:768,height:1024},{width:1024,height:600}]){
      const p=await browser.newPage({viewport});const errors=[];
      p.on('pageerror',e=>errors.push(e.message));await p.route('**/*',r=>r.request().url().startsWith(base)||r.request().url().startsWith('blob:')||r.request().url().startsWith('data:')?r.continue():r.abort());
      try{
        await p.goto(base+'/'+slug+'.html');await verifyFit(p,slug,viewport);
        assert.deepEqual(errors,[]);
        console.log('PASS viewport '+slug+' '+viewport.width+'x'+viewport.height);
      }catch(e){failures.push(slug+' '+viewport.width+'x'+viewport.height+': '+e.stack);console.log('FAIL viewport '+slug+' '+viewport.width+'x'+viewport.height+': '+e.message);}
      await p.close();
    }
  }
  if(process.argv[2]==='three'||!process.argv[2]){
    assert(slugs.every(x=>fs.existsSync(path.join(root,'assets','game-previews',x+'.jpg'))),'All twelve preview files must exist');
    const noJs=await browser.newContext({javaScriptEnabled:false});
    const staticPage=await noJs.newPage();await staticPage.goto(base+'/brain-gym.html');
    assert.equal(await staticPage.locator('#gameGrid a.game-card').count(),12,'Static game links remain visible without JavaScript');
    await noJs.close();
    for(const [width,columns] of [[1440,4],[1024,4],[900,2],[640,2],[375,1]]){
      const p=await browser.newPage({viewport:{width,height:900}});
      await p.route('https://code.jquery.com/**',r=>r.fulfill({path:jquery,contentType:'text/javascript'}));
      const errors=[];p.on('pageerror',e=>errors.push(e.message));
      await p.goto(base+'/index.html');
      assert.equal(await p.locator('#subjects .programme-card').count(),6);
      assert.deepEqual(await p.locator('#subjects .programme-card h3').allTextContents(),[
        'हिंदी साहित्य','Telangana DSC Preparation','Telangana History, Geography and Movement',
        'Computer Science','Deputy Educational Officer Exam Preparation','TG School Subjects'
      ]);
      assert.deepEqual(await p.locator('#subjects article.programme-card h3').allTextContents(),[
        'Telangana DSC Preparation'
      ],'Only the unpublished DSC programme remains a non-link');
      assert.deepEqual(await p.locator('#subjects a.programme-card').evaluateAll(es=>es.map(e=>e.getAttribute('href'))),[
        '/education/hindi-sahitya/','/education/telangana-history-geography/','/education/computer-science/','education/dyeo/index.html','/education/student-corner/'
      ]);
      assert.equal(await p.locator('.activity-grid a.activity-card').count(),2);
      assert.equal(await p.locator('.activity-grid a.activity-card[href="utility-tools.html"]').count(),1);
      assert.equal(await p.locator('.activity-grid a.activity-card[href="brain-gym.html"]').count(),1);
      assert.equal(await p.locator('#subjects a[href="utility-tools.html"],#subjects a[href="brain-gym.html"]').count(),0,'Utilities and games stay separate from subjects');
      assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),'Home must fit viewport');
      if(width<=1170){
        await p.locator('#menuToggle').click();
        assert(await p.locator('#mainNav a[href="brain-gym.html"]').isVisible());
        assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),'Expanded menu must fit');
        await p.locator('#menuToggle').click();
      }
      await p.locator('.activity-grid a.activity-card[href="brain-gym.html"]').click();
      await p.waitForURL('**/brain-gym.html');
      const rootGrid=p.locator('#gameGrid');
      async function checkLayout(grid,cards,expected){
        assert.equal(await cards.count(),expected);
        const layout=await grid.evaluate(el=>({display:getComputedStyle(el).display,columns:getComputedStyle(el).gridTemplateColumns.trim().split(' ').filter(Boolean).length,rect:el.getBoundingClientRect().toJSON()}));
        assert.equal(layout.display,'grid','Filtered or grouped cards must keep the responsive grid');
        assert.equal(layout.columns,columns,'Correct responsive column count');
        const rects=await cards.evaluateAll(els=>els.map(el=>({card:el.getBoundingClientRect().toJSON(),image:el.querySelector('.game-preview').getBoundingClientRect().toJSON(),fit:getComputedStyle(el.querySelector('.game-preview')).objectFit})));
        for(const item of rects){
          assert(item.card.width<=layout.rect.width/columns+2,'Card stretched past its allocated column');
          assert(item.image.height<=181 && item.image.height>=150,'Gameplay screenshot must stay compact');
          assert(item.image.width<=item.card.width && item.fit==='contain','Gameplay image must preserve proportions within its card');
          assert(item.card.left>=layout.rect.left-2&&item.card.right<=layout.rect.right+2,'Card must fit directory');
        }
        if(expected>=columns){
          const first=rects.slice(0,columns);
          assert(first.every(x=>Math.abs(x.card.top-first[0].card.top)<5),'First-row cards must align horizontally');
          if(columns>1)assert(first[1].card.left>first[0].card.left,'Cards must appear side by side');
        }
      }
      const cards=rootGrid.locator('.game-card:visible');
      await checkLayout(rootGrid,cards,12);
      assert.equal(await rootGrid.locator('.play-link,.game-card a,.game-card button').count(),0);
      const urls=await cards.evaluateAll(a=>a.map(x=>x.getAttribute('href')));
      assert.deepEqual(urls.sort(),slugs.map(x=>x+'.html').sort());
      for(const img of await cards.locator('img').all()){
        await img.scrollIntoViewIfNeeded();
        await p.waitForFunction(e=>e.complete&&e.naturalWidth>0,await img.elementHandle());
      }
      await p.locator('a.game-card[href="bring-chick-home.html"] img').click();
      await p.waitForURL('**/bring-chick-home.html');
      await p.goto(base+'/brain-gym.html');
      await p.locator('#gameSearch').fill('Bring Chick Home');await checkLayout(rootGrid,cards,1);
      await p.locator('#gameSearch').fill('Emoji Arcade');await checkLayout(rootGrid,cards,1);
      await p.locator('a.game-card[href="emoji-arcade.html"] img').click();await p.waitForURL('**/emoji-arcade.html');
      await p.locator('nav.gg-game-nav a[href="brain-gym.html"]').click();await p.waitForURL('**/brain-gym.html');
      await p.locator('#gameSearch').fill('not a real game');assert.equal(await cards.count(),0);assert(await p.locator('#noGames').isVisible());
      await p.locator('#gameSearch').fill('');await checkLayout(rootGrid,cards,12);
      assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),'Brain Gym must fit viewport');
      await p.locator('.main-nav a[href="utility-tools.html"]').click();
      await p.waitForURL('**/utility-tools.html');
      assert.equal(await p.locator('#categoryFilter option[value="games"]').count(),0);
      assert.equal(await p.locator('#toolsListGrid .game-card').count(),0);
      assert.equal(await p.locator('#toolsListGrid .tool-card').count(),43);
      await p.locator('a[data-category="media"]').click();
      assert.equal(await p.locator('#toolsListGrid .tool-card').count(),2);
      await p.locator('#directorySearch').fill('Audio Cutter');
      assert.equal(await p.locator('#toolsListGrid a.tool-card[href="audio-cutter.html"]').count(),1);
      assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+3),'Utility tools must fit viewport');
      await p.goto(base+'/utility-tools.html#tool-category-games');
      await p.waitForURL('**/brain-gym.html');
      await checkLayout(rootGrid,cards,12);
      assert.deepEqual(errors,[]);
      console.log('PASS Brain Gym '+width+'px: '+columns+' columns, home navigation, compact previews, search, utility separation and legacy link');await p.close();
    }
  }
 }finally{await browser.close();server.close();}
 assert.deepEqual(failures,[]);
})().catch(e=>{console.error(e);process.exitCode=1;});
