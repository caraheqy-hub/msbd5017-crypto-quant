"""Run the real LEAN Launcher locally. No Docker, cloud account, or live job."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
LEAN = ROOT / 'build/quantconnect-src'
OUT = ROOT / 'build/quantconnect-study'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--period', type=int, choices=(20, 60), nargs='+', default=[60, 20])
    args = parser.parse_args()
    binary = LEAN / 'Launcher/bin/Release'
    env = dict(os.environ)
    env.update({'DOTNET_CLI_HOME': str(ROOT / 'build/dotnet-home'), 'NUGET_PACKAGES': str(ROOT / 'build/nuget-cache'),
                'DOTNET_CLI_TELEMETRY_OPTOUT': '1'})
    records = []
    for period in args.period:
        run_id = f'group27-ma{period}-' + uuid.uuid4().hex[:12]
        folder = OUT / run_id; folder.mkdir(parents=True, exist_ok=False)
        config = {
            'environment': 'backtesting', 'algorithm-language': 'CSharp',
            'algorithm-type-name': 'Group27CryptoResearchAlgorithm',
            'algorithm-location': str(binary / 'QuantConnect.Algorithm.CSharp.dll'),
            'algorithm-id': run_id, 'backtest-name': run_id, 'close-automatically': True,
            'data-folder': str(OUT / 'data'), 'results-destination-folder': str(folder),
            'object-store-root': str(OUT / 'object-store'),
            'log-handler': 'QuantConnect.Logging.CompositeLogHandler',
            'log-file': str(folder / 'native-log.txt'),
            'messaging-handler': 'QuantConnect.Messaging.Messaging',
            'job-queue-handler': 'QuantConnect.Queues.JobQueue', 'api-handler': 'QuantConnect.Api.Api',
            'map-file-provider': 'QuantConnect.Data.Auxiliary.LocalDiskMapFileProvider',
            'factor-file-provider': 'QuantConnect.Data.Auxiliary.LocalDiskFactorFileProvider',
            'data-provider': 'QuantConnect.Lean.Engine.DataFeeds.DefaultDataProvider',
            'data-channel-provider': 'DataChannelProvider',
            'object-store': 'QuantConnect.Lean.Engine.Storage.LocalObjectStore',
            'data-aggregator': 'QuantConnect.Lean.Engine.DataFeeds.AggregationManager',
            'job-user-id': '0', 'api-access-token': '', 'job-organization-id': '',
            'show-missing-data-logs': True, 'maximum-data-points-per-chart-series': 1000000,
            'parameters': {'period': str(period), 'output': str(folder), 'run_id': run_id},
            'environments': {'backtesting': {'live-mode': False,
                'setup-handler': 'QuantConnect.Lean.Engine.Setup.BacktestingSetupHandler',
                'result-handler': 'QuantConnect.Lean.Engine.Results.BacktestingResultHandler',
                'data-feed-handler': 'QuantConnect.Lean.Engine.DataFeeds.FileSystemDataFeed',
                'real-time-handler': 'QuantConnect.Lean.Engine.RealTime.BacktestingRealTimeHandler',
                'history-provider': ['QuantConnect.Lean.Engine.HistoricalData.SubscriptionDataReaderHistoryProvider'],
                'transaction-handler': 'QuantConnect.Lean.Engine.TransactionHandlers.BacktestingTransactionHandler'}}}
        file = folder / 'config.json';file.write_text(json.dumps(config, indent=2)+'\n', encoding='utf-8', newline='\n')
        command = ['dotnet', str(binary / 'QuantConnect.Lean.Launcher.dll'), '--config', str(file)]
        started = time.monotonic()
        with (folder / 'console.log').open('w', encoding='utf-8') as log:
            try:
                process = subprocess.run(command, cwd=binary, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=180)
                code = process.returncode
            except subprocess.TimeoutExpired:
                code = None
        evidence = folder / 'algorithm-evidence.json'
        native_summary = folder / (run_id + '-summary.json')
        passed = code == 0 and evidence.is_file() and native_summary.is_file()
        if passed:
            result = json.loads(evidence.read_text(encoding='utf-8'))
            store = json.loads((folder / 'object-store-check.json').read_text(encoding='utf-8'))
            native = json.loads(native_summary.read_text(encoding='utf-8'))
            passed = (len(result['daily']) == 1691 and result['daily'][-1]['time'].startswith('2026-11-01')
                      and len(result['fills']) > 20 and store['restored']
                      and native['state']['Status'] == 'Completed' and not native['state']['RuntimeError'])
        record = dict(period=period, run_id=run_id, folder=folder.relative_to(ROOT).as_posix(),
                      exit_code=code, seconds=round(time.monotonic()-started, 3), status='pass' if passed else 'fail')
        records.append(record); print(json.dumps(record), flush=True)
        if not passed: break
    (OUT / 'runs.json').write_text(json.dumps(records, indent=2)+'\n', encoding='utf-8', newline='\n')
    raise SystemExit(0 if len(records) == len(args.period) and all(r['status'] == 'pass' for r in records) else 1)


if __name__ == '__main__':
    main()
