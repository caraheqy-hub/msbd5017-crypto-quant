import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const site=path.resolve('web/argo-research-audit/dist/public');
const read=p=>JSON.parse(fs.readFileSync(path.join(site,p),'utf8'));
const {checkManifest,checkDeclaredFiles,verifyChain,validateManifest}=await import(pathToFileURL(path.join(site,'verify.js')));
const {Interface}=await import(pathToFileURL(path.join(site,'vendor/ethers.min.js')));
const data=read('data/site.json'),v=data.latest_delivery,abi=read('data/registry-abi.json'),iface=new Interface(abi),checks=[];
const manifestBytes=fs.readFileSync(path.join(site,'downloads/ma60-manifest.json'));
const good=(await checkManifest(new File([manifestBytes],'delivery-manifest.json'),v.manifest_sha256));assert.equal(good.status,'MATCH');
const source=path.resolve(process.env.ARGO_SITE_MATERIALS_ROOT||'.','build/run-deliveries',v.delivery_id);
const all=good.manifest.files.map(e=>new File([fs.readFileSync(path.join(source,e.path))],e.path));
assert.equal((await checkDeclaredFiles(good.manifest,all)).matched,14);checks.push('actual authorised full current MA60 delivery: 14/14 files MATCH; no code executed');
const sample=async n=>new File([fs.readFileSync(path.join(site,'downloads',n))],'reports/replay.json');
const original=await checkDeclaredFiles(good.manifest,[await sample('replay-summary.json')]);assert.equal(original.matched,1);assert.equal(original.status,'MISSING_FILES');checks.push('public original: 1 MATCH, 13 MISSING_FILES');
const bad=await checkDeclaredFiles(good.manifest,[await sample('replay-summary.ALTERED.json')]);assert.equal(bad.status,'MISMATCH');checks.push('file changed only: MISMATCH');
const both=read('downloads/ma60-manifest.ALTERED.json');const self=await checkDeclaredFiles(both,[await sample('replay-summary.ALTERED.json')]);assert.equal(self.matched,1);assert.equal(self.status,'MISSING_FILES');
const changed=await checkManifest(new File([fs.readFileSync(path.join(site,'downloads/ma60-manifest.ALTERED.json'))],'delivery-manifest.json'),v.manifest_sha256);assert.equal(changed.status,'MISMATCH');
let requests=0;const rejected=await verifyChain(data.trust,v.proof,changed.actual_sha256,abi,async()=>{requests++;throw Error('must not query')},v);assert.equal(rejected.status,'MISMATCH');assert.equal(requests,0);assert.equal(rejected.rpc_requests,0);checks.push('file + manifest changed: selected file self-consistent; old Proof rejected before RPC');
for(const [key,value] of [['schema_version','unknown'],['run_id','../../bad']]){assert.throws(()=>validateManifest({...good.manifest,[key]:value}))}
for(const rel of ['../secret','/secret','a\\secret','a/../secret'])assert.throws(()=>validateManifest({...good.manifest,files:[{path:rel,sha256:'0'.repeat(64)}]}));
assert.throws(()=>validateManifest({...good.manifest,files:[good.manifest.files[0],good.manifest.files[0]]}));checks.push('unsafe, duplicate and unsupported manifest structures rejected');
const oldProof=JSON.parse(fs.readFileSync(path.resolve(process.env.ARGO_SITE_MATERIALS_ROOT||'.','proofs/run-deliveries',v.delivery_id+'.proof.json'),'utf8'));
const old=await verifyChain(data.trust,oldProof,v.manifest_sha256,abi,async()=>{throw Error('must not query')},v);assert.equal(old.status,'MISMATCH');assert.equal(old.rpc_requests,0);checks.push('Old Record13 Proof cannot be reused for recovered Record0');
const network=await verifyChain(data.trust,v.proof,v.manifest_sha256,abi,async()=>{throw Error('mock offline')},v);assert.equal(network.status,'NETWORK_UNAVAILABLE');checks.push('mock unavailable RPC is NETWORK_UNAVAILABLE, not tampering');
for(const mode of ['pass','absent','hash','publisher','event']){
 const p=v.proof,t=data.trust,hash=p.sha256,ts=123n;
 const log=iface.encodeEventLog(iface.getEvent('BacktestAnchored'),[BigInt(p.record_id),hash,t.expected_account,ts]);
 const rpc=async(method,params)=>{
  if(method==='eth_chainId')return '0x7a69';
  if(method==='eth_getBlockByNumber')return {hash:params[0]==='0x0'?t.genesis_hash:p.block_hash};
  if(method==='eth_getCode')return '0x1234';
  if(method==='eth_call'){const n=iface.parseTransaction({data:params[0].data}).name;if(n==='recordCount')return iface.encodeFunctionResult(n,[mode==='absent'?BigInt(p.record_id):BigInt(p.record_id)+1n]);if(n==='getHash')return iface.encodeFunctionResult(n,[mode==='hash'?'0x'+'00'.repeat(32):hash]);if(n==='records')return iface.encodeFunctionResult(n,[hash,mode==='publisher'?'0x'+'11'.repeat(20):t.expected_account,ts]);}
  if(method==='eth_getTransactionReceipt')return {status:'0x1',transactionHash:p.transaction_hash,blockNumber:'0x'+Number(p.block_number).toString(16),blockHash:p.block_hash,logs:mode==='event'?[]:[{address:t.contract_address,...log}]};
  if(method==='eth_getTransactionByHash')return {hash:p.transaction_hash,from:t.expected_account,to:t.contract_address,input:iface.encodeFunctionData('anchorBacktest',[hash])};
  throw Error('Unexpected read-only RPC '+method);
 };
 const result=await verifyChain(t,p,v.manifest_sha256,abi,rpc,v);
 assert.equal(result.status,mode==='pass'?'MATCH':mode==='absent'?'NOT_REGISTERED':'MISMATCH');checks.push('mock current MA60 delivery '+mode+': '+result.status);
}
const text=JSON.stringify(data);assert.ok(!/[CE]:[\\/]+(?:Users|2026fall)/i.test(text));assert.ok(data.cases.every(c=>c.trades===null&&!('top_trades'in c.diagnostic)));
checks.push('public dataset: no personal absolute paths or trade arrays');
fs.mkdirSync('build/step7/evidence',{recursive:true});fs.writeFileSync('build/step7/evidence/record13-tests.json',JSON.stringify({checks,count:checks.length,evidence_kind:'actual file bytes and explicitly mocked RPC; live query tested separately'},null,2));console.log(JSON.stringify({step7_tests:checks.length,status:'pass'}));
