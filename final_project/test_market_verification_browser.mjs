// Real Chromium rendering/payload tests. Live provider/core audits are recorded separately.
import fs from 'node:fs';
import path from 'node:path';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';

const root=process.cwd(),base=process.env.WORKBENCH_URL||'http://127.0.0.1:8876';
const out=path.join(root,'build/market-data-extension/browser');fs.mkdirSync(out,{recursive:true});
const fixture=JSON.parse(fs.readFileSync(process.env.MARKET_AUDIT_JSON||path.join(root,'build/market-data-extension/directory-audit.json'),'utf8'));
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
 await evaluate("document.getElementById('reviewerMode').click()");
 assert.equal(await evaluate("document.getElementById('marketProvider').value"),'');
 assert.equal(await evaluate('receiveBody().market_provider'),undefined);checks.push('Default NOT RUN sends no provider');
 await evaluate("document.getElementById('marketProvider').value='binance_spot';document.getElementById('marketProvider').dispatchEvent(new Event('change'))");
 assert.equal(await evaluate('receiveBody().market_provider'),'binance_spot');checks.push('Reviewer selection forwarded independently of package');
 await evaluate("document.getElementById('marketProvider').scrollIntoView({block:'center'})");await screenshot('reviewer-option');
 // Capture integrity-only payload without invoking a worker or changing historical inputs.
 await evaluate("window.originalJob=job;job=async(action,body)=>{window.captured={action,body};};document.getElementById('verifyReceived').disabled=false;document.getElementById('verifyReceived').click();job=window.originalJob;");
 assert.equal(await evaluate('window.captured.body.market_provider'),undefined);checks.push('Integrity-only action never requests market verification');
 await evaluate(`window.auditFixture=${JSON.stringify(fixture)}`);
 for(const status of ['MATCH','MISMATCH','UNAVAILABLE','UNSUPPORTED','NOT RUN']){
  await evaluate(`(()=>{const value=structuredClone(window.auditFixture);value.record.market_data_verification.status=${JSON.stringify(status)};value.record.extended_status=${JSON.stringify(status==='MATCH'?'verified':'not_verified')};showReceiver(value,'receiverResult');document.querySelector('.market-verification').scrollIntoView({block:'center'});})()`);
  assert.equal(await evaluate("document.querySelector('.market-verification').dataset.marketStatus"),status);
  assert.equal(await evaluate("document.querySelectorAll('#receiverResult .audit-core .good').length"),3);
  if(status!=='MATCH')assert.ok((await evaluate("document.querySelector('.market-verification').textContent")).includes('NOT verified'));
  await screenshot(status.toLowerCase().replaceAll(' ','-'));checks.push(status+' shown separately; three core PASS cards retained');
 }
 await evaluate("(()=>{const value=structuredClone(window.auditFixture);delete value.record.market_data_verification;delete value.record.extended_status;showReceiver(value,'receiverResult');})()");
 assert.ok((await evaluate("document.querySelector('.market-verification').textContent")).includes('Not recorded in this historical audit'));checks.push('Historical report without extension renders NOT RUN');
 await evaluate("showReceiver(window.auditFixture,'receiverResult')");
 await call('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await evaluate("document.querySelector('.market-verification').scrollIntoView({block:'start'})");
 assert.ok(await evaluate('document.documentElement.scrollWidth<=innerWidth+1'));await screenshot('mobile-match');checks.push('Mobile layout has no horizontal overflow');
 assert.equal(errors.length,0,JSON.stringify(errors));
 fs.writeFileSync(path.join(out,'results.json'),JSON.stringify({checks,errors},null,2));console.log(JSON.stringify({passed:checks.length,checks},null,2));
}finally{socket?.close();chrome.kill();}
