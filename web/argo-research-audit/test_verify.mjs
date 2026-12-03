import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const root=process.cwd(),site=path.join(root,'web/argo-research-audit'),out=path.join(root,'build/qa/website');fs.mkdirSync(out,{recursive:true});
const {checkManifest,checkDeclaredFiles,verifyChain,hashFile,validateManifest,LIMITS}=await import(pathToFileURL(path.join(site,'dist/preview/verify.js')));
const {Interface}=await import(pathToFileURL(path.join(site,'dist/preview/vendor/ethers.min.js')));
const d=JSON.parse(fs.readFileSync(path.join(site,'dist/preview/data/site.json'))),results=[];
d.trust=d.historical_trust; // Preserve the strict legacy Record12 test policy.
const record=(name,kind)=>results.push({name,evidence_kind:kind,status:'pass'});
const manifestBytes=fs.readFileSync(path.join(site,'dist/preview/downloads/delivery-manifest.json'));
const original=await checkManifest(new File([manifestBytes],'delivery-manifest.json'),d.manifest_sha256);assert.equal(original.status,'MATCH');record('Actual original manifest raw SHA-256','actual files + Web Crypto');
assert.equal((await checkManifest(new File([manifestBytes,Buffer.from(' ')],'delivery-manifest.json'),d.manifest_sha256)).status,'MISMATCH');record('Whitespace change detected','actual altered copy');
const altered=JSON.parse(manifestBytes);altered.files[0].sha256='0'.repeat(64);assert.equal((await checkManifest(new File([JSON.stringify(altered)],'delivery-manifest.json'),d.manifest_sha256)).status,'MISMATCH');record('Rehashed file plus edited manifest cannot match original commitment','actual altered manifest');
const delivery=path.join(process.env.ARGO_SITE_MATERIALS_ROOT||root,'build/research-runs',d.delivery_id,'delivery');
function walk(p){return fs.readdirSync(p,{withFileTypes:true}).flatMap(e=>e.isDirectory()?walk(path.join(p,e.name)):[path.join(p,e.name)])}
const files=walk(delivery).map(p=>new File([fs.readFileSync(p)],path.relative(delivery,p).split(path.sep).join('/')));
const complete=await checkDeclaredFiles(original.manifest,files);assert.equal(complete.status,'MATCH');assert.equal(complete.matched,d.manifest_files.length);record('Every actual declared delivery file matches, including executable bytes (not executed)','actual full local delivery + Web Crypto');
const sampleName='reports/historical-comparison.json';const sample=files.find(f=>f.name===sampleName);const bad=new File([await sample.arrayBuffer(),Buffer.from('tamper')],sampleName);
const mismatch=await checkDeclaredFiles(original.manifest,files.filter(f=>f!==sample).concat(bad));assert.equal(mismatch.status,'MISMATCH');record('Changed sample among complete input set rejected','in-memory altered copy');
assert.equal((await checkDeclaredFiles(original.manifest,[sample])).status,'MISSING_FILES');record('Partial selection is MISSING_FILES, not complete MATCH','actual one-file subset');
assert.equal((await checkManifest({size:LIMITS.manifest+1},d.manifest_sha256)).status,'NOT_CHECKED');assert.equal((await checkDeclaredFiles(original.manifest,files,{isCurrent:()=>false})).status,'NOT_CHECKED');record('Oversize and stale asynchronous input rejected','boundary');
for(const p of ['../x','/x','C:/x','a\\b'])assert.throws(()=>validateManifest({...original.manifest,files:[{path:p,sha256:'0'.repeat(64)}]}));record('Unsafe paths rejected','boundary');
const iface=new Interface(JSON.parse(fs.readFileSync(path.join(site,'dist/preview/data/registry-abi.json'))));
function rpcFixture(mode='pass'){
 const ts=1700000000n,hash='0x'+d.manifest_sha256,p=d.proof,t=d.trust;
 const event=iface.encodeEventLog(iface.getEvent('BacktestAnchored'),[12n,hash,t.expected_account,ts]);
 return async(method,params)=>{
  if(mode==='network')throw Error('mock network down');
  if(method==='eth_chainId')return '0x7a69';
  if(method==='eth_getBlockByNumber')return {hash:params[0]==='0x0'?t.genesis_hash:p.block_hash};
  if(method==='eth_getCode')return '0x60006000';
  if(method==='eth_call'){const name=iface.parseTransaction({data:params[0].data}).name;if(name==='recordCount')return iface.encodeFunctionResult(name,[mode==='absent'?12n:13n]);if(name==='getHash')return iface.encodeFunctionResult(name,[mode==='hash'?'0x'+'00'.repeat(32):hash]);if(name==='records')return iface.encodeFunctionResult(name,[hash,mode==='publisher'?'0x'+'11'.repeat(20):t.expected_account,ts]);throw Error('Unexpected ABI call')}
  if(method==='eth_getTransactionReceipt')return {status:'0x1',transactionHash:p.transaction_hash,blockNumber:'0x32',blockHash:p.block_hash,logs:mode==='event'?[]:[{address:t.contract_address,...event}]};
  if(method==='eth_getTransactionByHash')return {hash:p.transaction_hash,from:t.expected_account,to:t.contract_address,input:iface.encodeFunctionData('anchorBacktest',[hash])};
  throw Error('Forbidden/unexpected RPC method: '+method)
 };
}
for(const [mode,expected]of [['pass','MATCH'],['network','NETWORK_UNAVAILABLE'],['absent','NOT_REGISTERED'],['hash','MISMATCH'],['publisher','MISMATCH'],['event','MISMATCH']]){const r=await verifyChain(d.trust,d.proof,d.manifest_sha256,iface.fragments,rpcFixture(mode));assert.equal(r.status,expected);record('Chain rules: '+mode,'mock RPC (not a live chain result)')}
const pub=JSON.parse(fs.readFileSync(path.join(site,'dist/public/data/site.json')));assert.ok(pub.cases.every(c=>c.trades===null&&!Object.hasOwn(c.diagnostic,'top_trades')));assert.ok(!walk(path.join(site,'dist/public')).some(p=>/\.(zip|parquet|go|py|exe|wasm|env)$/i.test(p)));record('Public build contains aggregates, no trade arrays/raw data/source/ZIP','publication boundary');
fs.writeFileSync(path.join(out,'verification-tests.json'),JSON.stringify({results,matched_declared_files:complete.matched,total:results.length},null,2));console.log(JSON.stringify({passed:results.length,actual_files_matched:complete.matched}));
