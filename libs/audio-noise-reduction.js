/* Local spectral noise reduction. No network, model, or third-party dependency.
   Half-overlapped sqrt-Hann STFT, per-channel noise power estimates, smoothed
   spectral gains and exact-length overlap-add. The streaming processor only
   buffers its short training window plus the current block and overlap. */
(function(root){
  "use strict";
  const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
  const sizeFor=rate=>rate>24000?2048:1024;
  function fftPlan(n){
    const rev=new Uint32Array(n),cos=new Float64Array(n/2),sin=new Float64Array(n/2);
    for(let i=1;i<n;i++)rev[i]=(rev[i>>1]>>1)|((i&1)?n>>1:0);
    for(let k=0;k<n/2;k++){cos[k]=Math.cos(2*Math.PI*k/n);sin[k]=Math.sin(2*Math.PI*k/n);}
    return (re,im,inverse)=>{
      for(let i=0;i<n;i++){const j=rev[i];if(j>i){let x=re[i];re[i]=re[j];re[j]=x;x=im[i];im[i]=im[j];im[j]=x;}}
      for(let len=2;len<=n;len*=2){
        const half=len/2,step=n/len;
        for(let base=0;base<n;base+=len)for(let j=0;j<half;j++){
          const k=j*step,w=cos[k],v=(inverse?1:-1)*sin[k],a=base+j,b=a+half;
          const r=re[b]*w-im[b]*v,q=re[b]*v+im[b]*w;
          re[b]=re[a]-r;im[b]=im[a]-q;re[a]+=r;im[a]+=q;
        }
      }
      if(inverse)for(let i=0;i<n;i++){re[i]/=n;im[i]/=n;}
    };
  }
  function windowFor(n){return Float64Array.from({length:n},(_,i)=>Math.sqrt(.5-.5*Math.cos(2*Math.PI*i/n)));}
  function validate(channels){
    if(!channels.length||!channels[0].length||channels.some(x=>x.length!==channels[0].length))throw Error("Invalid audio channels.");
  }
  function learn(channels,sampleRate,automatic=false){
    validate(channels);
    const n=sizeFor(sampleRate),fft=fftPlan(n),win=windowFor(n),bins=n/2+1;
    const length=channels[0].length,frames=Math.max(1,Math.min(48,Math.floor(length/(n/2))));
    const profiles=channels.map(input=>{
      const powers=Array.from({length:bins},()=>[]);
      const re=new Float64Array(n),im=new Float64Array(n);
      for(let f=0;f<frames;f++){
        const off=Math.round((Math.max(0,length-n))*f/Math.max(1,frames-1));
        im.fill(0);
        for(let i=0;i<n;i++)re[i]=(input[off+i]||0)*win[i];
        fft(re,im,false);
        for(let k=0;k<bins;k++)powers[k].push(re[k]*re[k]+im[k]*im[k]);
      }
      return Float32Array.from(powers,values=>{
        if(!automatic)return values.reduce((a,b)=>a+b,0)/values.length;
        values.sort((a,b)=>a-b);
        return values[Math.floor((values.length-1)*.25)]*2.25;
      });
    });
    return {sampleRate,n,profiles};
  }
  function join(a,b){
    const result=new Float32Array(a.length+b.length);result.set(a);result.set(b,a.length);return result;
  }
  function create({sampleRate,strength=60,profile=null}){
    const amount=clamp(Number(strength)||0,0,100)/100,n=sizeFor(sampleRate),hop=n/2,bins=hop+1;
    const fft=fftPlan(n),win=windowFor(n),floor=Math.pow(10,-24*amount/20);
    let received=0,emitted=0,channelsCount=0,pending=null,tail=null,previous=null,stash=[],ready=false,first=true,finished=false;
    const empty=()=>Array.from({length:channelsCount},()=>new Float32Array(0));
    function setup(channels){
      channelsCount=channels.length;
      if(profile&&(profile.sampleRate!==sampleRate||profile.n!==n||profile.profiles.length!==channelsCount||profile.profiles.some(p=>p.length!==bins)))throw Error("The learned noise profile does not match this recording. Clear it and learn again.");
      pending=Array.from({length:channelsCount},()=>new Float32Array(hop));
      tail=Array.from({length:channelsCount},()=>new Float64Array(hop));
      previous=Array.from({length:channelsCount},()=>new Float64Array(bins).fill(1));
    }
    function drain(block,final=false){
      if(!ready)throw Error("Noise reducer not ready");
      pending=pending.map((p,c)=>join(p,block[c]));
      if(final)pending=pending.map(p=>join(p,new Float32Array(n+hop)));
      const frames=Math.max(0,Math.floor((pending[0].length-n)/hop)+1);
      const size=Math.min(received-emitted,Math.max(0,frames-(first?1:0))*hop);
      const out=Array.from({length:channelsCount},()=>new Float32Array(size));
      const re=new Float64Array(n),im=new Float64Array(n);
      let written=0,offset=0;
      for(let f=0;f<frames;f++,offset+=hop){
        const skip=first,usable=skip?0:Math.min(hop,size-written);
        for(let c=0;c<channelsCount;c++){
          im.fill(0);
          for(let i=0;i<n;i++)re[i]=pending[c][offset+i]*win[i];
          fft(re,im,false);
          for(let k=0;k<bins;k++){
            const power=re[k]*re[k]+im[k]*im[k],noise=Math.max(0,profile.profiles[c][k]);
            // Soft spectral subtraction; keep a floor to avoid hard gating.
            const desired=clamp(Math.sqrt(Math.max(0,1-1.65*amount*noise/(power+1e-12))),floor,1);
            const old=previous[c][k],memory=desired>old ? .25 : .55,gain=old*memory+desired*(1-memory);
            previous[c][k]=gain;
            re[k]*=gain;im[k]*=gain;
            if(k>0&&k<hop){re[n-k]*=gain;im[n-k]*=gain;}
          }
          fft(re,im,true);
          for(let i=0;i<hop;i++){
            const value=tail[c][i]+re[i]*win[i];tail[c][i]=re[i+hop]*win[i+hop];
            if(i<usable)out[c][written+i]=value;
          }
        }
        first=false;written+=usable;
      }
      pending=pending.map(p=>p.slice(offset));emitted+=written;
      return out;
    }
    function start(){
      const length=stash.reduce((s,b)=>s+b[0].length,0);
      const all=Array.from({length:channelsCount},()=>new Float32Array(length));
      let off=0;for(const block of stash){for(let c=0;c<channelsCount;c++)all[c].set(block[c],off);off+=block[0].length;}
      stash=[];
      if(!profile)profile=learn(all,sampleRate,true);
      ready=true;
      return all;
    }
    return {
      push(block){
        if(finished)throw Error("Noise reducer already finalized.");
        if(!block.length||!block[0].length)return empty();
        validate(block);if(!channelsCount)setup(block);
        if(block.length!==channelsCount)throw Error("Audio channel layout changed.");
        received+=block[0].length;
        if(!amount){emitted+=block[0].length;return block;}
        if(!ready){
          stash.push(block);
          if(!profile&&received<Math.round(sampleRate*1.2))return empty();
          return drain(start());
        }
        return drain(block);
      },
      finish(){
        if(finished)return empty();finished=true;
        if(!received||!amount)return empty();
        const out=drain(ready?empty():start(),true);
        if(emitted!==received)throw Error("Noise reduction did not preserve audio length.");
        return out;
      }
    };
  }
  function reduceInPlace(channels,{sampleRate,strength,profile},onProgress=()=>{}){
    validate(channels);
    if(!strength)return channels;
    const reducer=create({sampleRate,strength,profile});let written=0,frames=channels[0].length;
    const write=out=>{
      if(!out.length)return;
      for(let c=0;c<channels.length;c++)channels[c].set(out[c],written);
      written+=out[0].length;
    };
    for(let i=0;i<frames;i+=8192){
      // The reducer may retain blocks for its training interval; take a bounded copy.
      write(reducer.push(channels.map(ch=>ch.slice(i,Math.min(frames,i+8192)))));
      onProgress(Math.round(100*Math.min(frames,i+8192)/frames));
    }
    write(reducer.finish());if(written!==frames)throw Error("Unexpected noise-reduction length.");
    return channels;
  }
  const api={create,learn,reduceInPlace};
  if(typeof module!=="undefined"&&module.exports)module.exports=api;
  else root.GyanGemNoiseReduction=api;
})(typeof self!=="undefined"?self:globalThis);
