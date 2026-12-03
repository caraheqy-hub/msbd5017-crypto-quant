import assert from 'node:assert/strict';
import {join} from 'node:path';
import {root} from '../scripts/run-chain-tools.js';
import {runChainProfile,runProofPath,runChainPolicy} from '../scripts/run-chain-profile.js';

describe('Trusted run-based Chainlab profiles (no public transactions)',function(){
 it('keeps historical config separate and allows a new delivery ID on the new network',function(){
  const old=runChainProfile('legacy'),fresh=runChainProfile('recovery-20261203');
  assert.notEqual(old.genesis_hash,fresh.genesis_hash);assert.notEqual(old.contract_address,fresh.contract_address);
  const id='delivery-'+'c'.repeat(32);
  assert.equal(runProofPath(id,'legacy'),join(root,'proofs/run-deliveries',id+'.proof.json'));
  assert.equal(runProofPath(id,'recovery-20261203'),join(root,'proofs/run-deliveries/recovery-20261203',id+'.proof.json'));
  assert.throws(()=>runChainProfile('../../untrusted'),/INVALID_TRUSTED/);
  assert.throws(()=>runProofPath('../secret','recovery-20261203'),/INVALID_DELIVERY/);
 });
 it('checks endpoint, chain ID, genesis and registry using only provider reads',async function(){
  const p=runChainProfile('recovery-20261203');
  const c:any={networkName:'chainlab',networkConfig:{type:'http',url:{getUrl:async()=>p.rpc_url}},ethers:{provider:{getNetwork:async()=>({chainId:BigInt(p.chain_id)}),getBlock:async()=>({hash:p.genesis_hash}),getCode:async(address:string)=>{assert.equal(address,p.contract_address);return '0x1234';}}}};
  const policy=runChainPolicy(p);await policy(c);
  c.ethers.provider.getBlock=async()=>({hash:'0x'+'0'.repeat(64)});
  await assert.rejects(policy(c),/Wrong chainlab genesis/);
  c.ethers.provider.getBlock=async()=>({hash:p.genesis_hash});c.ethers.provider.getNetwork=async()=>({chainId:1n});
  await assert.rejects(policy(c),/Wrong chainlab chain ID/);
  c.ethers.provider.getNetwork=async()=>({chainId:BigInt(p.chain_id)});c.networkConfig.url.getUrl=async()=>'https://untrusted.invalid';
  await assert.rejects(policy(c),/Expected the configured/);
 });
});
