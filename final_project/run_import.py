"""Import one existing Argo run as data. Never build, replay or execute supplied code."""
import argparse
from datetime import date, datetime
import json
import os
from pathlib import Path
import re
import shutil
import uuid

import yaml
from review_workflow import ROOT, sha, safe_path
from unified_audit import atomic_new, fingerprint, now

STORE = ROOT / 'build/backtest-runs'
ID = re.compile(r'run-[0-9a-f]{32}\Z')
MAX_FILE = 256 * 1024 * 1024
OUTPUTS = {'trades': 'state.db/trades.parquet', 'orders': 'state.db/orders.parquet',
           'marks': 'marks.parquet', 'logs': 'logs.parquet'}


def plain(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, dict):
        if any(not isinstance(k, str) for k in value):
            raise ValueError('Non-string YAML key')
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [plain(v) for v in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise ValueError('Unsupported YAML value')


def regular(path):
    # Reject symlinks and Windows junctions in every ancestor before resolving.
    p = Path(os.path.abspath(path))
    for part in (p, *p.parents):
        if part.is_symlink() or (getattr(part.lstat(), 'st_file_attributes', 0) & 0x400):
            raise ValueError('Linked paths are not accepted')
    if not p.is_file() or p.stat().st_size > MAX_FILE:
        raise ValueError('Expected a regular file within the 256 MiB limit')
    return p


def table_summary(path, time_column):
    """Describe available observations, without reconstructing NAV or executing code."""
    import pandas as pd
    table = pd.read_parquet(path)
    result = dict(rows=len(table), columns=list(table.columns), date_range=None)
    if time_column in table and len(table):
        times = pd.to_datetime(table[time_column], utc=True, errors='raise')
        result['date_range'] = dict(start=times.min().isoformat(), end=times.max().isoformat())
    if 'symbol' in table:
        result['symbols'] = sorted(str(x) for x in table.symbol.dropna().unique())
    return result


def import_run(directory, store=STORE, **materials):
    directory = Path(os.path.abspath(directory))
    stats_path = regular(directory / 'stats.yaml')
    if stats_path.stat().st_size > 2 * 1024 * 1024:
        raise ValueError('stats.yaml exceeds 2 MiB')
    raw_stats_hash = sha(stats_path)
    stats = plain(yaml.safe_load(stats_path.read_text(encoding='utf-8-sig')))
    if not isinstance(stats, list) or not stats or not all(isinstance(s, dict) for s in stats):
        raise ValueError('Expected a nonempty Argo stats list')
    ids = {s.get('id') for s in stats}
    if len(ids) != 1 or not all(isinstance(x, str) and x for x in ids):
        raise ValueError('Select exactly one native run')
    for key in ('strategy', 'strategy_config', 'backtest_config', 'initial_balance', 'portfolio_calculation'):
        if any(s.get(key) != stats[0].get(key) for s in stats):
            raise ValueError('Inconsistent run configuration across stats rows: ' + key)
    # Serialisation also rejects NaN/Infinity and recursive YAML objects before any publication.
    json.dumps(stats, allow_nan=False)
    store = Path(store); store.mkdir(parents=True, exist_ok=True)
    run_id = 'run-' + uuid.uuid4().hex
    destination = safe_path(store, run_id)
    if destination.exists():
        raise FileExistsError('Run already exists')
    staging = store / ('.importing-' + uuid.uuid4().hex)
    staging.mkdir(exist_ok=False)
    entries, originals, issues, table_info = [], [], [], {}

    def capture(role, source, rel):
        if source is None:
            entries.append(dict(role=role, path=rel, state='not_supplied', sha256=None))
            return None
        source = Path(source)
        try:
            source = regular(source)
            digest = sha(source)
            target = safe_path(staging, rel)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            if sha(source) != digest or sha(target) != digest:
                raise ValueError('Input changed while importing')
            entries.append(dict(role=role, path=rel, state='present', sha256=digest,
                                evidence='observed_at_import_not_at_execution'))
            originals.append((source, digest))
            return target
        except FileNotFoundError:
            entries.append(dict(role=role, path=rel, state='missing', sha256=None))
        except PermissionError:
            entries.append(dict(role=role, path=rel, state='unreadable', sha256=None))
        return None

    capture('native_stats', stats_path, 'results/stats.yaml')
    if entries[0]['sha256'] != raw_stats_hash:
        raise ValueError('Stats changed during parsing')
    for role, rel in OUTPUTS.items():
        # Only known outputs under the explicitly selected directory are read.
        # Paths recorded by Argo can point to old locations; never follow them outside it.
        observed = capture(role, directory / rel, 'results/' + rel)
        declared = [s.get(role + '_file_path') for s in stats]
        if observed and role == 'trades':
            try:
                table_info['trades'] = table_summary(observed, 'executed_at')
            except Exception:
                issues.append(dict(role=role, status='unreadable_table'))
        if any(declared):
            issues.append(dict(role=role, status='path_association_unverified',
                               detail='Selected conventional output; historical paths retained in stats only'))
    filenames = {'market_data': 'inputs/market-data.parquet', 'strategy_source': 'inputs/strategy-source.go',
                 'strategy_wasm': 'inputs/strategy.wasm', 'engine_binary': 'inputs/engine-binary'}
    for role, rel in filenames.items():
        observed = capture(role, materials.get(role), rel)
        if observed and role == 'market_data':
            try:
                table_info['market_data'] = table_summary(observed, 'time')
            except Exception:
                issues.append(dict(role=role, status='unreadable_table'))
    config = stats[0].get('strategy_config')
    strategy = stats[0].get('strategy') or {}
    present = {e['role'] for e in entries if e['state'] == 'present'}
    record = dict(schema_version='group27.imported-run.v1', run_id=run_id,
                  native_run_id=next(iter(ids)), imported_at=now(),
                  original_results_directory=str(directory),
                  execution_timestamps=sorted({str(s.get('timestamp')) for s in stats}),
                  strategy=dict(metadata=strategy, name=strategy.get('name') if isinstance(strategy, dict) else None,
                                type=config.get('kind') if isinstance(config, dict) else None,
                                parameters=config),
                  execution_config=stats[0].get('backtest_config'),
                  initial_balance=stats[0].get('initial_balance'),
                  portfolio_calculation=stats[0].get('portfolio_calculation'),
                  statistics=stats, tables=table_info,
                  date_range_scope='Market file observation range and trade timestamps, not verified execution bounds',
                  provenance=dict(source_identity='unverified' if 'strategy_source' in present else 'unknown',
                                  build_identity='unknown', runtime_input_identity='unverified',
                                  note='All file fingerprints were collected at import; no execution-time or build authentication'),
                  source_completeness=dict(available_roles=sorted(present),
                                           unavailable_roles=[e['role'] for e in entries if e['state'] != 'present'],
                                           strategy_config_available=config is not None,
                                           execution_config_available=stats[0].get('backtest_config') is not None,
                                           historical_identity='unknown_or_unverified'),
                  files=entries, input_fingerprint=fingerprint(entries), issues=issues,
                  checks=dict(independent_replay='not_run', blockchain='not_checked'))
    if any(sha(p) != h for p, h in originals):
        raise ValueError('Inputs changed before import completed')
    atomic_new(staging / 'run.json', record)
    # Publish only a complete record. A failed import leaves a hidden, unlisted staging folder.
    if destination.exists():
        raise FileExistsError('Run already exists')
    staging.rename(destination)
    return record


def show_run(run_id, store=STORE):
    if not isinstance(run_id, str) or not ID.fullmatch(run_id):
        raise ValueError('Invalid run ID')
    root = safe_path(Path(store), run_id)
    path = regular(root / 'run.json')
    record = json.loads(path.read_text(encoding='utf-8'))
    if record.get('schema_version') != 'group27.imported-run.v1' or record.get('run_id') != run_id:
        raise ValueError('Invalid stored run record')
    freshness = []
    for entry in record['files']:
        if entry['state'] != 'present':
            continue
        try:
            p = regular(safe_path(root, entry['path']))
            state = 'match' if sha(p) == entry['sha256'] else 'changed'
        except (OSError, ValueError):
            state = 'missing_or_unreadable'
        freshness.append(dict(path=entry['path'], status=state))
    return dict(record=record, snapshot_integrity='match' if all(x['status'] == 'match' for x in freshness) else 'changed',
                files=freshness, scope='Local snapshot compared with import-time hashes; not an authenticated audit')


def list_runs(store=STORE):
    runs = []
    if Path(store).exists():
        for path in sorted(Path(store).iterdir()):
            if ID.fullmatch(path.name):
                try:
                    item = show_run(path.name, store); r = item['record']
                    runs.append(dict(run_id=r['run_id'], native_run_id=r['native_run_id'], strategy=r['strategy'],
                                     imported_at=r['imported_at'], snapshot_integrity=item['snapshot_integrity']))
                except (OSError, ValueError, KeyError):
                    runs.append(dict(run_id=path.name, status='unreadable_record'))
    return dict(runs=runs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--store', type=Path, default=STORE)
    actions = parser.add_subparsers(dest='action', required=True)
    imp = actions.add_parser('import-run'); imp.add_argument('--directory', type=Path, required=True)
    for option in ('market-data', 'strategy-source', 'strategy-wasm', 'engine-binary'):
        imp.add_argument('--' + option, type=Path)
    actions.add_parser('list-runs')
    show = actions.add_parser('show-run'); show.add_argument('--run-id', required=True)
    args = parser.parse_args()
    try:
        if args.action == 'import-run':
            result = import_run(args.directory, args.store, **{k: getattr(args, k) for k in
                                ('market_data', 'strategy_source', 'strategy_wasm', 'engine_binary')})
        elif args.action == 'list-runs':
            result = list_runs(args.store)
        else:
            result = show_run(args.run_id, args.store)
        print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
        return 0
    except (OSError, ValueError, KeyError, TypeError, RecursionError, yaml.YAMLError) as error:
        print(json.dumps(dict(status='error', error_type=type(error).__name__,
                              message='Import/view failed; check the selected run, format, permissions and file limits')))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
