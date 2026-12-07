// Real Chromium rendering/payload tests. Live provider/core audits are recorded separately.
import fs from 'node:fs';
import path from 'node:path';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';

const root=process.cwd(),base=process.env.WORKBENCH_URL||'http://127.0.0.1:8876';
const out=path.join(root,'build/reviewer-diagnostics/browser');fs.mkdirSync(out,{recursive:true});
const fixture=JSON.parse(fs.readFileSync(process.env.MARKET_AUDIT_JSON||path.join(root,'build/reviewer-diagnostics/williams14-view.json'),'utf8'));
const profile=fs.mkdtempSync(path.join(out,'chrome-'));
const chrome=spawn('C:/Program Files/Google/Chrome/Application/chrome.exe',['--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],{windowsHide:true,stdio:'ignore'});
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
let socket,id=0;const pending=new Map(),errors=[],checks=[];
try{
 let port;for(let i=0;i<100;i++){try{port=fs.readFileSync(path.join(profile,'DevToolsActivePort'),'utf8').split('\n')[0];break;}catch{}await pause(100);}assert.ok(port);
 const tab=await(await fetch(`http://127.0.0.1:${port}/json/new?${base}`,{method:'PUT'})).json();
 socket=new WebSocket(tab.webSocketDebuggerUrl);await new Promise((resolve,reject)=>{socket.onopen=resolve;socket.onerror=reject;});
 socket.onmessage=e=>{const message=JSON.parse(e.data);if(pending.has(message.id)){const {resolve,reject,timer}=pending.get(message.id);clearTimeout(timer);pending.delete(message.id);message.error?reject(Error(JSON.stringify(message.error))):resolve(message.result);}else if(message.method==='Runtime.exceptionThrown')errors.push(message.params.exceptionDetails);};
 const call=(method,params={})=>new Promise((resolve,reject)=>{const next=++id;const timer=setTimeout(()=>reject(Error('CDP timeout: '+method)),20000);pending.set(next,{resolve,reject,timer});socket.send(JSON.stringify({id:next,method,params}));});
 const evaluate=async expression=>{const r=await call('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result?.value;};
 const until=async expression=>{for(let i=0;i<200;i++){if(await evaluate(expression))return;await pause(100);}throw Error('Timed out: '+expression);};
 const screenshot=async name=>{await pause(150);const r=await call('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});fs.writeFileSync(path.join(out,name+'.png'),Buffer.from(r.data,'base64'));};
 await call('Page.enable');await call('Runtime.enable');await call('Emulation.setDeviceMetricsOverride',{width:1440,height:1100,deviceScaleFactor:1,mobile:false});await call('Page.navigate',{url:base});
 await until('window.workbenchReady&&state.bootstrap');

 await evaluate("document.getElementById('reviewerMode').click();document.getElementById('receiverHistory').open=true");
 await evaluate(`document.getElementById('auditSelect').value=${JSON.stringify(fixture.record.audit_id)};document.getElementById('auditSelect').dispatchEvent(new Event('change'))`);
 await until("document.querySelector('#auditDetails .receiver-diagnostics')");
 const content=()=>evaluate("document.querySelector('#auditDetails .receiver-diagnostics').textContent");
 assert.equal(await evaluate("document.querySelector('#auditDetails .receiver-diagnostics').open"),false);checks.push('Historical audit loaded through real API; diagnostics collapsed by default');
 await evaluate("document.querySelector('#auditDetails .receiver-diagnostics summary').click()");
 assert.ok((await content()).includes('Receiver-recomputed diagnostics'));assert.ok((await content()).includes('not strategy reliability certification'));checks.push('Receiver origin and limitations clearly labelled');
 assert.equal(await evaluate("document.querySelectorAll('#auditDetails .receiver-diagnostics svg').length"),4);
 assert.equal(await evaluate("document.querySelectorAll('#auditDetails .audit-core .good').length"),3);
 assert.equal(await evaluate("document.querySelector('#auditDetails .market-verification').dataset.marketStatus"),'MATCH');checks.push('NAV, drawdown, exposure and fee charts; existing four checks unchanged');
 assert.equal(await evaluate("document.querySelectorAll('#auditDetails .receiver-diagnostics .metric').length"),4);
 for(const word of ['172','2022','2026','Drawdown','1765'])assert.ok((await content()).includes(word),word);
 assert.ok(await evaluate("!Array.from(document.querySelectorAll('#auditDetails .receiver-diagnostics polyline')).some(p=>/NaN|Infinity/.test(p.getAttribute('points')))"));checks.push('Actual Williams14 metrics, years and finite chart series displayed');
 await evaluate("document.querySelector('#auditDetails .receiver-diagnostics').scrollIntoView({block:'start'})");await screenshot('williams14-overview');
 await evaluate("Array.from(document.querySelectorAll('#auditDetails .receiver-diagnostics h3')).find(e=>e.textContent.includes('Drawdown')).scrollIntoView({block:'start'})");await screenshot('williams14-drawdown-exposure');
 await evaluate("document.querySelector('#auditDetails .receiver-diagnostics table').scrollIntoView({block:'start'})");await screenshot('williams14-tables');
 const filters=await evaluate("document.querySelectorAll('#auditDetails .receiver-diagnostics select').length");assert.equal(filters,2);checks.push('Shared trade filters and annual/regime/concentration tables available');
 // The renderer must not alter researcher selection or any persisted audit fields.
 await evaluate(`window.auditFixture=${JSON.stringify(fixture)};window.selectionBefore=JSON.stringify({run:state.run,analysis:state.analysis,view:state.view});showReceiver(window.auditFixture,'receiverResult')`);
 assert.ok(await evaluate("window.selectionBefore===JSON.stringify({run:state.run,analysis:state.analysis,view:state.view})"));checks.push('Reviewer rendering does not change researcher state');
 await evaluate("(()=>{const v=structuredClone(window.auditFixture);v.return_diagnostics={status:'unavailable',reason:'Snapshot missing',charts:[],trades:[]};showReceiver(v,'receiverResult');})()");
 assert.ok((await evaluate("document.querySelector('#receiverResult .receiver-diagnostics').textContent")).includes('Snapshot missing'));assert.equal(await evaluate("document.querySelectorAll('#receiverResult .receiver-diagnostics svg').length"),0);checks.push('Unavailable snapshot shows saved receiver metrics without fabricated charts or sender fallback');
 await evaluate("(()=>{const v=structuredClone(window.auditFixture);v.record.diagnostic={status:'unsupported'};showReceiver(v,'receiverResult');})()");
 assert.ok((await evaluate("document.querySelector('#receiverResult .receiver-diagnostics').textContent")).includes('No sender results are substituted'));checks.push('Unsupported diagnostics have explicit empty state');
 await call('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await evaluate("document.querySelector('#auditDetails .receiver-diagnostics').scrollIntoView({block:'start'})");
 assert.ok(await evaluate('document.documentElement.scrollWidth<=innerWidth+1'));await screenshot('williams14-mobile');checks.push('Mobile layout has no horizontal overflow');
 assert.equal(errors.length,0,JSON.stringify(errors));
 fs.writeFileSync(path.join(out,'results.json'),JSON.stringify({checks,errors,audit_id:fixture.record.audit_id},null,2));console.log(JSON.stringify({passed:checks.length,checks},null,2));
}finally{socket?.close();chrome.kill();}
