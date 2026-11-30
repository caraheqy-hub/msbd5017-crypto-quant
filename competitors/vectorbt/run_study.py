"""Exercise public vectorbt APIs on local prices; no exchange or PRO access.

Run with the isolated vectorbt environment. Exports native outputs and clearly
labelled accounting checks; this is not an Argo signal-by-signal reproduction.
"""
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import sys
import time

import numpy as np
import pandas as pd
import vectorbt as vbt

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'build/vectorbt-study'
EVIDENCE = Path(__file__).resolve().parent / 'evidence'
PERIODS = (54, 60, 66, 75)
START = '2022-03-17'


def portfolio(close, opens, periods=PERIODS, fee=0.001):
    # Native MA computes indicators; decisions use completed close, then shift.
    native_ma = {}
    for p in periods:
        ma = vbt.MA.run(close, window=p).ma
        # Native indicator output keeps parameter levels; compare matching symbols.
        if isinstance(ma.columns, pd.MultiIndex):
            ma = ma.droplevel(list(range(ma.columns.nlevels-1)), axis=1)
        if not ma.index.equals(close.index) or not ma.columns.equals(close.columns):
            raise ValueError('Indicator symbols or dates do not align')
        native_ma[p] = ma
    entries = pd.concat({p: (close > native_ma[p]).shift(1, fill_value=False) for p in periods},
                        axis=1, names=['period', 'symbol']).loc[START:]
    exits = pd.concat({p: (close < native_ma[p]).shift(1, fill_value=False) for p in periods},
                      axis=1, names=['period', 'symbol']).loc[START:]
    c = pd.concat({p: close for p in periods}, axis=1, names=['period', 'symbol']).loc[START:]
    o = pd.concat({p: opens for p in periods}, axis=1, names=['period', 'symbol']).loc[START:]
    pf = vbt.Portfolio.from_signals(c, entries, exits, price=o, size=0.45, size_type='percent',
                                   direction='longonly', accumulate=False, init_cash=10000,
                                   fees=fee, slippage=0, cash_sharing=True, group_by='period',
                                   call_seq='default', freq='1D', log=True, engine='numba')
    return pf, entries, c


def check_accounting(pf, close):
    """Check given native orders, not an independent signal simulator."""
    cols = list(close.columns)
    periods = list(dict.fromkeys(p for p, _ in cols))
    cash = dict.fromkeys(periods, 10000.0)
    positions = np.zeros(len(cols))
    records = pf.orders.records_arr
    value = pf.value()
    native_cash = pf.cash()
    max_value_error, max_cash_error = 0.0, 0.0
    for i, (_, prices) in enumerate(close.iterrows()):
        for order in records[records['idx'] == i]:
            j = int(order['col']); period = cols[j][0]
            sign = 1 if int(order['side']) == 0 else -1
            cash[period] -= sign * float(order['size'] * order['price']) + float(order['fees'])
            positions[j] += sign * float(order['size'])
            if cash[period] < -1e-7 or positions[j] < -1e-9:
                raise ValueError('Negative cash or asset balance')
        for p in periods:
            market_value = sum(positions[j] * float(prices.iloc[j]) for j in range(len(cols)) if cols[j][0] == p)
            max_value_error = max(max_value_error, abs(cash[p] + market_value - float(value[p].iloc[i])))
            max_cash_error = max(max_cash_error, abs(cash[p] - float(native_cash[p].iloc[i])))
    if max(max_value_error, max_cash_error) > 1e-7:
        raise ValueError('Native account reconstruction mismatch')
    return dict(status='pass', max_nav_error=max_value_error, max_cash_error=max_cash_error,
                scope='Given native fills only; not independent signal validation.')


def timing_example():
    idx = pd.date_range('2026-01-01', periods=3, tz='UTC', freq='D')
    close = pd.Series([90., 110., 105.], index=idx)
    opens = pd.Series([90., 100., 120.], index=idx)
    ma = vbt.MA.run(close, window=2).ma
    entry = close > ma
    rows = []
    for label, signal in [('unshifted', entry), ('shifted', entry.shift(1, fill_value=False))]:
        pf = vbt.Portfolio.from_signals(close, signal, price=opens, size=1, init_cash=1000, freq='D', engine='numba')
        order = pf.orders.records_readable.iloc[0]
        rows.append(dict(model=label, date=str(order['Timestamp']), price=float(order['Price'])))
    if rows[0]['price'] != 100 or rows[1]['price'] != 120:
        raise ValueError('Unexpected native timing example')
    return dict(signal_known='2026-01-02 completed daily close = 110, MA2 = 100', orders=rows,
                explanation='Unshifted close-derived signal at that day open is not causal; shifting is the caller responsibility, not an engine bug.')


