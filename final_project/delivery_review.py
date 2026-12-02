"""Receiver-side adapter. Trust tools from ROOT, never from delivered files."""
from pathlib import Path
import shutil
import uuid
from review_workflow import ROOT, CASES, read_json, safe_path
from unified_audit import atomic_new, run_audit, view_record, validate_id, fingerprint, sha
from research_delivery import RECEIVED, valid_id, check_delivery

INDEX=ROOT/'build/delivery-audit-index'
AUDIT_STORE=ROOT/'build/delivery-audit-records'

def accepted_root(delivery_id):return safe_path(RECEIVED,valid_id(delivery_id))

def prepare_review(delivery,work):
    from unified_audit import PROGRAMS, CONTEXT
    work.mkdir(parents=True,exist_ok=False)
    data=['final_project/build_cases.py','final_project/input/btc_eth_daily.parquet','final_project/input/ledgers/engine_config.yaml','final_project/input/ledgers/strategy_search.go','run-manifest.json','delivery-manifest.json']
    for c in CASES:
        data += [f'final_project/input/ledgers/{c}.yaml',f'final_project/input/ledgers/{c}.parquet',f'final_project/cases/{c}/audit_package.json',f'proofs/chainlab/{c}.proof.json']
    for rel in data:
        p=safe_path(delivery,rel)
        if p.is_file():
            t=work/rel;t.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,t)
    from delivery_registration import prepare_registration
    prepare_registration(work,read_json(delivery/'delivery-manifest.json')['delivery_id'])
    # Only independent reviewer-installed programs/configuration are used.
    for rel in set(PROGRAMS+CONTEXT):
        p=safe_path(ROOT,rel)
        if p.is_file():
            t=work/rel;t.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,t)
    for p in (ROOT/'artifacts').rglob('*.json'):
        t=work/p.relative_to(ROOT);t.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,t)
    for name in ('hardhat','ethers','@nomicfoundation/hardhat-ethers','@nomicfoundation/hardhat-toolbox-mocha-ethers'):
        p=ROOT/f'node_modules/{name}/package.json'
        if p.exists():t=work/p.relative_to(ROOT);t.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,t)

def audit_delivery(delivery_id,case):
    delivery=accepted_root(delivery_id)
    initial=check_delivery(delivery)
    work=ROOT/'build/delivery-review-roots'/('review-'+uuid.uuid4().hex)
    from delivery_registration import check_registration,registration_state
    state=registration_state(delivery_id)
    prepare_review(delivery,work)
    atomic_new(work/'review-delivery-binding.json',dict(delivery_id=delivery_id,manifest_sha256=initial['manifest_sha256'],material_fingerprint=initial['fingerprint']))
    def guard():
        checked=check_delivery(delivery)
        if registration_state(delivery_id)!=state:
            checked.update(status='fail',registration_status='inputs_changed')
        return checked
    result=run_audit(case,root=work,store=AUDIT_STORE,source_guard=guard,chain_runner=lambda snapshot,c:check_registration(snapshot,delivery_id,c))
    record=result['record'];binding=dict(delivery_id=delivery_id,dedicated_store=True,registration_fingerprint=state,review_root=work.relative_to(ROOT).as_posix(),material_fingerprint=initial['fingerprint'],manifest_sha256=initial['manifest_sha256'])
    atomic_new(INDEX/(record['audit_id']+'.json'),binding)
    return delivery_record(record['audit_id'])

def delivery_record(audit_id):
    validate_id(audit_id);binding=read_json(safe_path(INDEX,audit_id+'.json'))
    result=view_record(audit_id,root=safe_path(ROOT,binding['review_root']),store=AUDIT_STORE if binding.get('dedicated_store') else None)
    try:
        from delivery_registration import registration_state
        if not binding.get('registration_fingerprint'):
            result['freshness']='unknown'
        if binding.get('registration_fingerprint') and registration_state(binding['delivery_id'])!=binding['registration_fingerprint']:
            result['freshness']='stale'
        current=check_delivery(accepted_root(binding['delivery_id']))
        same=current['status']=='pass' and current['fingerprint']==binding['material_fingerprint'] and current['manifest_sha256']==binding['manifest_sha256']
        if not same:result['freshness']='stale'
    except (OSError,ValueError,KeyError):
        result['freshness']='unknown'
    return dict(result,delivery_id=binding['delivery_id'],review_scope='receiver_tools; supplied code not executed')

def delivery_overview(delivery_id):
    from delivery_registration import registration_summary
    delivery=accepted_root(delivery_id);integrity=check_delivery(delivery);run=read_json(delivery/'run-manifest.json')
    records=[]
    for p in INDEX.glob('audit-*.json'):
        binding=read_json(p)
        if binding['delivery_id']==delivery_id:
            r=delivery_record(p.stem);records.append(dict(audit_id=p.stem,case_id=r['record']['case_id'],overall_status=r['record']['overall_status'],freshness=r['freshness']))
    return dict(delivery_id=delivery_id,integrity=integrity,build={k:v for k,v in run['build'].items() if k!='source_files'},runs=run['cases'],diagnostics=read_json(delivery/'reports/diagnostics.json'),audits=records,provenance_status='researcher_capture; reviewer verifies bytes and calculations, not rebuild',registration=registration_summary(delivery_id))

def list_deliveries():
    return dict(deliveries=[p.name for p in sorted(RECEIVED.glob('delivery-*')) if p.is_dir() and valid_id(p.name)])
