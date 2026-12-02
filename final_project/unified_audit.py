"""Immutable local audit records. No signing or supplied-package code execution."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import threading
import uuid
from datetime import datetime, timezone

from review_workflow import ROOT, CASES, read_json, sha, safe_path
from verify_case_sources import check_case, source_entries

STORE = ROOT / 'build/audit-records'
RUN_LOCK = threading.Lock()
ACTIVE = set()
LOADED_MODULE_SHA256 = sha(Path(__file__))
ID_PATTERN = re.compile(r'audit-[0-9a-f]{32}\Z')
PROGRAMS = ('final_project/independent_replay.py', 'scripts/verify-chainlab.ts',
            'scripts/audit-tools.ts', 'scripts/chainlab-tools.ts', 'hardhat.config.ts', 'package.json', 'bun.lock')
CONTEXT = ('final_project/delivery_registration.py', 'scripts/delivery-registrations.json', 'scripts/delivery-tools.ts', 'scripts/verify-delivery.ts', 'final_project/delivery_review.py', 'final_project/research_delivery.py', 'config/audit-record.schema.json', 'config/review-sources.json', 'scripts/chainlab-manifest.json', 'tsconfig.json',
           'requirements.txt', 'requirements-demo.txt', 'final_project/unified_audit.py',
           'final_project/review_server.py', 'final_project/review_workflow.py',
           'final_project/verify_case_sources.py')


def now():
    return datetime.now(timezone.utc).isoformat()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')


def fingerprint(manifest):
    return hashlib.sha256(canonical(manifest)).hexdigest()


def atomic_new(path, value):
    """Flush a complete temporary file, atomically publish without replacing any destination."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.parent / ('.tmp-' + uuid.uuid4().hex)
    try:
        with temp.open('xb') as f:
            f.write(canonical(value) + b'\n')
            f.flush()
            os.fsync(f.fileno())
        os.link(temp, path)  # fails if destination exists; same filesystem
    finally:
        temp.unlink(missing_ok=True)


def environment():
    versions = {}
    for name in ('numpy', 'pandas', 'pyarrow'):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    return dict(python=platform.python_version(), implementation=platform.python_implementation(),
                platform=platform.system(), machine=platform.machine(), python_packages=versions,
                engine_build_identity='not_verified', installed_dependency_bytes='not_verified')


def inspect_file(root, rel, **extra):
    item = dict(path=rel, **extra)
    try:
        path = safe_path(root, rel)
        item.update(state='present', sha256=sha(path))
    except FileNotFoundError:
        item.update(state='missing', sha256=None)
    except (OSError, ValueError):
        item.update(state='unreadable', sha256=None)
    return item


def capture_manifest(root, case):
    if case not in CASES:
        raise ValueError('Unsupported case')
    entries = {}
    for c in CASES:  # replay algorithm reads ALL three cases
        rel = f'final_project/cases/{c}/audit_package.json'
        entries[rel] = inspect_file(root, rel, role='audit_package', case_id=c)
        try:
            package = read_json(safe_path(root, rel))
            sources = source_entries(c, package)
        except (OSError, ValueError, KeyError, TypeError):
            sources = source_entries(c, {'schema': 'msbd5017.audit.v2', 'experiment': {'name': c}})
        for source in sources:
            rel = source['path']
            # shared sources retain all declaration expectations
            if rel not in entries:
                entries[rel] = inspect_file(root, rel, role='source', declarations=[])
            entries[rel]['declarations'].append(dict(case_id=c, name=source['name'],
                declaration='declared' if source['sha256'] is not None else 'not_declared', expected_sha256=source['sha256']))
    proof = f'proofs/chainlab/{case}.proof.json'
    for rel in (*PROGRAMS, *CONTEXT, proof):
        entries[rel] = inspect_file(root, rel, role='proof' if rel == proof else 'program_or_configuration')
    for rel in ('run-manifest.json', 'delivery-manifest.json', 'review-delivery-binding.json'):
        if (root / rel).exists():
            entries[rel] = inspect_file(root, rel, role='delivery_binding')
    binding_path=root/'review-delivery-binding.json'
    registration_path=root/'scripts/delivery-registrations.json'
    if binding_path.is_file() and registration_path.is_file():
        delivery_id=read_json(binding_path)['delivery_id']
        plan=read_json(registration_path).get('deliveries',{}).get(delivery_id)
        if plan:
            for rel in (plan['proof_path'],plan['proof_path']+'.pending.json'):
                entries[rel]=inspect_file(root,rel,role='external_delivery_receipt')
    # ABI/type metadata consumed by getContractAt; additions/removals also change identity.
    artifact_dir = root / 'artifacts'
    for path in sorted(artifact_dir.rglob('*.json')) if artifact_dir.exists() else []:
        rel = path.relative_to(root).as_posix()
        entries[rel] = inspect_file(root, rel, role='compiled_artifact')
    entries['node_modules/hardhat/dist/src/cli.js'] = inspect_file(root, 'node_modules/hardhat/dist/src/cli.js', role='installed_dependency_metadata')
    for name in ('hardhat', 'ethers', '@nomicfoundation/hardhat-ethers', '@nomicfoundation/hardhat-toolbox-mocha-ethers'):
        rel = f'node_modules/{name}/package.json'
        entries[rel] = inspect_file(root, rel, role='installed_dependency_metadata')
    return dict(scope='three_case_replay_and_selected_case_chain', case_id=case,
                replay_cases=list(CASES), files=[entries[p] for p in sorted(entries)], environment=environment())


