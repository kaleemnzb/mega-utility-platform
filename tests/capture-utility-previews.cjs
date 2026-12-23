/* Reproducible screenshots of real utility features using synthetic demo inputs only.
   Called by the utility browser test with CAPTURE_PREVIEWS=1. No production tools are modified. */
const fs=require('node:fs'), path=require('node:path'), os=require('node:os');
const {execFileSync}=require('node:child_process'), {PDFDocument,StandardFonts,rgb}=require('pdf-lib');
const assert=require('node:assert/strict');
module.exports=async function captureUtilityPreviews(page,origin,paths,root){
  const dir=path.join(root,'assets','utility-previews');fs.mkdirSync(dir,{recursive:true});
  const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'gg-preview-'));
  try{
    const makeMedia=(args,name)=>{const f=path.join(tmp,name);execFileSync('ffmpeg',['-v','error',...args,'-y',f]);return f;};
    const audio=makeMedia(['-f','lavfi','-i','aevalsrc=0.45*sin(2*PI*440*t)*(0.55+0.45*sin(2*PI*0.6*t)):s=44100:d=6','-ac','2'],'sample-audio.wav');
    const video=makeMedia(['-f','lavfi','-i','testsrc2=size=480x270:rate=25:duration=4','-c:v','libvpx','-an'],'sample-video.webm');
    const doc=await PDFDocument.create();doc.setTitle('Sample study notes');doc.setAuthor('GyanGem demo');doc.setSubject('Sample pages');
    const font=await doc.embedFont(StandardFonts.Helvetica);
    for(let i=1;i<=3;i++){
      const p=doc.addPage([420,560]);p.drawRectangle({x:30,y:450,width:360,height:74,color:rgb(.93,.88,.80)});
      p.drawText('STUDY NOTES  |  '+i,{x:45,y:480,size:20,font,color:rgb(.36,.24,.15)});
      for(let j=0;j<8;j++)p.drawRectangle({x:45,y:410-j*30,width:260-(j%3)*28,height:5,color:rgb(.65,.70,.61)});
      p.drawText('Sample page '+i,{x:45,y:65,size:14,font});
    }
    const pdf=Buffer.from(await doc.save());
    await page.goto(origin+'/image-resizer.html',{waitUntil:'domcontentloaded'});
    const photos=await page.evaluate(()=>{
      function picture(variant){
        const c=document.createElement('canvas');c.width=640;c.height=480;
        const x=c.getContext('2d');const g=x.createLinearGradient(0,0,0,480);g.addColorStop(0,'#7db9d5');g.addColorStop(.65,'#e3ecd5');g.addColorStop(1,'#91ba77');x.fillStyle=g;x.fillRect(0,0,640,480);
        x.fillStyle=variant?'#f3b55e':'#ffe4a0';x.beginPath();x.arc(455,105,51,0,2*Math.PI);x.fill();
        x.fillStyle='#779481';x.beginPath();x.moveTo(0,315);x.lineTo(140,118);x.lineTo(265,285);x.lineTo(400,155);x.lineTo(640,317);x.lineTo(640,480);x.lineTo(0,480);x.fill();
        x.fillStyle=variant?'#588e77':'#5a8a59';x.beginPath();x.moveTo(0,350);x.quadraticCurveTo(190,260,370,365);x.quadraticCurveTo(510,415,640,330);x.lineTo(640,480);x.lineTo(0,480);x.fill();
        x.fillStyle='#f0e3bb';x.beginPath();x.moveTo(308,480);x.quadraticCurveTo(370,410,450,363);x.lineTo(480,363);x.quadraticCurveTo(410,435,400,480);x.fill();
        return c.toDataURL('image/png').split(',')[1];
      }
      const c=document.createElement('canvas');c.width=480;c.height=600;const x=c.getContext('2d');
      x.fillStyle='#d0e9f3';x.fillRect(0,0,480,600);x.fillStyle='#475f7a';x.beginPath();x.ellipse(240,565,170,160,0,0,2*Math.PI);x.fill();x.fillStyle='#c68f6a';x.fillRect(202,320,76,120);
      x.fillStyle='#493326';x.beginPath();x.ellipse(240,215,110,142,0,0,2*Math.PI);x.fill();
      x.fillStyle='#e4b08b';x.beginPath();x.ellipse(240,240,91,113,0,0,2*Math.PI);x.fill();
      x.fillStyle='#493326';x.beginPath();x.arc(208,225,6,0,2*Math.PI);x.arc(270,225,6,0,2*Math.PI);x.fill();
      x.strokeStyle='#9e6253';x.lineWidth=4;x.beginPath();x.arc(240,263,26,.1,Math.PI-.1);x.stroke();
      return [picture(0),picture(1),c.toDataURL('image/png').split(',')[1]];
    });
    const demo=(i,name)=>({name,mimeType:'image/png',buffer:Buffer.from(photos[i],'base64')});
    const documents=[{name:'study-notes.pdf',mimeType:'application/pdf',buffer:pdf},{name:'practice-sheet.pdf',mimeType:'application/pdf',buffer:pdf}];
    const selectors={
      'passport-photo-studio.html':'#p2 .card',
      'audio-cutter.html':'section[aria-labelledby="ggAcWaveHeading"]',
      'video-cutter.html':'section[aria-labelledby="ggVcPreviewHeading"]',
      'calendar-generator.html':'#calendarMount',
      'number-to-words-converter.html':'.main-grid',
      'colour-picker-palette-generator.html':'.grid2',
      'graph-paper-generator.html':'.grid2',
      'stopwatch-countdown-timer.html':'.card',
      'pdf-metadata-viewer.html':'.card',
    };
    for(const f of paths){
      await page.setViewportSize({width:960,height:900});
      await page.goto(origin+'/'+f,{waitUntil:'domcontentloaded'});
      await page.locator('.card:visible,.gg-ac-card:visible,.gg-vc-card:visible').first().waitFor();
      if(f==='audio-cutter.html'){await page.locator('#ggAcFileInput').setInputFiles(audio);await page.locator('#ggAcWorkspace').waitFor({state:'visible',timeout:15000});}
      else if(f==='video-cutter.html'){await page.locator('#ggVcFileInput').setInputFiles(video);await page.locator('#ggVcWorkspace').waitFor({state:'visible',timeout:15000});}
      else if(f==='passport-photo-studio.html'){
        await page.locator('#fi').setInputFiles(demo(2,'sample-portrait.png'));
        await page.locator('#btn12').click();await page.locator('#p2').waitFor();
      }else{
        const input=page.locator('input[type=file]').first();
        if(await input.count()){
          const accept=(await input.getAttribute('accept'))||'';
          const multi=await input.evaluate(e=>e.multiple);
          const data=accept.includes('pdf')&&!accept.includes('image')?documents:[demo(0,'sample-landscape.png'),demo(1,'sample-garden.png')];
          await input.setInputFiles(multi?data:[data[0]]);
        }
      }
      if(f==='word-counter.html')await page.locator('#textInput').fill('Learning is a lifelong adventure. Read, practise and explore new ideas every day.');
      if(f==='case-converter.html'){await page.locator('#caseText').fill('Learn with GyanGem');await page.getByRole('button',{name:'UPPERCASE',exact:true}).click();}
      if(f==='qr-code-generator.html')await page.locator('#qrRawInput').fill('https://gyangem.com');
      if(f==='random-number-generator.html')await page.locator('#generateRngBtn').click();
      if(f==='age-calculator.html'){await page.locator('#asOfInput').fill('2026-01-01');await page.locator('#calcAgeBtn').click();}
      await page.waitForTimeout(550);
      const target=selectors[f]?page.locator(selectors[f]).filter({visible:true}).first():page.locator('.card:visible,.gg-ac-card:visible,.gg-vc-card:visible').first();
      await target.waitFor({state:'visible'});
      const raw=await target.screenshot({type:'jpeg',quality:80,animations:'disabled',timeout:15000});
      // Resize real browser screenshots to lightweight thumbnails, without changing application UI.
      const encoded=await page.evaluate(async data=>{
        const img=new Image();img.src='data:image/jpeg;base64,'+data;await img.decode();
        const c=document.createElement('canvas');c.width=480;c.height=320;const x=c.getContext('2d');
        x.fillStyle='#f4eadf';x.fillRect(0,0,480,320);
        const scale=Math.min(480/img.width,320/img.height);
        x.drawImage(img,(480-img.width*scale)/2,(320-img.height*scale)/2,img.width*scale,img.height*scale);
        return c.toDataURL('image/jpeg',.79).split(',')[1];
      },raw.toString('base64'));
      const out=Buffer.from(encoded,'base64');assert(out.length>1800,'Empty preview '+f);
      fs.writeFileSync(path.join(dir,f.replace(/\.html$/,'.jpg')),out);
      console.log('CAPTURED '+f+' '+out.length+' bytes');
    }
  }finally{fs.rmSync(tmp,{recursive:true,force:true});}
};
