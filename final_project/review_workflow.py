"""Read-only integration preparation; writes new reports under build/review.

python final_project/review_workflow.py prepare
python final_project/review_workflow.py prepare --skip-replay
No wallet, network, transaction or supplied-package code is executed.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT/'config/review-sources.json'
CASES = ('ma60','ema20','williams14')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def safe_path(root, relative):
    p=Path(relative)
    if p.is_absolute() or not relative or '..' in p.parts or '\\' in relative or ':' in relative:
        raise ValueError('Invalid relative file path')
    result=(root/p).resolve()
    if not result.is_relative_to(root.resolve()):
        raise ValueError('Path escapes repository')
    return result


def verify_sources(root, manifest):
    result=[]
    seen=set()
    for entry in manifest['files']:
        rel=entry['path']
        if rel in seen:raise ValueError('Duplicate manifest path')
        seen.add(rel)
        expected=entry['sha256']
        variants=entry.get('approved_raw_sha256',[])
        if not isinstance(variants,list):raise ValueError('Invalid raw-byte approval list')
        approved=[expected]+variants
        if len(approved)!=len(set(approved)) or any(not isinstance(h,str) or len(h)!=64 or any(c not in '0123456789abcdef' for c in h) for h in approved):
            raise ValueError('Invalid SHA-256')
        path=safe_path(root,rel)
        status='missing' if not path.is_file() else ('match' if sha(path) in approved else 'changed')
        result.append(dict(path=rel,status=status,expected_sha256=expected,approved_raw_sha256=approved,
                           actual_sha256=sha(path) if path.is_file() else None))
    if not result:raise ValueError('Empty source manifest')
    return dict(status='pass' if all(x['status']=='match' for x in result) else 'fail',files=result)


def check_package(root, case):
    folder=root/'final_project/cases'/case
    p=folder/'audit_package.json'
    proof_path=root/f'proofs/chainlab/{case}.proof.json'
    if not p.is_file():return dict(status='missing',online_check='not_run')
    summary=read_json(folder/'case_summary.json')
    actual=sha(p)
    proof=read_json(proof_path) if proof_path.is_file() else None
    summary_ok=summary['package_sha256']==actual
    proof_ok=proof is not None and proof['sha256'].removeprefix('0x').lower()==actual
    bindings=[]
    package=read_json(p)
    provenance=package.get('provenance',{})
    declared=[('data',root/'final_project/input/btc_eth_daily.parquet',package.get('data',{}).get('sha256')),
              ('ledger',root/f'final_project/input/ledgers/{case}.parquet',provenance.get('ledger_sha256')),
              ('indicator_config',root/f'final_project/input/ledgers/{case}.yaml',provenance.get('indicator_config_sha256')),
              ('engine_config',root/'final_project/input/ledgers/engine_config.yaml',provenance.get('engine_config_sha256')),
              ('strategy_source',root/'final_project/input/ledgers/strategy_search.go',provenance.get('strategy_source_sha256'))]
    for name,path,expected in declared:
        status='not_declared' if expected is None else ('missing' if not path.is_file() else ('match' if sha(path)==expected else 'changed'))
        bindings.append(dict(name=name,status=status))
    bindings_ok=all(x['status']=='match' for x in bindings)
    trust_path=root/'scripts/chainlab-manifest.json'
    trust_status='not_configured'
    if proof is not None and trust_path.is_file():
        trust=read_json(trust_path)
        pairs=[(proof.get('chain_id'),trust.get('chain_id')),
               (proof.get('genesis_hash'),trust.get('genesis_hash')),
               (proof.get('contract_address'),trust.get('contract_address')),
               (proof.get('submitter'),trust.get('expected_account')),
               (actual,trust.get('packages',{}).get(case))]
        trust_status='match' if all(a is not None and b is not None and str(a).lower()==str(b).lower() for a,b in pairs) else 'mismatch'
    return dict(status='pass' if summary_ok and (proof is None or proof_ok) else 'fail',
                package_sha256=actual,summary_matches=summary_ok,
                source_bindings=bindings,source_bindings_status='pass' if bindings_ok else 'incomplete_or_changed',
                trusted_chain_configuration=trust_status,
                saved_proof_status='match' if proof_ok else ('not_registered' if proof is None else 'mismatch'),
                online_check='not_run',publisher_identity='not_independently_verified',
                proof=proof)


def metadata(root):
    def git(*args):
        r=subprocess.run(['git',*args],cwd=root,capture_output=True,text=True)
        return r.stdout.strip() if r.returncode==0 else None
    return dict(python=platform.python_version(),platform=platform.platform(),
                toolkit_commit=git('rev-parse','HEAD'),
                toolkit_worktree_dirty=bool(git('status','--porcelain')),
                argo_baseline=read_json(root/'vendor/argo-fixes/manifest.json')['baseline_commit'],
                argo_build_verification='not_run',
                provenance_note='Saved ledger import; no new Go engine run; native Argo run ID not established.')


def write_new_json(path, payload):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf-8',newline='\n') as f:
        f.write(json.dumps(payload,ensure_ascii=False,indent=2,allow_nan=False)+'\n')


def prepare(output, skip_replay=False):
    manifest=read_json(MANIFEST)
    source_check=verify_sources(ROOT,manifest)
    run_id='review-'+uuid.uuid4().hex
    run_dir=output/run_id
    run_dir.mkdir(parents=True,exist_ok=False)
    replay=dict(status='not_run' if skip_replay else 'blocked',reason=None)
    diagnostics=dict(status='blocked')
    package_checks={c:check_package(ROOT,c) for c in CASES}
    # Refuse to execute toolkit scripts if their approved bytes or inputs changed.
    inputs_ok=source_check['status']=='pass' and all(x['status']=='pass' and x.get('source_bindings_status')=='pass'
        and x.get('trusted_chain_configuration')!='mismatch' for x in package_checks.values())
    if inputs_ok:
        scripts=[] if skip_replay else ['final_project/independent_replay.py']
        scripts+=['final_project/return_diagnostics.py']
        for script in scripts:
            r=subprocess.run([sys.executable,'-X','utf8',str(ROOT/script)],cwd=ROOT,
                             capture_output=True,text=True,encoding='utf-8',errors='replace')
            (run_dir/(Path(script).stem+'.log')).write_text(r.stdout+r.stderr,encoding='utf-8',newline='\n')
            if script.endswith('independent_replay.py'):
                replay=dict(status='pass' if r.returncode==0 else 'fail',
                            reason=None if r.returncode==0 else 'See independent_replay.log')
            else:diagnostics=dict(status='pass' if r.returncode==0 else 'fail')
            if r.returncode:break
    else:
        replay['reason']='Source or package check failed; no scripts executed.'
    cases=[]
    diag=read_json(ROOT/'final_project/diagnostics/return_diagnostics.json') if diagnostics['status']=='pass' else None
    for case in CASES:
        summary=read_json(ROOT/f'final_project/cases/{case}/case_summary.json')
        cases.append(dict(case=case,native_argo_run_id=None,summary=summary,
                          package_check=package_checks[case],
                          replay_status=replay['status'],
                          market_analysis=read_json(ROOT/f'final_project/cases/{case}/regime_summary.json') if inputs_ok else None,
                          return_diagnostics=next(x for x in diag['cases'] if x['case']==case) if diag else None))
    success=inputs_ok and diagnostics['status']=='pass' and replay['status'] in ('pass','not_run')
    report=dict(schema='group27.review-preparation.v1',review_id=run_id,
                created_at=datetime.now(timezone.utc).isoformat(),status='ready' if success else 'failed',
                scope='Local integration preparation; not live-chain or Go-build certification.',
                manifest_sha256=sha(MANIFEST),environment=metadata(ROOT),
                source_check=source_check,calculation_check=replay,diagnostics=diagnostics,cases=cases,
                next_commands=dict(read_only_chain_verification='bun run chainlab:verify',
                                   source_build='See vendor/argo-fixes/README.md'),
                limitations=['Three imported fixed strategy cases only.','No independent publisher identity verification.',
                             'Source manifest must itself come from a trusted repository revision.',
                             'Missing replay is not a calculation pass.','No transaction is submitted.'])
    report_path=run_dir/'report.json'
    write_new_json(report_path,report)
    # stdout contains one machine-readable JSON object; logs are separate files.
    print(json.dumps(dict(schema=report['schema'],status=report['status'],review_id=run_id,
                         report_path=str(report_path.resolve())),ensure_ascii=False))
    return 0 if success else 1


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['prepare'])
    parser.add_argument('--output',type=Path,default=ROOT/'build/review')
    parser.add_argument('--skip-replay',action='store_true')
    args=parser.parse_args()
    try:return prepare(args.output.resolve(),args.skip_replay)
    except (OSError,ValueError,KeyError,StopIteration) as e:
        print(json.dumps(dict(status='error',error=str(e)),ensure_ascii=False));return 2


if __name__=='__main__':
    raise SystemExit(main())
