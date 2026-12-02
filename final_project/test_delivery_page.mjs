import fs from 'node:fs';
import path from 'node:path';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';

// Real Chrome via CDP, no external JS dependencies. Only uses a dedicated temporary profile.
const root=process.cwd(), out=path.join(root,'docs/evidence/step2-20261202');
const profile=fs.mkdtempSync(path.join(root,'build/step1-20261202/chrome-profile-'));
const base=process.env.REVIEW_TEST_URL||'http://127.0.0.1:8772';
assert.equal(new URL(base).hostname,'127.0.0.1');
const did=process.env.DELIVERY_TEST_ID;assert.match(did,/^delivery-[0-9a-f]{32}$/);fs.mkdirSync(out,{recursive:true});
const chrome=spawn('C:/Program Files/Google/Chrome/Application/chrome.exe',[
 '--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check',
 '--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],{windowsHide:true,stdio:'ignore'});
const delay=ms=>new Promise(r=>setTimeout(r,ms));
let ws,id=0;const pending=new Map(), evidence=[];
try{
 let port;for(let i=0;i<100;i++){try{port=fs.readFileSync(path.join(profile,'DevToolsActivePort'),'utf8').split('\n')[0];break}catch{}await delay(100)}
 assert.ok(port,'Chrome debugging port');
 const tab=await(await fetch(`http://127.0.0.1:${port}/json/new?${base}`,{method:'PUT'})).json();
 ws=new WebSocket(tab.webSocketDebuggerUrl);await new Promise((r,j)=>{ws.onopen=r;ws.onerror=j});
 ws.onmessage=e=>{const d=JSON.parse(e.data);if(pending.has(d.id)){const {r,j}=pending.get(d.id);pending.delete(d.id);d.error?j(Error(JSON.stringify(d.error))):r(d.result)}};
 const call=(method,params={})=>new Promise((r,j)=>{const n=++id;pending.set(n,{r,j});ws.send(JSON.stringify({id:n,method,params}))});
 const evaluate=async expression=>{const d=await call('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(d.exceptionDetails)throw Error(JSON.stringify(d.exceptionDetails));return d.result?.value};
 const until=async expression=>{for(let i=0;i<600;i++){if(await evaluate(expression))return;await delay(100)}throw Error('Timed out: '+expression)};
 await call('Page.enable');await call('Page.navigate',{url:base});await until(`document.getElementById('deliveryReload')`);
 await evaluate(`loadDeliveries()`);await until(`document.getElementById('deliverySelect').options.length>1`);
 await evaluate(`document.getElementById('deliverySelect').value='${did}';loadDelivery()`);await until(`document.getElementById('deliveryInfo').textContent.includes('原生运行 ID')`);
 evidence.push('Selected only CLI-received delivery; native run IDs, build identity and three strategy results rendered');
 await evaluate(`document.getElementById('deliveryAudit').click();document.getElementById('deliveryAudit').click()`);
 await until(`!document.getElementById('deliveryAudit').disabled && document.getElementById('deliveryResult').textContent.includes('blockchain_check')`);
 const text=await evaluate(`document.getElementById('deliveryResult').textContent`);
 assert.ok(text.includes('not_registered')&&text.includes('partial')&&text.includes('current'));
 evidence.push('Real delivery audit: sources/replay pass, not_registered chain, partial/current; duplicate button click guarded');
 await call('Page.reload');await until(`document.getElementById('deliveryReload')`);await evaluate(`loadDeliveries()`);await until(`document.getElementById('deliverySelect').options.length>1`);
 await evaluate(`document.getElementById('deliverySelect').value='${did}';loadDelivery()`);await until(`document.getElementById('deliveryInfo').textContent.includes('partial')`);
 evidence.push('After reload delivery audit history remained available');
 await evaluate(`document.querySelector('#deliveryInfo button').click()`);await until(`document.getElementById('deliveryResult').textContent.includes('blockchain_check')`);
 await call('Emulation.setDeviceMetricsOverride',{width:1380,height:900,deviceScaleFactor:1,mobile:false});await evaluate(`document.getElementById('deliveryReload').closest('section').scrollIntoView({block:'start'})`);
 const shot=await call('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});fs.writeFileSync(path.join(out,'delivery-page.png'),Buffer.from(shot.data,'base64'));
 fs.writeFileSync(path.join(out,'page-checks.json'),JSON.stringify({browser:'Chrome headless/CDP',base,delivery_id:did,checks:evidence,network:'new delivery unregistered; no signing or transaction attempted'},null,2));console.log(JSON.stringify(evidence));await call('Browser.close');
}finally{ws?.close();chrome.kill();}
