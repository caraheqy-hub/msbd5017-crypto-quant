// Explicit real-transaction entry. Never invoked by receiver tools.
import {network} from 'hardhat';
import {join} from 'node:path';
import {existsSync} from 'node:fs';
import {anchorRun,root,checkRunDelivery} from './run-chain-tools.js';
import {runChainProfile,runChainPolicy,runProofPath,signingPublisher} from './run-chain-profile.js';
try{
 const id=process.env.RUN_DELIVERY_ID??'';const approval=process.env.RUN_DELIVERY_APPROVAL??'';
 if(!/^delivery-[0-9a-f]{32}$/.test(id)||!/^[0-9a-f]{64}$/.test(approval))throw Error('Explicit delivery ID and exact SHA-256 approval required');
 const folder=join(root,'build/run-deliveries',id);
 if(checkRunDelivery(folder,approval).delivery_id!==id)throw Error('DELIVERY_ID_MISMATCH');
 const manifest=runChainProfile(),policy=runChainPolicy(manifest),proofPath=runProofPath(id,manifest.name);
 if(existsSync(proofPath)||existsSync(proofPath+'.pending.json'))throw Error('PROOF_OR_PENDING_EXISTS');
 const account=signingPublisher(manifest.expected_account);
 const c=await network.create('chainlab');try{
  const proof=await anchorRun(c,folder,approval,proofPath,manifest.contract_address,account,policy);
  console.log('Actual Gas Fee (native test coins): '+proof.gas_cost?.fee_native);
  console.log('RUN_DELIVERY_ANCHORED '+JSON.stringify(proof));
 }finally{await c.close();}
}catch(error){console.error(String(error));process.exitCode=1;}
