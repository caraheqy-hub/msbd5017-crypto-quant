"""Loopback workbench adapter. Native picker grants paths; fixed workers never sign."""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import threading
import subprocess
import uuid
import re
import io
import contextlib
import os
import chainlab_profile as profile

from review_workflow import ROOT, sha, safe_path
import run_import as ri
import run_analysis as ra
import run_delivery as rd
import run_receiver as rr
from unified_audit import atomic_new, now, validate_id

JOBS={};GRANTS={};GUARD=threading.Lock();JOB_STORE=ROOT/'build/workbench-jobs'
KINDS={'run_results','delivery','market_data','strategy_source','strategy_wasm','engine_binary','proof','review_package'}
VERSION='Step 8C · Research & Audit · Local Publisher'


def proof_binding(directory,proof,expected_publisher=None):
    return rr.proof_binding(directory,proof,expected_publisher)


def registration_command(did,digest,account):
    # PowerShell single-quoted literals escape apostrophes; paths are never shell code.
    quote=lambda value:"'"+str(value).replace("'","''")+"'"
    values=dict(ARGO_CHAINLAB_PROFILE=profile.active_name(),ARGO_PUBLISHER_ADDRESS=account,
                RUN_DELIVERY_ID=did,RUN_DELIVERY_PYTHON=str(Path(sys.executable).resolve()))
    lines=['& {','    $argoLocation = Get-Location','    $argoPrevious = @{}']
    for key in values:lines.append(f"    $argoPrevious['{key}'] = [Environment]::GetEnvironmentVariable('{key}', 'Process')")
    lines+=['    try {',f'        Set-Location -LiteralPath {quote(ROOT.resolve())}']
    lines += [f'        $env:{key} = {quote(value)}' for key,value in values.items()]
    lines += [f'        $env:RUN_DELIVERY_APPROVAL = {quote(digest)}',
              '        bunx hardhat run --no-compile scripts/anchor-run-delivery.ts --network chainlab',
              "        if ($LASTEXITCODE -ne 0) { throw 'Registration failed; inspect output and pending journal before retrying.' }",
              '    } finally {','        Remove-Item Env:RUN_DELIVERY_APPROVAL -ErrorAction SilentlyContinue',
              '        foreach ($argoKey in $argoPrevious.Keys) {',
              '            if ($null -eq $argoPrevious[$argoKey]) { Remove-Item -LiteralPath ("Env:" + $argoKey) -ErrorAction SilentlyContinue }',
              '            else { Set-Item -LiteralPath ("Env:" + $argoKey) -Value $argoPrevious[$argoKey] }',
              '        }','        Set-Location -LiteralPath $argoLocation.Path','    }','}']
    return '\n'.join(lines)

def proof_download(did):
    from research_delivery import valid_id
    valid_id(did);folder=safe_path(rd.STORE,did)
    if rd.verify(folder)['status']!='pass':raise ValueError('Frozen delivery integrity failed')
    path=ri.regular(profile.proof_path(ROOT,did))
    data=path.read_bytes()
    if proof_binding(folder,json.loads(data),profile.signing_account(ROOT))['status']!='match':raise ValueError('Proof does not bind this delivery')
    return data


def review_package_download(did):
    import review_package
    proof=proof_download(did)
    try:return review_package.pack(safe_path(rd.STORE,did),rd.STORE/(did+'.zip'),proof,profile.signing_account(ROOT))
    except review_package.zipfile.BadZipFile as error:raise ValueError('Invalid original Delivery ZIP') from error


def run_summary(record):
    """Presentation DTO only; persisted records are unchanged."""
    tables=record.get('tables',{});market=tables.get('market_data',{});trades=tables.get('trades',{})
    available=set(record.get('source_completeness',{}).get('available_roles',[]))
    required={'native_stats','trades','market_data','strategy_source'}
    return dict(strategy=record.get('strategy',{}),assets=market.get('symbols') or trades.get('symbols') or sorted({s.get('symbol','') for s in record.get('statistics',[])}),
                date_range=market.get('date_range') or trades.get('date_range'),date_scope='行情覆盖' if market.get('date_range') else '成交覆盖（非完整回测区间）',
                executed_at=next(iter(record.get('execution_timestamps',[])),None),imported_at=record.get('imported_at'),
                materials_ready=required.issubset(available),missing_roles=sorted(required-available))


