"""Explicit local acceptance evidence; reads live chain, never signs. Run after browser downloads."""
import json,shutil,zipfile,uuid
from pathlib import Path
from unittest.mock import patch
import pandas as pd
import run_receiver as receiver
import run_delivery as delivery
from review_workflow import ROOT,safe_path,sha

def main():
    did='delivery-e4fefeb784984cd9962924a90386280f'
    downloads=ROOT/'build/step5c2/downloads';work=ROOT/'build/step5c2'/('receiver-'+uuid.uuid4().hex);work.mkdir()
    evidence=ROOT/'docs/evidence/step5c2-20261203';evidence.mkdir(parents=True,exist_ok=True)
    original=work/'A';original.mkdir()
    with zipfile.ZipFile(downloads/(did+'.zip')) as z:
        for entry in z.infolist():
            path=safe_path(original,entry.filename);path.parent.mkdir(parents=True,exist_ok=True)
            with z.open(entry) as source,path.open('xb') as target:shutil.copyfileobj(source,target)
    proof=work/'received.proof.json';shutil.copyfile(downloads/(did+'.proof.json'),proof)
    observed=[];base=receiver.analysis.state
    def guard(run,store):
        assert Path(store).resolve().is_relative_to(work.resolve()), 'Sender store dependency'
        observed.append(str(Path(store).relative_to(work)));return base(run,store)
    results={}
    def audit(name,folder,receipt):
        with patch.object(receiver.analysis,'state',side_effect=guard):value=receiver.audit(folder,None,receipt,work/'audits')
        r=value['record'];results[name]=dict(audit_id=r['audit_id'],file=r['file_check']['status'],commitment=r['file_check'].get('commitment'),metadata=r['metadata_check']['status'],replay=r['replay']['status'],observed_fills=r['replay'].get('observed_fills'),nav_days=r['replay'].get('nav_days'),blockchain=r['blockchain'],overall=r['overall_status'],freshness=value['freshness'],historical_origin_authenticated=r['full_historical_origin_authenticated'],errors=r['errors'])
        (evidence/(name+'-audit.json')).write_text(json.dumps(value,indent=2),encoding='utf-8');return r
    a=audit('A-proof-only',original,proof);assert a['expected_manifest_sha256'] is None;assert a['file_check']['status']==a['replay']['status']==a['blockchain']['status']=='pass';assert a['replay']['observed_fills']==168 and a['replay']['nav_days']==1765
    unregistered=next(p.parent for p in delivery.STORE.glob('delivery-*/delivery-manifest.json') if not (ROOT/'proofs/run-deliveries'/(p.parent.name+'.proof.json')).exists() and delivery.read(p)['run_id']==a['sender_run_id'])
    bfolder=work/'B';shutil.copytree(unregistered,bfolder);b=audit('B-not-registered',bfolder,None);assert b['file_check']['status']==b['replay']['status']=='pass';assert b['blockchain']['status']=='not_registered';assert b['overall_status']!='verified_within_stated_scope'
    tampered=work/'C';shutil.copytree(original,tampered);ledger=tampered/'materials/results/state.db/trades.parquet';trades=pd.read_parquet(ledger);trades.loc[0,'executed_qty']+=1;trades.to_parquet(ledger)
    c=audit('C-file-altered',tampered,proof);assert c['file_check']['status']=='fail';assert c['blockchain']['stage']=='file_integrity' and c['blockchain']['rpc_queried'] is False
    replaced=work/'D';shutil.copytree(tampered,replaced)
    run=delivery.read(replaced/'run-record.json')
    for e in run['files']:
        if e['state']=='present':e['sha256']=sha(replaced/'materials'/e['path'])
    (replaced/'run-record.json').write_text(json.dumps(run),encoding='utf-8')
    analysis=delivery.read(replaced/'analysis-record.json');analysis['input_manifest']['run_json_sha256']=sha(replaced/'run-record.json');(replaced/'analysis-record.json').write_text(json.dumps(analysis),encoding='utf-8')
    manifest=delivery.read(replaced/'delivery-manifest.json')
    for e in manifest['files']:e['sha256']=sha(replaced/e['path'])
    (replaced/'delivery-manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
    assert delivery.verify(replaced)['status']=='pass'
    d=audit('D-files-and-manifest-replaced',replaced,proof);assert d['file_check']['status']=='pass';assert d['blockchain']['status']=='version_mismatch';assert d['blockchain']['stage']=='local_proof_binding' and d['blockchain']['rpc_queried'] is False;assert d['replay']['status']=='fail'
    e=audit('E-wrong-delivery-proof',bfolder,proof);assert e['blockchain']['status']=='verification_failed';assert e['blockchain']['rpc_queried'] is False
    summary=dict(results=results,manual_expected_digest_used=False,all_calculation_stores_within_receiver_directory=True,calculation_store_accesses=observed,work_directory=str(work.relative_to(ROOT)),chain_evidence='A: real Chainlab read-only; B: no proof/no query; C/D/E: local prerequisites fail before RPC',transactions_sent=0)
    (evidence/'isolated-acceptance.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(results,indent=2))

if __name__=='__main__':main()
