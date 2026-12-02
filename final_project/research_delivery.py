"""Three-case Argo delivery CLI. Received files are data, never executable tools."""
import argparse
import importlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid
import zipfile
from review_workflow import ROOT, CASES, sha, read_json, safe_path
from unified_audit import atomic_new, canonical, fingerprint, now

DELIVERY_RE = re.compile(r'delivery-[0-9a-f]{32}\Z')
RECEIVED = ROOT/'build/research-deliveries'
LOADED_ADAPTER_SHA256 = sha(Path(__file__))

def valid_id(value):
    if not DELIVERY_RE.fullmatch(value): raise ValueError('Invalid delivery ID')
    return value

def files_under(root):
    paths=[]
    for p in sorted(root.rglob('*')):
        if p.is_symlink() or (getattr(p.lstat(), 'st_file_attributes', 0) & 0x400): raise ValueError('Links are not accepted')
        if p.is_file(): paths.append(p.relative_to(root).as_posix())
    return paths

def inventory(root):
    return [dict(path=p,sha256=sha(safe_path(root,p))) for p in files_under(root) if p!='delivery-manifest.json']

def check_delivery(root):
    """Strict byte integrity, not authentication of researcher provenance."""
    manifest=read_json(root/'delivery-manifest.json');valid_id(manifest['delivery_id'])
    if manifest['schema_version']!='group27.delivery.v1' or manifest['cases']!=list(CASES): raise ValueError('Unsupported delivery')
    seen=set();results=[]
    for entry in manifest['files']:
        rel=entry['path'];p=safe_path(root,rel)
        if rel in seen or rel.casefold() in {x.casefold() for x in seen} or Path(rel).as_posix()!=rel or rel=='delivery-manifest.json':raise ValueError('Duplicate/reserved path')
        seen.add(rel)
        if not re.fullmatch('[0-9a-f]{64}',entry['sha256']):raise ValueError('Invalid digest')
        # Delivered Python builder is a hashed source exhibit only. No delivered code is executed.
        if rel.endswith(('.py','.ts','.js','.mjs','.ps1','.bat','.cmd')) and rel!='final_project/build_cases.py':raise ValueError('Executable script not allowed')
        status='missing' if not p.is_file() else ('match' if sha(p)==entry['sha256'] else 'changed')
        results.append(dict(path=rel,status=status))
    required={'execution/argo-backtest.exe','execution/strategy_search.wasm','reports/diagnostics.json','reports/historical-comparison.json','run-manifest.json','final_project/build_cases.py','final_project/input/btc_eth_daily.parquet','final_project/input/ledgers/engine_config.yaml','final_project/input/ledgers/strategy_search.go'}
    for c in CASES:required.update({f'final_project/input/ledgers/{c}.yaml',f'final_project/input/ledgers/{c}.parquet',f'final_project/cases/{c}/audit_package.json'})
    results += [dict(path=p,status='not_declared') for p in sorted(required-seen)]
    run=read_json(root/'run-manifest.json')
    if run.get('schema_version')!='group27.run-manifest.v1' or sorted(x['case_id'] for x in run.get('cases',[]))!=sorted(CASES):raise ValueError('Invalid run manifest')
    bindings=[('execution/argo-backtest.exe',run['build']['engine_sha256']),('execution/strategy_search.wasm',run['build']['wasm_sha256'])]
    bindings += [(x['path'],x['sha256']) for x in run['input_snapshot']]
    for x in run['cases']:
        bindings += [(x['stats_path'],x['stats_sha256']),(x['ledger_path'],x['ledger_sha256']),(f"final_project/input/ledgers/{x['case_id']}.parquet",x['ledger_sha256'])]
    for rel,expected in bindings:
        p=safe_path(root,rel)
        if not p.is_file() or sha(p)!=expected:results.append(dict(path=rel,status='run_binding_mismatch'))
    for c in CASES:
        p=root/f'final_project/cases/{c}/audit_package.json'
        if p.is_file() and read_json(p)['provenance'].get('run_manifest_sha256')!=sha(root/'run-manifest.json'):
            results.append(dict(path=p.relative_to(root).as_posix(),status='package_run_binding_mismatch'))
    actual=set(files_under(root))-{'delivery-manifest.json'}
    results += [dict(path=p,status='unexpected') for p in sorted(actual-seen)]
    return dict(delivery_id=manifest['delivery_id'],status='pass' if all(x['status']=='match' for x in results) else 'fail',files=results,
                manifest_sha256=sha(root/'delivery-manifest.json'),fingerprint=fingerprint(inventory(root)),provenance='researcher_capture_not_independently_rebuilt')

