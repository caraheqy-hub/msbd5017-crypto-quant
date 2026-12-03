"""Collect real native LEAN results, with separate flags for optional diagnostics."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess
import numpy as np
import pandas as pd

from build_lean import REVISION

ROOT = Path(__file__).resolve().parents[2]
LEAN = ROOT / 'build/quantconnect-src'
OUT = ROOT / 'build/quantconnect-study'
DEST = Path(__file__).resolve().parent / 'evidence'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_account(record, prices):
    """Reconcile supplied native fills, including LEAN's net-of-base-fee fills."""
    fills = record['fills']
    cash, assets, cursor = 10000., {'BTC': 0., 'ETH': 0.}, 0
    errors = dict(cash=0., asset=0., nav=0.)
    for day in record['daily']:
        now = pd.Timestamp(day['time'], tz='UTC')
        while cursor < len(fills) and pd.Timestamp(fills[cursor]['time']) <= now:
            f = fills[cursor]; cursor += 1
            base = f['symbol'].replace('USDT', '')
            quantity, price, fee = float(f['fill_quantity']), float(f['price']), float(f['fee_amount'])
            if quantity > 0 and f['fee_currency'] == base:
                if abs(float(f['request_quantity'])-quantity-fee) > 1e-10:
                    raise ValueError('Unexpected gross/net quantity relation')
                # Native buy FillQuantity is already net of base-currency fee.
                cash -= (quantity+fee)*price
            elif f['fee_currency'] == 'USDT':
                cash -= quantity*price+fee
            else:
                raise ValueError('Unreviewed fee currency convention')
            assets[base] += quantity
            errors['cash'] = max(errors['cash'], abs(cash-f['cash_after']))
            errors['asset'] = max(errors['asset'], abs(assets['BTC']-f['btc_after']), abs(assets['ETH']-f['eth_after']))
            if cash < -1e-7 or min(assets.values()) < -1e-8:
                raise ValueError('Negative cash or currency amount')
        # A daily bar becomes available at EndTime, one day after its start.
        source = prices.loc[now-pd.Timedelta(days=1)]
        if max(abs(day['btc_close']-source['BTCUSDT']), abs(day['eth_close']-source['ETHUSDT'])) > 1e-8:
            raise ValueError('Daily bar timestamp/price mismatch')
        nav = cash + assets['BTC']*day['btc_close'] + assets['ETH']*day['eth_close']
        errors['nav'] = max(errors['nav'], abs(nav-day['nav']))
        errors['cash'] = max(errors['cash'], abs(cash-day['cash']))
    if cursor != len(fills) or max(errors.values()) > 1e-7:
        raise ValueError('Native fill/account reconciliation failed')
    return dict(status='pass', errors=errors, scope='Given native fills only; not independent signal replay.')


