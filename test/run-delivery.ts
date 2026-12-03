import assert from 'node:assert/strict';
import {network} from 'hardhat';
import {mkdtempSync,mkdirSync,writeFileSync,readFileSync,existsSync} from 'node:fs';
import {join,dirname} from 'node:path';
import {tmpdir} from 'node:os';
import {anchorRun,verifyRun,checkRunDelivery,classify,root} from '../scripts/run-chain-tools.js';
import {requireLocal,fileHash} from '../scripts/audit-tools.js';

function fixture(){
 const base=mkdtempSync(join(tmpdir(),'run-chain-'));const folder=join(base,'delivery');mkdirSync(folder);
 const run='run-'+'1'.repeat(32),analysis='analysis-'+'2'.repeat(32),id='delivery-'+'3'.repeat(32);
 const put=(name:string,data:unknown)=>{const p=join(folder,name);mkdirSync(dirname(p),{recursive:true});writeFileSync(p,JSON.stringify(data));};
 put('materials/results/stats.yaml',[]);
 put('run-record.json',{run_id:run,files:[{state:'present',role:'native_stats',path:'results/stats.yaml',sha256:fileHash(join(folder,'materials/results/stats.yaml')).slice(2)}]});
 put('analysis-record.json',{run_id:run,analysis_id:analysis,input_manifest:{run_json_sha256:fileHash(join(folder,'run-record.json')).slice(2)}});
 put('audit-material.json',{run_id:run,analysis_id:analysis});
 put('configs/strategy.json',{});put('configs/execution.json',{});put('reports/diagnostic.json',{status:'unsupported'});put('reports/replay.json',{status:'unsupported'});
 const names=['materials/results/stats.yaml','run-record.json','analysis-record.json','audit-material.json','configs/strategy.json','configs/execution.json','reports/diagnostic.json','reports/replay.json'];
 put('delivery-manifest.json',{schema_version:'group27.run-delivery.v1',delivery_id:id,run_id:run,analysis_id:analysis,files:names.map(path=>({path,sha256:fileHash(join(folder,path)).slice(2)}))});
 return {base,folder,digest:fileHash(join(folder,'delivery-manifest.json')).slice(2)};
}
describe('Run-based delivery registration (isolated simulated EVM)',function(){
 this.timeout(60000);
 it('registers and reads the new Williams14 delivery only on an isolated simulated EVM',async function(){
  const id='delivery-f6c179681c52453ab723feb226fb24d7';
  const folder=join(root,'build/run-deliveries',id);
  if(!existsSync(folder))this.skip();
  const digest=fileHash(join(folder,'delivery-manifest.json')).slice(2);
  const before=readFileSync(join(folder,'delivery-manifest.json'));
  const c=await network.create('hardhatMainnet');try{
   const registry=await c.ethers.deployContract('BacktestRegistry');await registry.waitForDeployment();
   const address=await registry.getAddress(),account=await (await c.ethers.getSigners())[0]!.getAddress();
   const temp=mkdtempSync(join(tmpdir(),'williams-simulated-'));
   const proof=await anchorRun(c,folder,digest,join(temp,'proof.json'),address,account,requireLocal);
   await verifyRun(c,folder,proof,address,account,requireLocal);
   assert.equal(proof.delivery_id,id);assert.equal(proof.run_id,'run-21bd4336154a46b396f9bbccbacd2ae7');
   assert.equal(await registry.recordCount(),1n);
   assert.deepEqual(readFileSync(join(folder,'delivery-manifest.json')),before);
   mkdirSync(join(root,'build/new-run-anchor-fix'),{recursive:true});
   writeFileSync(join(root,'build/new-run-anchor-fix/simulated-williams.json'),JSON.stringify({evidence:'Isolated simulated EVM, NOT a Chainlab registration or usable public Proof',verified:true,proof},null,2));
  }finally{await c.close();}
 });
 it('registers the actual user-approved MA60 delivery on simulated EVM only',async function(){
  const folder=join(root,'build/run-deliveries/delivery-e4fefeb784984cd9962924a90386280f');
  if(!existsSync(folder))this.skip();
  const digest='2293f5f084dc7f930393d13994bbfa338ad28d54d57ffdb17627125e63994edb';
  const c=await network.create('hardhatMainnet');try{
   const registry=await c.ethers.deployContract('BacktestRegistry');await registry.waitForDeployment();
   const address=await registry.getAddress(),account=await (await c.ethers.getSigners())[0]!.getAddress();
   const temp=mkdtempSync(join(tmpdir(),'actual-run-chain-'));
   const proof=await anchorRun(c,folder,digest,join(temp,'proof.json'),address,account,requireLocal);
   await verifyRun(c,folder,proof,address,account,requireLocal);
   assert.equal(fileHash(join(folder,'delivery-manifest.json')),'0x'+digest);
   mkdirSync(join(root,'build/step5b3'),{recursive:true});
   writeFileSync(join(root,'build/step5b3/simulated-real-proof.json'),JSON.stringify({evidence:'Simulated EVM only; NOT Chainlab proof',verified:true,proof},null,2));
  }finally{await c.close();}
 });
 it('registers exactly one manifest; verifies proof, account, receipt and transaction without changing delivery',async function(){
  const f=fixture(),c=await network.create('hardhatMainnet');try{
   const registry=await c.ethers.deployContract('BacktestRegistry');await registry.waitForDeployment();
   const address=await registry.getAddress(),account=await (await c.ethers.getSigners())[0]!.getAddress();
   const before=readFileSync(join(f.folder,'delivery-manifest.json'));const proofPath=join(f.base,'proof.json');
   const p=await anchorRun(c,f.folder,f.digest,proofPath,address,account,requireLocal);
   await verifyRun(c,f.folder,p,address,account,requireLocal);
   assert.equal(await registry.recordCount(),1n);assert.equal(p.run_id,'run-'+'1'.repeat(32));
   assert.deepEqual(readFileSync(join(f.folder,'delivery-manifest.json')),before);assert.ok(existsSync(proofPath));
   assert.ok(!existsSync(proofPath+'.pending.json'));
   await assert.rejects(anchorRun(c,f.folder,f.digest,join(f.base,'again.json'),address,account,requireLocal),/ALREADY_REGISTERED/);
   await assert.rejects(verifyRun(c,f.folder,{...p,target:'delivery-manifest' as any},address,account,requireLocal),/PROOF_IDENTITY/);
   await assert.rejects(verifyRun(c,f.folder,{...p,sha256:'0x'+'0'.repeat(64)},address,account,requireLocal),/VERSION_MISMATCH/);
   await assert.rejects(verifyRun(c,f.folder,p,address,'0x'+'1'.repeat(40),requireLocal),/PUBLISHER_UNTRUSTED/);
   await assert.rejects(verifyRun(c,f.folder,{...p,record_id:'999'},address,account,requireLocal),/NOT_REGISTERED/);
   await assert.rejects(verifyRun(c,f.folder,{...p,transaction_hash:'0x'+'0'.repeat(64)},address,account,requireLocal),/Proof transaction/);
   await assert.rejects(verifyRun(c,f.folder,{...p,chain_id:'1'},address,account,requireLocal),/Wrong blockchain/);
   const unavailable=async()=>{throw Error('ECONNREFUSED mock RPC unavailable');};
   try{await verifyRun(c,f.folder,p,address,account,unavailable);assert.fail('must fail');}catch(e){assert.equal(classify(e),'network_unavailable');}
  }finally{await c.close();}
 });
 it('rejects unapproved hashes, modified files and in-delivery proof paths before submission',async function(){
  const f=fixture(),c=await network.create('hardhatMainnet');try{
   const registry=await c.ethers.deployContract('BacktestRegistry');await registry.waitForDeployment();
   const address=await registry.getAddress(),account=await (await c.ethers.getSigners())[0]!.getAddress();
   await assert.rejects(anchorRun(c,f.folder,'',join(f.base,'proof.json'),address,account,requireLocal),/EXPLICIT/);
   await assert.rejects(anchorRun(c,f.folder,f.digest,join(f.folder,'..fake-proof.json'),address,account,requireLocal),/OUTSIDE/);
   writeFileSync(join(f.folder,'reports/replay.json'),'changed');
   assert.throws(()=>checkRunDelivery(f.folder,f.digest));
   await assert.rejects(anchorRun(c,f.folder,f.digest,join(f.base,'proof.json'),address,account,requireLocal));
   assert.equal(await registry.recordCount(),0n);
  }finally{await c.close();}
 });
});
