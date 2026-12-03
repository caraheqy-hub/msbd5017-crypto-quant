// Isolated recovery adapter. Default is read-only. Original config and Proof stay untouched.
import {readFileSync, existsSync} from 'node:fs';
import {join} from 'node:path';
import {network} from 'hardhat';
import {formatEther} from 'ethers';
import {root, checkRunDelivery, anchorRun, verifyRun, classify} from './run-chain-tools.js';
import type {RunProof} from './run-chain-tools.js';
import {manifest, requireChainlab, readOnlyConnection} from './chainlab-tools.js';

try {
 const profile=JSON.parse(readFileSync(join(root,'scripts/chainlab-recovery-20261203.json'),'utf8'));
 const action=process.env.CHAINLAB_RECOVERY_ACTION??'prepare';
 if(!['prepare','anchor','verify'].includes(action))throw Error('Invalid recovery action');
 if(profile.delivery_id!=='delivery-e4fefeb784984cd9962924a90386280f'||profile.manifest_sha256!=='2293f5f084dc7f930393d13994bbfa338ad28d54d57ffdb17627125e63994edb')throw Error('Unexpected recovery target');
 // The existing policy reads this shared object. Override only in this process, never on disk.
 Object.assign(manifest,{rpc_url:profile.rpc_url,chain_id:profile.chain_id,genesis_hash:profile.genesis_hash,contract_address:profile.contract_address,expected_account:profile.expected_account});
 const folder=action==='verify'&&process.env.RUN_DELIVERY_ROOT?process.env.RUN_DELIVERY_ROOT:join(root,'build/run-deliveries',profile.delivery_id);
 const proofPath=action==='verify'&&process.env.RUN_DELIVERY_PROOF?process.env.RUN_DELIVERY_PROOF:join(root,'proofs/run-deliveries/recovery-20261203',profile.delivery_id+'.proof.json');
 const checked=checkRunDelivery(folder,profile.manifest_sha256);
 if(checked.delivery_id!==profile.delivery_id)throw Error('Delivery identity mismatch');
 // Validate explicit approval before creating any signing connection.
 if(action==='anchor'&&process.env.RUN_DELIVERY_APPROVAL!==profile.manifest_sha256)throw Error('Explicit exact manifest SHA-256 approval required');
 const c=action==='anchor'?await network.create('chainlab'):await readOnlyConnection();
 try {
  await requireChainlab(c);
  if(action==='anchor'){
   const proof=await anchorRun(c,folder,profile.manifest_sha256,proofPath,profile.contract_address,profile.expected_account,requireChainlab);
   console.log('RECOVERY_ANCHOR_SUCCESS '+JSON.stringify(proof));
  }else if(action==='verify'){
   const proof:RunProof=JSON.parse(readFileSync(proofPath,'utf8'));
   if(proof.chain_id!==profile.chain_id||proof.genesis_hash!==profile.genesis_hash)throw Error('Proof network identity mismatch');
   await verifyRun(c,folder,proof,profile.contract_address,profile.expected_account,requireChainlab);
   console.log('RECOVERY_VERIFICATION '+JSON.stringify({status:'pass',publisher_status:'matches_configured_account',delivery_id:checked.delivery_id}));
  }else{
   const registry=await c.ethers.getContractAt('BacktestRegistry',profile.contract_address);
   const count=await registry.recordCount();if(count>1000n)throw Error('Too many records; inspect manually');
   let existingRecord:string|null=null;
   for(let i=0n;i<count;i++)if((await registry.getHash(i)).toLowerCase()==='0x'+profile.manifest_sha256)existingRecord=i.toString();
   if(existsSync(proofPath)||existsSync(proofPath+'.pending.json'))throw Error('Recovery proof/pending exists; inspect before retry');
   if(existingRecord!==null)throw Error('Already registered; recover Proof instead of resubmitting');
   console.log('RECOVERY_PREFLIGHT '+JSON.stringify({status:'ready_for_explicit_registration',...profile,record_count:count.toString(),account_balance:formatEther(await c.ethers.provider.getBalance(profile.expected_account)),proof_file:'proofs/run-deliveries/recovery-20261203/'+profile.delivery_id+'.proof.json',transactions_sent:0,signing_requested:false}));
  }
 }finally{await c.close();}
}catch(error){if(process.env.CHAINLAB_RECOVERY_ACTION==='verify')console.log('RUN_CHAIN_RESULT '+JSON.stringify({status:classify(error),detail:'Read-only recovery verification did not pass'}));else console.error(String(error));process.exitCode=1;}
