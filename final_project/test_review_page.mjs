import fs from 'node:fs';
import path from 'node:path';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';

// Real Chrome via CDP, no external JS dependencies. Only uses a dedicated temporary profile.
const root=process.cwd(), out=path.join(root,'docs/evidence/step1-20261202');
const profile=fs.mkdtempSync(path.join(root,'build/step1-20261202/chrome-profile-'));
const base=process.env.REVIEW_TEST_URL||'http://127.0.0.1:8769';
assert.equal(new URL(base).hostname,'127.0.0.1');
const latest=(await(await fetch(base+'/api/audits/ma60')).json()).records[0];assert.ok(latest,'Run one audit before page checks');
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
 const until=async expression=>{for(let i=0;i<150;i++){if(await evaluate(expression))return;await delay(100)}throw Error('Timed out: '+expression)};
 await call('Page.enable');await call('Page.navigate',{url:base});
 await until(`document.getElementById('title')?.textContent.includes('MA60') && document.getElementById('auditHistory')?.children.length>0`);
 evidence.push('Real page loaded existing persisted audit history');
 await call('Page.reload');await until(`document.getElementById('auditResult')?.textContent.includes('Audit ID')`);
 evidence.push('Reload restored persisted history and queried content fingerprints');
 // Delay a MA60 record response across a switch; it must not overwrite EMA20.
 await evaluate(`window.originalFetch=window.fetch;window.fetch=async(...a)=>{const r=await originalFetch(...a);if(String(a[0]).startsWith('/api/audit-record/'))await new Promise(resolve=>setTimeout(resolve,800));return r};openAudit(document.querySelector('#auditHistory button')? '${latest.audit_id}':'');select('ema20')`);
 await until(`document.getElementById('title')?.textContent.includes('EMA20')`);await delay(1100);
 assert.ok(!(await evaluate(`document.getElementById('auditResult').textContent`)).includes(latest.audit_id));
 evidence.push('Delayed old-case audit response did not overwrite selected EMA20');
 await evaluate(`window.fetch=originalFetch;select('ma60')`);await until(`document.getElementById('auditResult').textContent.includes('Audit ID')`);
 // Exercise double click guard with a mocked POST (never sends an audit/transaction).
 await evaluate(`window.auditPostCount=0;window.fetch=async(...a)=>{if(String(a[0])==='/api/audit/ma60'){auditPostCount++;await new Promise(r=>setTimeout(r,300));return new Response(JSON.stringify({error:'intentional request failure'}),{status:503,headers:{'Content-Type':'application/json'}})}return originalFetch(...a)};document.getElementById('fullAudit').click();document.getElementById('fullAudit').click()`);
 await until(`!document.getElementById('fullAudit').disabled`);assert.equal(await evaluate('auditPostCount'),1);assert.ok((await evaluate(`document.getElementById('auditResult').textContent`)).includes('intentional request failure'));
 evidence.push('Repeated clicks issued one POST; request failure displayed and button recovered (mock HTTP)');
 await evaluate(`window.fetch=originalFetch;refreshAudits()`);await until(`document.getElementById('auditResult').textContent.includes('Audit ID')`);
 assert.ok(await evaluate(`document.querySelector('#auditResult a').download.endsWith('.json')`));
 evidence.push('JSON download link created from full report');
 await call('Emulation.setDeviceMetricsOverride',{width:1280,height:1000,deviceScaleFactor:1,mobile:false});
 await evaluate(`document.getElementById('fullAudit').scrollIntoView({block:'start'})`);
 const shot=await call('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});fs.writeFileSync(path.join(out,'audit-page.png'),Buffer.from(shot.data,'base64'));
 fs.writeFileSync(path.join(out,'page-checks.json'),JSON.stringify({browser:'Chrome headless/CDP',base,checks:evidence,post_failure:'mocked; no transaction',screenshot:'audit-page.png'},null,2));
 console.log(JSON.stringify(evidence));
 await call('Browser.close');
}finally{ws?.close();chrome.kill();}
