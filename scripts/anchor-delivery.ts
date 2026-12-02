// Real transaction entry: do not run until the user approves the exact delivery hash.
import {network} from 'hardhat';
import {resolve} from 'node:path';
import {execFileSync} from 'node:child_process';
import {entryFor,root,safeRelative,requireDeliveryFile,anchorDeliveryWithPolicy} from './delivery-tools.js';
import {manifest,requireChainlab} from './chainlab-tools.js';
try{
 const id=process.env.AUDIT_DELIVERY_ID??'';const entry=entryFor(id);
 if(process.env.DELIVERY_ANCHOR_APPROVAL!==entry.manifest_sha256)throw new Error('Explicit approval of the exact manifest SHA-256 is required');
 const folder=safeRelative(root,entry.delivery_root);const file=resolve(folder,'delivery-manifest.json');
 const env=Object.fromEntries(Object.entries(process.env).filter(([k])=>['PATH','SYSTEMROOT','WINDIR','TEMP','TMP','USERPROFILE','LOCALAPPDATA','APPDATA'].includes(k.toUpperCase())));
 const checked=JSON.parse(execFileSync('python',['-X','utf8',resolve(root,'final_project/research_delivery.py'),'verify','--directory',folder],{cwd:root,env,encoding:'utf8',timeout:120000}));
 if(checked.status!=='pass')throw new Error('Delivery integrity prerequisites failed');
 requireDeliveryFile(file,id,entry);
 const c=await network.create('chainlab');try{
  const proof=await anchorDeliveryWithPolicy(c,file,id,entry,safeRelative(root,entry.proof_path),manifest.contract_address,manifest.expected_account,requireChainlab);
  console.log('DELIVERY_ANCHOR_SUCCESS',JSON.stringify(proof));
 }finally{await c.close();}
}catch(error){console.error(error);process.exitCode=1;}
