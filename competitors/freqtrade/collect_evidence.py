"""Read native JSON/CSV outputs; do not treat our summary as a native feature."""
import hashlib
import json
from pathlib import Path
import zipfile
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'build/freqtrade-study'
EVIDENCE = Path(__file__).resolve().parent / 'evidence'


def main():
    study = json.loads((OUT / 'study.json').read_text(encoding='utf-8'))
    if not all(x['status'] == 'pass' for x in study['tasks']):
        raise ValueError('At least one native task failed; inspect logs')
    chosen = None
    for file in sorted((OUT / 'backtest_results').glob('*.zip'), reverse=True):
        with zipfile.ZipFile(file) as z:
            report_name = file.stem + '.json'
            result = json.loads(z.read(report_name))
            if len(result['strategy']) == 3:
                chosen = (file, result, z.namelist())
                break
    if chosen is None:
        raise ValueError('Missing three-strategy native comparison')
    file, result, contents = chosen
    meta = json.loads(file.with_suffix('.meta.json').read_text(encoding='utf-8'))
    rows = []
    for name, s in result['strategy'].items():
        trades = s['trades']
        pnl = sum(x['profit_abs'] for x in trades)
        if abs(pnl-s['profit_total_abs']) > 1e-6:
            raise ValueError('Native trade P&L does not sum to native total')
        # Supplemental calculation by us; not an advertised native statistic.
        top5 = sum(sorted((x['profit_abs'] for x in trades if x['profit_abs'] > 0), reverse=True)[:5])
        rows.append(dict(strategy=name, round_trips=s['total_trades'], total_return=s['profit_total'],
                         final_balance=s['final_balance'], market_change=s['market_change'],
                         native_closed_trade_drawdown=s['max_drawdown_account'],
                         native_wallet_drawdown=s['wallet_stats']['max_drawdown_account'],
                         native_closed_trade_sharpe=s['sharpe'],
                         native_wallet_sharpe=s['wallet_stats']['sharpe'],
                         native_run_id=meta[name]['run_id'], notes=meta[name]['notes'],
                         annual_closed_pnl=s['periodic_breakdown']['year'],
                         supplemental_by_group27=dict(top5_net_pnl=top5,
                             top5_share_of_total_net_pnl=top5/pnl if pnl else None,
                             remainder_net_pnl=pnl-top5)))
    indicators = pd.read_csv(OUT / 'backtest_results/indicators.csv')
    if len(indicators) != 83 or abs(indicators.iloc[0]['ma (entry)']-40913.12033333334) > 1e-8:
        raise ValueError('Signal CSV is not the intended MA60 case')
    lookahead = pd.read_csv(OUT / 'lookahead.csv')
    EVIDENCE.mkdir(exist_ok=True)
    for name in ('backtest', 'backtest_ma60', 'analysis', 'show', 'lookahead', 'recursive'):
        (EVIDENCE / f'{name}.log').write_text((OUT / f'{name}.log').read_text(encoding='utf-8'),
                                           encoding='utf-8', newline='\n')
    for source, name in ((OUT / 'backtest_results/indicators.csv', 'ma60-indicators.csv'),
                         (OUT / 'lookahead.csv', 'lookahead.csv')):
        (EVIDENCE / name).write_text(source.read_text(encoding='utf-8'), encoding='utf-8', newline='\n')
    evidence = dict(study=study, native_result=dict(filename=file.name, sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                     contents=contents), cases=rows, signal_csv_rows=len(indicators),
                     lookahead=lookahead.astype(object).where(pd.notna(lookahead), None).to_dict(orient='records'),
                     caveats=['Native year breakdown is P&L of trades closed that year, not mark-to-market annual return.',
                              'Native market_change is not our fee-adjusted shared-account buy-and-hold benchmark.',
                              'Native closed-trade and wallet drawdowns differ; neither is labelled Argo daily-NAV MDD.',
                              'Top-5 concentration here is our calculation from native exported trades.'])
    (EVIDENCE / 'summary.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2, allow_nan=False)+'\n',
                                          encoding='utf-8', newline='\n')
    print(json.dumps(rows, indent=2))


if __name__ == '__main__':
    main()