def run_list():
    items=ri.list_runs()['runs'];groups={}
    for item in items:
        try:item['summary']=run_summary(rd.read(ri.STORE/item['run_id']/'run.json'))
        except (OSError,ValueError,KeyError):item['summary']={}
        groups.setdefault(item.get('native_run_id') or item['run_id'],[]).append(item)
    for entries in groups.values():
        entries.sort(key=lambda e:e.get('imported_at',''))
        for i,e in enumerate(entries):e.update(import_number=i+1,import_count=len(entries))
    return items


def inspect_received(directory,expected_publisher=None):
    checked=rd.verify(directory);m=rd.read(Path(directory)/'delivery-manifest.json')
    run=rd.read(Path(directory)/'run-record.json');a=rd.read(Path(directory)/'analysis-record.json')
    proof_path=profile.proof_path(ROOT,m['delivery_id'])
    proof=rd.read(proof_path) if proof_path.is_file() else None
    match=bool(proof and proof.get('delivery_id')==m['delivery_id'] and proof.get('run_id')==m['run_id'] and
               proof.get('target')=='run-delivery-manifest' and proof.get('sha256')=='0x'+checked['manifest_sha256'])
    trust=rd.read(profile.trust_path(ROOT))
    if match:
        trust['expected_account']=profile.reviewer_account(ROOT,expected_publisher)
        match=all(str(proof.get(k,'')).lower()==str(trust[t]).lower() for k,t in
                  [('chain_id','chain_id'),('genesis_hash','genesis_hash'),('contract_address','contract_address'),('submitter','expected_account')])
    return dict(manifest=m,summary=run_summary(run),sender_analysis=dict(completed_at=a['completed_at'],diagnostic=a['diagnostic']['status'],replay=a['replay']['status']),
                file_verification=checked,matching_proof=proof if match else None,
                note='包内摘要仅为观察值；匹配凭据来自本机独立工具目录，实时链核验尚未执行')


def grant(path,kind):
    if kind not in KINDS:raise ValueError('Unknown selection kind')
    p=Path(os.path.abspath(path))
    if kind in ('run_results','delivery'):
        ri.regular(p/('stats.yaml' if kind=='run_results' else 'delivery-manifest.json'))
    else:ri.regular(p)
    token='selection-'+uuid.uuid4().hex
    with GUARD:
        if len(GRANTS)>=128:GRANTS.pop(next(iter(GRANTS)))
        GRANTS[token]=(p,kind)
    return dict(token=token,label=p.name,kind=kind)


def selected(token,kind):
    if not isinstance(token,str) or token not in GRANTS or GRANTS[token][1]!=kind:
        raise ValueError('Choose the required material with the native picker')
    return str(GRANTS[token][0])


def analysis_list(run_id):
    ri.show_run(run_id)
    items=[]
    if ra.STORE.exists():
        for p in sorted(ra.STORE.glob('analysis-*/record.json')):
            r=rd.read(p)
            if r['run_id']==run_id:
                v=ra.show_result(r['analysis_id']);items.append(dict(analysis_id=r['analysis_id'],mode=r['mode'],
                    completed_at=r['completed_at'],diagnostic=r['diagnostic']['status'],replay=r['replay']['status'],freshness=v['freshness']))
    return dict(run_id=run_id,analyses=items)


def delivery_list():
    items=[]
    if rd.STORE.exists():
        for p in sorted(rd.STORE.glob('delivery-*/delivery-manifest.json')):
            m=rd.read(p);items.append(dict(delivery_id=m['delivery_id'],run_id=m['run_id'],analysis_id=m['analysis_id'],
                                          created_at=m['created_at'],manifest_sha256=sha(p),
                                          record_id=rd.read(profile.proof_path(ROOT,m['delivery_id']))['record_id']
                                          if (profile.proof_path(ROOT,m['delivery_id'])).is_file() else None,
                                          computation_status=m.get('computation_status'),summary=run_summary(rd.read(p.parent/'run-record.json'))))
    return items