def receive(source,store=RECEIVED):
    report=check_delivery(source)
    if report['status']!='pass':raise ValueError('Delivery incomplete or changed; no review pass claimed')
    destination=safe_path(store,valid_id(report['delivery_id']))
    if destination.exists():raise FileExistsError('Delivery already received')
    staging=store/('.receiving-'+uuid.uuid4().hex);staging.mkdir(parents=True,exist_ok=False)
    for rel in files_under(source):
        target=staging/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(safe_path(source,rel),target)
    copied=check_delivery(staging)
    if copied['fingerprint']!=report['fingerprint'] or copied['manifest_sha256']!=report['manifest_sha256']:raise ValueError('Delivery changed while receiving')
    if destination.exists():raise FileExistsError('Delivery already received')
    staging.rename(destination)
    return dict(delivery_id=report['delivery_id'],status='received',integrity=copied)

def tool_env(tools):
    env=os.environ.copy()
    env['PATH']=os.pathsep.join(str(tools/p) for p in ['go/bin','bin','gcc14/ucrt64/bin','msys64/ucrt64/bin'])+os.pathsep+env.get('PATH','')
    env.update(GOPATH=str(tools/'gopath'),GOCACHE=str(tools/'gocache'),GOBIN=str(tools/'bin'),CGO_ENABLED='1',CC=str(tools/'gcc14/ucrt64/bin/gcc.exe'),CXX=str(tools/'gcc14/ucrt64/bin/g++.exe'))
    return env

def capture_sources(argo,destination=None):
    names=subprocess.check_output(['git','ls-files','-z'],cwd=argo).decode().split('\0')
    extra=subprocess.check_output(['git','ls-files','--others','--exclude-standard','-z'],cwd=argo).decode().split('\0')
    names=sorted(set(p for p in names+extra if p and (p in names or p.endswith('.go'))))
    result=[]
    for rel in names:
        source=safe_path(argo,rel)
        if source.is_symlink():raise ValueError('Source links not supported')
        digest=sha(source);result.append(dict(path=rel,sha256=digest))
        if destination:
            target=destination/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
            if sha(target)!=digest:raise ValueError('Source changed during copy')
    return result

