// Headless Chrome UI test (fake camera, --mock server). Usage: python3 server.py --mock --port 8799 & node test/ui.test.js
if(typeof WebSocket==="undefined"){console.error("Needs Node >= 22 (global WebSocket). e.g. ~/.nvm/versions/node/v22.23.2/bin/node test/screen.test.js");process.exit(2)}
const {spawn}=require('child_process'), fs=require('fs');
const ch=spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',['--headless=new','--remote-debugging-port=9334','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--auto-select-desktop-capture-source=Entire screen','--window-size=1100,700','--user-data-dir=/tmp/clcprof2','about:blank'],{stdio:'ignore'});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{
 await sleep(2500);
 const t=await (await fetch('http://localhost:9334/json/new?http://localhost:8799/',{method:'PUT'})).json();
 const ws=new WebSocket(t.webSocketDebuggerUrl); await new Promise(r=>ws.onopen=r);
 let id=0; const pend={}; const errs=[];
 ws.onmessage=m=>{const d=JSON.parse(m.data); if(d.id&&pend[d.id])pend[d.id](d); if(d.method==='Runtime.exceptionThrown')errs.push(d.params.exceptionDetails.exception?.description||d.params.exceptionDetails.text)};
 const send=(method,params={})=>new Promise(r=>{const i=++id;pend[i]=r;ws.send(JSON.stringify({id:i,method,params}))});
 const ev=async e=>(await send('Runtime.evaluate',{expression:e,awaitPromise:true,returnByValue:true})).result.result.value;
 await send('Runtime.enable'); await send('Emulation.setDeviceMetricsOverride',{width:1100,height:700,deviceScaleFactor:1,mobile:false});
 await send('Page.reload'); await sleep(3500);
 const out={};
 await ev("S.speak=false");
 await ev("document.querySelector('#srcSeg [data-src=screen]').click()"); await sleep(400);
 out.mid=await ev("document.body.dataset.src+' | '+S.source+' | '+$('blockerMsg').textContent+' | hidden='+$('blocker').hidden"); await sleep(3000);
 out.src=await ev("document.body.dataset.src+' | track='+(curStream&&curStream.getVideoTracks()[0].label)+' | blocker hidden='+$('blocker').hidden+' | sharingBadge='+getComputedStyle($('sharing')).display");
 out.frames=await ev("buffer.length+' w='+(buffer[0]&&(()=>{const i=new Image();return canvas.width})())");
 const body=await ev("(async()=>{const f=pickFrames();return JSON.stringify({n:f.length,labels:f.map(x=>x.label)})})()");
 out.pick=body;
 await ev("submit('what is on my screen', false)"); await sleep(1500);
 out.reply=await ev("[...log.querySelectorAll('.m')].map(m=>m.textContent).join(' || ')");
 await ev("document.querySelector('#srcSeg [data-src=camera]').click()"); await sleep(2500);
 out.back=await ev("document.body.dataset.src+' tracks='+curStream.getVideoTracks()[0].label");
 fs.writeFileSync('/tmp/ui-screen.png',Buffer.from((await send('Page.captureScreenshot')).result.data,'base64'));
 out.errors=errs; console.log(JSON.stringify(out,null,1)); ws.close(); ch.kill(); process.exit(0);
})();
