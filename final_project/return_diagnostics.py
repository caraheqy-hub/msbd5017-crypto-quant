"""Diagnose saved backtests without changing or rerunning their trading rules.

Run: python final_project/return_diagnostics.py
Yearly returns include the first day's return. Concentration ranks profitable
closed round trips by net P&L, not by absolute P&L. Removing a P&L contribution
is an accounting diagnostic, never a counterfactual strategy return.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / 'diagnostics'
CASES = ('ma60', 'ema20', 'williams14')
INITIAL = 10000.0


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def diagnose(case, *, root=None):
    here = HERE if root is None else Path(root)
    folder = here / 'cases' / case
    package_path = folder / 'audit_package.json'
    pkg = json.loads(package_path.read_text(encoding='utf-8'))
    d = pd.read_csv(folder / 'regime_daily.csv', parse_dates=['day'])
    prices = pd.read_parquet(here / 'input/btc_eth_daily.parquet')
    prices['time'] = pd.to_datetime(prices.time, utc=True).dt.strftime('%Y-%m-%d')
    close = prices.pivot(index='time', columns='symbol', values='close').sort_index()
    np.testing.assert_allclose(d.strategy_nav, [x['nav'] for x in pkg['daily_nav']], atol=1e-7, rtol=0)
    assert d.day.dt.strftime('%Y-%m-%d').tolist() == close.index.tolist()
    net_profit = float(d.strategy_nav.iloc[-1] - INITIAL)
    annual = []
    previous_strategy = previous_benchmark = INITIAL
    for year, part in d.groupby(d.day.dt.year, sort=True):
        strategy_end = float(part.strategy_nav.iloc[-1])
        benchmark_end = float(part.benchmark_nav.iloc[-1])
        sr = strategy_end / previous_strategy - 1
        br = benchmark_end / previous_benchmark - 1
        annual.append(dict(year=int(year), strategy=sr, benchmark=br,
                           difference_pp=(sr-br)*100,
                           partial_year=part.day.iloc[-1].strftime('%m-%d') != '12-31'))
        previous_strategy, previous_benchmark = strategy_end, benchmark_end
    assert abs(np.prod([1+x['strategy'] for x in annual]) - d.strategy_nav.iloc[-1]/INITIAL) < 1e-9
    assert abs(np.prod([1+x['benchmark'] for x in annual]) - d.benchmark_nav.iloc[-1]/INITIAL) < 1e-9

    entries, rounds = {}, []
    for t in pkg['trades']:
        symbol = t['symbol']
        qty, price, fee = float(t['qty']), float(t['price']), float(t['fee'])
        if t['side'] == 'BUY':
            if symbol in entries:
                raise ValueError('This diagnostic supports one entry and full exit per symbol only')
            entries[symbol] = t
        else:
            entry = entries.pop(symbol)
            if abs(qty-float(entry['qty'])) > 1e-8:
                raise ValueError('Partial exits need lot matching; refusing a misleading pairing')
            pnl = qty*price-fee-float(entry['qty'])*float(entry['price'])-float(entry['fee'])
            rounds.append(dict(symbol=symbol, entry_day=entry['day'], exit_day=t['day'],
                               days=(pd.Timestamp(t['day'])-pd.Timestamp(entry['day'])).days,
                               net_pnl=pnl))
    closed = sum(x['net_pnl'] for x in rounds)
    open_pnl = sum(float(t['qty'])*(float(close.iloc[-1][s])-float(t['price']))-float(t['fee'])
                   for s,t in entries.items())
    assert abs(closed+open_pnl-net_profit) < 1e-6
    profitable = sorted((x for x in rounds if x['net_pnl'] > 0), key=lambda x: x['net_pnl'], reverse=True)
    gross_profit = sum(x['net_pnl'] for x in profitable)
    gross_loss = sum(x['net_pnl'] for x in rounds if x['net_pnl'] <= 0)
    top = []
    for n in (1,3,5,10):
        value = sum(x['net_pnl'] for x in profitable[:n])
        top.append(dict(n=n, net_pnl=value,
                        share_of_closed_net_profit=value/closed if closed>0 else None,
                        share_of_gross_winning_profit=value/gross_profit if gross_profit>0 else None,
                        other_closed_trade_pnl=closed-value))
    # Close exposure uses holdings after that day's opening fills, valued at close.
    exposure = d.strategy_close_exposure.to_numpy(float)
    flat = exposure < 1e-9
    full_s = float(d.strategy_nav.iloc[-1]/INITIAL-1)
    full_b = float(d.benchmark_nav.iloc[-1]/INITIAL-1)
    post2022 = d[d.day.dt.year >= 2023]
    before = d[d.day.dt.year < 2023]
    period_slice = None
    if len(before) and len(post2022):
        period_slice = dict(strategy=float(post2022.strategy_nav.iloc[-1]/before.strategy_nav.iloc[-1]-1),
                            benchmark=float(post2022.benchmark_nav.iloc[-1]/before.benchmark_nav.iloc[-1]-1))
    return dict(case=case, start=str(d.day.iloc[0].date()), end=str(d.day.iloc[-1].date()),
                total_return=full_s, benchmark_return=full_b,
                max_drawdown=float((d.strategy_nav/d.strategy_nav.cummax()-1).min()),
                annual=annual, closed_round_trips=len(rounds), winning_round_trips=len(profitable),
                win_rate=len(profitable)/len(rounds) if rounds else None, closed_net_profit=closed,
                open_position_pnl=open_pnl, gross_winning_profit=gross_profit,
                gross_losing_pnl=gross_loss, top_winners=top,
                top_trades=profitable[:10], average_close_exposure=float(exposure.mean()),
                flat_close_days=int(flat.sum()), total_days=len(d),
                total_fees=sum(float(t['fee']) for t in pkg['trades']),
                post2022_wealth_slice=period_slice,
                audit_sha256=fingerprint(package_path),
                daily_sha256=fingerprint(folder/'regime_daily.csv'))


def main():
    OUT.mkdir(exist_ok=True)
    result = dict(method=dict(
        annual='Previous year final close as denominator; initial capital for first year; 2026 ends Oct 31.',
        concentration='Top profitable closed round trips ranked by net P&L, including entry and exit fees.',
        counterfactual='No trades are deleted or strategy rerun; remainder is accounting P&L, not a return.',
        period_slice='Existing NAV path rebased at end-2022; not a fresh-start backtest or unseen holdout.',
        limitation='Descriptive historical diagnostics; no risk-adjusted alpha or future efficacy claim.'),
        script_sha256=fingerprint(Path(__file__)), cases=[diagnose(c) for c in CASES])
    (OUT/'return_diagnostics.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
    for r in result['cases']:
        print(r['case'], f"return={r['total_return']:+.2%} benchmark={r['benchmark_return']:+.2%}",
              f"closed={r['closed_round_trips']} top5/net={r['top_winners'][2]['share_of_closed_net_profit']:.2%}")
        print('annual',[(x['year'],round(x['strategy']*100,2),round(x['benchmark']*100,2)) for x in r['annual']])


if __name__ == '__main__':
    main()