def delivery_info(did):
    from research_delivery import valid_id
    valid_id(did);folder=safe_path(rd.STORE,did)
    checked=rd.verify(folder);proof=profile.proof_path(ROOT,did)
    return dict(manifest=rd.read(folder/'delivery-manifest.json'),verification=checked,summary=run_summary(rd.read(folder/'run-record.json')),
                proof=rd.read(proof) if proof.is_file() else None,proof_scope='Saved receipt only; use receiver audit for a new live query',
                zip_available=(rd.STORE/(did+'.zip')).is_file(),
                proof_binding=proof_binding(folder,rd.read(proof),profile.signing_account(ROOT)) if proof.is_file() else dict(status='not_supplied',rpc_queried=False))


def audit_list():
    records=[]
    if rr.STORE.exists():
        for p in sorted(rr.STORE.glob('audit-*/record.json')):
            r=rd.read(p)
            records.append(dict(audit_id=r['audit_id'],delivery_id=r.get('delivery_id'),completed_at=r['completed_at'],
                                replay=r['replay']['status'],blockchain=r['blockchain']['status'],overall_status=r['overall_status'],
                                summary=run_summary(rd.read(p.parent/'delivery/run-record.json')) if (p.parent/'delivery/run-record.json').is_file() else {}))
    return records


def diagnostic_visuals(r,folder,entries):
    """Presentation DTO using existing research functions and verified local snapshot files."""
    value=dict(charts=[],trades=[])
    if r.get('account') and r['diagnostic']['status']=='pass':
        files={e['role']:e for e in entries if e['state']=='present'}
        needed=[files.get('market_data'),files.get('trades')]
        if all(e and sha(ri.regular(safe_path(folder,e['path'])))==e['sha256'] for e in needed):
            import pandas as pd
            import regime_analysis as regime
            prices=safe_path(folder,files['market_data']['path']);ledger=safe_path(folder,files['trades']['path'])
            tr=pd.read_parquet(ledger);tr['timestamp']=pd.to_datetime(tr.executed_at,utc=True)
            tr=tr.sort_values('timestamp',kind='stable')
            trades=[dict(day=t.timestamp.strftime('%Y-%m-%d'),symbol=t.symbol,side=t.order_type,
                         qty=float(t.executed_qty),price=float(t.executed_price),fee=float(t.commission),cash_after=float(t.balance))
                    for t in tr.itertuples()]
            bars=regime.load_prices(prices);package=dict(daily_nav=r['account']['daily_nav'],trades=trades)
            nav=regime.audit_nav(package,bars);benchmark=regime.buy_hold_nav(bars)
            attribution=regime.replay_exposure_and_pnl(package,bars,nav)
            drawdown=nav/nav.cummax()-1  # Same peak-to-trough definition as return_diagnostics.py
            value['charts']=[dict(day=day,nav=float(nav.loc[day]),benchmark=float(benchmark.loc[day]),drawdown=float(drawdown.loc[day]),
                                  exposure=float(attribution.loc[day,'strategy_close_exposure']),
                                  cost=float(attribution.loc[day,'fee_return_contribution'])) for day in bars.index]
            value['trades']=trades
    return ra.finite(value)


def analysis_info(aid):
    value=ra.show_result(aid);r=value['record']
    value.update(diagnostic_visuals(r,safe_path(ra.STORE,aid)/'snapshot',r['input_manifest']['files']))
    return value


