/* Run after installing Playwright Chromium and ffmpeg/ffprobe. */
const {chromium}=require('playwright'),http=require('node:http'),fs=require('node:fs'),os=require('node:os'),path=require('node:path'),assert=require('node:assert/strict'),{execFileSync}=require('node:child_process');
const root=path.resolve(__dirname,'..'),tmp=fs.mkdtempSync(path.join(os.tmpdir(),'gyangem-media-'));
const files=new Set(['audio-cutter.html','video-cutter.html','bring-chick-home.html','snakes-and-ladders.html','little-maze-adventures.html','libs/lame.min.js','libs/large-audio.js','libs/audio-noise-reduction.js','libs/audio-noise-preview.js','assets/utility-design.css']);
const server=http.createServer((req,res)=>{const name=decodeURIComponent(req.url.split('?')[0].slice(1));if(!files.has(name)){res.writeHead(404);return res.end();}res.setHeader('Content-Type',name.endsWith('.js')?'text/javascript':name.endsWith('.css')?'text/css':'text/html; charset=utf-8');fs.createReadStream(path.join(root,name)).pipe(res);});
const run=(f,args)=>execFileSync(f,args,{stdio:['ignore','pipe','pipe']});
const probe=f=>JSON.parse(run('ffprobe',['-v','error','-show_format','-show_streams','-of','json',f]).toString());
const save=async(p,id,name)=>{const [download]=await Promise.all([p.waitForEvent('download'),p.locator(id).click()]);const dest=path.join(tmp,name);await download.saveAs(dest);return dest;};
const setTime=async(p,id,value)=>{await p.locator(id).fill(value);await p.locator(id).press('Tab');};
function padMp4(file,bytes){
 const size=fs.statSync(file).size,remaining=bytes-size;
 assert.ok(remaining>=8,'Padding fixture is too small');
 const header=Buffer.alloc(8);header.writeUInt32BE(remaining);header.write('free',4);
 fs.appendFileSync(file,header);fs.truncateSync(file,bytes);
}
function padWebm(file,bytes){
 const size=fs.statSync(file).size,remaining=bytes-size;
 assert.ok(remaining>=9);
 const header=Buffer.alloc(9);header[0]=0xec;header.writeBigUInt64BE((1n<<56n)+BigInt(remaining-9),1);
 fs.appendFileSync(file,header);fs.truncateSync(file,bytes);
}
async function main(){
 run('ffmpeg',['-v','error','-f','lavfi','-i','sine=frequency=440:sample_rate=44100:duration=4','-ac','2','-y',path.join(tmp,'original.wav')]);
 run('ffmpeg',['-v','error','-f','lavfi','-i','testsrc2=size=320x180:rate=25:duration=4','-f','lavfi','-i','sine=frequency=440:sample_rate=44100:duration=4','-c:v','libvpx','-c:a','libopus','-shortest','-y',path.join(tmp,'original.webm')]);
 // A deterministic 4-second voice-like two-tone mix with steady noise and hum.
 const sr=44100,frames=sr*4,mixed=Buffer.alloc(44+frames*2);mixed.write('RIFF',0);mixed.writeUInt32LE(36+frames*2,4);mixed.write('WAVEfmt ',8);mixed.writeUInt32LE(16,16);mixed.writeUInt16LE(1,20);mixed.writeUInt16LE(1,22);mixed.writeUInt32LE(sr,24);mixed.writeUInt32LE(sr*2,28);mixed.writeUInt16LE(2,32);mixed.writeUInt16LE(16,34);mixed.write('data',36);mixed.writeUInt32LE(frames*2,40);
 let randomSeed=11;for(let i=0;i<frames;i++){
  randomSeed=(randomSeed*1664525+1013904223)>>>0;const t=i/sr,noise=.035*(2*randomSeed/4294967296-1)+.045*Math.sin(2*Math.PI*60*t);
  const signal=t<1.2?0:.22*Math.sin(2*Math.PI*440*t)+.12*Math.sin(2*Math.PI*660*t);
  mixed.writeInt16LE(Math.round(32767*(signal+noise)),44+i*2);
 }
 const noisy=path.join(tmp,'noise-test.wav');fs.writeFileSync(noisy,mixed);
 // Real long AAC in an M4A container. A valid free box sets the exact
 // test input sizes without spending time encoding random noise.
 const mb=1024*1024,seed=path.join(tmp,'seed.m4a'),long=path.join(tmp,'long-60.m4a'),max=path.join(tmp,'long-100.m4a');
 run('ffmpeg',['-v','error','-f','lavfi','-i','sine=frequency=440:sample_rate=48000:duration=8','-ac','2','-c:a','aac','-b:a','128k','-y',seed]);
 run('ffmpeg',['-v','error','-stream_loop','-1','-i',seed,'-t','3000','-c','copy','-movflags','+faststart','-y',long]);
 padMp4(long,60*mb);fs.copyFileSync(long,max);padMp4(max,100*mb);
 const over=path.join(tmp,'over-100.m4a');fs.writeFileSync(over,'');fs.truncateSync(over,100*mb+1);
 const largeVideo=path.join(tmp,'video-100.webm');fs.copyFileSync(path.join(tmp,'original.webm'),largeVideo);padWebm(largeVideo,100*mb);
 const overVideo=path.join(tmp,'video-over.webm');fs.writeFileSync(overVideo,'');fs.truncateSync(overVideo,100*mb+1);
 await new Promise(r=>server.listen(0,'127.0.0.1',r));const base='http://127.0.0.1:'+server.address().port+'/';
 const browser=await chromium.launch({headless:true,channel:process.env.GG_MEDIA_BROWSER_CHANNEL||undefined,args:['--no-sandbox']});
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
  // Learn a noise-only profile, compare original/processed previews, then
  // export the selected range; the original file is never overwritten.
  await p.locator('#ggAcNewFileBtn').click();await p.locator('#ggAcFileInput').setInputFiles(noisy);
  await p.locator('#ggAcWorkspace').waitFor({state:'visible'});
  assert.equal(await p.locator('#ggAcNoiseToggle').isChecked(),false);
  await setTime(p,'#ggAcEndInput','00:00:01.000');await p.locator('#ggAcLearnNoiseBtn').click();
  await p.waitForFunction(()=>!!GyanGemAudioCutter.state.noiseProfile);
  assert(await p.locator('#ggAcNoiseToggle').isChecked());
  await p.locator('#ggAcResetTrimBtn').click();
  await p.locator('#ggAcNoiseStrength').fill('80');
  await p.locator('#ggAcNoisePreviewBtn').click();
  await p.locator('#ggAcNoiseComparison').waitFor({state:'visible'});
  const ab=await p.evaluate(async()=>{
    const rms=(data)=>{const v=new DataView(data);let sum=0,count=0;for(let i=44+11025*2;i<44+44100*2;i+=2){sum+=(v.getInt16(i,true)/32768)**2;count++;}return Math.sqrt(sum/count);};
    const [a,b]=await Promise.all(['ggAcNoiseBefore','ggAcNoiseAfter'].map(id=>fetch(document.getElementById(id).src).then(r=>r.arrayBuffer())));
    return {lengthA:a.byteLength,lengthB:b.byteLength,before:rms(a),after:rms(b)};
  });
  assert.equal(ab.lengthA,ab.lengthB);assert(ab.after<ab.before*.55,'Noise preview actually reduces noise');
  await p.locator('#ggAcFormatSelect').selectOption('wav');await p.locator('#ggAcExportBtn').click();
  await p.locator('#ggAcResultCard').waitFor({state:'visible'});const cleanWav=await save(p,'#ggAcDownloadLink','clean.wav');
  const cleanBytes=fs.readFileSync(cleanWav);assert.equal(cleanBytes.readUInt32LE(40),frames*2);
  const r0=(data)=>{let sum=0;for(let i=11025;i<44100;i++)sum+=(data.readInt16LE(44+i*2)/32768)**2;return Math.sqrt(sum/(44100-11025));};
  assert(r0(cleanBytes)<r0(mixed)*.55,'Cleaned WAV reduces measured noise');
  await p.locator('#ggAcFormatSelect').selectOption('mp3');await p.locator('#ggAcExportBtn').click();
  await p.locator('#ggAcResultCard').waitFor({state:'visible'});result=probe(await save(p,'#ggAcDownloadLink','clean.mp3'));
  assert.equal(result.streams[0].codec_name,'mp3');assert.ok(Math.abs(Number(result.format.duration)-4)<.15);
  await mobile();console.log('Noise profile, A/B comparison, WAV and MP3 noise-reduced export verified');
  // Reproduces the original failure: a ~50-minute M4A that would require
  // >1 GB of fully decoded PCM. Only the chosen 1.5 s is encoded.
  console.log('Native AAC support:',await p.evaluate(()=>new Audio().canPlayType('audio/mp4; codecs="mp4a.40.2"')));
  await p.locator('#ggAcNewFileBtn').click();
  await p.locator('#ggAcFileInput').setInputFiles(long);
  try{await p.locator('#ggAcLargeModeNotice').waitFor({state:'visible',timeout:30000});}catch(err){console.log('M4A load diagnostics',await p.evaluate(()=>({canPlay:new Audio().canPlayType('audio/mp4; codecs="mp4a.40.2"'),error:document.getElementById('ggAcErrorBanner').textContent,info:document.getElementById('ggAcInfoBanner').textContent,streaming:!!GyanGemAudioCutter.state.streamMedia})));throw err;}
  assert.ok(await p.evaluate(()=>GyanGemAudioCutter.state.audioBuffer.streaming&&GyanGemAudioCutter.state.audioBuffer.duration>2500));
  assert.equal(await p.locator('#ggAcMetaSize').textContent(),'60.00 MB');
  await setTime(p,'#ggAcStartInput','00:20:00.000');await setTime(p,'#ggAcEndInput','00:20:01.500');
  await p.locator('#ggAcPreviewSelBtn').click();await p.waitForTimeout(250);assert.ok(await p.evaluate(()=>GyanGemAudioCutter.state.isPlaying));await p.locator('#ggAcPauseBtn').click();
  await p.locator('#ggAcFormatSelect').selectOption('wav');await p.locator('#ggAcExportBtn').click();
  await p.locator('#ggAcResultCard').waitFor({state:'visible',timeout:45000});const largeWav=await save(p,'#ggAcDownloadLink','large-trim.wav');
  result=probe(largeWav);assert.equal(result.streams[0].codec_name,'pcm_s16le');assert.ok(Math.abs(Number(result.format.duration)-1.5)<.17);
  const pcm=fs.readFileSync(largeWav);assert.ok(pcm.subarray(44).some(x=>x!==0),'Large-file WAV has real signal');
  await p.locator('#ggAcFormatSelect').selectOption('mp3');await p.locator('#ggAcExportBtn').click();
  await p.locator('#ggAcResultCard').waitFor({state:'visible',timeout:45000});result=probe(await save(p,'#ggAcDownloadLink','large-trim.mp3'));
  assert.equal(result.streams[0].codec_name,'mp3');assert.ok(Math.abs(Number(result.format.duration)-1.5)<.22);
  // Enable reduction on the same 60 MB streaming recording and verify exact-duration nonempty output.
  assert.equal(await p.locator('#ggAcNoiseToggle').isChecked(),false);
  await p.locator('#ggAcNoiseToggle').check();await p.locator('#ggAcFormatSelect').selectOption('wav');await p.locator('#ggAcExportBtn').click();
  await p.locator('#ggAcResultCard').waitFor({state:'visible',timeout:45000});
  const streamClean=await save(p,'#ggAcDownloadLink','large-clean.wav');result=probe(streamClean);
  assert.equal(result.streams[0].codec_name,'pcm_s16le');assert(Math.abs(Number(result.format.duration)-1.5)<.17);
  assert(fs.readFileSync(streamClean).subarray(44).some(v=>v!==0));
  console.log('Noise reduction on 60 MB native streaming recording verified');
  await p.locator('#ggAcNewFileBtn').click();await p.locator('#ggAcFileInput').setInputFiles(max);
  await p.locator('#ggAcLargeModeNotice').waitFor({state:'visible',timeout:30000});assert.equal(await p.locator('#ggAcMetaSize').textContent(),'100.00 MB');
  await setTime(p,'#ggAcEndInput','00:00:05.000');await p.locator('#ggAcExportBtn').click();await p.locator('#ggAcCancelBtn').click();
  await p.locator('#ggAcCancelBtn').waitFor({state:'hidden'});assert.ok(await p.evaluate(()=>!GyanGemAudioCutter.state.streamJob));
  await p.locator('#ggAcNewFileBtn').click();await p.locator('#ggAcFileInput').setInputFiles(over);await p.locator('#ggAcErrorBanner').waitFor({state:'visible'});assert.match(await p.locator('#ggAcErrorBanner').textContent(),/100 MB/);
  console.log('Verified 60 MB M4A selected-range WAV/MP3 exports; 100 MB accepted, larger rejected, cancel and reset verified');
  await route('video-cutter.html');await p.locator('#ggVcFileInput').setInputFiles(largeVideo);await p.locator('#ggVcWorkspace').waitFor({state:'visible'});
  assert.equal(await p.locator('#ggVcMetaSize').textContent(),'100.00 MB');
  const webm=await p.locator('#ggVcFormatSelect option').evaluateAll(o=>o.find(x=>x.value==='video/webm;codecs=vp8,opus')?.value||o.find(x=>x.value==='video/webm')?.value||o.find(x=>x.value.startsWith('video/webm'))?.value);
  assert.ok(webm,'WebM recording unsupported');await p.locator('#ggVcFormatSelect').selectOption(webm);
  await setTime(p,'#ggVcEndInput','00:00:01.500');await p.locator('#ggVcExportBtn').click();
  await p.locator('#ggVcResultCard').waitFor({state:'visible',timeout:35000});result=probe(await save(p,'#ggVcDownloadLink','trim.webm'));
  assert.ok(result.streams.some(s=>s.codec_type==='video'&&s.width===320&&s.height===180));assert.ok(result.streams.some(s=>s.codec_type==='audio'));
  // Cancel and retry a nonzero selection, with audio removed.
  await setTime(p,'#ggVcStartInput','00:00:00.400');await setTime(p,'#ggVcEndInput','00:00:02.200');await p.locator('#ggVcExportBtn').click();await p.locator('#ggVcCancelBtn').click();await p.locator('#ggVcCancelBtn').waitFor({state:'hidden'});
  await p.locator('#ggVcMuteExportToggle').check();await p.locator('#ggVcExportBtn').click();await p.locator('#ggVcResultCard').waitFor({state:'visible',timeout:35000});
  result=probe(await save(p,'#ggVcDownloadLink','muted.webm'));assert.ok(result.streams.some(s=>s.codec_type==='video'));assert.ok(!result.streams.some(s=>s.codec_type==='audio'));await mobile();console.log('Browser 100 MB video export, cancel/retry and mute verified');
  await p.locator('#ggVcNewVideoBtn').click();await p.locator('#ggVcFileInput').setInputFiles(overVideo);await p.locator('#ggVcErrorBanner').waitFor({state:'visible'});assert.match(await p.locator('#ggVcErrorBanner').textContent(),/100 MB/);
  await route('bring-chick-home.html');await p.locator('#pause').click();await p.waitForTimeout(1200);assert.ok(Number.parseInt(await p.locator('#clock').textContent())<60);await p.locator('#pause').click();assert.equal(await p.locator('#pause').textContent(),'Resume');await p.locator('#rst').click();assert.equal(await p.locator('#clock').textContent(),'60s');await mobile();
  await route('snakes-and-ladders.html');await p.locator('[data-m=two]').click();await p.locator('[data-m=mute]').click();await p.evaluate(()=>Math.random=()=>0);await p.locator('#go').click();await p.waitForFunction(()=>P[0].pos===38&&!busy);await p.locator('#go').click();await p.locator('[data-m=cpu]').click();await p.waitForTimeout(3500);assert.equal(await p.evaluate(()=>P[0].pos+P[1].pos),0);await mobile();
  await route('little-maze-adventures.html');for(let i=0;i<50&&!await p.locator('#winbox').isVisible();i++){await p.locator('#hint').click();const m=/Try moving (up|right|down|left)/.exec(await p.locator('#status').textContent());assert.ok(m);await p.locator('[data-dir='+m[1]+']').click();}
  assert.ok(await p.locator('#winbox').isVisible(),'Could not solve Easy maze with hints');const pdf=await save(p,'#download','maze.pdf');assert.ok(fs.readFileSync(pdf).subarray(0,8).toString().startsWith('%PDF-1.4'));await mobile();
  assert.deepEqual(errors,[]);console.log('Browser game controls, PDF, mobile widths and page errors verified');await ctx.close();
 }finally{await browser.close();server.close();fs.rmSync(tmp,{recursive:true,force:true});}
}
main().catch(err=>{console.error(err);server.close();process.exitCode=1;});
