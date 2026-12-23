/* GyanGem: local native media playback and bounded, incremental audio export.
   Large input files are never converted into one full-file AudioBuffer. */
(function (global) {
  "use strict";
  const MiB = 1024 * 1024;
  const DECODE_BUDGET = 256 * MiB;
  const MAX_OUTPUT = 250 * MiB;

  function dispose(media) {
    if (!media) return;
    media.audio.pause();
    media.audio.removeAttribute("src");
    media.audio.load();
    URL.revokeObjectURL(media.url);
  }

  function probe(file) {
    const url = URL.createObjectURL(file);
    const audio = new Audio();
    audio.preload = "metadata";
    return new Promise(resolve => {
      let settled = false;
      const finish = ok => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        audio.removeEventListener("loadedmetadata", loaded);
        audio.removeEventListener("error", failed);
        if (ok) resolve({audio, url, duration: audio.duration});
        else { dispose({audio, url}); resolve(null); }
      };
      const loaded = () => finish(Number.isFinite(audio.duration) && audio.duration > 0);
      const failed = () => finish(false);
      const timer = setTimeout(failed, 10000);
      audio.addEventListener("loadedmetadata", loaded);
      audio.addEventListener("error", failed);
      audio.src = url;
    });
  }

  function needsStreaming(duration, sampleRate) {
    // Duration is read from the native container; stereo float32 estimate.
    return duration * Math.max(sampleRate, 48000) * 2 * 4 > DECODE_BUDGET;
  }

  // Batches only a few thousand PCM frames in the audio thread. The worker
  // receives transferable buffers and never holds the full decoded recording.
  const workletSource = `
    class GGCapture extends AudioWorkletProcessor {
      constructor(options) {
        super();
        this.target = options.processorOptions.frames;
        this.active = false; this.finished = false; this.frames = 0;
        this.capacity = 8192; this.used = 0; this.buffers = null;
        this.port.onmessage = e => {
          if (e.data === "start" && !this.finished) this.active = true;
          if (e.data === "pause") this.active = false;
          if (e.data === "finish") this.finish();
        };
      }
      flush() {
        if (!this.used || !this.buffers) return;
        const channels = this.buffers.map(x => x.slice(0, this.used));
        this.port.postMessage({type:"block", channels}, channels.map(x => x.buffer));
        this.used = 0;
      }
      finish() {
        if (this.finished) return;
        this.finished = true; this.active = false; this.flush();
        this.port.postMessage({type:"done",frames:this.frames});
      }
      process(inputs) {
        if (!this.active || this.finished || !inputs[0] || !inputs[0].length) return true;
        const input = inputs[0];
        if (!this.buffers) this.buffers = input.map(() => new Float32Array(this.capacity));
        if (input.length !== this.buffers.length) {
          this.active = false; this.finished = true;
          this.port.postMessage({type:"error",message:"Audio channel layout changed during playback."});
          return true;
        }
        const n = Math.min(input[0].length, this.target-this.frames);
        for (let offset=0; offset<n;) {
          const take = Math.min(n-offset,this.capacity-this.used);
          for (let c=0;c<input.length;c++) this.buffers[c].set(input[c].subarray(offset,offset+take),this.used);
          offset+=take; this.used+=take; this.frames+=take;
          if (this.used===this.capacity) this.flush();
        }
        if (this.frames >= this.target) this.finish();
        return true;
      }
    }
    registerProcessor("gg-large-capture",GGCapture);
  `;

  function createEncoder() {
    let cfg, frames=0, numChannels=0, chunks=[], bytes=0, mp3=null, noise=null;
    const push = data => {
      if (!data.byteLength) return;
      bytes += data.byteLength;
      if (bytes > cfg.maxBytes) throw new Error("The output exceeds 250 MB. Choose MP3 or select a shorter segment.");
      chunks.push(data);
    };
    const int16 = x => x<0 ? x*32768 : x*32767;
    function encodeBlock(channels){
      if(!channels.length||!channels[0].length)return;
      const n=channels[0].length;
          if(!numChannels){
            numChannels=channels.length;
            if(cfg.format==="mp3"){
              if(numChannels>2 || ![8000,11025,12000,16000,22050,24000,32000,44100,48000].includes(cfg.sampleRate))throw new Error("MP3 supports mono/stereo at standard sample rates. Choose WAV.");
              importScripts(cfg.encoderUrl);
              mp3=new lamejs.Mp3Encoder(numChannels,cfg.sampleRate,cfg.bitrate);
            }else if(cfg.frames*numChannels*2+44>cfg.maxBytes)throw new Error("The selected WAV would exceed 250 MB. Choose MP3 or a shorter segment.");
          }
          if(channels.length!==numChannels)throw new Error("Audio channel layout changed.");
          const gainAt=i=>{
            const f=frames+i; let gain=1;
            if(cfg.fadeIn>0&&f<cfg.fadeIn)gain*=f/cfg.fadeIn;
            if(cfg.fadeOut>0&&f>=cfg.frames-cfg.fadeOut)gain*=Math.max(0,(cfg.frames-1-f)/cfg.fadeOut);
            return gain;
          };
          if(mp3){
            for(let off=0;off<n;off+=1152){
              const len=Math.min(1152,n-off),pcm=channels.map(()=>new Int16Array(len));
              for(let j=0;j<len;j++){const gain=gainAt(off+j);for(let c=0;c<numChannels;c++)pcm[c][j]=int16(Math.max(-1,Math.min(1,channels[c][off+j]*gain)));}
              const out=numChannels===1?mp3.encodeBuffer(pcm[0]):mp3.encodeBuffer(pcm[0],pcm[1]);push(new Uint8Array(out));
            }
          }else{
            const data=new ArrayBuffer(n*numChannels*2),view=new DataView(data);let off=0;
            for(let i=0;i<n;i++){const gain=gainAt(i);for(let c=0;c<numChannels;c++){view.setInt16(off,int16(Math.max(-1,Math.min(1,channels[c][i]*gain))),true);off+=2;}}
            push(new Uint8Array(data));
          }
          frames+=n;
          self.postMessage({type:"progress",frames});
    }
    self.onmessage = e => {
      try {
        const m=e.data;
        if(m.type==="init"){
          cfg=m;
          if(cfg.noiseStrength>0){
            importScripts(cfg.noiseUrl);
            noise=self.GyanGemNoiseReduction.create({sampleRate:cfg.sampleRate,strength:cfg.noiseStrength,profile:cfg.noiseProfile});
          }
          return;
        }
        if(m.type==="block"){
          encodeBlock(noise?noise.push(m.channels):m.channels);
        }else if(m.type==="finish"){
          if(noise)encodeBlock(noise.finish());
          if(!frames)throw new Error("No audio was captured. Please retry the selection.");
          let blob;
          if(mp3){push(new Uint8Array(mp3.flush()));blob=new Blob(chunks,{type:"audio/mpeg"});}
          else{
            const header=new ArrayBuffer(44),v=new DataView(header);
            const str=(o,s)=>{for(let i=0;i<s.length;i++)v.setUint8(o+i,s.charCodeAt(i));};
            str(0,"RIFF");v.setUint32(4,36+bytes,true);str(8,"WAVE");str(12,"fmt ");v.setUint32(16,16,true);
            v.setUint16(20,1,true);v.setUint16(22,numChannels,true);v.setUint32(24,cfg.sampleRate,true);
            v.setUint32(28,cfg.sampleRate*numChannels*2,true);v.setUint16(32,numChannels*2,true);
            v.setUint16(34,16,true);str(36,"data");v.setUint32(40,bytes,true);
            blob=new Blob([header,...chunks],{type:"audio/wav"});
          }
          self.postMessage({type:"done",blob,frames,sampleRate:cfg.sampleRate,channels:numChannels});
        }
      }catch(err){self.postMessage({type:"error",message:err.message||"Audio encoding failed."});}
    };
  }

  const modules = new WeakMap();
  function ensureWorklet(ctx) {
    if (!ctx.audioWorklet || !global.AudioWorkletNode) return Promise.reject(new Error("Large-file export requires AudioWorklet support. Try a current Chrome, Edge or Firefox browser."));
    if (!modules.has(ctx)) {
      const url=URL.createObjectURL(new Blob([workletSource],{type:"text/javascript"}));
      const pending=ctx.audioWorklet.addModule(url).catch(e=>{modules.delete(ctx);throw e;}).finally(()=>URL.revokeObjectURL(url));
      modules.set(ctx,pending);
    }
    return modules.get(ctx);
  }

  function waitForMedia(audio, event, valid) {
    if(valid())return Promise.resolve();
    return new Promise((resolve,reject)=>{
      const clean=()=>{clearTimeout(timer);audio.removeEventListener(event,done);audio.removeEventListener("error",failed);};
      const done=()=>{if(valid()){clean();resolve();}};
      const failed=()=>{clean();reject(new Error("Could not prepare the selected audio segment."));};
      const timer=setTimeout(failed,15000);
      audio.addEventListener(event,done);audio.addEventListener("error",failed);
    });
  }

  function exportSelection({ctx,url,start,end,format,bitrate,fadeIn,fadeOut,encoderUrl,onProgress,noiseStrength=0,noiseProfile=null,noiseUrl=null}) {
    let worker=null,node=null,source=null,silent=null,workerUrl=null,audio=null,settled=false,finishRequested=false,stallTimer=null,rejectPromise,sentFrames=0,encodedFrames=0;
    const cleanup=()=>{
      clearTimeout(stallTimer);
      if(audio){audio.pause();audio.removeAttribute("src");audio.load();}
      if(source)source.disconnect();if(node){node.port.onmessage=null;node.disconnect();}if(silent)silent.disconnect();
      if(worker)worker.terminate();if(workerUrl)URL.revokeObjectURL(workerUrl);
    };
    const promise=new Promise((resolve,reject)=>{
      rejectPromise=reject;
      const fail=err=>{if(settled)return;settled=true;cleanup();reject(err instanceof Error?err:new Error(String(err)));};
      const complete=result=>{if(settled)return;settled=true;cleanup();resolve(result);};
      const finish=()=>{if(finishRequested||settled)return;finishRequested=true;audio.pause();clearTimeout(stallTimer);node.port.postMessage("finish");};
      const watchdog=()=>{clearTimeout(stallTimer);stallTimer=setTimeout(()=>fail(new Error("Audio playback stopped responding. Keep this tab open and retry.")),30000);};
      (async()=>{
        await ctx.resume();await ensureWorklet(ctx);if(settled)return;
        audio=new Audio();audio.preload="auto";audio.src=url;
        await waitForMedia(audio,"loadedmetadata",()=>audio.readyState>=1);
        if(settled)return;
        audio.currentTime=start;
        await waitForMedia(audio,"seeked",()=>!audio.seeking && Math.abs(audio.currentTime-start)<0.25);
        if(settled)return;
        const frames=Math.max(1,Math.round((end-start)*ctx.sampleRate));
        workerUrl=URL.createObjectURL(new Blob(["("+createEncoder.toString()+")();"],{type:"text/javascript"}));
        worker=new Worker(workerUrl);
        worker.onerror=()=>fail(new Error("The large-file encoder stopped unexpectedly."));
        worker.onmessage=e=>{
          const m=e.data;
          if(m.type==="done"){
            // Never silently publish a substantially truncated recording.
            if(m.frames<frames-Math.max(0.15*ctx.sampleRate,256))fail(new Error("The recording ended before the selected segment was captured. Retry or choose a shorter selection."));
            else complete(m);
          }else if(m.type==="error")fail(new Error(m.message));
          else if(m.type==="progress"){encodedFrames=m.frames;onProgress(Math.min(99,Math.round(m.frames/frames*100)));}
        };
        worker.postMessage({type:"init",format,bitrate,sampleRate:ctx.sampleRate,frames,fadeIn:Math.floor(fadeIn*ctx.sampleRate),fadeOut:Math.floor(fadeOut*ctx.sampleRate),encoderUrl,maxBytes:MAX_OUTPUT,noiseStrength,noiseProfile,noiseUrl});
        node=new AudioWorkletNode(ctx,"gg-large-capture",{numberOfInputs:1,numberOfOutputs:1,outputChannelCount:[1],channelCountMode:"max",channelInterpretation:"discrete",processorOptions:{frames}});
        node.onprocessorerror=()=>fail(new Error("Audio capture failed in this browser."));
        node.port.onmessage=e=>{
          if(settled)return;
          const m=e.data;
          if(m.type==="block"){watchdog();sentFrames+=m.channels[0].length;if(sentFrames-encodedFrames>ctx.sampleRate*20){fail(new Error("The device cannot encode audio fast enough. Choose WAV or try on a faster device."));return;}worker.postMessage(m,m.channels.map(c=>c.buffer));}
          else if(m.type==="done"){audio.pause();clearTimeout(stallTimer);watchdog();worker.postMessage({type:"finish"});}
          else if(m.type==="error")fail(new Error(m.message));
        };
        source=ctx.createMediaElementSource(audio);
        silent=ctx.createGain();silent.gain.value=0;
        source.connect(node);node.connect(silent);silent.connect(ctx.destination);
        audio.addEventListener("playing",()=>{if(!finishRequested&&!settled){node.port.postMessage("start");watchdog();}});
        audio.addEventListener("waiting",()=>{if(!settled)node.port.postMessage("pause");});
        audio.addEventListener("ended",finish);
        audio.addEventListener("error",()=>fail(new Error("Browser could not decode the selected recording during export.")));
        watchdog();
        await audio.play();
      })().catch(fail);
    });
    return {promise,cancel(){if(settled)return;settled=true;cleanup();rejectPromise(new Error("Export cancelled."));}};
  }
  global.GyanGemLargeAudio={probe,dispose,needsStreaming,exportSelection,DECODE_BUDGET};
})(window);
