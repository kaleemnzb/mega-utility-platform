/* Run after installing Playwright Chromium and ffmpeg/ffprobe. */
const {chromium}=require('playwright'),http=require('node:http'),fs=require('node:fs'),os=require('node:os'),path=require('node:path'),assert=require('node:assert/strict'),{execFileSync}=require('node:child_process');
const root=path.resolve(__dirname,'..'),tmp=fs.mkdtempSync(path.join(os.tmpdir(),'gyangem-media-'));
const files=new Set(['audio-cutter.html','video-cutter.html','bring-chick-home.html','snakes-and-ladders.html','little-maze-adventures.html','libs/lame.min.js']);
const server=http.createServer((req,res)=>{const name=decodeURIComponent(req.url.split('?')[0].slice(1));if(!files.has(name)){res.writeHead(404);return res.end();}res.setHeader('Content-Type',name.endsWith('.js')?'text/javascript':'text/html; charset=utf-8');fs.createReadStream(path.join(root,name)).pipe(res);});
const run=(f,args)=>execFileSync(f,args,{stdio:['ignore','pipe','pipe']});
const probe=f=>JSON.parse(run('ffprobe',['-v','error','-show_format','-show_streams','-of','json',f]).toString());
const save=async(p,id,name)=>{const [download]=await Promise.all([p.waitForEvent('download'),p.locator(id).click()]);const dest=path.join(tmp,name);await download.saveAs(dest);return dest;};
const setTime=async(p,id,value)=>{await p.locator(id).fill(value);await p.locator(id).press('Tab');};
async function main(){
 run('ffmpeg',['-v','error','-f','lavfi','-i','sine=frequency=440:sample_rate=44100:duration=4','-ac','2','-y',path.join(tmp,'original.wav')]);
 run('ffmpeg',['-v','error','-f','lavfi','-i','testsrc2=size=320x180:rate=25:duration=4','-f','lavfi','-i','sine=frequency=440:sample_rate=44100:duration=4','-c:v','libvpx','-c:a','libopus','-shortest','-y',path.join(tmp,'original.webm')]);
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const base='http://127.0.0.1:'+server.address().port+'/';
 const browser=await chromium.launch({headless:true,args:['--no-sandbox']});
 try{
  const ctx=await browser.newContext({viewport:{width:1280,height:900},acceptDownloads:true});
  await ctx.route('**/*',r=>{const u=r.request().url();return /^https?:/.test(u)&&!u.startsWith(base)?r.abort():r.continue()});
  const p=await ctx.newPage();p.setDefaultTimeout(15000);const errors=[];p.on('pageerror',e=>errors.push(e.message));
  const route=async f=>{await p.goto(base+f);};
  const mobile=async()=>{await p.setViewportSize({width:390,height:844});assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+2),'Mobile horizontal overflow');await p.setViewportSize({width:1280,height:900});};
  await route('audio-cutter.html');await p.locator('#ggAcFileInput').setInputFiles(path.join(tmp,'original.wav'));await p.locator('#ggAcWorkspace').waitFor({state:'visible'});
  await setTime(p,'#ggAcStartInput','00:00:01.000');await setTime(p,'#ggAcEndInput','00:00:02.500');await p.locator('#ggAcExportBtn').click();
  await p.locator('#ggAcResultCard').waitFor({state:'visible'});let result=probe(await save(p,'#ggAcDownloadLink','trim.wav'));
  assert.equal(result.streams[0].codec_name,'pcm_s16le');assert.ok(Math.abs(Number(result.format.duration)-1.5)<.002);
  await p.locator('#ggAcFormatSelect').selectOption('mp3');await p.locator('#ggAcExportBtn').click();await p.locator('#ggAcResultCard').waitFor({state:'visible'});
  result=probe(await save(p,'#ggAcDownloadLink','trim.mp3'));assert.equal(result.streams[0].codec_name,'mp3');assert.ok(Math.abs(Number(result.format.duration)-1.5)<.15);await mobile();console.log('Browser WAV and MP3 export verified');
  await route('video-cutter.html');await p.locator('#ggVcFileInput').setInputFiles(path.join(tmp,'original.webm'));await p.locator('#ggVcWorkspace').waitFor({state:'visible'});
  const webm=await p.locator('#ggVcFormatSelect option').evaluateAll(o=>o.find(x=>x.value==='video/webm;codecs=vp8,opus')?.value||o.find(x=>x.value==='video/webm')?.value||o.find(x=>x.value.startsWith('video/webm'))?.value);
  assert.ok(webm,'WebM recording unsupported');await p.locator('#ggVcFormatSelect').selectOption(webm);
  await setTime(p,'#ggVcEndInput','00:00:01.500');await p.locator('#ggVcExportBtn').click();
  await p.locator('#ggVcResultCard').waitFor({state:'visible',timeout:35000});result=probe(await save(p,'#ggVcDownloadLink','trim.webm'));
  assert.ok(result.streams.some(s=>s.codec_type==='video'&&s.width===320&&s.height===180));assert.ok(result.streams.some(s=>s.codec_type==='audio'));
  // Cancel and retry a nonzero selection, with audio removed.
  await setTime(p,'#ggVcStartInput','00:00:00.400');await setTime(p,'#ggVcEndInput','00:00:02.200');await p.locator('#ggVcExportBtn').click();await p.locator('#ggVcCancelBtn').click();await p.locator('#ggVcCancelBtn').waitFor({state:'hidden'});
  await p.locator('#ggVcMuteExportToggle').check();await p.locator('#ggVcExportBtn').click();await p.locator('#ggVcResultCard').waitFor({state:'visible',timeout:35000});
  result=probe(await save(p,'#ggVcDownloadLink','muted.webm'));assert.ok(result.streams.some(s=>s.codec_type==='video'));assert.ok(!result.streams.some(s=>s.codec_type==='audio'));await mobile();console.log('Browser video export, cancel/retry and mute verified');
  await route('bring-chick-home.html');await p.locator('#pause').click();await p.waitForTimeout(1200);assert.ok(Number.parseInt(await p.locator('#clock').textContent())<60);await p.locator('#pause').click();assert.equal(await p.locator('#pause').textContent(),'Resume');await p.locator('#rst').click();assert.equal(await p.locator('#clock').textContent(),'60s');await mobile();
  await route('snakes-and-ladders.html');await p.locator('[data-m=two]').click();await p.locator('[data-m=mute]').click();await p.evaluate(()=>Math.random=()=>0);await p.locator('#go').click();await p.waitForFunction(()=>P[0].pos===38&&!busy);await p.locator('#go').click();await p.locator('[data-m=cpu]').click();await p.waitForTimeout(3500);assert.equal(await p.evaluate(()=>P[0].pos+P[1].pos),0);await mobile();
  await route('little-maze-adventures.html');for(let i=0;i<50&&!await p.locator('#winbox').isVisible();i++){await p.locator('#hint').click();const m=/Try moving (up|right|down|left)/.exec(await p.locator('#status').textContent());assert.ok(m);await p.locator('[data-dir='+m[1]+']').click();}
  assert.ok(await p.locator('#winbox').isVisible(),'Could not solve Easy maze with hints');const pdf=await save(p,'#download','maze.pdf');assert.ok(fs.readFileSync(pdf).subarray(0,8).toString().startsWith('%PDF-1.4'));await mobile();
  assert.deepEqual(errors,[]);console.log('Browser game controls, PDF, mobile widths and page errors verified');await ctx.close();
 }finally{await browser.close();server.close();fs.rmSync(tmp,{recursive:true,force:true});}
}
main().catch(err=>{console.error(err);server.close();process.exitCode=1;});