def build_delivery(argo,output,tools):
    import yaml
    did='delivery-'+uuid.uuid4().hex;work=output/did;delivery=work/'delivery';src=work/'source'
    delivery.mkdir(parents=True);src.mkdir()
    run=dict(schema_version='group27.run-manifest.v1',delivery_id=did,started_at=now(),completed_at=None,status='running',build={},cases=[],errors=[])
    env=tool_env(tools)
    def command(label,args,cwd,override=None):
        actual=[str(cwd/args[0]),*args[1:]] if args[0].startswith('execution/') else args
        r=subprocess.run(actual,cwd=cwd,env=override or env,stdin=subprocess.DEVNULL,capture_output=True,timeout=300)
        logs=delivery/'reports/logs';logs.mkdir(parents=True,exist_ok=True)
        text=(r.stdout+r.stderr).decode('utf-8',errors='replace').replace(str(work),'{work}').replace(str(ROOT),'{toolkit}').replace(str(argo),'{argo}')
        (logs/(label+'.log')).write_text(text,encoding='utf-8')
        run.setdefault('commands',[]).append(dict(label=label,args=args,cwd='source' if cwd==src else 'delivery',exit_code=r.returncode,log='reports/logs/'+label+'.log'))
        if r.returncode:raise RuntimeError(label+' failed')
        return text
    try:
        head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=argo,text=True).strip()
        dirty=subprocess.check_output(['git','status','--porcelain'],cwd=argo,text=True).strip()
        sources=capture_sources(argo,src)
        run['build'].update(argo_head=head,dirty=bool(dirty),source_files=sources,source_fingerprint=fingerprint(sources),source_scope='tracked files plus untracked Go files; build in source snapshot without .git',vcs_embedding='disabled; identity captured before build')
        go=str(tools/'go/bin/go.exe');gcc=env['CC']
        run['build']['go_version']=subprocess.check_output([go,'version'],env=env,text=True).strip()
        run['build']['compiler_version']=subprocess.check_output([gcc,'--version'],env=env,text=True).splitlines()[0]
        inp=delivery/'final_project/input';(inp/'ledgers').mkdir(parents=True)
        input_names=['btc_eth_daily.parquet','ledgers/engine_config.yaml','ledgers/strategy_search.go',*[f'ledgers/{c}.yaml' for c in CASES]]
        for rel in input_names:shutil.copyfile(ROOT/'final_project/input'/rel,inp/rel)
        run['input_snapshot']=[dict(path='final_project/input/'+p,sha256=sha(inp/p)) for p in input_names]
        exe=delivery/'execution';exe.mkdir()
        # Commands stored portably, executables identified separately by version/hash.
        native_args=['build','-trimpath','-buildvcs=false','-o','../delivery/execution/argo-backtest.exe','./cmd/backtest']
        command('module-verify',[go,'mod','verify'],src)
        command('engine-build',[go,*native_args],src)
        wasm_env=dict(env,GOOS='wasip1',GOARCH='wasm',CGO_ENABLED='0')
        command('wasm-build',[go,'build','-trimpath','-buildvcs=false','-o','../delivery/execution/strategy_search.wasm','-buildmode=c-shared','../delivery/final_project/input/ledgers/strategy_search.go'],src,wasm_env)
        run['build']['snapshot_unchanged_after_build']=all(sha(src/x['path'])==x['sha256'] for x in sources)
        if not run['build']['snapshot_unchanged_after_build']:raise ValueError('Build source snapshot changed')
        run['build']['engine_sha256']=sha(exe/'argo-backtest.exe');run['build']['wasm_sha256']=sha(exe/'strategy_search.wasm')
        run['build']['source_unchanged_after_build']=capture_sources(argo)==sources
        if not run['build']['source_unchanged_after_build']:raise ValueError('Original source changed during build')
        for c in CASES:
            args=['execution/argo-backtest.exe','-strategy-wasm','execution/strategy_search.wasm','-config','final_project/input/ledgers/engine_config.yaml','-strategy-config',f'final_project/input/ledgers/{c}.yaml','-data','final_project/input/btc_eth_daily.parquet','-results',f'raw/{c}']
            command('run-'+c,args,delivery)
            stats_paths=list((delivery/f'raw/{c}').rglob('stats.yaml'))
            if len(stats_paths)!=1:raise ValueError('Expected exactly one native result')
            stats_path=stats_paths[0];stats=yaml.safe_load(stats_path.read_text(encoding='utf-8'))
            ids={x['id'] for x in stats}
            if len(ids)!=1:raise ValueError('Ambiguous run ID')
            engine=yaml.safe_load((inp/'ledgers/engine_config.yaml').read_text());config=yaml.safe_load((inp/f'ledgers/{c}.yaml').read_text())
            if any(x['strategy_config']!=config or any(x['backtest_config'].get(k)!=v for k,v in engine.items()) for x in stats):raise ValueError('Effective configuration mismatch')
            ledger=stats_path.parent/'state.db/trades.parquet'
            # Resolve from the actual result folder, never a guessed previous timestamp.
            if any(safe_path(delivery,x['trades_file_path'].replace('\\','/'))!=ledger.resolve() for x in stats):raise ValueError('Ledger path mismatch')
            shutil.copyfile(ledger,inp/f'ledgers/{c}.parquet')
            run['cases'].append(dict(case_id=c,native_run_id=next(iter(ids)),exit_code=0,stats_path=stats_path.relative_to(delivery).as_posix(),stats_sha256=sha(stats_path),ledger_path=ledger.relative_to(delivery).as_posix(),ledger_sha256=sha(ledger),effective_config_matches=True))
        if any(sha(delivery/e['path'])!=e['sha256'] for e in run['input_snapshot']):raise ValueError('Run inputs changed')
        if sha(exe/'argo-backtest.exe')!=run['build']['engine_sha256'] or sha(exe/'strategy_search.wasm')!=run['build']['wasm_sha256']:raise ValueError('Execution binary changed')
        if capture_sources(argo)!=sources or not all(sha(src/x['path'])==x['sha256'] for x in sources):raise ValueError('Source changed during run')
        run['status']='completed';run['inputs_unchanged']=True
        run['build']['adapter_sha256']=LOADED_ADAPTER_SHA256
    except Exception as error:
        run['status']='blocked';run['errors'].append(dict(type=type(error).__name__,message=str(error) if isinstance(error,(ValueError,RuntimeError)) else 'Build/run environment unavailable; see local logs'))
    finally:
        # Replace absolute tool locations by logical names in portable command records.
        for c in run.get('commands',[]):c['args']=[('go' if x==str(tools/'go/bin/go.exe') else x) for x in c['args']]
        run['completed_at']=now();atomic_new(delivery/'run-manifest.json',run)
    if run['status']!='completed':return dict(delivery_id=did,status='blocked',directory=str(delivery),run_manifest=run)
    package_results(delivery,run)
    manifest=dict(schema_version='group27.delivery.v1',delivery_id=did,cases=list(CASES),created_at=now(),registration='not_registered',files=inventory(delivery))
    atomic_new(delivery/'delivery-manifest.json',manifest)
    report=check_delivery(delivery)
    if report['status']!='pass':raise ValueError('Generated delivery failed integrity')
    archive=work/(did+'.zip')
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        for rel in files_under(delivery):z.write(delivery/rel,rel)
    receive(delivery)
    from delivery_review import audit_delivery
    audits=[audit_delivery(did,c) for c in CASES]
    atomic_new(work/'research-audit-records.json',dict(delivery_id=did,audits=audits))
    return dict(delivery_id=did,status='completed',directory=str(delivery),zip=str(archive),integrity=report,audits=[dict(case_id=a['record']['case_id'],audit_id=a['record']['audit_id'],overall_status=a['record']['overall_status'],freshness=a['freshness']) for a in audits])

