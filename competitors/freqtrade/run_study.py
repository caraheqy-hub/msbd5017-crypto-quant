"""Run native Freqtrade commands and retain exact commands, exits and timings.

    Run with the isolated environment's Python, after prepare.py.
Only backtesting/analysis commands are invoked; no trading process is started.
"""
from datetime import datetime, timezone
import argparse
import importlib.metadata
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'build/freqtrade-study'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--retry-failed', action='store_true', help='Keep passed task records, rerun failed tasks')
    args = parser.parse_args()
    prior = json.loads((OUT / 'study.json').read_text(encoding='utf-8')) if args.retry_failed else None
    lookahead_path = OUT / ('lookahead-' + uuid.uuid4().hex + '.csv')
    env = {k: v for k, v in os.environ.items() if k.lower() not in ('http_proxy', 'https_proxy', 'all_proxy')}
    env['PYTHONUTF8'] = '1'
    common = ['--config', 'build/freqtrade-study/config.json', '--userdir', 'build/freqtrade-study', '--no-color']
    base = [*common, '--strategy-path', 'competitors/freqtrade']
    data = ['--datadir', 'build/freqtrade-study/data/binance']
    tasks = [
        ('backtest', ['backtesting', *base, *data, '--strategy-list', 'ResearchMA60', 'ResearchMA20',
                      'ResearchEMA20',
                      '--timerange', '20220302-20261101', '--cache', 'none', '--export', 'signals',
                      '--breakdown', 'year', '--notes', 'Group27 native workflow test; not Argo execution parity']),
        # Native analysis CSV names collide across strategies. Analyze a single-strategy export.
        ('backtest_ma60', ['backtesting', *base, *data, '--strategy', 'ResearchMA60',
                          '--timerange', '20220302-20261101', '--cache', 'none', '--export', 'signals',
                          '--breakdown', 'year', '--notes', 'MA60 only: preserve unambiguous signal CSV']),
        ('analysis', ['backtesting-analysis', *common,
                      '--analysis-groups', '0', '2', '4', '--indicator-list', 'ma', 'close', 'volume',
                      '--analysis-to-csv']),
        ('show', ['backtesting-show', *common, '--breakdown', 'year']),
        ('lookahead', ['lookahead-analysis', *base, *data, '--strategy', 'ResearchMA60',
                       '--timerange', '20220302-20261101', '--minimum-trade-amount', '5',
                       '--targeted-trade-amount', '10', '--lookahead-analysis-exportfilename',
                       lookahead_path.relative_to(ROOT).as_posix()]),
        ('recursive', ['recursive-analysis', *base, *data, '--strategy', 'ResearchEMA20',
                       '--timerange', '20220101-20261101', '--startup-candle', '20', '60', '120', '240']),
    ]
    records = []
    for name, args in tasks:
        previous = next((r for r in prior['tasks'] if r['task'] == name), None) if prior else None
        if previous and previous['status'] == 'pass':
            records.append(previous)
            continue
        if name != 'backtest' and records[0]['status'] != 'pass':
            records.append(dict(task=name, status='not_run', reason='Backtest failed'))
            continue
        if name in ('analysis', 'show') and next(r for r in records if r['task'] == 'backtest_ma60')['status'] != 'pass':
            records.append(dict(task=name, status='not_run', reason='Single-strategy backtest failed'))
            continue
        started = time.monotonic()
        previous_results = set((OUT / 'backtest_results').glob('*.zip'))
        command = [sys.executable, '-m', 'freqtrade', *args]
        with (OUT / f'{name}.log').open('w', encoding='utf-8', newline='\n') as f:
            try:
                result = subprocess.run(command, cwd=ROOT, env=env, stdout=f, stderr=subprocess.STDOUT, timeout=240)
                code = result.returncode
            except subprocess.TimeoutExpired:
                code = None
        log = (OUT / f'{name}.log').read_text(encoding='utf-8')
        logged_error = bool(re.search(r' - ERROR - | - CRITICAL - |error: unrecognized arguments|Traceback \(most recent call last\)', log))
        if name.startswith('backtest'):
            artifact_ok = bool(set((OUT / 'backtest_results').glob('*.zip')) - previous_results)
        elif name == 'analysis':
            artifact_ok = (OUT / 'backtest_results/indicators.csv').is_file()
        elif name == 'lookahead':
            artifact_ok = lookahead_path.is_file() and 'Lookahead Analysis' in log
        elif name == 'recursive':
            artifact_ok = 'Recursive Analysis' in log
        else:
            artifact_ok = 'BACKTESTING REPORT' in log
        record = dict(task=name, command=['python', '-m', 'freqtrade', *args],
                      exit_code=code, seconds=round(time.monotonic()-started, 3),
                      logged_error=logged_error, artifact_check=artifact_ok,
                      status='pass' if code == 0 and not logged_error and artifact_ok else ('timeout' if code is None else 'fail'))
        records.append(record)
        if name == 'lookahead' and record['status'] == 'pass':
            (OUT / 'lookahead.csv').write_bytes(lookahead_path.read_bytes())
        print(json.dumps(record), flush=True)
    report = dict(date=datetime.now(timezone.utc).isoformat(), python=sys.version.split()[0],
                  versions={p: importlib.metadata.version(p) for p in ('freqtrade', 'ccxt', 'pandas', 'numpy')},
                  input=json.loads((OUT / 'input_manifest.json').read_text(encoding='utf-8')),
                  previous_failed_tasks=[r for r in prior['tasks'] if r['status'] != 'pass'] if prior else [],
                  tasks=records, limitations=[
                      'No Argo/Freqtrade P&L ranking: sizing time, precision, warmup and forced final exits differ.',
                      'Exchange trading limits are fetched now, not reconstructed historically.',
                      'Lookahead task targets ten trades, not exhaustive proof.',
                      'CLI tasks only; native web UI not tested here.'])
    (OUT / 'study.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')
    raise SystemExit(0 if all(x['status'] == 'pass' for x in records) else 1)


if __name__ == '__main__':
    main()
