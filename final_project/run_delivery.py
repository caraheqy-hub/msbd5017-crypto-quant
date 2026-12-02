"""Freeze one explicitly selected run/analysis pair. Data-only portable verification."""
import argparse
import json
from pathlib import Path
import shutil
import uuid
import zipfile

import run_analysis as analysis
import run_import as runs
from research_delivery import files_under, inventory, valid_id
from review_workflow import ROOT, sha, safe_path
from unified_audit import atomic_new, now

STORE=ROOT/'build/run-deliveries'
SCHEMA='group27.run-delivery.v1'


def read(path):
    return json.loads(runs.regular(path).read_text(encoding='utf8'))


def verify(directory, expected_sha256=None):
    directory=Path(directory)
    manifest_path=runs.regular(directory/'delivery-manifest.json')
    digest=sha(manifest_path)
    manifest=read(manifest_path)
    valid_id(manifest['delivery_id'])
    if manifest.get('schema_version')!=SCHEMA or not runs.ID.fullmatch(manifest.get('run_id','')) or not analysis.ID.fullmatch(manifest.get('analysis_id','')):
        raise ValueError('Unsupported or invalid run delivery')
    results=[]; seen=set()
    for e in manifest['files']:
        rel=e['path'];p=safe_path(directory,rel)
        if (rel=='delivery-manifest.json' or rel.casefold() in seen or Path(rel).as_posix()!=rel or
                any(x in ('','.','..') for x in rel.split('/'))):
            raise ValueError('Duplicate, noncanonical or reserved file path')
        seen.add(rel.casefold())
        if not isinstance(e['sha256'],str) or len(e['sha256'])!=64 or any(c not in '0123456789abcdef' for c in e['sha256']):
            raise ValueError('Invalid SHA-256')
        try: status='match' if sha(runs.regular(p))==e['sha256'] else 'changed'
        except (OSError,ValueError): status='missing_or_unreadable'
        results.append(dict(path=rel,status=status))
    actual=set(files_under(directory))-{'delivery-manifest.json'}
    declared={e['path'] for e in manifest['files']}
    required={'run-record.json','analysis-record.json','audit-material.json','configs/strategy.json',
              'configs/execution.json','reports/diagnostic.json','reports/replay.json','materials/results/stats.yaml'}
    results += [dict(path=p,status='not_declared') for p in sorted(required-declared)]
    results += [dict(path=p,status='unexpected') for p in sorted(actual-declared)]
    if expected_sha256 is not None:
        expected_sha256=expected_sha256.removeprefix('0x')
        if len(expected_sha256)!=64 or any(c not in '0123456789abcdef' for c in expected_sha256):
            raise ValueError('Invalid expected manifest SHA-256')
        results.append(dict(path='delivery-manifest.json',status='match' if digest==expected_sha256 else 'changed'))
    # Bind metadata without following any paths embedded in received run or analysis records.
    if all(x['status']=='match' for x in results):
        r=read(directory/'run-record.json');a=read(directory/'analysis-record.json');audit=read(directory/'audit-material.json')
        if (r['run_id']!=manifest['run_id'] or a['run_id']!=r['run_id'] or
                a['analysis_id']!=manifest['analysis_id'] or audit['run_id']!=r['run_id'] or
                audit['analysis_id']!=a['analysis_id'] or
                a['input_manifest']['run_json_sha256']!=sha(directory/'run-record.json')):
            results.append(dict(path='record_bindings',status='mismatch'))
        for e in r['files']:
            rel='materials/'+e['path']
            if e['state']=='present' and not any(x['path']==rel and x['sha256']==e['sha256'] for x in manifest['files']):
                results.append(dict(path=rel,status='run_binding_mismatch'))
    return dict(delivery_id=manifest['delivery_id'],run_id=manifest['run_id'],analysis_id=manifest['analysis_id'],
                status='pass' if all(x['status']=='match' for x in results) else 'fail',
                manifest_sha256=digest,commitment='matched_expected_digest' if expected_sha256 else 'not_authenticated',
                files=results,scope='File integrity and internal bindings only; no replay, origin authentication or chain query')


