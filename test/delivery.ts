import assert from 'node:assert/strict';
import {network} from 'hardhat';
import {mkdtempSync,readFileSync,writeFileSync,existsSync} from 'node:fs';
import {join} from 'node:path';
import {tmpdir} from 'node:os';
import {anchorDeliveryWithPolicy,verifyDeliveryWithPolicy,entryFor,requireDeliveryFile,safeRelative,root} from '../scripts/delivery-tools.js';
import {requireLocal,fileHash,anchorAuditWithPolicy} from '../scripts/audit-tools.js';

const id='delivery-d24b67fe36434118a2043a4196665fa3';
describe('Delivery manifest registration (in-memory EVM only)',function(){
 it('anchors ONE manifest and verifies coverage, publisher, receipts and immutable versions',async function(){
  const c=await network.create('hardhatMainnet');try{
   const registry=await c.ethers.deployContract('BacktestRegistry');await registry.waitForDeployment();
   const [signer]=await c.ethers.getSigners();const account=await signer!.getAddress();
   const entry=entryFor(id);const dir=mkdtempSync(join(tmpdir(),'delivery-registry-'));
   const file=join(dir,'delivery-manifest.json');
   // Recreate exact frozen LF fixture bytes from committed evidence; verification itself never normalizes.
   writeFileSync(file,readFileSync(join(root,'docs/evidence/step2-20261202/delivery-manifest.json'),'utf8').replace(/\r\n/g,'\n'));
   const bytes=readFileSync(file);const proofFile=join(dir,'manifest.proof.json');
   const proof=await anchorDeliveryWithPolicy(c,file,id,entry,proofFile,await registry.getAddress(),account,requireLocal);
   assert.equal(await registry.recordCount(),1n);assert.equal(proof.sha256,fileHash(file));
   await verifyDeliveryWithPolicy(c,file,id,entry,proof,account,requireLocal);
   for(const name of ['ma60','ema20','williams14'])assert.ok(entry.package_sha256[name]);
   await assert.rejects(anchorDeliveryWithPolicy(c,file,id,entry,proofFile,await registry.getAddress(),account,requireLocal),/EXISTS/);
   await assert.rejects(anchorDeliveryWithPolicy(c,file,id,entry,join(dir,'another.json'),await registry.getAddress(),account,requireLocal),/ALREADY_REGISTERED/);
   assert.equal(await registry.recordCount(),1n);
   const changed=join(dir,'changed.json');writeFileSync(changed,Buffer.concat([bytes,Buffer.from(' ')]));
   assert.throws(()=>requireDeliveryFile(changed,id,entry),/VERSION_MISMATCH/);
   await assert.rejects(anchorAuditWithPolicy(c,changed,join(dir,'unapproved.json'),await registry.getAddress(),requireLocal,undefined,fileHash(file)),/fingerprint changed before submission/);
   assert.equal(await registry.recordCount(),1n);
   await assert.rejects(verifyDeliveryWithPolicy(c,file,id,entry,{...proof,submitter:'0x'+'11'.repeat(20)},account,requireLocal),/PUBLISHER_UNTRUSTED/);
   await assert.rejects(verifyDeliveryWithPolicy(c,file,id,entry,{...proof,transaction_hash:'0x'+'00'.repeat(32)},account,requireLocal),/Proof transaction/);
   await assert.rejects(verifyDeliveryWithPolicy(c,file,id,entry,{...proof,chain_id:'1'},account,requireLocal),/Wrong blockchain/);
   assert.deepEqual(readFileSync(file),bytes);assert.ok(existsSync(proofFile));
   assert.ok(!existsSync(proofFile+'.pending.json'));
  }finally{await c.close();}
 });
 it('rejects unapproved IDs and path traversal before any network use',function(){
  assert.throws(()=>entryFor('../x'),/INVALID/);assert.throws(()=>entryFor('delivery-'+'0'.repeat(32)),/NOT_APPROVED/);
  for(const p of ['../x','/tmp/x','C:/x','a\\b','a//b'])assert.throws(()=>safeRelative(root,p),/INVALID/);
 });
});
