"""Fixed-case local review UI. No signing or transaction endpoints."""
import argparse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
import sys
import uuid

from review_workflow import ROOT, CASES, read_json, sha
from verify_case_sources import check_case
from verify_case_sources import source_entries

LOCK = threading.Lock()
LOADED_SERVER_SHA256 = sha(Path(__file__))


def replay_check():
    started = now()
    result = dict(started_at=started, cases=[dict(case=c, status='not_run') for c in CASES])
    checks = [check_case(c) for c in CASES]
    if any(c['status'] != 'pass' for c in checks):
        return dict(result, status='blocked', finished_at=now(), detail='来源检查未通过，请先检查缺失或变化的配套文件。')
    script = 'final_project/independent_replay.py'
    approved = read_json(ROOT / 'config/review-sources.json')['files']
    expected = next((e['sha256'] for e in approved if e['path'] == script), None)
    if expected is None or sha(ROOT / script) != expected:
        return dict(result, status='blocked', finished_at=now(), detail='复算程序与可信清单不符，未执行。')
    paths = {script}
    for case in CASES:
        package = f'final_project/cases/{case}/audit_package.json'
        paths.add(package)
        paths.update(e['path'] for e in source_entries(case, read_json(ROOT / package)))
    before = {p: sha(ROOT / p) for p in paths}
    run_dir = ROOT / 'build/review-replays' / uuid.uuid4().hex
    for p in paths:
        target = run_dir / p
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / p, target)
        if sha(target) != before[p]:
            return dict(result, status='inputs_changed', finished_at=now(), detail='复制输入时文件发生变化，请重试。')
    try:
        run = subprocess.run([sys.executable, '-X', 'utf8', str(run_dir / script)], cwd=run_dir,
                             stdin=subprocess.DEVNULL, capture_output=True, encoding='utf-8', errors='replace', timeout=120)
        (run_dir / 'replay.log').write_text(run.stdout + run.stderr, encoding='utf-8')
        if any(not (ROOT / p).is_file() or sha(ROOT / p) != digest for p, digest in before.items()):
            return dict(result, status='inputs_changed', finished_at=now(), detail='运行期间原始输入改变，请重试。')
        if run.returncode:
            return dict(result, status='failed', finished_at=now(), detail=(run.stdout + run.stderr)[-5000:])
        output = read_json(run_dir / 'final_project/cases/independent_validation.json')
        if [c['case'] for c in output['cases']] != list(CASES):
            raise ValueError('Unexpected replay result cases')
        result['cases'] = [dict(c, status='pass', package_sha256=before[f"final_project/cases/{c['case']}/audit_package.json"]) for c in output['cases']]
        result.update(status='pass', finished_at=now(), script_sha256=before[script],
                      limitation=output['limitation'], report_path=str(run_dir / 'report.json'))
        (run_dir / 'report.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        return result
    except subprocess.TimeoutExpired:
        return dict(result, status='timeout', finished_at=now(), detail='复算超时，未确认任何案例通过。')


def now():
    return datetime.now(timezone.utc).isoformat()


def overview(case):
    folder = ROOT / f'final_project/cases/{case}'
    package = folder / 'audit_package.json'
    diagnostic = next(x for x in read_json(ROOT / 'final_project/diagnostics/return_diagnostics.json')['cases'] if x['case'] == case)
    bound = (diagnostic['audit_sha256'] == sha(package) and
             diagnostic['daily_sha256'] == sha(folder / 'regime_daily.csv'))
    contents = read_json(package)
    provenance = contents.get('provenance', {})
    manifest_path = ROOT / 'vendor/argo-fixes/manifest.json'
    manifest = read_json(manifest_path)
    versions = dict(
        historical_engine_commit=provenance.get('engine_commit_reported'),
        historical_engine_status=provenance.get('engine_commit_status'),
        historical_source_run=provenance.get('source_run'),
        source_hashes={k: v for k, v in provenance.items() if k.endswith('_sha256')},
        data_sha256=contents.get('data', {}).get('sha256'),
        handoff_baseline=manifest['baseline_commit'],
        handoff_manifest_sha256=sha(manifest_path),
        handoff_file_count=len(manifest['files']),
        native_run_id=None,
        note='Historical package and current handoff are different provenance records; baseline alone does not identify the patched engine. No build verification performed by this page.')
    return dict(case=case, experiment=contents['experiment'], versions=versions, package_sha256=sha(package),
                diagnostics=diagnostic if bound else None, diagnostics_status='saved_inputs_match' if bound else 'stale',
                calculation_status='not_run', loaded_at=now())


def chain_check(case, root=None, isolated=False):
    root = root or ROOT
    package = root / f'final_project/cases/{case}/audit_package.json'
    proof_path = root / f'proofs/chainlab/{case}.proof.json'
    result = dict(case=case, checked_at=now(), package_sha256=sha(package), publisher_status='not_confirmed')
    if not proof_path.exists():
        return dict(result, status='not_registered')
    proof = read_json(proof_path)
    trust = read_json(root / 'scripts/chainlab-manifest.json')
    result['proof'] = ({k: proof.get(k) for k in ('schema', 'chain_id', 'genesis_hash', 'contract_address', 'record_id', 'transaction_hash', 'block_number', 'block_hash', 'submitter', 'sha256')} if isolated else proof)
    for field, expected in [('chain_id', trust['chain_id']), ('genesis_hash', trust['genesis_hash']),
                            ('contract_address', trust['contract_address']), ('submitter', trust['expected_account'])]:
        if str(proof.get(field, '')).lower() != str(expected).lower():
            return dict(result, status='publisher_untrusted' if field == 'submitter' else 'configuration_mismatch', detail=f'Unexpected {field}')
    if result['package_sha256'] != trust['packages'][case] or proof['sha256'].removeprefix('0x').lower() != result['package_sha256']:
        return dict(result, status='version_mismatch')
    bun = shutil.which('bun')
    if not bun:
        return dict(result, status='tool_error', detail='Bun is not installed or not on PATH')
    env = {k: v for k, v in os.environ.items() if not k.startswith('AUDIT_')}
    if isolated:
        from unified_audit import clean_env
        env = clean_env()
    env['AUDIT_CASE'] = case
    node = shutil.which('node') if isolated else None
    if isolated and not node:
        return dict(result, status='tool_error', detail='Node.js is required for the isolated Hardhat verifier')
    command = ([node, str(ROOT / 'node_modules/hardhat/dist/src/cli.js'), 'run', '--no-compile',
                'scripts/verify-chainlab.ts', '--network', 'chainlab'] if isolated else [bun, 'run', 'chainlab:verify'])
    try:
        run = subprocess.run(command, cwd=root, env=env,
                             stdin=subprocess.DEVNULL, capture_output=True, text=True,
                             encoding='utf-8', errors='replace', timeout=55)
    except subprocess.TimeoutExpired:
        return dict(result, status='network_unavailable', detail='Read-only verification timed out')
    output = run.stdout + run.stderr
    if sha(package) != result['package_sha256'] or read_json(proof_path) != proof:
        return dict(result, status='inputs_changed', detail='Files changed during verification; retry')
    if run.returncode == 0 and 'CHAINLAB VERIFICATION PASSED' in output:
        return dict(result, status='pass', publisher_status='matches_configured_account')
    if 'hhe904' in output.lower() and isolated:
        status = 'tool_error'
    elif any(s in output.lower() for s in ('timeout', 'enotfound', 'econn', 'fetch failed', 'socket', 'hhe904')):
        status = 'network_unavailable'
    elif any(s in output for s in ('fingerprint mismatch', 'does not match', 'Wrong ', 'registry missing', 'Registry contract missing')):
        status = 'verification_failed'
    else:
        status = 'tool_error'
    return dict(result, status=status, detail=('Read-only chain verifier returned ' + status if isolated else output[-5000:]))


class Handler(BaseHTTPRequestHandler):
    def send(self, status, data, mime='application/json; charset=utf-8'):
        payload = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(payload)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(payload)

    def allowed(self):
        return self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'

    def do_GET(self):
        if not self.allowed():
            return self.send(403, {'error': 'Local host only'})
        try:
            if self.path == '/':
                return self.send(200, (ROOT / 'final_project/workbench.html').read_bytes(), 'text/html; charset=utf-8')
            if self.path == '/legacy':
                return self.send(200, (ROOT / 'final_project/review_page.html').read_bytes(), 'text/html; charset=utf-8')
            if self.path in ('/workbench.js','/workbench.css','/workbench-i18n.js'):
                return self.send(200,(ROOT/'final_project'/self.path[1:]).read_bytes(),
                                 'text/javascript; charset=utf-8' if self.path.endswith('.js') else 'text/css; charset=utf-8')
            if self.path.startswith('/api/workbench/'):
                import workbench_api as wb
                resource=self.path.removeprefix('/api/workbench/')
                if resource.startswith('review-package/'):
                    return self.send(200,wb.review_package_download(resource.removeprefix('review-package/')),'application/zip')
                if resource.startswith('proof-download/'):
                    return self.send(200,wb.proof_download(resource.removeprefix('proof-download/')),'application/json; charset=utf-8')
                if resource.startswith('download/'):
                    from research_delivery import valid_id
                    did=valid_id(resource.removeprefix('download/'))
                    return self.send(200,(ROOT/'build/run-deliveries'/(did+'.zip')).read_bytes(),'application/zip')
                return self.send(200,wb.get(resource))
            if self.path == '/api/deliveries':
                from delivery_review import list_deliveries
                return self.send(200, list_deliveries())
            if self.path.startswith('/api/delivery/'):
                from delivery_review import delivery_overview
                return self.send(200, delivery_overview(self.path.removeprefix('/api/delivery/')))
            if self.path.startswith('/api/delivery-record/'):
                from delivery_review import delivery_record
                return self.send(200, delivery_record(self.path.removeprefix('/api/delivery-record/')))
            if self.path.startswith('/api/audits/'):
                from unified_audit import list_records
                case = self.path.removeprefix('/api/audits/')
                if case not in CASES:
                    return self.send(404, {'error': 'Unknown case'})
                return self.send(200, list_records(case))
            if self.path.startswith('/api/audit-record/'):
                from unified_audit import view_record
                audit_id = self.path.removeprefix('/api/audit-record/')
                return self.send(200, view_record(audit_id))
            for case in CASES:
                if self.path == f'/api/case/{case}':
                    return self.send(200, overview(case))
                if self.path == f'/diagnostic/{case}.png':
                    return self.send(200, (ROOT / f'final_project/diagnostics/{case}_diagnostic_demo.png').read_bytes(), 'image/png')
            return self.send(404, {'error': 'Unknown route'})
        except FileNotFoundError:
            return self.send(404, {'error': 'Requested file or record not found'})
        except ValueError:
            return self.send(400, {'error': 'Invalid request or data'})
        except (OSError, KeyError, StopIteration, TypeError):
            return self.send(500, {'error': 'Unable to read requested data'})

    def do_POST(self):
        origin = f'http://127.0.0.1:{self.server.server_port}'
        if not self.allowed() or self.headers.get('Origin') != origin or self.headers.get('X-Review-Request') != '1':
            return self.send(403, {'error': 'Same-origin review requests only'})
        if self.path.startswith('/api/workbench/'):
            try:
                if self.headers.get('Transfer-Encoding') or self.headers.get('Content-Type')!='application/json':
                    return self.send(400,{'error':'Expected bounded JSON'})
                length=int(self.headers.get('Content-Length','0'))
                if not 0<length<=16384:return self.send(400,{'error':'Invalid request size'})
                import workbench_api as wb
                data=json.loads(self.rfile.read(length))
                return self.send(202,wb.start(self.path.removeprefix('/api/workbench/'),data,LOCK))
            except BlockingIOError:return self.send(409,{'error':'Another operation is running'})
            except (OSError,ValueError,KeyError,TypeError):return self.send(400,{'error':'Invalid selection or request'})
        if self.headers.get('Transfer-Encoding') or self.headers.get('Content-Length', '0') != '0':
            return self.send(400, {'error': 'Review actions take no request body'})
        parts = self.path.split('/')
        is_replay = self.path == '/api/replay/all'
        is_delivery = len(parts) == 5 and parts[1:3] == ['api', 'delivery-audit'] and parts[4] in CASES
        if is_delivery:
            from research_delivery import valid_id
            try:
                valid_id(parts[3])
            except ValueError:
                return self.send(400, {'error': 'Invalid delivery ID'})
        if not is_replay and not is_delivery and (len(parts) != 4 or parts[1] != 'api' or parts[2] not in ('sources', 'chain', 'audit') or parts[3] not in CASES):
            return self.send(404, {'error': 'Unknown action'})
        if not LOCK.acquire(blocking=False):
            return self.send(409, {'error': 'Another check is running; please retry'})
        try:
            if is_delivery:
                from delivery_review import audit_delivery
                result = audit_delivery(parts[3], parts[4])
            elif is_replay:
                result = replay_check()
            else:
                case = parts[3]
                if parts[2] == 'audit':
                    from unified_audit import run_audit
                    result = run_audit(case)
                else:
                    result = (dict(check_case(case), checked_at=now()) if parts[2] == 'sources' else chain_check(case))
            return self.send(200, result)
        except BlockingIOError:
            return self.send(409, {'error': 'Another full audit is running'})
        except (OSError, ValueError, KeyError, TypeError):
            return self.send(500, {'error': 'Check could not complete; inspect local audit records'})
        finally:
            LOCK.release()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    print(f'Local review: http://127.0.0.1:{args.port} (read-only checks)', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
