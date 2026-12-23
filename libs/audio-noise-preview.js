/* Local worker for short A/B previews and noise-only profile learning. */
"use strict";
importScripts("audio-noise-reduction.js");
function wav(channels,rate){
  const frames=channels[0].length,n=channels.length,bytes=frames*n*2;
  const data=new ArrayBuffer(44+bytes),v=new DataView(data);
  const str=(off,s)=>{for(let i=0;i<s.length;i++)v.setUint8(off+i,s.charCodeAt(i));};
  str(0,"RIFF");v.setUint32(4,36+bytes,true);str(8,"WAVE");str(12,"fmt ");v.setUint32(16,16,true);
  v.setUint16(20,1,true);v.setUint16(22,n,true);v.setUint32(24,rate,true);
  v.setUint32(28,rate*n*2,true);v.setUint16(32,n*2,true);v.setUint16(34,16,true);
  str(36,"data");v.setUint32(40,bytes,true);
  let off=44;for(let i=0;i<frames;i++)for(let c=0;c<n;c++){
    const x=Math.max(-1,Math.min(1,channels[c][i]));v.setInt16(off,x<0?x*32768:x*32767,true);off+=2;
  }
  return data;
}
self.onmessage=({data:m})=>{
  try{
    if(m.kind==="profile"){
      const profile=self.GyanGemNoiseReduction.learn(m.channels,m.sampleRate,false);
      self.postMessage({type:"profile",profile});return;
    }
    if(m.kind!=="preview")throw Error("Unknown noise reduction task.");
    const original=wav(m.channels,m.sampleRate);
    self.GyanGemNoiseReduction.reduceInPlace(m.channels,{sampleRate:m.sampleRate,strength:m.strength,profile:m.profile},
      progress=>self.postMessage({type:"progress",progress}));
    const reduced=wav(m.channels,m.sampleRate);
    self.postMessage({type:"preview",original,reduced},[original,reduced]);
  }catch(err){self.postMessage({type:"error",message:err.message||"Noise reduction failed."});}
};
