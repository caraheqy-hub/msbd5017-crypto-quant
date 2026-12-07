"""Independent receiver audit: received data + locally trusted tools, never sender stores."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import uuid
import sys
import chainlab_profile as profile

import run_delivery as delivery
import run_import as runs
import run_analysis as analysis
import market_data_verification as market
from review_workflow import ROOT, safe_path, sha
from research_delivery import files_under
from unified_audit import atomic_new, now, fingerprint, clean_env, validate_id

STORE=ROOT/'build/run-receiver-audits'
TOOLS=['final_project/run_receiver.py','final_project/run_delivery.py','final_project/run_import.py',
       'final_project/run_analysis.py','final_project/independent_replay.py','final_project/build_cases.py',
       'final_project/regime_analysis.py','final_project/return_diagnostics.py','scripts/run-chain-tools.ts',
       'scripts/verify-run-delivery.ts','scripts/audit-tools.ts','scripts/chainlab-tools.ts',
       'scripts/run-chain-profile.ts',
       'scripts/chainlab-manifest.json','hardhat.config.ts','package.json','bun.lock']


def capture(directory,proof=None,market_requested=False):
    files=[dict(path=p,sha256=sha(runs.regular(safe_path(directory,p)))) for p in files_under(directory)]
    receipt=dict(state='not_supplied')
    if proof:
        try:receipt=dict(state='present',sha256=sha(runs.regular(proof)))
        except (OSError,ValueError):receipt=dict(state='missing_or_unreadable')
    tools={p:sha(ROOT/p) for p in TOOLS}
    if market_requested:tools['final_project/market_data_verification.py']=sha(ROOT/'final_project/market_data_verification.py')
    tools['final_project/chainlab_profile.py']=sha(ROOT/'final_project/chainlab_profile.py')
    if profile.active_name()!='legacy':
        for p in ['scripts/chainlab-recovery-20261203.json','scripts/recover-run-delivery-20261203.ts']:tools[p]=sha(ROOT/p)
    return dict(files=files,proof=receipt,tools=tools,network_profile=profile.active_name())


def proof_binding(directory,proof,expected_publisher=None):
    """Local receipt binding only. Never claims a chain lookup or authentic registration."""
    m=delivery.read(runs.regular(Path(directory)/'delivery-manifest.json'));trust=delivery.read(profile.trust_path(ROOT))
    expected=profile.reviewer_account(ROOT,expected_publisher)
    status='match'
    if not isinstance(proof,dict):return dict(status='verification_failed',stage='local_proof_binding',rpc_queried=False,reason='Proof must be an object')
    if proof.get('schema')!='msbd5017.proof.v1' or proof.get('target')!='run-delivery-manifest':status='verification_failed'
    elif proof.get('delivery_id')!=m['delivery_id'] or proof.get('run_id')!=m['run_id']:status='verification_failed'
    elif str(proof.get('sha256','')).lower()!='0x'+sha(Path(directory)/'delivery-manifest.json'):status='version_mismatch'
    elif any(str(proof.get(k,'')).lower()!=str(trust[t]).lower() for k,t in [('chain_id','chain_id'),('genesis_hash','genesis_hash'),('contract_address','contract_address')]):status='configuration_mismatch'
    elif str(proof.get('submitter','')).lower()!=str(expected).lower():status='publisher_untrusted'
    return dict(status=status,record_id=proof.get('record_id'),stage='local_proof_binding',rpc_queried=False,
                note='Local metadata match only; authenticity requires live verification against independently trusted configuration')



def chain_check(directory,proof=None,expected_publisher=None):
    expected=profile.reviewer_account(ROOT,expected_publisher)
    if proof is None:
        return dict(status='not_registered',reason='No proof supplied; registration not established, no RPC queried')
    # Fail closed before starting a network connection when local prerequisites fail.
    try:
        if delivery.verify(directory)['status']!='pass':
            return dict(status='blocked',stage='file_integrity',rpc_queried=False,reason='File integrity failed; no chain query executed')
        binding=proof_binding(directory,delivery.read(proof),expected)
        if binding['status']!='match':return binding
    except (OSError,ValueError,KeyError,TypeError):
        return dict(status='verification_failed',stage='local_proof_binding',rpc_queried=False,reason='Receipt or delivery could not be read safely')
    node=shutil.which('node')
    if not node:return dict(status='tool_error',reason='Node.js is required for read-only chain verification')
    env=clean_env();env.update(RUN_DELIVERY_ROOT=str(Path(directory).resolve()),RUN_DELIVERY_PROOF=str(Path(proof).resolve()),RUN_DELIVERY_PYTHON=sys.executable,
                               ARGO_CHAINLAB_PROFILE=profile.active_name(),RUN_EXPECTED_PUBLISHER=expected)
    script='scripts/verify-run-delivery.ts'
    try:
        p=subprocess.run([node,str(ROOT/'node_modules/hardhat/dist/src/cli.js'),'run','--no-compile',
                          script,'--network','chainlab'],cwd=ROOT,env=env,
                         stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding='utf8',timeout=60)
        for line in p.stdout.splitlines():
            if line.startswith('RUN_CHAIN_RESULT '):return json.loads(line[len('RUN_CHAIN_RESULT '):])
            if line.startswith('RECOVERY_VERIFICATION '):return json.loads(line[len('RECOVERY_VERIFICATION '):])
        return dict(status='tool_error',reason='Trusted read-only tool did not return a result')
    except subprocess.TimeoutExpired:return dict(status='network_unavailable',reason='Read-only query timed out')
    except OSError:return dict(status='tool_error',reason='Read-only chain tool could not start')


def audit(directory,expected_sha256=None,proof=None,store=STORE,chain_runner=None,expected_publisher=None,market_provider=None):
    if market_provider is not None and market_provider not in market.PROVIDERS:raise ValueError('Unsupported market provider')
    expected_publisher=profile.reviewer_account(ROOT,expected_publisher)
    query=chain_runner or (lambda directory,proof:chain_check(directory,proof,expected_publisher))
    directory=Path(directory).resolve();proof=Path(proof).resolve() if proof else None
    aid='audit-'+uuid.uuid4().hex;folder=Path(store)/aid;folder.mkdir(parents=True,exist_ok=False)
    record=dict(schema_version='group27.receiver-audit.v1',audit_id=aid,started_at=now(),completed_at=None,
                received_directory=str(directory),proof_path=str(proof) if proof else None,
                expected_manifest_sha256=expected_sha256,expected_publisher=expected_publisher,inputs_stable=False,
                file_check=dict(status='not_run'),metadata_check=dict(status='not_run'),
                diagnostic=dict(status='not_run'),replay=dict(status='not_run'),
                blockchain=dict(status='not_run'),provenance=dict(source_identity='unknown',build_identity='unknown',runtime_input_identity='unverified'),
                market_data_verification=market.not_run(),full_historical_origin_authenticated=False,errors=[])
    observe=lambda directory,proof=None:capture(directory,proof,market_provider is not None)
    try:
        initial=observe(directory,proof);record['input_manifest']=initial;record['input_fingerprint']=fingerprint(initial)
        checked=delivery.verify(directory,expected_sha256);record['file_check']=checked
        record.update(delivery_id=checked['delivery_id'],sender_run_id=checked['run_id'],sender_analysis_id=checked['analysis_id'])
        if checked['status']=='pass':
            snapshot=folder/'delivery';snapshot.mkdir()
            for rel in files_under(directory):
                p=safe_path(snapshot,rel);p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(runs.regular(safe_path(directory,rel)),p)
            if delivery.verify(snapshot,expected_sha256)['status']!='pass' or observe(directory,proof)!=initial:
                raise ValueError('Received materials changed during snapshot')
            proof_copy=None
            if proof and initial['proof']['state']=='present':
                proof_copy=folder/'proof.json';shutil.copyfile(runs.regular(proof),proof_copy)
                if sha(proof_copy)!=initial['proof']['sha256']:raise ValueError('Proof changed during snapshot')
            sender=delivery.read(snapshot/'run-record.json')
            # Re-import actual stats and materials locally, rather than following sender run_store paths
            # or trusting the sender's diagnostic/replay status or provenance claims.
            mapping={e['role']:safe_path(snapshot,'materials/'+e['path']) for e in sender['files'] if e['state']=='present'}
            if len(mapping)!=sum(e['state']=='present' for e in sender['files']):raise ValueError('Duplicate material roles')
            selected=runs.import_run(snapshot/'materials/results',folder/'receiver-runs',
                                     **{role:mapping.get(role) for role in ['market_data','strategy_source','strategy_wasm','engine_binary']})
            record['receiver_run_id']=selected['run_id'];record['provenance']=selected['provenance']
            comparable=['native_run_id','strategy','execution_config','initial_balance','portfolio_calculation','statistics']
            record['metadata_check']=dict(status='pass' if all(selected[k]==sender[k] for k in comparable) else 'fail',
                                           scope='Received raw stats compared with sender run metadata')
            result=analysis.execute(selected['run_id'],'analyze',folder/'receiver-runs',folder/'receiver-analysis')
            own=result['record'];record.update(diagnostic=own['diagnostic'],replay=own['replay'],
                                               receiver_analysis_id=own['analysis_id'],account=own.get('account'),
                                               calculation_inputs_stable=own['inputs_stable'])
            record['blockchain']=query(snapshot,proof_copy)
            if market_provider:
                try:
                    record['market_data_verification']=market.verify(mapping['market_data'],folder/'market-data',market_provider) if 'market_data' in mapping else dict(status='UNSUPPORTED',reason='Delivery has no market_data material',scope=market.SCOPE,reviewer_selected_source=market_provider)
                except (OSError,ValueError) as error:
                    record['market_data_verification']=dict(status='UNAVAILABLE',reason=str(error)[:200],scope=market.SCOPE,reviewer_selected_source=market_provider)
                record['market_data_verification']['package_source_claim']=dict(broker=sender.get('execution_config',{}).get('broker'),authenticated=False,note='Sender execution metadata; not proof of data acquisition')
                record['market_evidence_files']={str(p.relative_to(folder)).replace('\\','/'):sha(runs.regular(p)) for p in (folder/'market-data').glob('*') if p.is_file()}
            record['snapshot_fingerprint']=fingerprint(observe(snapshot,proof_copy))
        else:
            record['diagnostic']=record['replay']=dict(status='blocked',reason='Received file/commitment verification failed')
            record['blockchain']=query(directory,proof)
        record['inputs_stable']=observe(directory,proof)==initial
    except (Exception,KeyboardInterrupt) as error:
        record['errors'].append(dict(type=type(error).__name__,message=str(error)[:200]))
        for key in ['diagnostic','replay','blockchain']:
            if record[key]['status']=='not_run':record[key]=dict(status='blocked',reason='Audit did not complete')
    finally:
        if market_provider and record['market_data_verification']['status']=='NOT RUN':
            record['market_data_verification']=dict(status='NOT RUN',reviewer_selected_source=market_provider,reason='Core audit prerequisites did not complete; market verification was not executed',scope=market.SCOPE)
        statuses=[record[k]['status'] for k in ['file_check','metadata_check','diagnostic','replay','blockchain']]
        bad={'fail','version_mismatch','publisher_untrusted','configuration_mismatch','verification_failed'}
        record['overall_status']='failed' if any(s in bad for s in statuses) else ('verified_within_stated_scope' if all(s=='pass' for s in statuses) and record['inputs_stable'] else 'partial')
        if not record['inputs_stable'] or not record.get('calculation_inputs_stable',False):
            record['overall_status']='unable_to_complete' if record['overall_status']!='failed' else 'failed'
        # Keep the established core verdict unchanged; the extension has a separate verdict.
        record['extended_status']=('not_requested' if not market_provider else
                                   'verified' if record['overall_status']=='verified_within_stated_scope' and record['market_data_verification']['status']=='MATCH' else 'not_verified')
        record['completed_at']=now();record['local_record_only']=True
        atomic_new(folder/'record.json',record)
    return view(aid,store)


def view(audit_id,store=STORE):
    validate_id(audit_id);folder=safe_path(Path(store),audit_id);record=delivery.read(folder/'record.json')
    freshness='unknown'
    try:
        market_requested='final_project/market_data_verification.py' in record['input_manifest']['tools']
        original=capture(Path(record['received_directory']),Path(record['proof_path']) if record['proof_path'] else None,market_requested)
        stable=record['inputs_stable'] and original==record['input_manifest']
        if 'snapshot_fingerprint' in record:
            stable &= fingerprint(capture(folder/'delivery',folder/'proof.json' if (folder/'proof.json').is_file() else None,market_requested))==record['snapshot_fingerprint']
        for rel,expected in record.get('market_evidence_files',{}).items():
            stable &= sha(runs.regular(safe_path(folder,rel)))==expected
        freshness='current' if stable else 'stale'
    except Exception:pass
    return dict(record=record,freshness=freshness,chain_freshness='historical_observation_not_requeried',
                scope='Independent receiver computation under stated model; historical build/source identity not authenticated')


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--store',type=Path,default=STORE)
    parser.add_argument('--full',action='store_true');sub=parser.add_subparsers(dest='action',required=True)
    p=sub.add_parser('audit');p.add_argument('--directory',type=Path,required=True);p.add_argument('--expected-sha256');p.add_argument('--proof',type=Path);p.add_argument('--expected-publisher');p.add_argument('--market-provider',choices=list(market.PROVIDERS))
    p=sub.add_parser('show');p.add_argument('--audit-id',required=True)
    args=parser.parse_args()
    try:
        result=audit(args.directory,args.expected_sha256,args.proof,args.store,expected_publisher=args.expected_publisher,market_provider=args.market_provider) if args.action=='audit' else view(args.audit_id,args.store)
        if not args.full:
            r=result['record'];result=dict(audit_id=r['audit_id'],delivery_id=r.get('delivery_id'),
                                          sender_run_id=r.get('sender_run_id'),receiver_run_id=r.get('receiver_run_id'),
                                          overall_status=r['overall_status'],file_status=r['file_check']['status'],
                                          commitment=r['file_check'].get('commitment'),metadata_check=r['metadata_check'],
                                          diagnostic=r['diagnostic']['status'],replay=r['replay'],provenance=r['provenance'],
                                          blockchain=r['blockchain'],market_data_verification=r.get('market_data_verification',market.not_run()),extended_status=r.get('extended_status','not_requested'),freshness=result['freshness'],errors=r['errors'])
        print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False));return 0
    except (OSError,ValueError,KeyError) as e:
        print(json.dumps(dict(status='error',type=type(e).__name__)));return 1


if __name__=='__main__':raise SystemExit(main())
