const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),test=require('node:test');
const root=path.join(__dirname,'..');
const read=f=>fs.readFileSync(path.join(root,f),'utf8');
const scripts=f=>Array.from(read(f).matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)).filter(m=>!m[1].includes('src=')&&!m[1].includes('application/ld+json')).map(m=>m[2]);
const code=f=>scripts(f).at(-1);
function mock(){
 const els=new Map,urls=new Map,downloads=[];let count=0;
 const canvas=new Proxy({},{get:(o,k)=>o[k]??(()=>{}),set:(o,k,v)=>(o[k]=v,true)});
 function node(){return {textContent:'',innerHTML:'',style:{},classList:{add(){},remove(){},toggle(){}},value:'',children:[],dataset:{},disabled:false,setAttribute(){},addEventListener(){},removeEventListener(){},appendChild(e){this.children.push(e)},insertAdjacentHTML(){},querySelectorAll(){return []},focus(){},remove(){},click(){if(this.download)downloads.push({name:this.download,blob:urls.get(this.href)})},getContext:()=>canvas}}
 const document={readyState:'loading',getElementById:id=>{if(!els.has(id))els.set(id,node());return els.get(id)},querySelectorAll:s=>s==='.level'?[node(),node(),node()]:[],addEventListener(){},createElement:node,body:node(),baseURI:'https://example.invalid/'};
 const c=vm.createContext({document,Math:Object.create(Math),console,TextEncoder,Blob,URL:{createObjectURL(b){const u='blob:'+ ++count;urls.set(u,b);return u},revokeObjectURL:u=>urls.delete(u)},Date,localStorage:{getItem:()=>null,setItem(){}},setTimeout:f=>{queueMicrotask(f);return 1},clearTimeout(){},setInterval:()=>1,clearInterval(){},requestAnimationFrame:()=>1,cancelAnimationFrame(){},performance:{now:()=>0},addEventListener(){},devicePixelRatio:1});c.window=c;return {c,downloads}
}
const pages=['audio-cutter.html','video-cutter.html','bring-chick-home.html','snakes-and-ladders.html','little-maze-adventures.html'];
test('All pages parse, have sitemap and catalogue links, and do not load CDN scripts/fonts',()=>{
 const sitemap=read('sitemap.xml'),catalogue=read('utility-tools.html'),games=read('brain-gym.html');
 assert.ok(sitemap.includes('https://www.gyangem.com/brain-gym.html'));
 for(const f of [...pages,'utility-tools.html','index.html','brain-gym.html'])for(const s of scripts(f))new vm.Script(s);
 for(const f of pages){
  if(f==='audio-cutter.html'||f==='video-cutter.html'){
   assert.ok(catalogue.includes('href: "'+f+'"'));assert.ok(read(f).includes('href="utility-tools.html"'));
  }else{
   assert.ok(games.includes('href="'+f+'"'));assert.ok(!catalogue.includes('href: "'+f+'"'));assert.ok(read(f).includes('href="brain-gym.html"'));
  }
  assert.ok(sitemap.includes('https://www.gyangem.com/'+f));
  assert.doesNotMatch(read(f),/<(?:script|link)\b[^>]*(?:src|href)="https?:\/\/[^"]+"[^>]*(?:rel="stylesheet"|<\/script>)/);
 }
});
test('600 generated mazes have reciprocal walls, closed exterior, and complete route',async()=>{
 const {c,downloads}=mock();
 vm.runInContext(code('little-maze-adventures.html').replace('newMaze();\n})();','newMaze();\nwindow.mazeTest={generate,makePDF};\n})();'),c);
 const result=vm.runInContext(`(()=>{const ds=[[0,-1,0,2],[1,0,1,3],[0,1,2,0],[-1,0,3,1]];let pass=0;for(const n of [7,13,19])for(let t=0;t<200;t++){const g=mazeTest.generate(n),q=[[0,0]],seen=new Set(['0,0']);for(let y=0;y<n;y++)for(let x=0;x<n;x++)for(const[dx,dy,w,o]of ds){const xx=x+dx,yy=y+dy,inside=xx>=0&&yy>=0&&xx<n&&yy<n;if(inside?g[y][x].w[w]!==g[yy][xx].w[o]:!g[y][x].w[w])throw Error('Invalid boundary');}for(let i=0;i<q.length;i++){const[x,y]=q[i];for(const[dx,dy,w]of ds){const xx=x+dx,yy=y+dy,k=xx+','+yy;if(!g[y][x].w[w]&&!seen.has(k)){seen.add(k);q.push([xx,yy]);}}}if(seen.size!==n*n||!seen.has((n-1)+','+(n-1)))throw Error('Unsolvable');pass++;}return pass})()`,c);
 assert.equal(result,600);
 vm.runInContext('mazeTest.makePDF()',c);assert.equal(downloads.length,1);
 const pdf=Buffer.from(await downloads[0].blob.arrayBuffer()).toString('utf8');assert.ok(pdf.startsWith('%PDF-1.4'));assert.ok(pdf.includes('/Count 1'));assert.ok(pdf.includes('START'));assert.ok(pdf.endsWith('%%EOF'));
});
test('Chick timer counts down, pauses, expires; placement and undo work',()=>{
 const {c}=mock();vm.runInContext(code('bring-chick-home.html'),c);
 assert.equal(vm.runInContext('state',c),'ready');
 vm.runInContext('A=()=>({currentTime:0});cluck=()=>{};beep=()=>{};sel="bar";hover=[4,0];place()',c);assert.equal(vm.runInContext('blocks.length',c),1);
 vm.runInContext('undo()',c);assert.equal(vm.runInContext('blocks.length',c),0);
 vm.runInContext('state="play";step(1);',c);assert.equal(vm.runInContext('time',c),59);
 vm.runInContext('state="paused";step(1)',c);assert.equal(vm.runInContext('time',c),59);
 vm.runInContext('state="play";time=.2;step(.25)',c);assert.equal(vm.runInContext('state',c),'lose');
 vm.runInContext('load(1)',c);assert.equal(vm.runInContext('time',c),55);assert.equal(vm.runInContext('state',c),'ready');
});
test('Snakes and ladders: ladder, snake, win, extra turn and mode switch race',async()=>{
 const {c}=mock();vm.runInContext(code('snakes-and-ladders.html'),c);
 await vm.runInContext('(async()=>{mode="two";newGame();mute=true;Math.random=()=>0;await roll()})()',c);
 assert.equal(vm.runInContext('P[0].pos',c),38);assert.equal(vm.runInContext('turn',c),1);
 await vm.runInContext('(async()=>{P[turn].pos=15;await roll()})()',c);assert.equal(vm.runInContext('P[1].pos',c),6);
 await vm.runInContext('(async()=>{P[turn].pos=99;await roll()})()',c);assert.equal(vm.runInContext('over',c),true);
 await vm.runInContext('(async()=>{newGame();Math.random=()=>.999;await roll()})()',c);assert.equal(vm.runInContext('turn',c),0);assert.equal(vm.runInContext('P[0].pos',c),6);
 await vm.runInContext('(async()=>{mode="two";newGame();const old=roll();mode="cpu";newGame();await old})()',c);
 assert.equal(vm.runInContext('turn',c),0);assert.equal(vm.runInContext('P[0].pos+P[1].pos',c),0);assert.equal(vm.runInContext('busy',c),false);
});
test('Timestamps reject malformed values and video resolution obeys both bounds',()=>{
 for(const [page,name] of [['audio-cutter.html','GyanGemAudioCutter'],['video-cutter.html','GyanGemVideoCutter']]){
  const {c}=mock();vm.runInContext(code(page),c);
  const run=s=>vm.runInContext(name+'.'+s,c);
  assert.equal(run('parseTime("00:01:02.500")'),62.5);assert.ok(Number.isNaN(run('parseTime("00::01.000")')));assert.ok(Number.isNaN(run('parseTime("Infinity:00:00")')));assert.equal(run('formatTime(1.001)'),'00:00:01.001');
  if(page==='video-cutter.html'){
   vm.runInContext(name+'.state.width=3840;'+name+'.state.height=1080;'+name+'.el.resSelect={value:"720"}',c);
   const d=run('computeTargetDimensions()');assert.ok(d.w<=1280&&d.h<=720);assert.equal(d.w,1280);
   vm.runInContext(name+'.state.width=1080;'+name+'.state.height=3840',c);const portrait=run('computeTargetDimensions()');assert.ok(portrait.w<=720&&portrait.h<=1280);
  }
 }
});
test('Real WAV and LAME MP3 worker encodes media with correct signatures and fades',()=>{
 const source=/const WAV_WORKER_SOURCE = `([\s\S]*?)`;/.exec(code('audio-cutter.html'))[1],lame=read('libs/lame.min.js');
 for(const [format,bitrate] of [['wav',192],['mp3',128],['mp3',192],['mp3',256],['mp3',320]]){
  let done,error;const c=vm.createContext({self:{postMessage:m=>{if(m.type==='done')done=m.buffer;else if(m.type==='error')error=m.message}},importScripts:()=>vm.runInContext(lame,c)});
  vm.runInContext(source,c);const sampleRate=44100,numFrames=66150,channels=[new Float32Array(numFrames),new Float32Array(numFrames)];
  for(let i=0;i<numFrames;i++)for(const ch of channels)ch[i]=.5*Math.cos(i/sampleRate*440*2*Math.PI);
  c.self.onmessage({data:{channels,sampleRate,numFrames,format,bitrate,fadeInFrames:2205,fadeOutFrames:2205,encoderUrl:'libs/lame.min.js'}});
  assert.ok(done,error);const b=Buffer.from(done);
  if(format==='wav'){assert.equal(b.toString('ascii',0,4),'RIFF');assert.equal(b.readUInt32LE(24),sampleRate);assert.equal(b.readUInt16LE(22),2);assert.equal(b.readUInt32LE(40),numFrames*4);assert.equal(b.readInt16LE(44),0);assert.equal(b.readInt16LE(b.length-2),0);}
  else{assert.equal(b[0],255);assert.equal(b[1]&224,224);assert.ok(b.length>10000);assert.notEqual(b.toString('ascii',0,4),'RIFF');}
  if(process.env.GG_TEST_OUTPUT){fs.mkdirSync(process.env.GG_TEST_OUTPUT,{recursive:true});fs.writeFileSync(path.join(process.env.GG_TEST_OUTPUT,`encoder-${bitrate}.${format}`),b);}
 }
});

