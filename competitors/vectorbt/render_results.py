"""Group27 illustration of exported native results, not a vectorbt UI screenshot."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / 'evidence'


def main():
    report = json.loads((OUT / 'summary.json').read_text(encoding='utf-8'))
    daily = pd.read_csv(OUT / 'ma60-daily.csv', index_col=0, parse_dates=True)
    data = pd.read_parquet(ROOT / 'final_project/input/btc_eth_daily.parquet')
    close = data.pivot(index='time', columns='symbol', values='close').loc[daily.index]
    first_open = data[data.time == daily.index[0]].set_index('symbol').open
    benchmark = close.mul(5000 / (first_open * 1.001), axis=1).sum(axis=1)
    if abs(benchmark.iloc[-1]/10000-1-report['benchmark']['total_return']) > 1e-10:
        raise ValueError('Illustrated benchmark differs from native holding portfolio')
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.6), layout='constrained')
    fig.patch.set_facecolor('#faf9f6')
    for ax in axes:
        ax.set_facecolor('#faf9f6'); ax.spines[['top', 'right']].set_visible(False)
        ax.grid(axis='y', alpha=.15); ax.tick_params(labelsize=9)
    cases = report['cases']
    axes[0].bar([f"MA{x['period']}" for x in cases], [100*x['total_return'] for x in cases], color='#425e70', width=.58)
    axes[0].axhline(100*report['benchmark']['total_return'], color='#ad573c', linestyle='--', label='50/50 buy & hold')
    axes[0].set(title='Same-date parameter comparison', ylabel='Cumulative return (%)')
    axes[0].legend(frameon=False, fontsize=8)
    axes[1].plot(daily.index, daily.nav, label='MA60', color='#425e70', lw=1.5)
    axes[1].plot(daily.index, benchmark, label='50/50 buy & hold', color='#ad573c', lw=1)
    axes[1].set(title='Daily account value', ylabel='USDT'); axes[1].legend(frameon=False, fontsize=8)
    axes[2].plot(daily.index, daily.exposure*100, color='#425e70', lw=.9)
    axes[2].set(title='MA60 exposure at the close', ylabel='Invested value / account value (%)', ylim=(-3, 100))
    for ax in axes[1:]:
        ax.set_xticks(pd.to_datetime(['2023-01-01', '2024-01-01', '2025-01-01', '2026-01-01'], utc=True))
        ax.set_xticklabels(['2023', '2024', '2025', '2026'])
    fig.suptitle('vectorbt 1.2.2: shared-cash BTC/ETH research example', fontsize=15, fontweight='bold')
    fig.savefig(OUT / 'study-overview.png', dpi=150)
    plt.close(fig)
    print(OUT / 'study-overview.png')


if __name__ == '__main__':
    main()
