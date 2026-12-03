import {network} from 'hardhat';
import {existsSync,readFileSync,writeFileSync,mkdirSync,mkdtempSync,unlinkSync,rmdirSync} from 'node:fs';
import {resolve,dirname,join,relative,sep,isAbsolute} from 'node:path';
import {fileURLToPath} from 'node:url';
import {execFileSync} from 'node:child_process';
import {formatEther} from 'ethers';
import {fileHash,anchorAuditWithPolicy,verifyAuditWithPolicy,saveJson} from './audit-tools.js';
import type {AuditProof} from './audit-tools.js';
export const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
type Connection=Awaited<ReturnType<typeof network.create>>;
type Policy=Parameters<typeof anchorAuditWithPolicy>[4];
export function actualGasCost(receipt:{gasUsed:bigint;gasPrice:bigint}){
 const fee=receipt.gasUsed*receipt.gasPrice;
 return {gas_used:receipt.gasUsed.toString(),effective_gas_price_wei:receipt.gasPrice.toString(),fee_wei:fee.toString(),fee_native:formatEther(fee)};
}
export type RunProof=AuditProof & {target:'run-delivery-manifest';delivery_id:string;run_id:string;gas_cost?:ReturnType<typeof actualGasCost>};
// Set only by the locally trusted caller/terminal, never by received package data.
export function resolvePython():string {
 const configured=process.env.RUN_DELIVERY_PYTHON;
 if(configured){
  if(!isAbsolute(configured)||!existsSync(configured))throw Error('INVALID_TRUSTED_PYTHON_PATH');
  return configured;
 }
 for(const p of ['.venv/Scripts/python.exe','build/diagnostics-venv/Scripts/python.exe']){
  const full=join(root,p);if(existsSync(full))return full;
 }
 return 'python';
}
export function checkRunDelivery(folder:string,expected?:string){
 const python=resolvePython();
 const args=['-X','utf8',join(root,'final_project/run_delivery.py'),'verify','--directory',resolve(folder)];
 if(expected)args.push('--expected-sha256',expected.replace(/^0x/,''));
 const r=JSON.parse(execFileSync(python,args,{cwd:root,encoding:'utf8',timeout:120000}));
 if(r.status!=='pass')throw Error('DELIVERY_INTEGRITY_FAILED');
 return r as {delivery_id:string;run_id:string;manifest_sha256:string};
}
export async function anchorRun(c:Connection,folder:string,approval:string,proofPath:string,address:string,account:string,policy:Policy):Promise<RunProof>{
 if(!/^[0-9a-f]{64}$/.test(approval))throw Error('EXPLICIT_HASH_APPROVAL_REQUIRED');
 const checked=checkRunDelivery(folder,approval);await policy(c);
 const proofRelative=relative(resolve(folder),resolve(proofPath));
 if(proofRelative!=='..'&&!proofRelative.startsWith('..'+sep)&&!isAbsolute(proofRelative))throw Error('PROOF_MUST_BE_OUTSIDE_DELIVERY');
 if(existsSync(proofPath)||existsSync(proofPath+'.pending.json'))throw Error('PROOF_OR_PENDING_EXISTS');
 const [signer]=await c.ethers.getSigners();if(!signer||(await signer.getAddress()).toLowerCase()!==account.toLowerCase())throw Error('PUBLISHER_UNTRUSTED');
 const registry=await c.ethers.getContractAt('BacktestRegistry',address);
 const count=await registry.recordCount();if(count>1000n)throw Error('TOO_MANY_RECORDS_REVIEW_REQUIRED');
 for(let i=0n;i<count;i++)if((await registry.getHash(i)).toLowerCase()==='0x'+approval&&
   (await registry.records(i)).submitter.toLowerCase()===account.toLowerCase())throw Error('ALREADY_REGISTERED_RECOVER_PROOF');
 mkdirSync(dirname(proofPath),{recursive:true});
 writeFileSync(proofPath+'.pending.json',JSON.stringify({delivery_id:checked.delivery_id,sha256:approval,status:'prepared'}),{flag:'wx'});
 const temp=mkdtempSync(join(dirname(proofPath),'.run-proof-'));const raw=join(temp,'proof.json');
 const proof=await anchorAuditWithPolicy(c,join(folder,'delivery-manifest.json'),raw,address,policy,
  tx=>saveJson(proofPath+'.pending.json',{delivery_id:checked.delivery_id,sha256:approval,transaction_hash:tx,recovery_proof:raw}),'0x'+approval);
 if(proof.submitter.toLowerCase()!==account.toLowerCase())throw Error('PUBLISHER_UNTRUSTED');
 checkRunDelivery(folder,approval);
 const receipt=await c.ethers.provider.getTransactionReceipt(proof.transaction_hash);
 if(!receipt||receipt.status!==1)throw Error('PROOF_RECEIPT_UNAVAILABLE');
 const result:RunProof={...proof,file:'delivery-manifest.json',target:'run-delivery-manifest',delivery_id:checked.delivery_id,run_id:checked.run_id,gas_cost:actualGasCost(receipt)};
 writeFileSync(proofPath,JSON.stringify(result,null,2)+'\n',{flag:'wx'});
 unlinkSync(proofPath+'.pending.json');unlinkSync(raw);rmdirSync(temp);return result;
}
export async function verifyRun(c:Connection,folder:string,proof:RunProof,address:string,account:string,policy:Policy){
 const checked=checkRunDelivery(folder);
 if(!proof||proof.schema!=='msbd5017.proof.v1'||!c.ethers.isAddress(proof.contract_address??'')||!c.ethers.isAddress(proof.submitter??'')||!/^0x[0-9a-fA-F]{64}$/.test(proof.sha256??''))throw Error('INVALID_PROOF');
 if(proof.target!=='run-delivery-manifest'||proof.delivery_id!==checked.delivery_id||proof.run_id!==checked.run_id)throw Error('PROOF_IDENTITY_MISMATCH');
 if(proof.contract_address.toLowerCase()!==address.toLowerCase())throw Error('CONFIGURATION_MISMATCH');
 if(proof.submitter.toLowerCase()!==account.toLowerCase())throw Error('PUBLISHER_UNTRUSTED');
 if(proof.sha256.toLowerCase()!=='0x'+checked.manifest_sha256)throw Error('VERSION_MISMATCH');
 if(!/^\d+$/.test(proof.record_id))throw Error('INVALID_PROOF');
 await policy(c);
 const registry=await c.ethers.getContractAt('BacktestRegistry',address);
 if(BigInt(proof.record_id)>=await registry.recordCount())throw Error('NOT_REGISTERED');
 await verifyAuditWithPolicy(c,join(folder,'delivery-manifest.json'),proof,policy);
 const record=await registry.records(BigInt(proof.record_id));
 if(record.submitter.toLowerCase()!==account.toLowerCase())throw Error('PUBLISHER_UNTRUSTED');
 const tx=await c.ethers.provider.getTransaction(proof.transaction_hash);
 const block=await c.ethers.provider.getBlock(proof.block_number);
 if(!tx||tx.to?.toLowerCase()!==address.toLowerCase()||tx.from.toLowerCase()!==account.toLowerCase()||block?.hash!==proof.block_hash)throw Error('PROOF_TRANSACTION_MISMATCH');
 const call=registry.interface.parseTransaction({data:tx.data});
 if(call?.name!=='anchorBacktest'||String(call.args[0]).toLowerCase()!==proof.sha256.toLowerCase())throw Error('PROOF_TRANSACTION_MISMATCH');
 const receipt=await c.ethers.provider.getTransactionReceipt(proof.transaction_hash);
 if(!receipt||receipt.status!==1||receipt.blockHash!==proof.block_hash)throw Error('PROOF_RECEIPT_UNAVAILABLE');
 // Report provider receipt values, never trust optional fee fields in the Proof.
 return actualGasCost(receipt);
}
export function classify(error:unknown){
 const text=String(error);
 if(/PUBLISHER_UNTRUSTED/.test(text))return 'publisher_untrusted';
 if(/VERSION_MISMATCH|fingerprint mismatch/.test(text))return 'version_mismatch';
 if(/NOT_REGISTERED/.test(text))return 'not_registered';
 if(/CONFIGURATION_MISMATCH|Wrong |Expected the configured|Old registry/.test(text))return 'configuration_mismatch';
 if(/timeout|timed out|ENOTFOUND|ECONN|ETIMEDOUT|fetch failed|socket|SERVER_ERROR|could not detect network/i.test(text))return 'network_unavailable';
 if(/PROOF|Proof|event|record|Invalid proof/.test(text))return 'verification_failed';
 return 'tool_error';
}