def package_results(delivery,run):
    """Reuse original trusted builder and diagnostics; never import code from the delivery."""
    import build_cases as builder
    import return_diagnostics as diagnostic
    import pandas as pd
    target=delivery/'final_project';shutil.copyfile(ROOT/'final_project/build_cases.py',target/'build_cases.py')
    old=(builder.INPUT,builder.OUT);builder.INPUT=target/'input';builder.OUT=target/'cases'
    try:
        for c,label in builder.CASES:
            package,folder=builder.build(c,label)
            p=read_json(package);native=next(x for x in run['cases'] if x['case_id']==c)
            p['provenance'].update(source_run=native['stats_path'],engine_commit_reported=run['build']['argo_head'],engine_commit_status='Built from captured dirty source snapshot; HEAD alone is not source identity',native_run_id=native['native_run_id'],run_manifest_sha256=sha(delivery/'run-manifest.json'),engine_sha256=run['build']['engine_sha256'],wasm_sha256=run['build']['wasm_sha256'],source_fingerprint=run['build']['source_fingerprint'],delivery_adapter_sha256=LOADED_ADAPTER_SHA256)
            package.write_text(json.dumps(p,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')
            summary=read_json(folder/'case_summary.json');summary['package_sha256']=sha(package);(folder/'case_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
            subprocess.run([sys.executable,'-I','-X','utf8',str(ROOT/'final_project/regime_analysis.py'),'--prices',str(target/'input/btc_eth_daily.parquet'),'--audit-package',str(package),'--output-dir',str(folder)],check=True,capture_output=True,timeout=120)
    finally:builder.INPUT,builder.OUT=old
    old_here=diagnostic.HERE;diagnostic.HERE=target
    try:results=[diagnostic.diagnose(c) for c in CASES]
    finally:diagnostic.HERE=old_here
    reports=delivery/'reports';reports.mkdir(exist_ok=True)
    atomic_new(reports/'diagnostics.json',dict(cases=results))
    # Semantic comparison against protected historical cases, not Parquet byte equality.
    comparison=[]
    for c in CASES:
        new=read_json(target/f'cases/{c}/audit_package.json');old=read_json(ROOT/f'final_project/cases/{c}/audit_package.json')
        if new['trades']!=old['trades'] or new['daily_nav']!=old['daily_nav']:raise ValueError('New result differs from historical trades/NAV: '+c)
        comparison.append(dict(case_id=c,trades=len(new['trades']),daily_nav_days=len(new['daily_nav']),historical_semantic_match=True))
    if sum(x['trades'] for x in comparison)!=730:raise ValueError('Expected 730 historical fills')
    atomic_new(reports/'historical-comparison.json',dict(total_trades=730,cases=comparison))

def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='action',required=True)
    b=sub.add_parser('build');b.add_argument('--argo',type=Path,required=True);b.add_argument('--output',type=Path,default=ROOT/'build/research-runs');b.add_argument('--tools',type=Path,default=ROOT/'build/argo-tools')
    r=sub.add_parser('receive');r.add_argument('--directory',type=Path,required=True)
    v=sub.add_parser('verify');v.add_argument('--directory',type=Path,required=True)
    a=sub.add_parser('audit');a.add_argument('--delivery',required=True);a.add_argument('--case',choices=CASES,default='ma60')
    args=parser.parse_args()
    try:
        if args.action=='build':result=build_delivery(args.argo.resolve(),args.output.resolve(),args.tools.resolve())
        elif args.action=='receive':result=receive(args.directory.resolve())
        elif args.action=='verify':result=check_delivery(args.directory.resolve())
        else:
            from delivery_review import audit_delivery
            result=audit_delivery(args.delivery,args.case)
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0 if result.get('status') not in ('blocked','fail') else 1
    except (OSError,ValueError,KeyError,RuntimeError) as e:
        print(json.dumps(dict(status='error',error_type=type(e).__name__,message='Delivery action could not complete; verify inputs and environment')));return 1

if __name__=='__main__':raise SystemExit(main())
