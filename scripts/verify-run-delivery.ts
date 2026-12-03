import {existsSync,readFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {verifyRun,classify} from './run-chain-tools.js';
import type {RunProof} from './run-chain-tools.js';
import {runChainProfile,runChainPolicy,readOnlyRunConnection,reviewingPublisher} from './run-chain-profile.js';
try{
 const manifest=runChainProfile();
 const folder=resolve(process.env.RUN_DELIVERY_ROOT??'');const file=process.env.RUN_DELIVERY_PROOF;
 if(!process.env.RUN_DELIVERY_ROOT)throw Error('Delivery directory required');
 if(!file||!existsSync(file))console.log('RUN_CHAIN_RESULT '+JSON.stringify({status:'not_registered',reason:'No proof supplied; registration has not been established'}));
 else{
  const proof:RunProof=JSON.parse(readFileSync(resolve(file),'utf8'));
  if(proof.chain_id!==manifest.chain_id||proof.genesis_hash!==manifest.genesis_hash)throw Error('CONFIGURATION_MISMATCH');
  const expected=reviewingPublisher(manifest.expected_account);
  const c=await readOnlyRunConnection();let gas_cost;try{gas_cost=await verifyRun(c,folder,proof,manifest.contract_address,expected,runChainPolicy(manifest));}finally{await c.close();}
  console.log('RUN_CHAIN_RESULT '+JSON.stringify({status:'pass',publisher_status:'matches_configured_account',expected_publisher:expected,gas_cost,target:'run-delivery-manifest'}));
 }
}catch(error){console.log('RUN_CHAIN_RESULT '+JSON.stringify({status:classify(error),detail:'Read-only verification did not pass'}));process.exitCode=1;}
