// MCP stdio test: spawns mcp_server.py, checks handshake, tools/list, error shapes, and a real look_screen call.
// look_screen needs Screen Recording permission; if denied it must come back as a well-formed isError result (reported as "denied", not failed).
// Camera, mic and speaker tools are NOT exercised here (need real hardware). Usage: node test/mcp.test.js
const {spawn}=require('child_process'), path=require('path'), assert=require('assert');
const srv=path.join(__dirname,'..','mcp_server.py');
const p=spawn(process.env.PYTHON||'python3',[srv],{env:{...process.env,CLC_NOVENV:'1'},stdio:['pipe','pipe','pipe']});
let buf='',pend={},id=0,stderr='';
p.stderr.on('data',d=>stderr+=d);
p.stdout.on('data',d=>{buf+=d;let i;while((i=buf.indexOf('\n'))>=0){const l=buf.slice(0,i);buf=buf.slice(i+1);if(!l.trim())continue;const m=JSON.parse(l);if(pend[m.id])pend[m.id](m)}});
const rpc=(method,params)=>new Promise((res,rej)=>{const i=++id;const t=setTimeout(()=>rej(new Error('timeout '+method)),40000);pend[i]=m=>{clearTimeout(t);res(m)};p.stdin.write(JSON.stringify({jsonrpc:'2.0',id:i,method,params})+'\n')});
(async()=>{
 const out={};
 let r=await rpc('initialize',{protocolVersion:'2025-06-18',capabilities:{},clientInfo:{name:'t',version:'0'}});
 assert.strictEqual(r.jsonrpc,'2.0'); assert.ok(r.result.capabilities.tools); assert.strictEqual(r.result.serverInfo.name,'claude-live-cam'); assert.strictEqual(r.result.protocolVersion,'2025-06-18');
 p.stdin.write(JSON.stringify({jsonrpc:'2.0',method:'notifications/initialized'})+'\n');
 out.initialize='ok';
 r=await rpc('ping',{}); assert.deepStrictEqual(r.result,{}); out.ping='ok';
 r=await rpc('tools/list',{}); const tools=r.result.tools;
 const names=tools.map(t=>t.name).sort();
 assert.deepStrictEqual(names,['list_devices','listen','live_start','live_stop','live_turn','look_camera','look_screen','recent_frames','speak','watch_start','watch_stop']);
 for(const t of tools){assert.ok(t.description&&t.description.length>10,t.name);assert.strictEqual(t.inputSchema.type,'object');assert.ok(Array.isArray(t.inputSchema.required))}
 assert.deepStrictEqual(tools.find(t=>t.name==='speak').inputSchema.required,['text']);
 out.tools_list=names.length+' tools';
 r=await rpc('nope/method',{}); assert.strictEqual(r.error.code,-32601); out.unknown_method='-32601 ok';
 r=await rpc('tools/call',{name:'bogus',arguments:{}}); assert.strictEqual(r.result.isError,true); out.unknown_tool='isError ok';
 r=await rpc('tools/call',{name:'speak',arguments:{text:'  '}}); assert.strictEqual(r.result.isError,true); assert.match(r.result.content[0].text,/empty/); out.speak_empty='isError ok';
 r=await rpc('tools/call',{name:'recent_frames',arguments:{}}); assert.ok(!r.result.isError); assert.match(r.result.content[0].text,/No frames buffered/); out.recent_frames_empty='ok';
 r=await rpc('tools/call',{name:'watch_stop',arguments:{}}); assert.match(r.result.content[0].text,/Nothing was being watched/); out.watch_stop_idle='ok';
 r=await rpc('prompts/list',{}); assert.equal(r.result.prompts[0].name,'live_mode'); out.prompts='ok'; r=await rpc('tools/call',{name:'look_screen',arguments:{}});
 const c=r.result.content;
 if(r.result.isError){ assert.strictEqual(c[0].type,'text'); assert.match(c[0].text,/Screen capture failed|Error/); out.look_screen='DENIED (well-formed error): '+c[0].text.slice(0,120); }
 else{ assert.strictEqual(c.length,2); assert.strictEqual(c[0].type,'text'); assert.strictEqual(c[1].type,'image'); assert.strictEqual(c[1].mimeType,'image/jpeg');
   const b=Buffer.from(c[1].data,'base64'); assert.ok(b.length>1000); assert.strictEqual(b[0],0xFF); assert.strictEqual(b[1],0xD8); out.look_screen='real JPEG, '+b.length+' bytes'; }
 console.log(JSON.stringify(out,null,1)); console.log('mcp tests ok'); p.kill(); process.exit(0);
})().catch(e=>{console.error('FAIL',e.message,'\nstderr:',stderr.slice(-500));p.kill();process.exit(1)});