def main():
    OUT.mkdir(parents=True, exist_ok=True); EVIDENCE.mkdir(exist_ok=True)
    print('Running four parameter groups using native vectorbt APIs...', flush=True)
    source = ROOT / 'final_project/input/btc_eth_daily.parquet'
    data = pd.read_parquet(source)
    close = data.pivot(index='time', columns='symbol', values='close').sort_index()[['BTCUSDT', 'ETHUSDT']]
    opens = data.pivot(index='time', columns='symbol', values='open').sort_index()[close.columns]
    t = time.perf_counter(); pf, entries, c = portfolio(close, opens)
    first_seconds = time.perf_counter()-t
    t = time.perf_counter(); warm, _, _ = portfolio(close, opens)
    warm_seconds = time.perf_counter()-t
    if not np.allclose(pf.value().to_numpy(), warm.value().to_numpy(), rtol=0, atol=1e-9):
        raise ValueError('Repeated native run changed NAV')
    account = check_accounting(pf, c)
    print('Repeated NAV and given-order accounting checks passed.', flush=True)
    nav, cash, exposure = pf.value(), pf.cash(), pf.gross_exposure()
    fees = pf.orders.fees.sum()
    rows = []
    for p in PERIODS:
        values = np.r_[10000., nav[p].to_numpy()]
        manual_dd = float(np.min(values / np.maximum.accumulate(values)-1))
        native_dd = float(pf.max_drawdown()[p])
        if abs(manual_dd-native_dd) > 1e-9:
            raise ValueError('Native and daily-NAV drawdown differ')
        pf.stats(column=p, settings={'year_freq': '365D'}).to_csv(EVIDENCE / f'ma{p}-native-stats.csv')
        rows.append(dict(period=p, total_return=float(pf.total_return()[p]), max_drawdown=native_dd,
                         orders=int(pf.orders.count()[p]), fees=float(fees[p]),
                         mean_close_exposure=float(exposure[p].mean()),
                         flat_close_days=int((exposure[p].abs() < 1e-12).sum())))
    pf.orders.records_readable.to_csv(EVIDENCE / 'native-orders.csv', index=False)
    pf.logs.records_readable.head(12).to_csv(EVIDENCE / 'native-log-sample.csv', index=False)
    pd.DataFrame({'nav': nav[60], 'cash': cash[60], 'exposure': exposure[60]}).to_csv(EVIDENCE / 'ma60-daily.csv')

    # Our explicit equal-weight buy-and-hold, executed by the native engine.
    base_close, base_open = close.loc[START:], opens.loc[START:]
    first = pd.DataFrame(False, index=base_close.index, columns=base_close.columns);first.iloc[0] = True
    quantity = 5000 / (base_open.iloc[0] * 1.001)
    hold = vbt.Portfolio.from_signals(base_close, first, price=base_open, size=quantity.to_numpy(),
                                     size_type='amount', init_cash=10000, fees=0.001,
                                     cash_sharing=True, group_by=True, freq='1D', engine='numba')
    benchmark = float(np.asarray(hold.total_return()).item())
    for row in rows:
        row['return_difference_pp'] = 100 * (row['total_return']-benchmark)
    reverse, _, _ = portfolio(close[['ETHUSDT', 'BTCUSDT']], opens[['ETHUSDT', 'BTCUSDT']], periods=(60,))
    order_effect = dict(btc_first=float(pf.total_return()[60]), eth_first=float(np.asarray(reverse.total_return()).item()),
                        explanation='Same signals and cash pool; fixed 45% of available cash makes processing order affect allocations.')
    costs = []
    for fee in (0.001, 0.002, 0.004):
        variant, _, _ = portfolio(close, opens, periods=(60,), fee=fee)
        costs.append(dict(fee_per_side=fee, total_return=float(np.asarray(variant.total_return()).item())))
    native_file = OUT / 'portfolio.pkl'
    pf.save(str(native_file))
    loaded = vbt.Portfolio.load(str(native_file))  # Load only the object we just wrote ourselves.
    if not np.allclose(loaded.value(), nav, rtol=0, atol=1e-9):
        raise ValueError('Native save/load mismatch')
    figure = pf.plot(column=60, subplots=['value', 'cash', 'gross_exposure'])
    figure.write_html(str(OUT / 'ma60-native.html'), include_plotlyjs=True)
    summary = dict(date=datetime.now(timezone.utc).isoformat(), platform=platform.platform(), python=sys.version.split()[0],
        script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        versions={p: importlib.metadata.version(p) for p in ('vectorbt', 'numba', 'numpy', 'pandas', 'plotly')},
        method=dict(source='final_project/input/btc_eth_daily.parquet',
                    data_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                    start=str(nav.index[0]), end=str(nav.index[-1]), days=len(nav),
                    periods=PERIODS, initial_capital_per_group=10000, cash_shared_between='BTCUSDT and ETHUSDT within each period only',
                    execution='Close-derived signals shifted one full bar; execute at next bar open; mark at daily close.',
                    sizing='45% of available cash at execution, including fees per native percent sizing.',
                    fees=0.001, quantity_granularity='Native continuous quantity; no exchange lot rules',
                    engine='numba', call_sequence='BTC then ETH', force_close_final=False),
        cases=rows, benchmark=dict(total_return=benchmark,
            definition='Our explicit 50/50 buy-and-hold in native engine, same first open and final close, entry fee included; not default benchmark or alpha.'),
        accounting_check=account, timing_example=timing_example(), order_sequence=order_effect,
        costs=costs, execution_seconds=dict(first_call=first_seconds, warm_call=warm_seconds,
                                           scope='Same Python process, existing caches possible; excludes import and analysis; not a cross-platform speed ranking.'),
        save_load='pass', native_plot='build/vectorbt-study/ma60-native.html',
        limitations=['Historical exploration, not out-of-sample selection.', 'No exchange liquidity, lot limits or slippage.',
                     'No Argo signal parity; start date and sizing convention differ.',
                     'Shared cash only within each parameter group; groups are separate experiments.',
                     'Native exposure measured at close, not opening exposure or risk-adjusted alpha.',
                     'Pickle save/load is not a trusted-delivery or blockchain verification mechanism.'])
    (EVIDENCE / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False)+'\n',
                                         encoding='utf-8', newline='\n')
    print(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