def create(run_id,analysis_id,run_store=runs.STORE,analysis_store=analysis.STORE,output=STORE):
    imported=runs.show_run(run_id,run_store)
    selected=analysis.show_result(analysis_id,analysis_store);a=selected['record'];r=imported['record']
    if a['run_id']!=run_id: raise ValueError('Analysis belongs to a different run')
    if Path(a['run_store']).resolve()!=Path(run_store).resolve(): raise ValueError('Analysis belongs to a different run store')
    if imported['snapshot_integrity']!='match' or selected['freshness']!='current':
        raise ValueError('Run or analysis is stale/unavailable; run analysis again before delivery')
    before=analysis.state(run_id,run_store)[1]
    analysis_path=Path(analysis_store)/analysis_id/'record.json';analysis_hash=sha(analysis_path)
    did='delivery-'+uuid.uuid4().hex;output=Path(output);output.mkdir(parents=True,exist_ok=True)
    destination=safe_path(output,did);archive=output/(did+'.zip')
    if destination.exists() or archive.exists():raise FileExistsError('Delivery already exists')
    staging=output/('.freezing-'+uuid.uuid4().hex);staging.mkdir(exist_ok=False)
    source=Path(run_store)/run_id
    for e in r['files']:
        if e['state']=='present':
            target=safe_path(staging,'materials/'+e['path']);target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(runs.regular(safe_path(source,e['path'])),target)
            if sha(target)!=e['sha256']:raise ValueError('Input changed while freezing')
    shutil.copyfile(runs.regular(source/'run.json'),staging/'run-record.json')
    shutil.copyfile(runs.regular(analysis_path),staging/'analysis-record.json')
    if sha(staging/'analysis-record.json')!=analysis_hash:raise ValueError('Analysis changed while freezing')
    atomic_new(staging/'configs/strategy.json',r['strategy']['parameters'])
    atomic_new(staging/'configs/execution.json',r['execution_config'])
    atomic_new(staging/'reports/diagnostic.json',a['diagnostic'])
    atomic_new(staging/'reports/replay.json',a['replay'])
    audit=dict(schema_version='group27.run-audit-material.v1',run_id=run_id,analysis_id=analysis_id,
               native_run_id=r['native_run_id'],strategy=r['strategy'],provenance=r['provenance'],
               source_completeness=r['source_completeness'],file_states=r['files'],
               support=a.get('support'),diagnostic=a['diagnostic'],replay=a['replay'],account=a.get('account'),
               analysis_input_fingerprint=a['input_fingerprint'],analysis_completed_at=a['completed_at'],
               analysis_freshness_at_freeze='current',
               computation_status='verified_within_supported_model' if a['diagnostic']['status']==a['replay']['status']=='pass' else 'limited',
               full_audit_status='not_claimed',registration_status='not_registered_by_this_workflow',
               limitations=['Historical source/build identity is unchanged; no chain lookup or registration.',
                            'This is frozen historical analysis evidence; no receiver-side replay was executed.',
                            'Received scripts and executables are exhibits, never trusted tools.'])
    atomic_new(staging/'audit-material.json',audit)
    manifest=dict(schema_version=SCHEMA,delivery_id=did,run_id=run_id,analysis_id=analysis_id,
                  created_at=now(),computation_status=audit['computation_status'],full_audit_status='not_claimed',
                  files=inventory(staging))
    atomic_new(staging/'delivery-manifest.json',manifest)
    digest=sha(staging/'delivery-manifest.json')
    if verify(staging,digest)['status']!='pass':raise ValueError('Frozen delivery verification failed')
    if (analysis.state(run_id,run_store)[1]!=before or sha(analysis_path)!=analysis_hash or
            analysis.show_result(analysis_id,analysis_store)['freshness']!='current'):
        raise ValueError('Inputs or analysis changed during delivery')
    # Publish unique immutable versions; incomplete staging is not a successful delivery.
    staging.rename(destination)
    zip_temp=output/('.zip-'+uuid.uuid4().hex)
    with zipfile.ZipFile(zip_temp,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        for rel in files_under(destination):z.write(destination/rel,rel)
    with zipfile.ZipFile(zip_temp) as z:
        if z.testzip() is not None:raise ValueError('ZIP integrity error')
    if archive.exists():raise FileExistsError('ZIP already exists')
    zip_temp.rename(archive)
    return dict(status='created',delivery_id=did,run_id=run_id,analysis_id=analysis_id,
                directory=str(destination),zip=str(archive),zip_sha256=sha(archive),manifest_sha256=digest,
                computation_status=audit['computation_status'],diagnostic=a['diagnostic']['status'],
                replay=a['replay']['status'],provenance=r['provenance'],full_audit_status='not_claimed',
                note='Keep this manifest digest independently; ZIP verification alone does not authenticate the sender')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-store',type=Path,default=runs.STORE)
    parser.add_argument('--analysis-store',type=Path,default=analysis.STORE)
    parser.add_argument('--output',type=Path,default=STORE)
    sub=parser.add_subparsers(dest='action',required=True)
    p=sub.add_parser('create');p.add_argument('--run-id',required=True);p.add_argument('--analysis-id',required=True)
    p=sub.add_parser('verify');p.add_argument('--directory',type=Path,required=True);p.add_argument('--expected-sha256')
    args=parser.parse_args()
    try:
        result=create(args.run_id,args.analysis_id,args.run_store,args.analysis_store,args.output) if args.action=='create' else verify(args.directory,args.expected_sha256)
        print(json.dumps(result,ensure_ascii=False,indent=2));return 1 if result['status']=='fail' else 0
    except (OSError,ValueError,KeyError,TypeError) as e:
        print(json.dumps(dict(status='error',type=type(e).__name__,message=str(e))));return 1


if __name__=='__main__':raise SystemExit(main())
