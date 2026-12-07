"""Bounded evidence inspection and scoped Windows receiver audit CLI.

Inspector is stdlib-only. No LLM, wallet, network, report-embedded path access or replay.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
MAX_REPORT = 16 * 1024 * 1024
SCOPE = ('Recorded evidence only. No fresh file, chain, replay or market verification is implied. '
         'Report authenticity is not established by internal consistency. Diagnostics do not certify strategy quality, future profit or absence of p-hacking.')
STATUSES = {'pass','fail','failed','partial','not_run','blocked','unsupported','not_registered',
            'network_unavailable','tool_error','version_mismatch','publisher_untrusted',
            'configuration_mismatch','verification_failed','MATCH','MISMATCH','UNAVAILABLE','UNSUPPORTED','NOT RUN'}


class ToolError(ValueError):
    pass


class JSONArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise ToolError('INVALID_ARGUMENTS')


def regular(path):
    path = Path(os.path.abspath(path))
    for part in (path, *path.parents):
        info = part.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ToolError('LINKED_PATH_REJECTED')
    if not stat.S_ISREG(path.stat().st_mode):raise ToolError('REGULAR_FILE_REQUIRED')
    return path


def unique_pairs(pairs):
    result = {}
    for key,value in pairs:
        if key in result:raise ToolError('DUPLICATE_JSON_KEY')
        result[key] = value
    return result


def reject_constant(value):
    raise ToolError('NONFINITE_JSON_VALUE')


def finite_float(value):
    result=float(value)
    if not math.isfinite(result):raise ToolError('NONFINITE_JSON_VALUE')
    return result


def inspect_report(path, expected_sha256=None):
    candidate=Path(path)
    if candidate.suffix.lower()!='.json' or any(part.lower() in {'.aws','.ssh','keystore','.keystore','hardhat-keystore'} for part in candidate.parts):
        raise ToolError('REPORT_PATH_NOT_ALLOWED')
    path = regular(path)
    if path.stat().st_size > MAX_REPORT:raise ToolError('REPORT_TOO_LARGE')
    with path.open('rb') as stream:raw = stream.read(MAX_REPORT + 1)
    if len(raw) > MAX_REPORT:raise ToolError('REPORT_TOO_LARGE')
    digest = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and not re.fullmatch('[0-9a-f]{64}', expected_sha256):raise ToolError('INVALID_EXPECTED_SHA256')
    value = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique_pairs, parse_constant=reject_constant,parse_float=finite_float)
    if not isinstance(value,dict):raise ToolError('REPORT_OBJECT_REQUIRED')
    wrapped = 'record' in value
    record = value.get('record') if wrapped else value
    if not isinstance(record,dict) or record.get('schema_version') != 'group27.receiver-audit.v1':
        raise ToolError('FULL_RECEIVER_REPORT_REQUIRED')
    if not re.fullmatch('audit-[0-9a-f]{32}',str(record.get('audit_id',''))):raise ToolError('INVALID_AUDIT_ID')
    prefix = '/record' if wrapped else ''
    checks = {};findings = []
    def finding(code, pointer, observed, message):
        findings.append(dict(code=code, pointer=prefix+pointer if pointer is not None else None, observed=observed, message=message))
    for name in ['file_check','metadata_check','diagnostic','replay','blockchain']:
        item = record.get(name)
        if not isinstance(item,dict) or item.get('status') not in STATUSES:raise ToolError('INVALID_CHECK_STATUS:'+name)
        checks[name] = dict(recorded_status=item['status'], pointer=prefix+'/'+name+'/status')
        if item['status'] != 'pass':finding('CHECK_NOT_PASS','/'+name+'/status',item['status'],'This recorded check is not PASS; do not upgrade it.')
    market = record.get('market_data_verification', {'status':'NOT RUN'})
    if not isinstance(market,dict) or market.get('status') not in STATUSES:raise ToolError('INVALID_MARKET_STATUS')
    if 'coverage' in market and not isinstance(market['coverage'],dict):raise ToolError('INVALID_MARKET_COVERAGE')
    checks['market_data_verification'] = dict(recorded_status=market['status'],pointer=prefix+'/market_data_verification/status' if 'market_data_verification' in record else None)
    for key in ['inputs_stable','calculation_inputs_stable']:
        if type(record.get(key)) is not bool:raise ToolError('BOOLEAN_REQUIRED:'+key)
        if not record[key]:finding('INPUT_STABILITY_NOT_ESTABLISHED','/'+key,record[key],'Saved input stability is not established.')
    core = all(checks[k]['recorded_status']=='pass' for k in ['file_check','metadata_check','diagnostic','replay','blockchain']) and record['inputs_stable'] and record['calculation_inputs_stable']
    declared = record.get('overall_status')
    if declared not in {'verified_within_stated_scope','failed','partial','unable_to_complete'}:raise ToolError('INVALID_OVERALL_STATUS')
    consistent = declared != 'verified_within_stated_scope' or core
    if not consistent:finding('CONTRADICTORY_CORE_VERDICT','/overall_status',declared,'Declared core verification conflicts with recorded checks or input stability.')
    replay=record['replay']
    if replay['status']=='pass' and (replay.get('errors') or replay.get('rejects',0) or
            replay.get('generated_fills')!=replay.get('observed_fills')):
        consistent=False;finding('CONTRADICTORY_REPLAY','/replay/status','pass','Saved replay PASS conflicts with its counts or errors.')
    if record['blockchain']['status']=='pass' and record['blockchain'].get('publisher_status')!='matches_configured_account':
        consistent=False;finding('PUBLISHER_NOT_CONFIRMED','/blockchain/publisher_status',record['blockchain'].get('publisher_status'),'Chain PASS lacks matching configured publisher evidence.')
    if market['status']=='MATCH' and (market.get('coverage',{}).get('complete') is not True or market.get('mismatch_count')!=0 or
            not market.get('matching_bars') or market.get('matching_bars')!=market.get('coverage',{}).get('expected_bars')):
        consistent=False;finding('CONTRADICTORY_MARKET','/market_data_verification/status','MATCH','Saved MATCH conflicts with coverage or mismatch counts.')
    extension = record.get('extended_status','not_recorded')
    if extension not in {'verified','not_verified','not_requested','not_recorded'}:raise ToolError('INVALID_EXTENDED_STATUS')
    if extension=='verified' and not (core and market['status']=='MATCH'):
        consistent=False;finding('CONTRADICTORY_EXTENDED_VERDICT','/extended_status',extension,'Extended verification requires core checks and a market MATCH.')
    if market['status']!='MATCH':finding('MARKET_NOT_MATCH','/market_data_verification/status' if 'market_data_verification' in record else None,market['status'],'Independent market agreement is not recorded as MATCH; absence defaults to NOT RUN.')
    hash_status = 'not_supplied' if expected_sha256 is None else 'match' if expected_sha256==digest else 'mismatch'
    if hash_status=='mismatch':consistent=False;finding('REPORT_DIGEST_MISMATCH','',digest,'Report bytes differ from the caller-supplied expected digest.')
    metrics = record.get('diagnostic',{}).get('metrics',{})
    if not isinstance(metrics,dict):raise ToolError('INVALID_METRICS')
    facts = {}
    for key in ['total_return','max_drawdown','total_fees','average_close_exposure']:
        if key in metrics:
            if type(metrics[key]) not in (int,float) and metrics[key] is not None:raise ToolError('INVALID_METRIC:'+key)
            facts[key] = dict(value=metrics[key],pointer=prefix+'/diagnostic/metrics/'+key)
    for key in ['observed_fills','nav_days']:
        if key in record['replay']:
            if type(record['replay'][key]) is not int or record['replay'][key]<0:raise ToolError('INVALID_COUNT:'+key)
            facts[key]=dict(value=record['replay'][key],pointer=prefix+'/replay/'+key)
    if 'matching_bars' in market:
        if type(market['matching_bars']) is not int or market['matching_bars']<0:raise ToolError('INVALID_MARKET_COUNT')
        facts['market_matching_bars']=dict(value=market['matching_bars'],pointer=prefix+'/market_data_verification/matching_bars')
    recorded_at=record.get('completed_at')
    if recorded_at is not None:
        if not isinstance(recorded_at,str):raise ToolError('INVALID_COMPLETION_TIME')
        datetime.fromisoformat(recorded_at.replace('Z','+00:00'))
    # Freshness is only reported, never rechecked by following embedded directories.
    return dict(audit_id=record['audit_id'], report_sha256=digest, expected_digest_status=hash_status,
                inspection_status='consistent' if consistent else 'inconsistent',
                declared_core_status=declared, declared_extended_status=extension,
                recorded_checks=checks, facts=facts, findings=findings,
                wrapper_reported_freshness=value.get('freshness') if wrapped and value.get('freshness') in ('current','stale','unknown') else 'not_supplied',
                current_freshness='NOT CHECKED', authenticity='NOT ESTABLISHED',
                recorded_at=recorded_at,scope=SCOPE)


def delivery_check(directory, expected_sha256=None):
    # Lazy import keeps report inspection independent of pandas/Node and existing app startup.
    sys.path.insert(0,str(ROOT/'final_project'))
    import run_delivery
    result = run_delivery.verify(directory, expected_sha256)
    return dict(result=result,scope='Fresh local file integrity only. No replay, RPC or market request performed.')


def _modules():
    if str(ROOT/'final_project') not in sys.path:sys.path.insert(0,str(ROOT/'final_project'))
    import run_delivery, run_receiver, review_package, market_data_verification, chainlab_profile
    return run_delivery,run_receiver,review_package,market_data_verification,chainlab_profile


def _policy(args, operation):
    scopes=set(args.scope.split(','))
    allowed={'files','chain','market'} if operation=='check' else {'local','full','market'}
    if not scopes or not scopes<=allowed or len(scopes)!=len(args.scope.split(',')):
        raise ToolError('INVALID_SCOPE')
    if operation=='check' and 'files' not in scopes:raise ToolError('FILES_SCOPE_REQUIRED')
    if operation=='audit' and ('local' in scopes)==('full' in scopes):raise ToolError('AUDIT_SCOPE_REQUIRED')
    if operation=='audit' and 'local' in scopes and 'market' in scopes:raise ToolError('MARKET_REQUIRES_FULL_AUDIT')
    networks={'none':set(),'chainlab':{'chain'},'binance':{'market'},'all':{'chain','market'}}[args.network]
    requested=({'chain' if 'full' in scopes else 'local'} | ({'market'} if 'market' in scopes else set())) if operation=='audit' else scopes
    needed=requested & {'chain','market'}
    if not needed<=networks:raise ToolError('NETWORK_NOT_AUTHORIZED')
    if args.network!='none' and not needed:raise ToolError('UNUSED_NETWORK_PERMISSION')
    if args.network=='all' and needed!={'chain','market'}:raise ToolError('UNUSED_NETWORK_PERMISSION')
    return scopes


def _source(args, review_package, profile):
    if args.profile is not None:os.environ['ARGO_CHAINLAB_PROFILE']=args.profile
    profile.active_name()
    if args.package:
        if args.proof:raise ToolError('PROOF_ALREADY_IN_PACKAGE')
        receipt=review_package.unpack(args.package,store=ROOT/'build/reviewer-skill-phase2/receipts',expected_publisher=args.expected_publisher)
        return Path(receipt['directory']),Path(receipt['proof']),receipt
    if not args.directory:raise ToolError('DIRECTORY_OR_PACKAGE_REQUIRED')
    return Path(args.directory),Path(args.proof) if args.proof else None,None


def _market_input(directory, delivery):
    from review_workflow import safe_path
    from run_import import regular
    sender=delivery.read(regular(directory/'run-record.json'))
    matches=[entry for entry in sender['files'] if entry.get('role')=='market_data' and entry.get('state')=='present']
    if len(matches)!=1: return None
    return regular(safe_path(directory,'materials/'+matches[0]['path']))


def _check(args):
    scopes=_policy(args,'check')
    delivery,receiver,package,market,profile=_modules()
    directory,proof,receipt=_source(args,package,profile)
    files=delivery.verify(directory,args.expected_sha256)
    checks={'files':dict(status=files['status'],evidence_pointer='/data/details/files/status')}
    details={'files':files}
    network_attempted=set()
    if 'chain' in scopes:
        # Existing chain_check verifies local binding, expected publisher and trusted network before RPC.
        chain=receiver.chain_check(directory,proof,args.expected_publisher) if files['status']=='pass' else dict(status='blocked',reason='File integrity failed; no RPC queried',rpc_queried=False)
        checks['chain']=dict(status=chain['status'],evidence_pointer='/data/details/chain/status')
        details['chain']=chain
        if chain.get('rpc_queried') or chain['status'] not in ('blocked','publisher_untrusted','configuration_mismatch','version_mismatch','verification_failed','not_registered'):
            network_attempted.add('chainlab')
    if 'market' in scopes:
        if files['status']!='pass':observed=market.not_run('File integrity failed; no market query performed')
        else:
            source=_market_input(directory,delivery)
            if source is not None:
                evidence=ROOT/'build/reviewer-skill-phase2/market-checks'/('check-'+uuid.uuid4().hex)
                observed=market.verify(source,evidence)
                details['market_evidence_directory']=str(evidence)
            else:observed=dict(status='UNSUPPORTED',reason='Delivery has no market_data material',reviewer_selected_source='binance_spot')
            if observed.get('requests'):network_attempted.add('binance')
        checks['market']=dict(status=observed['status'],evidence_pointer='/data/details/market/status')
        details['market']=observed
    good={'files':'pass','chain':'pass','market':'MATCH'}
    status='pass' if all(item['status']==good[name] for name,item in checks.items()) else 'not_verified'
    return dict(status=status,requested_scopes=sorted(scopes),network_permission=args.network,network_attempted=sorted(network_attempted),
                receipt=receipt,checks=checks,details=details,
                scope='Fresh scoped checks only. File integrity, live chain lookup and current Binance agreement are distinct; no independent replay.'),bool(network_attempted)


def _audit(args):
    scopes=_policy(args,'audit')
    delivery,receiver,package,market,profile=_modules()
    directory,proof,receipt=_source(args,package,profile)
    store=ROOT/'build/reviewer-skill-phase2/audits'
    offline=lambda directory,proof:dict(status='not_run',reason='Local-only audit; chain query not requested',rpc_queried=False)
    result=receiver.audit(directory,args.expected_sha256,proof,store=store,
                          chain_runner=offline if 'local' in scopes else None,
                          expected_publisher=args.expected_publisher,
                          market_provider='binance_spot' if 'market' in scopes else None)
    record=result['record'];report=store/record['audit_id']/'record.json'
    source=regular(report);digest=hashlib.sha256(source.read_bytes()).hexdigest()
    # report_path points to raw record.json, rather than the in-memory view wrapper.
    checks={name:dict(status=record[name]['status'],evidence_pointer='/'+name+'/status') for name in ('file_check','metadata_check','diagnostic','replay','blockchain','market_data_verification')}
    status='pass' if record['overall_status']=='verified_within_stated_scope' and ('market' not in scopes or record['market_data_verification']['status']=='MATCH') else 'not_verified'
    attempted=[]
    if record['blockchain'].get('rpc_queried') or record['blockchain']['status'] not in ('blocked','publisher_untrusted','configuration_mismatch','version_mismatch','verification_failed','not_registered','not_run'):
        attempted.append('chainlab')
    if record['market_data_verification'].get('requests'):attempted.append('binance')
    return dict(status=status,audit_id=record['audit_id'],report_path=str(report),report_sha256=digest,
                market_evidence_directory=str(report.parent/'market-data') if 'market' in scopes else None,
                requested_scopes=sorted(scopes),network_permission=args.network,network_attempted=attempted,receipt=receipt,
                current_freshness=result['freshness'],chain_freshness=result['chain_freshness'],
                declared_core_status=record['overall_status'],declared_extended_status=record['extended_status'],
                checks=checks,errors=record['errors'],scope=result['scope']),bool(attempted)


def parser():
    p=JSONArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='operation',required=True)
    sub.add_parser('capabilities')
    for name in ['inspect','explain']:
        item=sub.add_parser(name);item.add_argument('--report',required=True);item.add_argument('--expected-sha256')
    for name in ['check','audit']:
        item=sub.add_parser(name)
        source=item.add_mutually_exclusive_group(required=True)
        source.add_argument('--directory');source.add_argument('--package')
        item.add_argument('--proof');item.add_argument('--expected-sha256');item.add_argument('--expected-publisher')
        item.add_argument('--profile',choices=['legacy','recovery-20261203'])
        item.add_argument('--network',choices=['none','chainlab','binance','all'],default='none')
        item.add_argument('--scope',default='files' if name=='check' else 'local',
                          help='check: files[,chain][,market]; audit: local or full[,market]')
    return p


def main(argv=None):
    envelope=dict(schema='argo.audit-tool.v1',operation=None,execution_status='error',network_requests=0,transactions_sent=0)
    try:
        # Parser errors are JSON too, so agents never need to infer state from console prose.
        p=parser()
        args=p.parse_args(argv);envelope['operation']=args.operation
        live=False
        if args.operation=='capabilities':
            data=dict(available=['inspect','explain','check','audit'],
                      check_scope='files[,chain][,market]',audit_scope='local or full[,market]',
                      network_default='none; explicit --network required for live checks',
                      explain_scope='Deterministic evidence facts; no LLM or fresh audit')
        elif args.operation=='check':data,live=_check(args)
        elif args.operation=='audit':data,live=_audit(args)
        else:data=inspect_report(args.report,args.expected_sha256)
        envelope.update(execution_status='completed',data=data)
        if live:envelope['network_requests']=None # Existing clients do not expose a complete RPC/HTTP request count.
        code=1 if data.get('inspection_status')=='inconsistent' or data.get('result',{}).get('status')=='fail' or data.get('status')=='not_verified' else 0
    except (OSError,ValueError,TypeError,KeyError,RecursionError,ImportError) as error:
        envelope['error']=dict(code=str(error) if isinstance(error,ToolError) else type(error).__name__,message='Operation did not complete; no verification pass may be inferred.')
        code=2
    print(json.dumps(envelope,ensure_ascii=True,allow_nan=False))
    return code


if __name__=='__main__':
    raise SystemExit(main())
