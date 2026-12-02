import { network } from "hardhat";
import { existsSync,readFileSync,writeFileSync,mkdirSync,mkdtempSync,unlinkSync,rmdirSync } from "node:fs";
import { dirname,resolve,join } from "node:path";
import { fileURLToPath } from "node:url";
import { anchorAuditWithPolicy,verifyAuditWithPolicy,fileHash,saveJson } from "./audit-tools.js";
import type { AuditProof } from "./audit-tools.js";

export type Connection=Awaited<ReturnType<typeof network.create>>;
export interface DeliveryEntry { delivery_root:string;manifest_sha256:string;package_sha256:Record<string,string>;proof_path:string;zip_sha256?:string; }
export type DeliveryProof=AuditProof & {target:"delivery-manifest";delivery_id:string};
export const root=resolve(dirname(fileURLToPath(import.meta.url)),"..");
export function safeRelative(base:string,rel:string):string {
 if(!rel || rel.includes("\\") || rel.includes(":") || rel.startsWith("/") || rel.split("/").some(p=>p===".."||p==="."||!p))throw new Error("INVALID_DELIVERY_PATH");
 return resolve(base,rel);
}
export function entryFor(id:string):DeliveryEntry {
 if(!/^delivery-[0-9a-f]{32}$/.test(id))throw new Error("INVALID_DELIVERY_ID");
 const plan=JSON.parse(readFileSync(resolve(root,"scripts/delivery-registrations.json"),"utf8"));
 if(plan.schema_version!=="group27.delivery-registrations.v1" || !Object.hasOwn(plan.deliveries,id))throw new Error("DELIVERY_NOT_APPROVED");
 return plan.deliveries[id];
}
export function requireDeliveryFile(file:string,id:string,entry:DeliveryEntry):string {
 const digest=fileHash(file);
 if(digest!=="0x"+entry.manifest_sha256)throw new Error("DELIVERY_VERSION_MISMATCH");
 const m=JSON.parse(readFileSync(file,"utf8"));
 if(m.schema_version!=="group27.delivery.v1"||m.delivery_id!==id||JSON.stringify(m.cases)!==JSON.stringify(['ma60','ema20','williams14']))throw new Error("INVALID_DELIVERY_MANIFEST");
 const seen=new Set<string>();
 for(const e of m.files){safeRelative(root,e.path);if(seen.has(e.path.toLowerCase())||!/^[0-9a-f]{64}$/.test(e.sha256)||e.path==='delivery-manifest.json')throw new Error("INVALID_DELIVERY_MANIFEST");seen.add(e.path.toLowerCase());}
 for(const c of ['ma60','ema20','williams14'])if(!m.files.some((e:{path:string;sha256:string})=>e.path===`final_project/cases/${c}/audit_package.json`&&e.sha256===entry.package_sha256[c]))throw new Error("PACKAGE_NOT_COMMITTED");
 if(!seen.has('run-manifest.json'))throw new Error("RUN_NOT_COMMITTED");
 return digest;
}
export async function anchorDeliveryWithPolicy(c:Connection,file:string,id:string,entry:DeliveryEntry,proofPath:string,address:string,account:string,policy:Parameters<typeof anchorAuditWithPolicy>[4]):Promise<DeliveryProof>{
 await policy(c);const expected=requireDeliveryFile(file,id,entry);
 if(existsSync(proofPath)||existsSync(proofPath+'.pending.json'))throw new Error("DELIVERY_PROOF_OR_PENDING_EXISTS");
 const [signer]=await c.ethers.getSigners();if(!signer||(await signer.getAddress()).toLowerCase()!==account.toLowerCase())throw new Error("PUBLISHER_UNTRUSTED");
 const registry=await c.ethers.getContractAt('BacktestRegistry',address);
 const count=await registry.recordCount();if(count>1000n)throw new Error('REVIEW_REQUIRED_TOO_MANY_RECORDS');
 for(let i=0n;i<count;i++)if((await registry.getHash(i)).toLowerCase()===expected.toLowerCase())throw new Error('DELIVERY_ALREADY_REGISTERED_RECOVER_PROOF');
 mkdirSync(dirname(proofPath),{recursive:true});
 writeFileSync(proofPath+'.pending.json',JSON.stringify({delivery_id:id,sha256:expected,status:'prepared'}),{flag:'wx'});
 const temp=mkdtempSync(join(dirname(proofPath),'.delivery-'));const tempProof=join(temp,'proof.json');
 const proof=await anchorAuditWithPolicy(c,file,tempProof,address,policy,tx=>saveJson(proofPath+'.pending.json',{delivery_id:id,sha256:expected,transaction_hash:tx,recovery_proof:tempProof}),expected);
 if(fileHash(file)!==expected)throw new Error('DELIVERY_CHANGED_DURING_REGISTRATION');
 const result:DeliveryProof={...proof,file:'delivery-manifest.json',target:'delivery-manifest',delivery_id:id};
 writeFileSync(proofPath,JSON.stringify(result,null,2)+'\n',{flag:'wx'});
 unlinkSync(proofPath+'.pending.json');unlinkSync(tempProof);rmdirSync(temp);
 return result;
}
export async function verifyDeliveryWithPolicy(c:Connection,file:string,id:string,entry:DeliveryEntry,proof:DeliveryProof,account:string,policy:Parameters<typeof verifyAuditWithPolicy>[3]):Promise<void>{
 requireDeliveryFile(file,id,entry);
 if(proof.target!=='delivery-manifest'||proof.delivery_id!==id)throw new Error('INVALID_DELIVERY_PROOF');
 if(proof.submitter.toLowerCase()!==account.toLowerCase())throw new Error('PUBLISHER_UNTRUSTED');
 await verifyAuditWithPolicy(c,file,proof,policy);
}