def audit_info(audit_id,store=None,value=None):
    """Read-only reviewer visuals: never read sender analysis or follow sender store paths."""
    store=Path(store) if store is not None else rr.STORE
    value=value if value is not None else rr.view(audit_id,store)
    r=value['record']
    dto=dict(source='Receiver-recomputed diagnostics',audit_id=r['audit_id'],
             receiver_analysis_id=r.get('receiver_analysis_id'),status='unavailable',charts=[],trades=[],
             scope='Descriptive research diagnostics, not strategy reliability certification or a guarantee of future profit.')
    try:
        validate_id(audit_id)
        aid=r.get('receiver_analysis_id','')
        if not ra.ID.fullmatch(aid):raise ValueError('No receiver analysis is available')
        folder=safe_path(safe_path(store,audit_id)/'receiver-analysis',aid)
        own=rd.read(folder/'record.json')
        if (own['analysis_id']!=aid or own['run_id']!=r.get('receiver_run_id') or
                own['diagnostic']!=r['diagnostic'] or own.get('account')!=r.get('account')):
            raise ValueError('Receiver report and receiver analysis do not agree')
        dto.update(diagnostic_visuals(r,folder/'snapshot',own['input_manifest']['files']))
        dto['status']='available' if dto['charts'] else 'unavailable'
        if not dto['charts']:dto['reason']='Receiver charts unavailable: diagnostic or snapshot prerequisites did not pass.'
    except (OSError,ValueError,KeyError,TypeError) as error:
        dto['reason']=str(error)[:200]
    value['return_diagnostics']=dto
    return value


def get(resource):
    if resource=='bootstrap':return dict(version=VERSION+" · "+profile.active_name(),network_profile=profile.active_name(),default_publisher=profile.reviewer_account(ROOT),local_publisher=profile.signing_account(ROOT),runs=run_list(),deliveries=delivery_list(),audits=audit_list())
    kind,_,identity=resource.partition('/')
    if kind=='run':return ri.show_run(identity)
    if kind=='analyses':return analysis_list(identity)
    if kind=='analysis':return analysis_info(identity)
    if kind=='delivery':return delivery_info(identity)
    if kind=='audit':return audit_info(identity)
    if kind=='job':
        with GUARD:
            if identity not in JOBS:raise ValueError('Unknown job')
            return dict(JOBS[identity])
    raise ValueError('Unknown workbench resource')


def prepare(action,body):
    if not isinstance(body,dict):raise ValueError('Expected an object')
    allowed={'pick':{'kind'},'open_package':{'package','expected_publisher'},'use_delivery':{'delivery_id'},'import':{'directory','market_data','strategy_source','strategy_wasm','engine_binary'},
             'analyze':{'run_id','mode'},'create':{'run_id','analysis_id'},'registration':{'delivery_id'},
             'inspect_proof':{'directory','proof','expected_publisher'},'inspect_delivery':{'directory','expected_publisher'},'verify':{'directory','expected_sha256'},'receive':{'directory','expected_sha256','proof','delivery_id','saved_proof_delivery_id','expected_publisher','market_provider'}}
    if action not in allowed or set(body)-allowed[action]:raise ValueError('Unknown action/fields')
    p=dict(body)
    if action=='receive':
        if p.get('market_provider') not in (None,'binance_spot'):raise ValueError('Unsupported reviewer-selected market source')
    if action in ('open_package','inspect_proof','inspect_delivery','receive'):
        p['expected_publisher']=profile.reviewer_account(ROOT,p.get('expected_publisher'))
    if action=='pick':
        if p.get('kind') not in KINDS:raise ValueError('Unknown picker')
    if action=='open_package':p['package']=selected(p.get('package'),'review_package')
    if action=='import':
        p['directory']=selected(p.get('directory'),'run_results')
        for k in ['market_data','strategy_source','strategy_wasm','engine_binary']:
            if p.get(k):p[k]=selected(p[k],k)
            else:p.pop(k,None)
    if action in ('analyze','create'):
        ri.show_run(p.get('run_id'))
    if action=='analyze' and p.get('mode') not in ('analyze','diagnose','replay'):raise ValueError('Invalid calculation')
    if action=='create' and not ra.ID.fullmatch(p.get('analysis_id','')):raise ValueError('Invalid analysis ID')
    if action in ('registration','use_delivery'):delivery_info(p.get('delivery_id'))
    if action in ('inspect_delivery','inspect_proof','verify','receive'):
        p['directory']=selected(p.get('directory'),'delivery')
    if action=='inspect_proof':p['proof']=selected(p.get('proof'),'proof')
    if action in ('verify','receive'):
        digest=p.get('expected_sha256')
        if digest and not re.fullmatch('[0-9a-f]{64}',digest):raise ValueError('Expected raw SHA-256')
        if not digest:p['expected_sha256']=None
        if p.get('proof'):p['proof']=selected(p['proof'],'proof')
        else:p.pop('proof',None)
        if p.get('delivery_id'):
            # Only a locally stored matching receipt can be used via a known delivery ID.
            info=delivery_info(p['delivery_id']);m=rd.read(Path(p['directory'])/'delivery-manifest.json')
            if m['delivery_id']!=p['delivery_id']:raise ValueError('Receipt belongs to another delivery')
            proof=profile.proof_path(ROOT,p['delivery_id'])
            if proof.is_file() and 'proof' not in p:p['proof']=str(proof)
            p.pop('delivery_id')
        if p.get('saved_proof_delivery_id'):
            from research_delivery import valid_id
            did=valid_id(p.pop('saved_proof_delivery_id'));m=rd.read(Path(p['directory'])/'delivery-manifest.json')
            if did!=m['delivery_id']:raise ValueError('Receipt belongs to another delivery')
            proof=profile.proof_path(ROOT,did)
            if not proof.is_file():raise ValueError('Saved proof unavailable')
            p['proof']=str(proof)
    return p


