// Headless Chrome UI test (fake camera, --mock server). Usage: python3 server.py --mock --port 8799 & node test/ui.test.js
if(typeof WebSocket==="undefined"){console.error("Needs Node >= 22 (global WebSocket). e.g. ~/.nvm/versions/node/v22.23.2/bin/node test/ui.test.js");process.exit(2)}
const {spawn}=require('child_process'), fs=require('fs');
const ch=spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',['--headless=new','--remote-debugging-port=9334','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream','--window-size=1100,700','--user-data-dir=/tmp/clcprof2','about:blank'],{stdio:'ignore'});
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
 out.state0=await ev("document.body.dataset.state+' | '+$('pillText').textContent");
 out.frames=await ev("buffer.length"); out.stripGone=await ev("!document.getElementById('strip')");
 out.hint=await ev("!!document.getElementById('hint')");
 fs.writeFileSync('/tmp/ui-idle.png',Buffer.from((await send('Page.captureScreenshot')).result.data,'base64'));
 // wake word flow
 out.wakeIgnoresNormal=await ev("(onFinal('nice weather today','wake'), busy+' '+awaiting)");
 await ev("onFinal('Hey Claude what do you see','wake')"); await sleep(150);
 out.wakeWithCommand=await ev("document.body.dataset.state+' | '+[...log.querySelectorAll('.m')].map(m=>m.className+':'+m.textContent).join(' || ')");
 await sleep(2500);
 out.afterReply=await ev("document.body.dataset.state+' | '+log.lastElementChild.textContent+' | hint='+!!document.getElementById('hint')+' seen='+S.seen");
 // wake word alone, then follow-up
 await ev("onFinal('hey claude','wake')"); await sleep(100);
 out.awaiting=await ev("document.body.dataset.state+' | '+$('pillSub').textContent");
 fs.writeFileSync('/tmp/ui-listening.png',Buffer.from((await send('Page.captureScreenshot')).result.data,'base64'));
 await ev("onFinal('is the door open','wake')"); await sleep(2500);
 out.followUp=await ev("log.lastElementChild.textContent");
 // thinking/stop
 await ev("submit('slow one', false)"); await sleep(100);
 out.thinking=await ev("document.body.dataset.state+' stopVisible='+getComputedStyle($('stop')).visibility");
 await ev("stopAll()"); await sleep(400);
 out.afterStop=await ev("document.body.dataset.state");
 // mute
 await ev("toggleMute()"); out.muted=await ev("document.body.dataset.state+' | '+$('pillText').textContent+' | rec='+(rec?'on':'off')");
 await ev("toggleMute()");
 // drawer + settings
 await ev("openDrawer()"); await sleep(300);
 await ev("document.querySelector('.seg[data-key=interval] button[data-v=\"5\"]').click()");
 out.drawer=await ev("JSON.stringify({keep:keepN(),interval:S.interval,voices:$('voice').options.length,saved:localStorage.getItem('clc2').slice(0,60)})");
 fs.writeFileSync('/tmp/ui-settings.png',Buffer.from((await send('Page.captureScreenshot')).result.data,'base64'));
 await ev("closeDrawer()");
 out.errors=errs;
 console.log(JSON.stringify(out,null,1)); ch.kill(); process.exit();
})();
