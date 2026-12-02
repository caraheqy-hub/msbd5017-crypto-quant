"""Run-scoped research and replay using trusted existing algorithms. No chain or delivery."""
import argparse
import contextlib
import importlib.metadata
import importlib.util
import io
import json
import math
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import uuid

import numpy as np
import pandas as pd
import run_import as imports
from review_workflow import ROOT, sha, safe_path
from unified_audit import atomic_new, fingerprint, now

STORE = ROOT/'build/run-analysis-records'
ID = re.compile(r'analysis-[0-9a-f]{32}\Z')
SOURCE = 'ba074f0bcf27707e409b8d2682abfd4d4a70f2efa66f100ef699230651a9600c'
PROGRAMS = ['run_analysis.py', 'run_import.py', 'build_cases.py', 'independent_replay.py',
            'return_diagnostics.py', 'regime_analysis.py']


def state(run_id, run_store):
    view = imports.show_run(run_id, run_store)
    record = view['record']; root = safe_path(Path(run_store), run_id)
    files = []
    for entry in record['files']:
        item = dict(entry)
        if entry['state'] == 'present':
            try:
                item['actual_sha256'] = sha(imports.regular(safe_path(root, entry['path'])))
            except (OSError, ValueError):
                item['actual_sha256'] = None
        files.append(item)
    result = dict(run_json_sha256=sha(root/'run.json'), files=files,
                  programs={name: sha(ROOT/'final_project'/name) for name in PROGRAMS},
                  environment=dict(python=platform.python_version(), packages={
                      name: importlib.metadata.version(name) for name in ['numpy', 'pandas', 'pyarrow', 'PyYAML']}))
    return view, result


def module(name):
    # Load only reviewer-installed code. Independent module namespaces avoid changing legacy globals.
    spec = importlib.util.spec_from_file_location('trusted_' + name, ROOT/'final_project'/(name+'.py'))
    obj = importlib.util.module_from_spec(spec); spec.loader.exec_module(obj)
    return obj