def work(action,p):
    if action=='open_package':
        import review_package
        return review_package.unpack(Path(p['package']),expected_publisher=p.get('expected_publisher'))
    if action=='inspect_proof':return proof_binding(Path(p['directory']),rd.read(ri.regular(p['proof'])),p.get('expected_publisher'))
    if action=='inspect_delivery':return inspect_received(Path(p['directory']),p.get('expected_publisher'))
    if action=='use_delivery':
        info=delivery_info(p['delivery_id']);proof=info['proof']
        return dict(path=str(safe_path(rd.STORE,p['delivery_id'])),kind='delivery',delivery_id=p['delivery_id'],
                    expected_sha256=proof['sha256'].removeprefix('0x') if proof else info['verification']['manifest_sha256'])
    if action=='pick':
        import tkinter as tk
        from tkinter import filedialog
        root=tk.Tk();root.withdraw();root.attributes('-topmost',True)
        filters={'market_data':[('Market data','*.parquet')],'strategy_source':[('Go source','*.go')],
                 'strategy_wasm':[('WASM','*.wasm')],'engine_binary':[('Engine','*.exe')],'proof':[('Proof JSON','*.json')],
                 'review_package':[('Review Package ZIP','*.zip')]}
        try:path=filedialog.askdirectory(title='Select local research directory') if p['kind'] in ('run_results','delivery') else filedialog.askopenfilename(title='Select '+p['kind'],filetypes=filters[p['kind']])
        finally:root.destroy()
        return dict(path=path,kind=p['kind'],cancelled=not bool(path))
    if action=='import':
        record=ri.import_run(Path(p.pop('directory')),**p)
        duplicates=[r['run_id'] for r in ri.list_runs()['runs'] if r.get('native_run_id')==record['native_run_id'] and r['run_id']!=record['run_id']]
        return dict(record=record,duplicate_imports=duplicates,note='Importing an existing run does not execute a new backtest')
    if action=='analyze':return ra.execute(p['run_id'],p['mode'])
    if action=='create':return rd.create(p['run_id'],p['analysis_id'])
    if action=='registration':
        info=delivery_info(p['delivery_id']);v=info['verification']
        if v['status']!='pass':raise ValueError('Frozen delivery integrity failed')
        if info.get('proof_binding',{}).get('status') not in (None,'match','not_supplied'):raise ValueError('Saved proof binding failed')
        trust=rd.read(profile.trust_path(ROOT));trust['expected_account']=profile.signing_account(ROOT);did=p['delivery_id'];digest=v['manifest_sha256']
        if not re.fullmatch(r'delivery-[0-9a-f]{32}',did) or not re.fullmatch(r'[0-9a-f]{64}',digest):raise ValueError('Invalid delivery identity or digest')
        if Path(str(profile.proof_path(ROOT,did))+'.pending.json').exists():raise ValueError('Pending registration exists; inspect transaction before retrying')
        command=registration_command(did,digest,trust['expected_account'])
        return dict(delivery_id=did,manifest_sha256=digest,network={k:trust[k] for k in ['rpc_url','chain_id','genesis_hash','contract_address','expected_account']},
                    saved_proof=info['proof'],transactions_sent=0,
                    warning='Terminal command only. Executing it signs and sends ONE transaction. Do not re-register an already registered version.',
                    command=None if info['proof'] else command)
    if action=='verify':return rd.verify(Path(p['directory']),p['expected_sha256'])
    if action=='receive':
        value=rr.audit(Path(p['directory']),p['expected_sha256'],Path(p['proof']) if p.get('proof') else None,expected_publisher=p.get('expected_publisher'),market_provider=p.get('market_provider'))
        return audit_info(value['record']['audit_id'],value=value)
    raise ValueError('Unknown action')


