// Trusted terminal configuration for run-based deliveries. Never supplied by a ZIP or Proof.
import {network} from 'hardhat';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {root} from './run-chain-tools.js';

type Connection=Awaited<ReturnType<typeof network.create>>;
// Public addresses only. Never derive trust from a received Proof or a private key.
export function trustedPublisher(fallback:string,override?:string){
 const value=override??fallback;
 if(!/^0x[0-9a-fA-F]{40}$/.test(value)||/^0x0{40}$/i.test(value))throw Error('INVALID_TRUSTED_PUBLISHER');
 return value.toLowerCase();
}
export function signingPublisher(fallback:string){return trustedPublisher(fallback,process.env.ARGO_PUBLISHER_ADDRESS);}
export function reviewingPublisher(fallback:string){return trustedPublisher(fallback,process.env.RUN_EXPECTED_PUBLISHER);}
export function runChainProfile(name=process.env.ARGO_CHAINLAB_PROFILE??'legacy'){
 if(name!=='legacy'&&name!=='recovery-20261203')throw Error('INVALID_TRUSTED_CHAINLAB_PROFILE');
 const file=name==='legacy'?'chainlab-manifest.json':'chainlab-recovery-20261203.json';
 const data=JSON.parse(readFileSync(join(root,'scripts',file),'utf8'));
 // Recovery target IDs are historical context, not a restriction on new run deliveries.
 const {rpc_url,chain_id,genesis_hash,contract_address,expected_account}=data;
 if(typeof rpc_url!=='string'||!/^https?:\/\//.test(rpc_url)||!/^\d+$/.test(chain_id)||
    !/^0x[0-9a-fA-F]{64}$/.test(genesis_hash)||!/^0x[0-9a-fA-F]{40}$/.test(contract_address)||
    !/^0x[0-9a-fA-F]{40}$/.test(expected_account))throw Error('INVALID_TRUSTED_CHAINLAB_CONFIG');
 return {name,rpc_url:String(rpc_url),chain_id:String(chain_id),genesis_hash:String(genesis_hash),contract_address:String(contract_address),expected_account:String(expected_account)};
}
export function runProofPath(id:string,name=process.env.ARGO_CHAINLAB_PROFILE??'legacy'){
 if(!/^delivery-[0-9a-f]{32}$/.test(id))throw Error('INVALID_DELIVERY_ID');
 const profile=runChainProfile(name);
 return join(root,'proofs/run-deliveries',...(profile.name==='legacy'?[]:[profile.name]),id+'.proof.json');
}
export function runChainPolicy(profile:ReturnType<typeof runChainProfile>){
 return async(c:Connection):Promise<void>=>{
  const config=c.networkConfig;
  if(c.networkName!=='chainlab'||config.type!=='http'||await config.url.getUrl()!==profile.rpc_url)throw Error('Expected the configured chainlab endpoint');
  const p=c.ethers.provider;
  if((await p.getNetwork()).chainId.toString()!==profile.chain_id)throw Error('Wrong chainlab chain ID');
  if((await p.getBlock(0))?.hash?.toLowerCase()!==profile.genesis_hash.toLowerCase())throw Error('Wrong chainlab genesis; stop and review');
  if(await p.getCode(profile.contract_address)==='0x')throw Error('Old registry missing');
 };
}
export async function readOnlyRunConnection(){return network.create({network:'chainlab',override:{accounts:[]}});}