def finite(value):
    if isinstance(value, dict): return {k: finite(v) for k, v in value.items()}
    if isinstance(value, list): return [finite(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value): return None
    return value


def support(record, paths):
    missing = [role for role in ['market_data', 'trades', 'strategy_source'] if role not in paths]
    if missing: return dict(status='blocked', reason='Required materials not supplied: '+', '.join(missing))
    config = record['strategy'].get('parameters'); engine = record.get('execution_config')
    if not isinstance(config, dict) or not isinstance(engine, dict):
        return dict(status='blocked', reason='Actual strategy or engine configuration is missing')
    kind = config.get('kind')
    if kind not in ('ma', 'ema', 'williams'):
        return dict(status='unsupported', reason='No independently validated replay for this strategy type')
    period = config.get('period')
    allowed = {'kind', 'period', 'delay'} | ({'oversold', 'overbought'} if kind == 'williams' else set())
    if (set(config)-allowed or config.get('delay', False) is not False or
            type(period) is not int or period < 1):
        return dict(status='unsupported', reason='Unsupported strategy parameters or delayed signal rules')
    if kind == 'williams':
        low, high = config.get('oversold'), config.get('overbought')
        if not all(type(x) in (int, float) and math.isfinite(x) for x in [low, high]) or not -100 <= low < high <= 0:
            return dict(status='unsupported', reason='Unsupported Williams thresholds')
    required = dict(broker='binance', decimal_precision=2, initial_capital=10000,
                    next_bar_execution=True, portfolio_calculation='average_cost')
    if set(engine) - (set(required) | {'market_data_cache_size','risk_free_rate','sharpe_annualization_factor'}):
        return dict(status='unsupported', reason='Unrecognised execution configuration fields')
    if (any(type(engine.get(k)) is not type(v) or engine[k] != v for k, v in required.items()) or
            record.get('initial_balance') != 10000 or record.get('portfolio_calculation') != 'average_cost'):
        return dict(status='unsupported', reason='Only validated 10000 shared cash, next-open, precision-2 average-cost execution is supported')
    cache=engine.get('market_data_cache_size')
    if type(cache) is not int or cache < period*(3 if kind=='ema' else 1):
        return dict(status='unsupported', reason='Missing or insufficient indicator history cache for this replay model')
    if sha(paths['strategy_source']) != SOURCE:
        return dict(status='unsupported', reason='Supplied strategy source does not match the validated model (45% cash budget and fixed execution rules)')
    data = pd.read_parquet(paths['market_data'])
    needed = {'time', 'symbol', 'open', 'high', 'low', 'close'}
    if not needed.issubset(data.columns):
        return dict(status='blocked', reason='Market data lacks required OHLC fields')
    if set(data.symbol.unique()) != {'BTCUSDT', 'ETHUSDT'}:
        return dict(status='unsupported', reason='Replay currently supports BTCUSDT and ETHUSDT only')
    data = data.copy(); data['time'] = pd.to_datetime(data.time, utc=True, errors='raise')
    if data.duplicated(['time', 'symbol']).any():
        return dict(status='blocked', reason='Duplicate time/symbol observations')
    frames = [data[data.symbol == s].sort_values('time') for s in ['BTCUSDT', 'ETHUSDT']]
    times = frames[0].time.reset_index(drop=True)
    if (not len(times) or not times.equals(frames[1].time.reset_index(drop=True)) or
            not (times == times.dt.normalize()).all() or
            (len(times)>1 and not (times.diff().iloc[1:] == pd.Timedelta(days=1)).all())):
        return dict(status='unsupported', reason='Replay requires aligned complete UTC daily bars')
    numeric = data[['open', 'high', 'low', 'close']].to_numpy(float)
    if not np.isfinite(numeric).all() or (numeric <= 0).any():
        return dict(status='blocked', reason='Invalid market prices')
    return dict(status='supported', profile='search-shared-cash-daily-v1',
                rules=dict(symbol_order=['BTCUSDT','ETHUSDT'], initial_cash=10000, buy_fraction=.45,
                           fee_per_side=.001, quantity_decimals=2, fill='next daily open',
                           ema='Argo finite-window initialisation'),
                identity_scope='Conformance to supplied model; historical runtime/build identity remains unverified')


def compute(record, paths, work, mode):
    config = record['strategy']['parameters']
    simulated = None
    if mode in ('replay', 'analyze'):
        # Generate signals/fills before loading the observed ledger.
        simulated = module('independent_replay').simulate(pd.read_parquet(paths['market_data']), config)
    selected = 'selected'
    input_dir = work/'input'; (input_dir/'ledgers').mkdir(parents=True)
    for role, rel in [('market_data','btc_eth_daily.parquet'), ('trades','ledgers/selected.parquet'),
                      ('strategy_source','ledgers/strategy_search.go')]:
        shutil.copyfile(paths[role], input_dir/rel)
    (input_dir/'ledgers/selected.yaml').write_text(json.dumps(config), encoding='utf8')
    (input_dir/'ledgers/engine_config.yaml').write_text(json.dumps(record['execution_config']), encoding='utf8')
    builder = module('build_cases'); builder.INPUT=input_dir; builder.OUT=work/'cases'
    with contextlib.redirect_stdout(io.StringIO()):
        package_path, folder = builder.build(selected, 'Selected imported run')
    package = json.loads(package_path.read_text(encoding='utf8'))
    # The legacy builder's historical provenance is not evidence for an imported run.
    package['provenance'] = dict(run_id=record['run_id'], scope='Derived temporary account reconstruction from selected snapshot')
    package['experiment']['name'] = record['run_id']
    package_path.write_text(json.dumps(package), encoding='utf8')
    result = dict(account=dict(method='cash plus all positions at daily close; stable ledger order',
                              days=len(package['daily_nav']), trades=len(package['trades']),
                              final_nav=package['daily_nav'][-1]['nav'], daily_nav=package['daily_nav'],
                              native_final_balances=[dict(symbol=s.get('symbol'), final_balance=s.get('final_balance'))
                                                     for s in record['statistics']],
                              native_scope='Native per-symbol balances are not portfolio NAV and are not summed'))
    if simulated is not None:
        fills, nav, rejects = simulated
        observed = pd.read_parquet(paths['trades'])
        observed['timestamp'] = pd.to_datetime(observed.executed_at, utc=True)
        observed = observed.sort_values('timestamp',kind='stable').reset_index(drop=True)
        observed['day'] = observed.timestamp.dt.strftime('%Y-%m-%d')
        errors = {}; problems = []
        if not (observed.timestamp == observed.timestamp.dt.normalize()).all():
            problems.append('Daily-open fill timestamps are not midnight UTC')
        if len(fills) != len(observed): problems.append('Trade count differs from independently generated fills')
        else:
            fills = fills.reindex(columns=['day','symbol','side','qty','price','fee','cash_after'])
            for expected, actual in [('day','day'),('symbol','symbol'),('side','order_type')]:
                if fills[expected].tolist() != observed[actual].tolist(): problems.append(expected+' order mismatch')
            for expected, actual in [('qty','executed_qty'),('price','executed_price'),('fee','commission'),('cash_after','balance')]:
                errors[expected] = float(np.max(np.abs(fills[expected].to_numpy(float)-observed[actual].to_numpy(float)))) if len(fills) else 0.0
                if errors[expected]>1e-7: problems.append(expected+' exceeds tolerance')
        nav_error = float(np.max(np.abs(nav-np.array([x['nav'] for x in package['daily_nav']]))))
        if nav_error>1e-7 or rejects: problems.append('NAV mismatch or rejected orders')
        result['replay'] = dict(status='fail' if problems else 'pass', errors=problems,
                                generated_fills=len(fills), observed_fills=len(observed),
                                nav_days=len(nav), max_daily_nav_error=nav_error,
                                max_trade_errors=errors, rejects=rejects, tolerance=1e-7,
                                scope='Supplied inputs and validated execution model, not historical engine authentication')
    if mode in ('diagnose','analyze'):
        try:
            proc = subprocess.run([sys.executable,'-I','-X','utf8',str(ROOT/'final_project/regime_analysis.py'),
                                   '--prices',str(input_dir/'btc_eth_daily.parquet'), '--audit-package',str(package_path),
                                   '--output-dir',str(folder)],capture_output=True,timeout=120)
            if proc.returncode: raise ValueError('Existing market-state diagnostic could not reconcile the selected account')
            diagnostic = module('return_diagnostics').diagnose(selected, root=work)
            diagnostic.pop('case',None); diagnostic.pop('audit_sha256',None); diagnostic.pop('daily_sha256',None)
            result['diagnostic'] = dict(status='pass', metrics=finite(diagnostic),
                                        market_states=finite(json.loads((folder/'regime_summary.json').read_text(encoding='utf8'))),
                                        scope='Descriptive account diagnostics, not independent replay')
        except Exception as error:
            result['diagnostic']=dict(status='fail',reason='Existing diagnostic could not complete',
                                      error_type=type(error).__name__)
    return result


def execute(run_id, mode='analyze', run_store=imports.STORE, store=STORE):
    if mode not in ('diagnose','replay','analyze'): raise ValueError('Invalid operation')
    view, captured = state(run_id, run_store)
    original = view['record']; analysis_id='analysis-'+uuid.uuid4().hex
    folder=Path(store)/analysis_id; folder.mkdir(parents=True,exist_ok=False)
    record=dict(schema_version='group27.run-analysis.v1', analysis_id=analysis_id, run_id=run_id,
                mode=mode, started_at=now(), completed_at=None, run_store=str(Path(run_store).resolve()),
                input_manifest=captured, input_fingerprint=fingerprint(captured), inputs_stable=False,
                file_integrity=view['snapshot_integrity'], provenance=original['provenance'],
                diagnostic=dict(status='not_run'), replay=dict(status='not_run'), errors=[])
    targets = ['diagnostic','replay'] if mode=='analyze' else ['diagnostic' if mode=='diagnose' else 'replay']
    try:
        if view['snapshot_integrity'] != 'match':
            for key in targets: record[key]=dict(status='blocked',reason='Imported snapshot differs from import-time hashes')
        else:
            snapshot=folder/'snapshot'; snapshot.mkdir(); paths={}
            for e in original['files']:
                if e['state']=='present':
                    source=safe_path(Path(run_store)/run_id,e['path']); target=safe_path(snapshot,e['path'])
                    target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(source,target)
                    if sha(target)!=e['sha256']: raise ValueError('Input changed during snapshot')
                    paths[e['role']]=target
            record['support']=support(original,paths)
            if record['support']['status']!='supported':
                for key in targets: record[key]=dict(record['support'])
            else:
                with tempfile.TemporaryDirectory(prefix='calculation-',dir=folder) as temp:
                    result=compute(original,paths,Path(temp),mode)
                record.update(result)
        _, final=state(run_id,run_store)
        record['inputs_stable']=final==captured
    except (Exception, KeyboardInterrupt) as error:
        status='blocked' if isinstance(error,KeyboardInterrupt) else 'fail'
        record['errors'].append(dict(type=type(error).__name__,message=str(error)[:240]))
        for key in targets:
            if record[key]['status']=='not_run': record[key]=dict(status=status,reason='Calculation did not complete; see errors')
        try: record['inputs_stable']=state(run_id,run_store)[1]==captured
        except Exception: pass
    finally:
        record['completed_at']=now()
        atomic_new(folder/'record.json',finite(record))
    return show_result(analysis_id,store)


def show_result(analysis_id, store=STORE):
    if not ID.fullmatch(analysis_id): raise ValueError('Invalid analysis ID')
    folder=safe_path(Path(store),analysis_id)
    record=json.loads(imports.regular(folder/'record.json').read_text(encoding='utf8'))
    if record.get('analysis_id')!=analysis_id or record.get('schema_version')!='group27.run-analysis.v1':
        raise ValueError('Invalid analysis record')
    fresh='unknown'
    try:
        _, current=state(record['run_id'],Path(record['run_store']))
        intact=True
        for e in record['input_manifest']['files']:
            if e['state']=='present':
                p=imports.regular(safe_path(folder/'snapshot',e['path']))
                intact &= sha(p)==e['sha256']
        fresh='current' if record['inputs_stable'] and intact and current==record['input_manifest'] else 'stale'
    except Exception: pass
    return dict(record=record,freshness=fresh,local_only=True,
                scope='Historical calculation result and current local input correspondence; no chain verification')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-store',type=Path,default=imports.STORE)
    parser.add_argument('--store',type=Path,default=STORE)
    parser.add_argument('--summary',action='store_true',help='Print concise statuses and metrics; the complete record is still saved')
    sub=parser.add_subparsers(dest='action',required=True)
    for action in ['analyze','diagnose','replay','list-results']:
        p=sub.add_parser(action);p.add_argument('--run-id',required=True)
    p=sub.add_parser('show-result');p.add_argument('--analysis-id',required=True)
    args=parser.parse_args()
    try:
        if args.action=='show-result': result=show_result(args.analysis_id,args.store)
        elif args.action=='list-results':
            imports.show_run(args.run_id,args.run_store)
            items=[]
            if args.store.exists():
                for p in sorted(args.store.iterdir()):
                    if ID.fullmatch(p.name) and (p/'record.json').is_file():
                        header=json.loads(imports.regular(p/'record.json').read_text(encoding='utf8'))
                        if header.get('run_id')!=args.run_id:
                            continue  # Do not hash inputs belonging to another run.
                        item=show_result(p.name,args.store)
                        r=item['record'];items.append(dict(analysis_id=p.name,mode=r['mode'],completed_at=r['completed_at'],
                                                          diagnostic=r['diagnostic']['status'],replay=r['replay']['status'],freshness=item['freshness']))
            result=dict(run_id=args.run_id,results=items)
        else: result=execute(args.run_id,args.action,args.run_store,args.store)
        if args.summary and 'record' in result:
            r=result['record'];metrics=r['diagnostic'].get('metrics',{})
            result=dict(run_id=r['run_id'],analysis_id=r['analysis_id'],mode=r['mode'],
                        completed_at=r['completed_at'],file_integrity=r['file_integrity'],provenance=r['provenance'],
                        diagnostic=dict(status=r['diagnostic']['status'],reason=r['diagnostic'].get('reason'),
                                        total_return=metrics.get('total_return'),max_drawdown=metrics.get('max_drawdown')),
                        replay=r['replay'],freshness=result['freshness'],errors=r['errors'])
        print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False));return 0
    except (OSError,ValueError,KeyError) as error:
        print(json.dumps(dict(status='error',type=type(error).__name__,message='Invalid or unavailable run/result')));return 1


if __name__=='__main__': raise SystemExit(main())