def start(action,body,lock):
    payload=prepare(action,body)
    if not lock.acquire(blocking=False):raise BlockingIOError('Another operation is running')
    try:
        job_id='job-'+uuid.uuid4().hex;folder=JOB_STORE/job_id;folder.mkdir(parents=True,exist_ok=False)
        atomic_new(folder/'request.json',dict(action=action,payload=payload))
    except Exception:
        lock.release();raise
    with GUARD:
        if len(JOBS)>128:
            completed=next((k for k,v in JOBS.items() if v['status']!='running'),None)
            if completed:JOBS.pop(completed)
        JOBS[job_id]=dict(job_id=job_id,status='running',started_at=now(),action=action)
    def run():
        result=None;status='failed';error=None
        try:
            proc=subprocess.run([sys.executable,'-I','-X','utf8',str(Path(__file__).resolve()),'--job',str(folder/'request.json')],
                                cwd=ROOT,stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding='utf8',timeout=300 if action=='receive' and payload.get('market_provider') else 180)
            if proc.returncode:
                try:error=json.loads(proc.stdout).get('worker_error')
                except (ValueError,AttributeError):pass
                raise ValueError('Trusted worker failed')
            result=json.loads(proc.stdout)
            if action in ('pick','use_delivery') and not result.get('cancelled'):
                chosen=grant(result['path'],result['kind'])
                result={**chosen,**{k:result[k] for k in ['delivery_id','expected_sha256'] if k in result}}
            if action=='open_package':
                directory=grant(result.pop('directory'),'delivery');proof=grant(result.pop('proof'),'proof')
                result.update(directory_token=directory['token'],proof_token=proof['token'],
                              label=result['delivery_id'],proof_label=proof['label'])
            status='completed'
        except subprocess.TimeoutExpired:error='Operation timed out; check history before retrying';status='timeout'
        except Exception:error=error or 'Operation failed; check selected IDs, freshness, files and permissions'
        finally:
            data=dict(job_id=job_id,action=action,status=status,completed_at=now(),result=result,error=error)
            atomic_new(folder/'result.json',data)
            with GUARD:JOBS[job_id]=data
            lock.release()
    threading.Thread(target=run,daemon=True).start()
    return dict(job_id=job_id,status='running')


if __name__=='__main__':
    try:
        if len(sys.argv)!=3 or sys.argv[1]!='--job':raise ValueError('Internal worker only')
        request=rd.read(Path(sys.argv[2]));buf=io.StringIO()
        with contextlib.redirect_stdout(buf):result=work(request['action'],request['payload'])
        print(json.dumps(ra.finite(result),ensure_ascii=False,allow_nan=False))
    except Exception as error:
        print(json.dumps(dict(worker_error=str(error)[:200] if isinstance(error,ValueError) else 'Worker failed; inspect permissions or saved records')))
        sys.exit(1)
