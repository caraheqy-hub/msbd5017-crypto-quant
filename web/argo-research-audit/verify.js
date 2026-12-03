import {Interface} from './vendor/ethers.min.js';
export const LIMITS={manifest:256*1024,file:96*1024*1024,total:256*1024*1024,count:128};
export function validPath(path){return typeof path==='string'&&path.length>0&&!path.startsWith('/')&&!/[\\:\x00-\x1f]/.test(path)&&path.split('/').every(p=>p&&p!=='.'&&p!=='..')}
export function validateManifest(m){
 if(!['group27.delivery.v1','group27.run-delivery.v1'].includes(m?.schema_version)||!/^delivery-[0-9a-f]{32}$/.test(m.delivery_id)||!Array.isArray(m.files)||!m.files.length||m.files.length>LIMITS.count)throw Error('Unsupported manifest structure');
 if(m.schema_version==='group27.run-delivery.v1'&&(!/^run-[0-9a-f]{32}$/.test(m.run_id)||!/^analysis-[0-9a-f]{32}$/.test(m.analysis_id)))throw Error('Invalid run/analysis identity');
 const seen=new Set();for(const e of m.files){if(!validPath(e.path)||e.path==='delivery-manifest.json'||seen.has(e.path.toLowerCase())||!/^[0-9a-f]{64}$/.test(e.sha256))throw Error('Unsafe, duplicate or invalid manifest path');seen.add(e.path.toLowerCase())}return m;
}
export async function hashFile(file,max=LIMITS.file){
 if(!globalThis.crypto?.subtle)throw Error('Web Crypto requires HTTPS or a supported localhost secure context');
 if(file.size>max)throw Error('File exceeds the browser verification size limit');
 return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await file.arrayBuffer())),b=>b.toString(16).padStart(2,'0')).join('');
}
export async function checkManifest(file,expected){
 try{const actual=await hashFile(file,LIMITS.manifest);if(actual!==expected)return {status:'MISMATCH',actual_sha256:actual,expected_sha256:expected,detail:'Selected bytes differ from the independently pinned registered manifest.'};
 const manifest=validateManifest(JSON.parse(await file.text()));return {status:'MATCH',actual_sha256:actual,expected_sha256:expected,manifest,detail:'Exact raw file bytes match the pinned commitment.'}}catch(e){return {status:'NOT_CHECKED',detail:e.message}}
}
export async function checkDeclaredFiles(manifest,files,options={}){
 validateManifest(manifest);const selected=Array.from(files);if(selected.length>256||selected.reduce((n,f)=>n+f.size,0)>LIMITS.total)return {status:'NOT_CHECKED',detail:'Selection exceeds 256 files or 256 MiB. No file was uploaded.'};
 const rows=[];const basenames=new Map();for(const e of manifest.files){const n=e.path.split('/').at(-1);basenames.set(n,(basenames.get(n)||0)+1)}
 for(const e of manifest.files){
  if(options.isCurrent&&!options.isCurrent())return {status:'NOT_CHECKED',detail:'Inputs changed; previous check discarded'};
  const candidates=selected.filter(f=>{const p=f.webkitRelativePath||f.name;if(!validPath(p))return false;return p===e.path||p.endsWith('/'+e.path)||(!f.webkitRelativePath&&f.name===e.path.split('/').at(-1)&&basenames.get(f.name)===1)});
  if(candidates.length!==1){rows.push({path:e.path,status:'MISSING_FILES',detail:candidates.length?'Ambiguous duplicate selection':'Not selected'});continue}
  try{const actual=await hashFile(candidates[0]);rows.push({path:e.path,status:actual===e.sha256?'MATCH':'MISMATCH',actual_sha256:actual,expected_sha256:e.sha256})}catch(error){rows.push({path:e.path,status:'NOT_CHECKED',detail:error.message})}
  options.onProgress?.(rows.length,manifest.files.length);
 }
 const status=rows.some(r=>r.status==='MISMATCH')?'MISMATCH':rows.some(r=>r.status==='NOT_CHECKED')?'NOT_CHECKED':rows.some(r=>r.status==='MISSING_FILES')?'MISSING_FILES':'MATCH';
 return {status,files:rows,matched:rows.filter(r=>r.status==='MATCH').length,total:rows.length,detail:'Only declared file bytes were checked. No code was executed and no file contents were uploaded.'};
}
class Mismatch extends Error{};class Absent extends Error{};
export async function verifyChain(trust,proof,expectedHash,abi,rpcOverride,expectedIdentity){
 const checks=[];const iface=new Interface(abi);let seq=0,rpcRequests=0;
 const transport=rpcOverride||async function(method,params){const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),10000);try{const r=await fetch(trust.rpc_url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({jsonrpc:'2.0',id:++seq,method,params}),signal:controller.signal,credentials:'omit',cache:'no-store'});if(!r.ok)throw Error('RPC HTTP '+r.status);const data=await r.json();if(data.error||!Object.hasOwn(data,'result'))throw Error('RPC returned an error or incomplete response');return data.result}finally{clearTimeout(timer)}};
 const rpc=async(method,params)=>{rpcRequests++;return transport(method,params)};
 const equal=(name,actual,expected)=>{const ok=String(actual).toLowerCase()===String(expected).toLowerCase();checks.push({name,status:ok?'MATCH':'MISMATCH'});if(!ok)throw new Mismatch(name+' differs from trusted configuration/proof')};
 const call=async(name,args=[])=>iface.decodeFunctionResult(name,await rpc('eth_call',[{to:trust.contract_address,data:iface.encodeFunctionData(name,args)},'latest']));
 try{
  if(expectedIdentity){equal('Proof schema',proof.schema,'msbd5017.proof.v1');equal('Proof delivery ID',proof.delivery_id,expectedIdentity.delivery_id);equal('Proof run ID',proof.run_id,expectedIdentity.run_id)}
  equal('Proof target',proof.target,expectedIdentity?'run-delivery-manifest':'delivery-manifest');equal('Proof commitment',proof.sha256,'0x'+expectedHash);equal('Proof contract',proof.contract_address,trust.contract_address);equal('Proof publisher',proof.submitter,trust.expected_account);equal('Proof chain ID',proof.chain_id,trust.chain_id);equal('Proof genesis',proof.genesis_hash,trust.genesis_hash);
  equal('Live chain ID',BigInt(await rpc('eth_chainId',[])).toString(),trust.chain_id);
  const genesis=await rpc('eth_getBlockByNumber',['0x0',false]);equal('Live genesis block',genesis?.hash,trust.genesis_hash);
  const code=await rpc('eth_getCode',[trust.contract_address,'latest']);if(!code||code==='0x'){checks.push({name:'Registry bytecode presence',status:'NOT_REGISTERED'});throw new Absent('No registry exists at the trusted contract address')};checks.push({name:'Registry bytecode presence',status:'MATCH'});
  const count=(await call('recordCount'))[0];if(count<=BigInt(proof.record_id)){checks.push({name:'Record existence',status:'NOT_REGISTERED'});throw new Absent('Pinned record is absent on the current network')};checks.push({name:'Record existence',status:'MATCH'});
  equal('Registry file hash',(await call('getHash',[BigInt(proof.record_id)]))[0],'0x'+expectedHash);
  const record=await call('records',[BigInt(proof.record_id)]);equal('Stored publisher',record[1],trust.expected_account);equal('Stored record hash',record[0],'0x'+expectedHash);
  const receipt=await rpc('eth_getTransactionReceipt',[proof.transaction_hash]);if(!receipt){checks.push({name:'Transaction receipt',status:'NOT_REGISTERED'});throw new Absent('No transaction receipt available')};equal('Receipt success',BigInt(receipt.status).toString(),'1');equal('Receipt transaction',receipt.transactionHash,proof.transaction_hash);equal('Receipt block number',BigInt(receipt.blockNumber).toString(),String(proof.block_number));equal('Receipt block hash',receipt.blockHash,proof.block_hash);
  const block=await rpc('eth_getBlockByNumber',['0x'+Number(proof.block_number).toString(16),false]);equal('Canonical block hash',block?.hash,proof.block_hash);
  const tx=await rpc('eth_getTransactionByHash',[proof.transaction_hash]);equal('Transaction sender',tx?.from,trust.expected_account);equal('Transaction destination',tx?.to,trust.contract_address);equal('Transaction hash',tx?.hash,proof.transaction_hash);
  const decoded=iface.parseTransaction({data:tx.input});equal('Transaction function',decoded?.name,'anchorBacktest');equal('Transaction argument',decoded?.args[0],'0x'+expectedHash);
  const event=receipt.logs.filter(l=>l.address?.toLowerCase()===trust.contract_address.toLowerCase()).map(l=>{try{return iface.parseLog(l)}catch{return null}}).find(l=>l?.name==='BacktestAnchored'&&l.args.recordId===BigInt(proof.record_id)&&String(l.args.dataHash).toLowerCase()===('0x'+expectedHash)&&String(l.args.submitter).toLowerCase()===trust.expected_account.toLowerCase());
  if(!event){checks.push({name:'Anchoring event',status:'MISMATCH'});throw new Mismatch('Expected contract event does not match record/hash/publisher')};equal('Record/event timestamp',record[2].toString(),event.args.timestamp.toString());checks.push({name:'Anchoring event',status:'MATCH'});
  return {status:'MATCH',rpc_requests:rpcRequests,checked_at:new Date().toISOString(),checks,detail:'Read-only RPC checks completed. Account match is not real-world identity certification. No transaction was sent.'};
 }catch(error){return {rpc_requests:rpcRequests,status:error instanceof Mismatch?'MISMATCH':error instanceof Absent?'NOT_REGISTERED':'NETWORK_UNAVAILABLE',checked_at:new Date().toISOString(),checks,detail:error instanceof Mismatch||error instanceof Absent?error.message:'Browser RPC transport failed (CORS, HTTPS, timeout or endpoint availability). This is not evidence of file tampering.',error_type:error.name}}
}
