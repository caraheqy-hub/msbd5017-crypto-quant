"""Check the six source fingerprints recorded in existing v2 audit packages.

Read-only: no supplied code execution, network, wallet or package rewriting.
"""
import argparse
import json
from pathlib import Path

from review_workflow import CASES, ROOT, read_json, sha, verify_sources


def source_entries(case, package):
    if case not in CASES:
        raise ValueError('Unsupported case')
    if package.get('schema') != 'msbd5017.audit.v2':
        raise ValueError('Unsupported audit schema')
    if package.get('experiment', {}).get('name') != case:
        raise ValueError('Package case does not match selected case')
    # v2 records most hashes without paths. Bind them to this known layout,
    # never to arbitrary paths supplied by an imported package.
    provenance = package.get('provenance', {})
    fields = [
        ('data', 'final_project/input/btc_eth_daily.parquet', package.get('data', {}).get('sha256')),
        ('ledger', f'final_project/input/ledgers/{case}.parquet', provenance.get('ledger_sha256')),
        ('indicator_config', f'final_project/input/ledgers/{case}.yaml', provenance.get('indicator_config_sha256')),
        ('engine_config', 'final_project/input/ledgers/engine_config.yaml', provenance.get('engine_config_sha256')),
        ('strategy_source', 'final_project/input/ledgers/strategy_search.go', provenance.get('strategy_source_sha256')),
        ('builder', 'final_project/build_cases.py', provenance.get('builder_sha256')),
    ]
    return [dict(name=name, path=path, sha256=digest) for name, path, digest in fields]


def check_case(case, source_root=ROOT, package_root=ROOT):
    if case not in CASES:
        raise ValueError('Unsupported case')
    package_path = package_root / f'final_project/cases/{case}/audit_package.json'
    package = read_json(package_path)
    results = []
    for entry in source_entries(case, package):
        expected = entry['sha256']
        if expected is None:
            item = dict(path=entry['path'], status='not_declared',
                        expected_sha256=None, actual_sha256=None)
        elif not isinstance(expected, str):
            raise ValueError('Invalid SHA-256 value')
        else:
            try:
                item = verify_sources(source_root, {'files': [entry]})['files'][0]
            except OSError as error:
                item = dict(path=entry['path'], status='unreadable',
                            expected_sha256=expected, actual_sha256=None, error=str(error))
        results.append(dict(name=entry['name'], **item))
    return dict(case=case, status='pass' if all(x['status'] == 'match' for x in results) else 'fail',
                package_sha256=sha(package_path), files=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', choices=(*CASES, 'all'), default='all')
    parser.add_argument('--source-root', type=Path, default=ROOT,
                        help='Root containing source files in repository layout; useful for checking copies')
    parser.add_argument('--json', action='store_true', help='Print machine-readable report')
    args = parser.parse_args()
    cases = CASES if args.case == 'all' else (args.case,)
    results = []
    for case in cases:
        try:
            results.append(check_case(case, args.source_root.resolve()))
        except (OSError, ValueError, KeyError, TypeError) as error:
            results.append(dict(case=case, status='error', error=str(error)))
    report = dict(schema='group27.case-source-check.v1', cases=results,
                  scope='Source bytes only; package trust, live chain and calculation checks are separate.')
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for result in results:
            print(f"[{result['case']}] {result['status'].upper()}")
            for item in result.get('files', []):
                print(f"  {item['status'].upper():12} {item['path']}")
            if 'error' in result:
                print('  ' + result['error'])
        print('Read-only source check. No calculation or live-chain verification performed.')
    return 0 if all(x['status'] == 'pass' for x in results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