test('Large recording mode separates uploaded size from decoded memory, and both tools cap input at 100 MB',()=>{
 const c=vm.createContext({window:{}});vm.runInContext(read('libs/large-audio.js'),c);
 assert.equal(c.window.GyanGemLargeAudio.needsStreaming(10,48000),false);
 assert.equal(c.window.GyanGemLargeAudio.needsStreaming(3000,48000),true);
 assert.equal(c.window.GyanGemLargeAudio.DECODE_BUDGET,256*1024*1024);
 for(const f of ['audio-cutter.html','video-cutter.html']){
  assert.match(read(f),/file\.size\s*>\s*100\*1024\*1024/);
  assert.match(read(f),/Maximum (?:audio|video) file size is 100 MB/);
 }
});

test('Noise reducer lowers measured noise without losing the wanted tones or length',()=>{
 const dsp=require('../libs/audio-noise-reduction.js'),sampleRate=48000,frames=sampleRate*4;
 let seed=5;const random=()=>{seed=(seed*1664525+1013904223)>>>0;return seed/4294967296*2-1;};
 const clean=new Float32Array(frames),noisy=new Float32Array(frames);
 for(let i=0;i<frames;i++){
   const t=i/sampleRate;clean[i]=t<1.2?0:.22*Math.sin(2*Math.PI*440*t)+.12*Math.sin(2*Math.PI*660*t);
   noisy[i]=clean[i]+.034*random()+.045*Math.sin(2*Math.PI*60*t);
 }
 const rms=(x,a,b,y)=>Math.sqrt(x.subarray(a,b).reduce((sum,v,i)=>sum+(v-(y?y[a+i]:0))**2,0)/(b-a));
 const tone=(x,f)=>{let a=0,b=0;for(let i=2*sampleRate;i<frames;i++){const w=2*Math.PI*f*i/sampleRate;a+=x[i]*Math.cos(w);b+=x[i]*Math.sin(w);}return Math.hypot(a,b)*2/(frames-2*sampleRate);};
 for(const profile of [null,dsp.learn([noisy.slice(0,sampleRate)],sampleRate)]){
   const out=noisy.slice();dsp.reduceInPlace([out],{sampleRate,strength:80,profile});
   assert.equal(out.length,frames);assert(out.every(Number.isFinite));
   const before=rms(noisy,sampleRate/4,sampleRate),after=rms(out,sampleRate/4,sampleRate);
   assert(20*Math.log10(before/after)>6,'Noise-only section reduced by >6 dB');
   assert(rms(out,2*sampleRate,frames,clean)<rms(noisy,2*sampleRate,frames,clean)*.65,'Mixed signal has less error');
   assert(Math.abs(tone(out,440)-tone(clean,440))<.025,'Wanted tone preserved');
 }
 const bypass=noisy.slice();dsp.reduceInPlace([bypass],{sampleRate,strength:0});assert.deepEqual(bypass,noisy);
 const profile=dsp.learn([noisy.slice(0,sampleRate),noisy.slice(0,sampleRate)],sampleRate);
 const all=[noisy.slice(),noisy.slice()];dsp.reduceInPlace(all,{sampleRate,strength:80,profile});
 const stream=dsp.create({sampleRate,strength:80,profile});
 let count=0,maxError=0;function append(block){
   for(let ch=0;ch<2;ch++)for(let i=0;i<block[ch].length;i++)maxError=Math.max(maxError,Math.abs(block[ch][i]-all[ch][count+i]));
   count+=block[0].length;
 }
 for(let i=0;i<frames;i+=3333)append(stream.push([noisy.slice(i,i+3333),noisy.slice(i,i+3333)]));
 append(stream.finish());assert.equal(count,frames);assert(maxError<1e-6,'Chunk boundaries preserve waveform');
 for(const length of [1,31,1024,2048,8193,48001]){
   const x=new Float32Array(length).fill(.1);dsp.reduceInPlace([x],{sampleRate,strength:60});assert(x.every(Number.isFinite));
 }
});
