"""External delivery-manifest receipts. All programs/policy come from reviewer ROOT."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
from review_workflow import ROOT,CASES,read_json,sha,safe_path
from unified_audit import atomic_new,clean_env,fingerprint,inspect_file,approved
from research_delivery import valid_id

PROGRAMS=('scripts/delivery-tools.ts','scripts/verify-delivery.ts')
PLAN='scripts/delivery-registrations.json'

def entry(delivery_id,root=None):
    root=root or ROOT
    valid_id(delivery_id);plan=read_json(root/PLAN)
    if plan.get('schema_version')!='group27.delivery-registrations.v1':raise ValueError('Invalid approval plan')
    return plan['deliveries'].get(delivery_id)

def registration_state(delivery_id):
    e=entry(delivery_id)
    paths=[PLAN,*PROGRAMS,'scripts/chainlab-manifest.json']
    if e:paths += [e['proof_path'],e['proof_path']+'.pending.json']
    return fingerprint([inspect_file(ROOT,p) for p in paths])

def registration_summary(delivery_id):
    e=entry(delivery_id)
    if not e:return 'not_registered'
    proof=safe_path(ROOT,e['proof_path'])
    if proof.is_file():return 'proof_available_unverified'
    if Path(str(proof)+'.pending.json').is_file():return 'pending'
    return 'not_registered'

def prepare_registration(work,delivery_id):
    e=entry(delivery_id)
    for rel in (PLAN,*PROGRAMS,*([e['proof_path'],e['proof_path']+'.pending.json'] if e else [])):
        p=safe_path(ROOT,rel)
        if p.is_file():
            t=work/rel;t.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,t)

def check_registration(snapshot,delivery_id,case):
    e=entry(delivery_id,root=snapshot)
    if not e:return dict(status='not_registered',reason='No independently approved registration for this delivery')
    proof=safe_path(snapshot,e['proof_path'])
    if not proof.is_file() and Path(str(proof)+'.pending.json').exists():return dict(status='blocked',reason='Registration journal exists; transaction outcome requires recovery')
    if not proof.is_file():return dict(status='not_registered',target='delivery-manifest',reason='No delivery-manifest proof; no transaction attempted')
    if sha(snapshot/'delivery-manifest.json')!=e['manifest_sha256'] or sha(snapshot/f'final_project/cases/{case}/audit_package.json')!=e['package_sha256'][case]:
        return dict(status='version_mismatch',target='delivery-manifest')
    if not approved(snapshot,PROGRAMS):return dict(status='blocked',reason='Delivery verification programs are not approved')
    node=shutil.which('node')
    if not node:return dict(status='tool_error',reason='Node.js unavailable')
    env=clean_env();env.update(AUDIT_DELIVERY_ID=delivery_id,AUDIT_DELIVERY_ROOT=str(snapshot))
    try:
        r=subprocess.run([node,str(ROOT/'node_modules/hardhat/dist/src/cli.js'),'run','--no-compile','scripts/verify-delivery.ts','--network','chainlab'],cwd=snapshot,env=env,stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=55)
    except subprocess.TimeoutExpired:return dict(status='network_unavailable',reason='Read-only verification timed out')
    lines=[line.removeprefix('DELIVERY_VERIFICATION ') for line in r.stdout.splitlines() if line.startswith('DELIVERY_VERIFICATION ')]
    if not lines:return dict(status='tool_error',reason='Verifier did not produce a structured result')
    result=json.loads(lines[-1])
    if result.get('status')=='pass' and r.returncode!=0:return dict(status='tool_error',reason='Verifier failed after observation')
    result.update(target='delivery-manifest',manifest_sha256=e['manifest_sha256'],case_coverage=case)
    return result

def attach(delivery_id,source):
    e=entry(delivery_id)
    if not e:raise ValueError('Delivery is not independently approved')
    proof=read_json(source);trust=read_json(ROOT/'scripts/chainlab-manifest.json')
    if proof.get('schema')!='msbd5017.proof.v1' or proof.get('target')!='delivery-manifest' or proof.get('delivery_id')!=delivery_id:raise ValueError('Invalid delivery receipt')
    pairs=[('chain_id',trust['chain_id']),('genesis_hash',trust['genesis_hash']),('contract_address',trust['contract_address']),('submitter',trust['expected_account']),('sha256','0x'+e['manifest_sha256'])]
    if any(str(proof.get(k,'')).lower()!=str(value).lower() for k,value in pairs):raise ValueError('Receipt differs from independent trust policy')
    atomic_new(safe_path(ROOT,e['proof_path']),proof)
    return dict(status='attached_unverified',delivery_id=delivery_id,next_step='Run delivery audit for live event/receipt verification')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--delivery',required=True);p.add_argument('--proof',type=Path,required=True);args=p.parse_args()
    print(json.dumps(attach(args.delivery,args.proof),ensure_ascii=False))