def main():
    runs = json.loads((OUT / 'runs.json').read_text(encoding='utf-8'))
    if {r['period'] for r in runs} != {20, 60} or not all(r['status'] == 'pass' for r in runs):
        raise ValueError('Both native backtests must complete')
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=LEAN, capture_output=True, text=True, check=True).stdout.strip()
    if revision != REVISION: raise ValueError('LEAN source version changed')
    if sha(LEAN/'Algorithm.CSharp/Group27CryptoResearchAlgorithm.cs') != sha(Path(__file__).with_name('Group27CryptoResearchAlgorithm.cs')):
        raise ValueError('Built sample source differs from published sample')
    data = pd.read_parquet(ROOT / 'final_project/input/btc_eth_daily.parquet')
    prices = data.pivot(index='time', columns='symbol', values='close').sort_index()
    DEST.mkdir(exist_ok=True)
    cases = []
    for run in runs:
        folder = ROOT / run['folder']; label = 'ma'+str(run['period'])
        raw = json.loads((folder / 'algorithm-evidence.json').read_text(encoding='utf-8'))
        native_path = folder / (run['run_id']+'-summary.json')
        native = json.loads(native_path.read_text(encoding='utf-8'))
        full = json.loads((folder / (run['run_id']+'.json')).read_text(encoding='utf-8'))
        if native['state']['Status'] != 'Completed' or native['state']['RuntimeError']:
            raise ValueError('Native engine reports an incomplete run')
        check = verify_account(raw, prices)
        daily = pd.DataFrame(raw['daily']); fills = pd.DataFrame(raw['fills'])
        nav = np.r_[10000., daily.nav.to_numpy()]
        points = full['charts']['Strategy Equity']['series']['Equity']['values']
        curve = pd.Series([p[-1] for p in points], index=pd.to_datetime([p[0] for p in points], unit='s', utc=True))
        curve = curve.groupby(level=0).last()
        after_orders = daily.set_index(pd.to_datetime(daily.time, utc=True)).nav
        fees_quote = fills.fee_amount.where(fills.fee_currency == 'USDT', fills.fee_amount*fills.price)
        fees_quote.index = pd.to_datetime(fills.time, utc=True)
        fees_quote = fees_quote.groupby(level=0).sum()
        common = curve.index.intersection(after_orders.index)
        residual = (curve.loc[common]-after_orders.loc[common]-fees_quote.reindex(common, fill_value=0)).abs().max()
        if residual > 0.001: raise ValueError('Equity sampling timing is not explained by fee timing')
        curve_values = np.r_[10000., curve.to_numpy()]
        console = (folder/'console.log').read_text(encoding='utf-8')
        missing = sorted({line for file in folder.glob('failed-data-requests*')
                          for line in file.read_text(encoding='utf-8').splitlines() if line})
        # Post-run analysis requests do not all appear in the data-monitor file.
        if 'spy.zip' in console.lower() and 'File not found:' in console:
            missing.append('equity/usa/daily/spy.zip (post-run analysis; console evidence)')
        case = dict(period=run['period'], run=run, daily_rows=len(daily), fills=len(fills),
                    rejected=len(raw['rejected']), final_value=raw['native_account_nav'],
                    total_return=raw['native_account_nav']/10000-1,
                    reconstructed_daily_drawdown=float(np.min(nav/np.maximum.accumulate(nav)-1)),
                    native_equity_curve_precise_drawdown=float(np.min(curve_values/np.maximum.accumulate(curve_values)-1)),
                    sampling_check=dict(status='pass', max_residual=float(residual),
                        explanation='Native default equity sample precedes same-time order fees; custom daily snapshot follows orders. Native curve values rounded to 4 decimals.'),
                    native_statistics=native['statistics'], mean_close_exposure=float(daily.exposure.mean()),
                    first_observation=raw['daily'][0]['time'], last_observation=raw['daily'][-1]['time'],
                    account_check=check, object_store=json.loads((folder/'object-store-check.json').read_text(encoding='utf-8')),
                    chart_names=list(full['charts']), native_analysis=full.get('analysis', []),
                    automatic_diagnostics_status='not_validated_missing_SPY' if any('spy' in x.lower() for x in missing) else 'not_reviewed',
                    missing_local_data=missing, native_summary_sha256=sha(native_path))
        cases.append(case)
        daily.to_csv(DEST/(label+'-daily.csv'), index=False, lineterminator='\n')
        fills.to_csv(DEST/(label+'-fills.csv'), index=False, lineterminator='\n')
        pd.DataFrame(raw['signals'][:12]).to_csv(DEST/(label+'-signal-sample.csv'), index=False, lineterminator='\n')
        # Preserve native statistics; redact only machine-specific fields and local paths.
        native['state']['Hostname'] = '<redacted>'
        native.pop('serverStatistics', None)
        safe = json.dumps(native, ensure_ascii=False, indent=2).replace(str(ROOT).replace('\\', '\\\\'), '<repo>')
        (DEST/(label+'-native-summary-redacted.json')).write_text(safe+'\n', encoding='utf-8', newline='\n')
        text = console.replace(str(ROOT), '<repo>')
        (DEST/(label+'-console.log')).write_text(text, encoding='utf-8', newline='\n')
    binary = LEAN/'Launcher/bin/Release'
    summary = dict(date=datetime.now(timezone.utc).isoformat(), product_scope='Native local QuantConnect LEAN, C#; cloud IDE not tested',
        platform=platform.platform(), source_commit=revision,
        dotnet_sdk=subprocess.run(['dotnet', '--version'], capture_output=True, text=True, check=True).stdout.strip(),
        source_url='https://github.com/QuantConnect/Lean/tree/'+revision,
        algorithm_sha256=sha(Path(__file__).with_name('Group27CryptoResearchAlgorithm.cs')),
        launcher_sha256=sha(binary/'QuantConnect.Lean.Launcher.dll'),
        engine_sha256=sha(binary/'QuantConnect.Lean.Engine.dll'),
        algorithm_dll_sha256=sha(binary/'QuantConnect.Algorithm.CSharp.dll'),
        input=json.loads((OUT/'input_manifest.json').read_text(encoding='utf-8')),
        cases=cases, limitations=['No cloud IDE, subscriptions, optimization UI, or live trading tested.',
            'Native immediate model fills at the available completed bar price; no order-book/spread data supplied.',
            '365 trading days/year and constant zero risk-free rate explicitly configured.',
            'Optional post-run diagnostic suite additionally requests SPY, which is not supplied; its p-value is not strategy evidence.',
            'Built-in capacity estimate and alpha are not independently validated.',
            'Do not rank platforms by returns with unmatched execution, timestamps, fees or quantity conventions.'])
    (DEST/'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps([dict(period=c['period'], return_=c['total_return'], fills=c['fills'], errors=c['account_check']['errors'],
                           native_status='Completed', diagnostic_status=c['automatic_diagnostics_status']) for c in cases], indent=2))


if __name__ == '__main__':main()