def approved(snapshot, paths):
    try:
        allowed = {x['path']: x['sha256'] for x in read_json(snapshot / 'config/review-sources.json')['files']}
        return all(allowed.get(p) == sha(snapshot / p) for p in paths)
    except (OSError, ValueError, KeyError, TypeError):
        return False


def snapshot_inputs(root, destination, manifest):
    for entry in manifest['files']:
        if entry['state'] != 'present' or entry['role'] == 'installed_dependency_metadata':
            continue
        source = safe_path(root, entry['path'])
        target = destination / entry['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        if sha(target) != entry['sha256']:
            raise ValueError('Inputs changed while copying snapshot')


def clean_env():
    # No wallet, API key, PYTHONPATH, NODE_OPTIONS or AUDIT_* inherited.
    return {k: v for k, v in os.environ.items() if k.upper() in
            ('PATH', 'SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP', 'HOME', 'USERPROFILE', 'LOCALAPPDATA', 'APPDATA')}


def replay_snapshot(snapshot, case):
    if not approved(snapshot, ('final_project/independent_replay.py',)):
        return dict(status='blocked', reason='Replay program is not approved')
    try:
        r = subprocess.run([sys.executable, '-I', '-X', 'utf8', str(snapshot / 'final_project/independent_replay.py')],
                           cwd=snapshot, env=clean_env(), stdin=subprocess.DEVNULL,
                           capture_output=True, encoding='utf-8', errors='replace', timeout=120)
    except subprocess.TimeoutExpired:
        return dict(status='timeout', reason='Independent replay exceeded 120 seconds')
    if r.returncode:
        return dict(status='failed', reason='Independent replay failed; no calculation pass claimed', exit_code=r.returncode)
    # Existing replay validates ledger + NAV, but does not compare package.trades.
    # Bind packaged trades to that independently validated ledger without changing simulation.
    import math
    import pandas as pd
    for c in CASES:
        package = read_json(snapshot / f'final_project/cases/{c}/audit_package.json')
        ledger = pd.read_parquet(snapshot / f'final_project/input/ledgers/{c}.parquet')
        ledger['timestamp'] = pd.to_datetime(ledger.executed_at, utc=True)
        ledger = ledger.sort_values('timestamp', kind='stable').reset_index(drop=True)
        trades = package.get('trades', [])
        if len(trades) != len(ledger):
            return dict(status='failed', reason='Packaged trade count differs from independently replayed ledger')
        for trade, (_, row) in zip(trades, ledger.iterrows()):
            if (trade.get('day'), trade.get('symbol'), trade.get('side')) != (row.timestamp.strftime('%Y-%m-%d'), row.symbol, row.order_type):
                return dict(status='failed', reason='Packaged trade identity/order differs from independently replayed ledger')
            for key, column in [('qty','executed_qty'), ('price','executed_price'), ('fee','commission'), ('cash_after','balance')]:
                value = float(trade[key])
                if not math.isfinite(value) or abs(value-float(row[column])) > 1e-7:
                    return dict(status='failed', reason='Packaged trade values differ from independently replayed ledger')
    output = read_json(snapshot / 'final_project/cases/independent_validation.json')
    if [x['case'] for x in output['cases']] != list(CASES):
        return dict(status='error', reason='Unexpected replay output')
    return dict(status='pass', selected_case=next(x for x in output['cases'] if x['case'] == case),
                all_cases=output['cases'], limitation=output['limitation'])


def chain_snapshot(snapshot, case):
    # Reuse existing trusted-network/proof/event validator, running from the snapshot.
    from review_server import chain_check
    if not approved(snapshot, PROGRAMS):
        return dict(status='blocked', reason='Chain verifier or configuration program is not approved')
    return chain_check(case, root=snapshot, isolated=True)


def summarize(record):
    statuses = [record[k]['status'] for k in ('source_check', 'replay_check', 'blockchain_check')]
    if not record.get('inputs_stable', False):
        return 'unable_to_complete'
    if any(s in ('fail', 'failed', 'version_mismatch', 'verification_failed', 'publisher_untrusted', 'configuration_mismatch') for s in statuses):
        return 'failed'
    if all(s == 'pass' for s in statuses):
        return 'passed'
    if any(s == 'pass' for s in statuses):
        return 'partial'
    return 'unable_to_complete'


def validate_id(audit_id):
    if not isinstance(audit_id, str) or not ID_PATTERN.fullmatch(audit_id):
        raise ValueError('Invalid audit ID')
    return audit_id


def run_audit(case, root=ROOT, store=None, replay_runner=None, chain_runner=None, source_guard=None):
    if case not in CASES:
        raise ValueError('Unsupported case')
    if not RUN_LOCK.acquire(blocking=False):
        raise BlockingIOError('Another full audit is running')
    store = store or STORE
    audit_id = 'audit-' + uuid.uuid4().hex
    folder = safe_path(store, audit_id)
    record = dict(schema_version='group27.audit-record.v1', audit_id=audit_id, case_id=case,
                  started_at=now(), completed_at=None, audit_package_sha256=None,
                  input_manifest=None, input_fingerprint=None, inputs_stable=False,
                  overall_status='running', evidence_references=[], errors=[],
                  blockchain_observation='Historical observation only; not a current RPC availability claim')
    for key in ('source_check', 'replay_check', 'blockchain_check'):
        record[key] = dict(status='not_run', started_at=None, completed_at=None, objects=[], evidence=[])
    ACTIVE.add(audit_id)
    sequence = 0
    def checkpoint():
        nonlocal sequence
        atomic_new(folder / f'event-{sequence:04d}.json', record)
        sequence += 1
    def step(key, action, objects):
        record[key].update(status='running', started_at=now(), objects=objects)
        checkpoint()
        try:
            result = action()
        except subprocess.TimeoutExpired:
            result = dict(status='timeout', reason='Check timed out')
        except Exception as error:
            result = dict(status='error', reason='Check could not complete', error_type=type(error).__name__)
        record[key].update(result, completed_at=now())
        if result['status'] != 'pass':
            record['errors'].append(dict(check=key, code=result['status'], message=result.get('reason', result.get('detail', 'Check did not pass'))))
        atomic_new(folder / f'{key}.json', record[key])
        record[key]['evidence'] = [f'{key}.json']
        record['evidence_references'].append(f'{key}.json')
        checkpoint()
    try:
        folder.mkdir(parents=True, exist_ok=False)
        checkpoint()  # durable running journal before hashing/copying
        manifest = capture_manifest(root, case)
        record.update(input_manifest=manifest, input_fingerprint=fingerprint(manifest))
        record['audit_package_sha256'] = next(x['sha256'] for x in manifest['files'] if x['path'] == f'final_project/cases/{case}/audit_package.json')
        checkpoint()
        import review_server
        record['implementation_identity'] = dict(unified_audit_sha256=LOADED_MODULE_SHA256, review_server_sha256=review_server.LOADED_SERVER_SHA256)
        if sha(Path(__file__)) != LOADED_MODULE_SHA256 or sha(Path(review_server.__file__)) != review_server.LOADED_SERVER_SHA256:
            raise RuntimeError('Server code changed; restart required')
        snapshot = folder / 'snapshot'
        snapshot_inputs(root, snapshot, manifest)
        objects = [x['path'] for x in manifest['files']]
        def sources():
            results = []
            for c in CASES:
                try:
                    checked = check_case(c, source_root=snapshot, package_root=snapshot)
                    for item in checked.get('files', []):
                        if 'error' in item:
                            item['error'] = 'Source file could not be read'
                    results.append(checked)
                except (OSError, ValueError, KeyError, TypeError):
                    results.append(dict(case=c, status='error', reason='Package/source declaration is unavailable or invalid'))
            guard = source_guard() if source_guard else {'status': 'pass'}
            if source_guard:
                record['source_check']['delivery_fingerprint'] = guard.get('fingerprint')
                record['source_check']['delivery_manifest_sha256'] = guard.get('manifest_sha256')
            if guard['status'] != 'pass':
                results.append(dict(case='delivery_materials', status='fail', integrity=guard))
            return dict(status='pass' if all(x['status'] == 'pass' for x in results) else 'fail', cases=results,
                        reason=None if all(x['status'] == 'pass' for x in results) else 'Source prerequisites failed for shared three-case replay')
        step('source_check', sources, objects)
        step('replay_check', lambda: (replay_runner or replay_snapshot)(snapshot, case)
             if record['source_check']['status'] == 'pass' else dict(status='blocked', reason='Source prerequisites failed'), objects)
        step('blockchain_check', lambda: (chain_runner or chain_snapshot)(snapshot, case),
             [f'final_project/cases/{case}/audit_package.json', f'proofs/chainlab/{case}.proof.json', 'scripts/chainlab-manifest.json', *PROGRAMS])
        if source_guard:
            final_guard = source_guard()
            record['delivery_materials_stable'] = final_guard['status'] == 'pass' and final_guard.get('fingerprint') == record['source_check'].get('delivery_fingerprint') and final_guard.get('manifest_sha256') == record['source_check'].get('delivery_manifest_sha256')
        record['inputs_stable'] = fingerprint(capture_manifest(root, case)) == record['input_fingerprint']
        # Also detect modifications to the isolated inputs by an executing tool.
        record['snapshot_stable'] = all(x['state'] != 'present' or x['role'] == 'installed_dependency_metadata' or inspect_file(snapshot, x['path'])['sha256'] == x['sha256'] for x in manifest['files'])
        record['inputs_stable'] &= record['snapshot_stable']
        record['inputs_stable'] &= record.get('delivery_materials_stable', True)
        record['inputs_stable'] &= not any(record[k]['status'] == 'inputs_changed' for k in ('source_check', 'replay_check', 'blockchain_check'))
        if not record['inputs_stable']:
            record['errors'].append(dict(code='inputs_changed', message='Inputs changed during audit; rerun required'))
        record['overall_status'] = summarize(record)
    except BaseException as error:
        record['errors'].append(dict(code='interrupted' if not isinstance(error, Exception) else 'audit_error', error_type=type(error).__name__, message='Audit interrupted or snapshot unavailable; check file access and restart after code edits'))
        record['overall_status'] = 'interrupted' if not isinstance(error, Exception) else 'unable_to_complete'
    finally:
        try:
            record['completed_at'] = now()
            for key in ('source_check', 'replay_check', 'blockchain_check'):
                if record[key]['status'] == 'running':
                    record[key].update(status='interrupted', completed_at=now())
            atomic_new(folder / 'record.json', record)
        finally:
            ACTIVE.discard(audit_id)
            RUN_LOCK.release()
    return view_record(audit_id, root=root, store=store)


def load_record(audit_id, store):
    folder = safe_path(store, validate_id(audit_id))
    if (folder / 'record.json').is_file():
        return read_json(folder / 'record.json')
    events = sorted(folder.glob('event-*.json'))
    if not events:
        raise FileNotFoundError('Audit record not found')
    record = read_json(events[-1])
    if audit_id not in ACTIVE:
        record['overall_status'] = 'interrupted'
        record['errors'] = record['errors'] + [dict(code='process_interrupted', message='No terminal record; recovered from immutable journal')]
    return record


def freshness(record, current):
    if record['overall_status'] in ('running', 'interrupted') or not record.get('input_fingerprint'):
        return 'unknown'
    if not record.get('inputs_stable'):
        return 'stale'
    if current is None or any(x['state'] == 'unreadable' for x in current['files']):
        return 'unknown'
    return 'current' if fingerprint(current) == record['input_fingerprint'] else 'stale'


def view_record(audit_id, root=ROOT, store=None, current=None):
    record = load_record(audit_id, store or STORE)
    if current is None:
        try:
            current = capture_manifest(root, record['case_id'])
        except (OSError, ValueError, KeyError, TypeError):
            current = None
    return dict(record=record, freshness=freshness(record, current), freshness_checked_at=now(),
                chain_freshness='not_rechecked', local_record_only=True)


def list_records(case, root=ROOT, store=None):
    if case not in CASES:
        raise ValueError('Unsupported case')
    store = store or STORE
    current = capture_manifest(root, case)  # hash once per explicit request, never periodic metadata-only pass
    result = []
    for folder in store.glob('audit-*'):
        if not ID_PATTERN.fullmatch(folder.name):
            continue
        try:
            record = load_record(folder.name, store)
            if record['case_id'] != case or record.get('source_check', {}).get('delivery_fingerprint'):
                continue
            result.append(dict(audit_id=record['audit_id'], case_id=case, started_at=record['started_at'],
                               completed_at=record['completed_at'], overall_status=record['overall_status'],
                               freshness=freshness(record, current)))
        except (OSError, ValueError, KeyError):
            continue
    return dict(case_id=case, records=sorted(result, key=lambda x: x['started_at'], reverse=True),
                freshness_checked_at=now(), chain_freshness='not_rechecked')
