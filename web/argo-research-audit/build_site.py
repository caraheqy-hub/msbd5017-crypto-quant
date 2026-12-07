"""Export existing frozen results. No backtest/replay/diagnostic regeneration."""
import argparse
import os
import csv
import hashlib
import json
from pathlib import Path
import shutil
import zipfile
from datetime import datetime,timezone

HERE=Path(__file__).resolve().parent
ROOT=Path(os.environ.get('ARGO_SITE_MATERIALS_ROOT',HERE.parents[1])).resolve()
DID='delivery-d24b67fe36434118a2043a4196665fa3'
AID='audit-5ff0d8cc7b844b7791412f0c046436c7'
D=ROOT/'build/research-runs'/DID/'delivery'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n',encoding='utf-8')

def build(mode):
    policy=read(HERE/'publication-policy.json')
    if policy['aggregate_research']!='approved_by_user_2026-12-02':raise ValueError('Aggregate publication approval required')
    run=read(D/'run-manifest.json');manifest=read(D/'delivery-manifest.json');diag=read(D/'reports/diagnostics.json')
    proof_path=ROOT/f'proofs/deliveries/{DID}.manifest.proof.json';proof=read(proof_path)
    audit_path=ROOT/f'build/delivery-audit-records/{AID}/record.json';audit=read(audit_path)
    trust=read(ROOT/'scripts/chainlab-manifest.json');plan=read(ROOT/'scripts/delivery-registrations.json')['deliveries'][DID]
    assert sha(D/'delivery-manifest.json')==plan['manifest_sha256']==proof['sha256'].removeprefix('0x')
    entry_map={e['path']:e['sha256'] for e in manifest['files']}
    # Verify all frozen inputs, including diagnostics and regime summaries, before export.
    assert len(entry_map)==len(manifest['files'])
    assert all(sha(D/path)==digest for path,digest in entry_map.items()),'Frozen delivery differs from registered manifest'
    assert audit['overall_status']=='passed' and proof['record_id']=='12'
    cases=[]
    for c,label in [('ma60','MA60'),('ema20','EMA20'),('williams14','Williams14')]:
        package_path=D/f'final_project/cases/{c}/audit_package.json';package=read(package_path)
        daily_path=D/f'final_project/cases/{c}/regime_daily.csv';regime=read(D/f'final_project/cases/{c}/regime_summary.json')
        diagnostic=next(x for x in diag['cases'] if x['case']==c)
        assert sha(package_path)==entry_map[f'final_project/cases/{c}/audit_package.json']==plan['package_sha256'][c]==diagnostic['audit_sha256']
        assert sha(daily_path)==diagnostic['daily_sha256']
        rows=list(csv.DictReader(daily_path.open(encoding='utf-8')));peak=0;series=[]
        for row in rows:
            nav=float(row['strategy_nav']);peak=max(peak,nav)
            series.append(dict(day=row['day'],nav=nav,benchmark=float(row['benchmark_nav']),drawdown=nav/peak-1,exposure=float(row['strategy_close_exposure'])))
        public_diagnostic={k:v for k,v in diagnostic.items() if k!='top_trades'}
        cases.append(dict(id=c,label=label,experiment=package['experiment'],diagnostic=public_diagnostic,series=series,regimes=regime['regimes'],regime_method='BTC prior 30-day close return, lagged one day: >10% rising, <-10% falling, otherwise sideways. Descriptive, not out-of-sample.',trades=package['trades'] if mode=='preview' else None,package_sha256=sha(package_path),source_daily_sha256=sha(daily_path)))
    replay=audit['replay_check']['all_cases']
    assert sum(c['trades'] for c in replay)==730 and sum(len(c['series']) for c in cases)==5295
    historical=dict(audit_id=AID,case_id=audit['case_id'],started_at=audit['started_at'],completed_at=audit['completed_at'],overall_status=audit['overall_status'],freshness_at_original_observation='current',current_freshness='not_checked_by_static_site',input_fingerprint=audit['input_fingerprint'],checks={k:audit[k]['status'] for k in ['source_check','replay_check','blockchain_check']},replay_cases=replay,source_record_sha256=sha(audit_path),scope='Historical saved local audit; this website does not execute Python replay')
    dataset=dict(schema='group27.public-site.v1',build_mode=mode,exported_at=datetime.now(timezone.utc).isoformat(),publication_policy=policy,delivery_id=DID,cases=cases,historical_audit=historical,proof=proof,trust={k:trust[k] for k in ['rpc_url','chain_id','genesis_hash','contract_address','expected_account']},manifest_sha256=plan['manifest_sha256'],manifest_files=manifest['files'],run_summary=dict(status=run['status'],started_at=run['started_at'],completed_at=run['completed_at'],build={k:v for k,v in run['build'].items() if k!='source_files'},cases=run['cases'],input_snapshot=run['input_snapshot']),limitations=['Historical simulations, not fund live performance.','No return, strategy or real-world identity certification.','Trade publication pending; only the local preview includes trade details.'])
    latest_id='delivery-e4fefeb784984cd9962924a90386280f'
    latest_root=ROOT/'build/run-deliveries'/latest_id
    latest_manifest=read(latest_root/'delivery-manifest.json')
    latest_proof_path=ROOT/f'proofs/run-deliveries/recovery-20261203/{latest_id}.proof.json'
    latest_proof=read(latest_proof_path)
    assert latest_proof['record_id']=='0' and latest_proof['target']=='run-delivery-manifest'
    recovery_trust=read(ROOT/'scripts/chainlab-recovery-20261203.json')
    for pk,tk in [('chain_id','chain_id'),('genesis_hash','genesis_hash'),('contract_address','contract_address'),('submitter','expected_account')]:
        assert str(latest_proof[pk]).lower()==str(recovery_trust[tk]).lower()
    dataset['historical_trust']=dataset['trust']
    dataset['trust']={k:recovery_trust[k] for k in ['rpc_url','chain_id','genesis_hash','contract_address','expected_account']}
    assert latest_manifest['delivery_id']==latest_proof['delivery_id']==latest_id
    assert latest_manifest['run_id']==latest_proof['run_id']
    assert sha(latest_root/'delivery-manifest.json')==latest_proof['sha256'].removeprefix('0x')
    assert len({e['path'] for e in latest_manifest['files']})==len(latest_manifest['files'])
    assert all(sha(latest_root/e['path'])==e['sha256'] for e in latest_manifest['files'])
    sample_path=latest_root/'reports/replay.json'; sample_value=read(sample_path)
    assert set(sample_value)<=set('errors generated_fills max_daily_nav_error max_trade_errors nav_days observed_fills rejects scope status tolerance'.split())
    assert sample_value['errors']==[] and sample_value['observed_fills']==168 and sample_value['nav_days']==1765
    latest_run=read(latest_root/'run-record.json')
    dataset['latest_delivery']=dict(delivery_id=latest_id,run_id=latest_manifest['run_id'],native_run_id=latest_run['native_run_id'],analysis_id=latest_manifest['analysis_id'],manifest_sha256=sha(latest_root/'delivery-manifest.json'),manifest_files=latest_manifest['files'],proof=latest_proof,provenance=latest_run['provenance'],sample_path='reports/replay.json',historical_replay=sample_value)
    receiver_path=ROOT/'build/run-receiver-audits/audit-d5dfb988a8464574acde0c4bf582a82e/record.json'
    receiver=read(receiver_path)
    assert receiver['delivery_id']==latest_id and receiver['overall_status']=='verified_within_stated_scope'
    assert receiver['blockchain']['status']=='pass' and receiver['replay']['status']=='pass'
    assert receiver['input_manifest']['network_profile']=='recovery-20261203'
    assert receiver['input_manifest']['proof']['sha256']==sha(latest_proof_path)
    assert receiver['file_check']['manifest_sha256']==sha(latest_root/'delivery-manifest.json')
    assert receiver['replay']['observed_fills']==168 and receiver['replay']['nav_days']==1765
    dataset['latest_historical_audit']={k:receiver[k] for k in ['audit_id','delivery_id','completed_at','overall_status']}
    dataset['latest_historical_audit'].update(replay={k:receiver['replay'][k] for k in sample_value if k in receiver['replay']},provenance=latest_run['provenance'],source_sha256=sha(receiver_path),scope='Saved receiver audit, not a current browser replay or live chain observation')
    dataset['comparison_evidence']={}
    for tool in ['freqtrade','vectorbt']:
        base=HERE.parents[1]/'competitors'/tool
        dataset['comparison_evidence'][tool]={name:sha(base/name) for name in ['README.md','evidence/summary.json']}
    out=HERE/'dist'/mode;out.mkdir(parents=True,exist_ok=True)
    for name in ['record13-manifest.json','record13.proof.json','record13-manifest.ALTERED.json']:
        old_export=out/'downloads'/name
        if old_export.is_file():old_export.unlink()  # Remove obsolete generated aliases only; original Proofs stay at ROOT.
    for source,target in [(latest_root/'delivery-manifest.json','ma60-manifest.json'),(latest_proof_path,'ma60.proof.json'),(sample_path,'replay-summary.json')]:
        dest=out/'downloads'/target;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,dest)
    altered=dict(sample_value);altered['observed_fills']=169
    write(out/'downloads/replay-summary.ALTERED.json',altered)
    changed=read(latest_root/'delivery-manifest.json')
    for entry in changed['files']:
        if entry['path']=='reports/replay.json':entry['sha256']=sha(out/'downloads/replay-summary.ALTERED.json')
    write(out/'downloads/ma60-manifest.ALTERED.json',changed)
    assets=HERE/'assets';(out/'assets').mkdir(exist_ok=True)
    for name in ['researcher-en.png','reviewer-en.png']:shutil.copyfile(assets/name,out/'assets'/name)
    icon_files=['chart-candlestick.svg', 'chart-no-axes-combined.svg', 'folder-archive.svg', 'blocks.svg', 'shield-check.svg', 'file-text.svg', 'hash.svg', 'arrow-right.svg', 'LICENSE.txt']
    (out/'assets/icons').mkdir(exist_ok=True)
    for name in icon_files:shutil.copyfile(assets/'icons'/name,out/'assets/icons'/name)

    for name in ['app.js','styles.css','verify.js','presentation.js','reviewer-demo.js','research-review.js']:shutil.copyfile(HERE/name,out/name)
    for page in ['index','research','delivery','verification','comparison','help','reviewer-demo','research-review']:
        html=(HERE/'index.html').read_text(encoding='utf-8').replace('__PAGE__',page)
        if page in ['research-review','verification','reviewer-demo']:
            html=html.replace('data-page="'+page+'"','data-page="research-review"')
            html=html.replace('src="app.js"','src="research-review.js"')
        (out/(page+'.html')).write_text(html,encoding='utf-8')
    if policy.get('reviewer_demo')!='approved_by_user_2026-12-05_aggregate_historical_replay_only':raise ValueError('Reviewer aggregate replay publication approval required')
    from build_reviewer_demo import export
    export(ROOT,out/'data/williams14-reviewer-demo.json')
    public_data=dict(dataset)
    if mode=='public':
        for name in ['proof','manifest_sha256','manifest_files','run_summary','delivery_id','historical_trust']:public_data.pop(name,None)
        public_data['historical_audit']={'replay_cases':replay}  # Research comparison counts only, not an active legacy registration.
    write(out/'data/site.json',public_data)
    if mode=='preview':
        write(out/'downloads/public-audit-summary.json',historical)
        write(out/'downloads/public-run-summary.json',dataset['run_summary'])
        for source,target in [(D/'delivery-manifest.json','delivery-manifest.json'),(proof_path,'delivery.proof.json'),(D/'reports/historical-comparison.json','historical-comparison.json')]:
            p=out/'downloads'/target;p.parent.mkdir(exist_ok=True);shutil.copyfile(source,p)
        # Marked copies only; official materials remain untouched.
        (out/'downloads/delivery-manifest.TAMPERED.json').write_bytes((D/'delivery-manifest.json').read_bytes()+b' ')
        sample=read(D/'reports/historical-comparison.json');sample['total_trades']=731
        write(out/'downloads/historical-comparison.TAMPERED.json',sample)
    else:
        for name in ['public-audit-summary.json','public-run-summary.json','delivery-manifest.json','delivery.proof.json','historical-comparison.json','delivery-manifest.TAMPERED.json','historical-comparison.TAMPERED.json']:
            old=out/'downloads'/name
            if old.is_file():old.unlink()  # Generated public exports only; frozen sources are untouched.
    vendor=out/'vendor';vendor.mkdir(exist_ok=True)
    shutil.copyfile(ROOT/'node_modules/ethers/dist/ethers.min.js',vendor/'ethers.min.js');shutil.copyfile(ROOT/'node_modules/ethers/LICENSE.md',vendor/'ethers-LICENSE.md')
    write(out/'data/registry-abi.json',read(ROOT/'artifacts/contracts/BacktestRegistry.sol/BacktestRegistry.json')['abi'])
    if mode=='public':
        assert all(c['trades'] is None and 'top_trades' not in c['diagnostic'] for c in dataset['cases'])
        allowed={'help.html','index.html','research.html','delivery.html','verification.html','comparison.html','app.js','styles.css','verify.js','data/site.json','data/registry-abi.json','vendor/ethers.min.js','vendor/ethers-LICENSE.md'}
        allowed.update({'research-review.html','research-review.js','reviewer-demo.html','reviewer-demo.js','presentation.js','data/williams14-reviewer-demo.json'})
        allowed.update('downloads/'+n for n in ['ma60-manifest.json','ma60.proof.json','replay-summary.json','replay-summary.ALTERED.json','ma60-manifest.ALTERED.json'])
        allowed.update('assets/'+name for name in ['researcher-en.png','reviewer-en.png'])
        allowed.update('assets/icons/'+name for name in icon_files)
        assert {p.relative_to(out).as_posix() for p in out.rglob('*') if p.is_file()}==allowed,'Unexpected public asset; publication blocked'
        assert not any(p.suffix.lower() in ['.zip','.parquet','.go','.py','.exe','.wasm','.env'] for p in out.rglob('*') if p.is_file())
    if mode=='public':
        archive=HERE.parents[1]/'build/site-recovery-20261203/argo-research-audit-public.zip';archive.parent.mkdir(parents=True,exist_ok=True)
        with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for p in sorted(out.rglob('*')):
                if p.is_file():z.write(p,p.relative_to(out).as_posix())
    print(json.dumps(dict(mode=mode,output=str(out),cases=len(cases),nav_points=sum(len(c['series']) for c in cases),trade_details='local_only' if mode=='preview' else 'withheld',manifest_sha256=dataset['manifest_sha256'])))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=['preview','public','all'],default='all');args=p.parse_args()
    for mode in ['preview','public'] if args.mode=='all' else [args.mode]:build(mode)
