import {readFileSync,existsSync} from 'node:fs';
import {resolve} from 'node:path';
import {entryFor,safeRelative,root,verifyDeliveryWithPolicy,requireDeliveryFile} from './delivery-tools.js';
import type {DeliveryProof} from './delivery-tools.js';
import {manifest,readOnlyConnection,requireChainlab} from './chainlab-tools.js';
try{
 const id=process.env.AUDIT_DELIVERY_ID??'';const entry=entryFor(id);
 const folder=process.env.AUDIT_DELIVERY_ROOT?resolve(process.env.AUDIT_DELIVERY_ROOT):safeRelative(root,entry.delivery_root);
 requireDeliveryFile(resolve(folder,'delivery-manifest.json'),id,entry);
 if(!existsSync(safeRelative(root,entry.proof_path))){
  if(existsSync(safeRelative(root,entry.proof_path+'.pending.json')))throw new Error('REGISTRATION_PENDING');
  throw new Error('DELIVERY_NOT_REGISTERED');
 }
 const proof:DeliveryProof=JSON.parse(readFileSync(safeRelative(root,entry.proof_path),'utf8'));
 if(proof.chain_id!==manifest.chain_id||proof.genesis_hash!==manifest.genesis_hash||proof.contract_address.toLowerCase()!==manifest.contract_address.toLowerCase())throw new Error('CONFIGURATION_MISMATCH');
 const c=await readOnlyConnection();try{await verifyDeliveryWithPolicy(c,resolve(folder,'delivery-manifest.json'),id,entry,proof,manifest.expected_account,requireChainlab);}finally{await c.close();}
 console.log('DELIVERY_VERIFICATION '+JSON.stringify({status:'pass',publisher_status:'matches_configured_account',target:'delivery-manifest'}));
}catch(error){
 const message=String(error);let status='tool_error';
 if(message.includes('DELIVERY_NOT_REGISTERED'))status='not_registered';
 else if(message.includes('REGISTRATION_PENDING'))status='blocked';
 else if(message.includes('PUBLISHER_UNTRUSTED'))status='publisher_untrusted';
 else if(message.includes('DELIVERY_VERSION_MISMATCH')||message.includes('fingerprint mismatch'))status='version_mismatch';
 else if(message.includes('CONFIGURATION_MISMATCH')||message.includes('Wrong '))status='configuration_mismatch';
 else if(/timeout|enotfound|econn|fetch failed|socket/i.test(message))status='network_unavailable';
 else if(/Proof |Invalid proof|INVALID_DELIVERY_PROOF|event|record|Registry contract missing/.test(message))status='verification_failed';
 console.log('DELIVERY_VERIFICATION '+JSON.stringify({status,detail:'Read-only verification did not pass'}));process.exitCode=1;
}
