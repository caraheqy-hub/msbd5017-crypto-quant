// Explicit real-transaction entry. Never invoked by receiver tools.
import {network} from 'hardhat';
import {join} from 'node:path';
import {anchorRun,root,checkRunDelivery} from './run-chain-tools.js';
import {manifest,requireChainlab} from './chainlab-tools.js';
try{
 const id=process.env.RUN_DELIVERY_ID??'';const approval=process.env.RUN_DELIVERY_APPROVAL??'';
 if(!/^delivery-[0-9a-f]{32}$/.test(id)||!/^[0-9a-f]{64}$/.test(approval))throw Error('Explicit delivery ID and exact SHA-256 approval required');
 const folder=join(root,'build/run-deliveries',id);
 if(checkRunDelivery(folder,approval).delivery_id!==id)throw Error('DELIVERY_ID_MISMATCH');
 const c=await network.create('chainlab');try{
  const proof=await anchorRun(c,folder,approval,join(root,'proofs/run-deliveries',id+'.proof.json'),manifest.contract_address,manifest.expected_account,requireChainlab);
  console.log('RUN_DELIVERY_ANCHORED '+JSON.stringify(proof));
 }finally{await c.close();}
}catch(error){console.error(String(error));process.exitCode=1;}
