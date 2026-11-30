"""Convert our existing public daily prices; never download or place orders."""
import hashlib
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'build/freqtrade-study'


def main():
    source = ROOT / 'final_project/input/btc_eth_daily.parquet'
    data = pd.read_parquet(source)
    folder = OUT / 'data/binance'
    folder.mkdir(parents=True, exist_ok=True)
    records = []
    for symbol, frame in data.groupby('symbol', sort=True):
        frame = frame.sort_values('time').rename(columns={'time': 'date'})
        frame = frame[['date', 'open', 'high', 'low', 'close', 'volume']].reset_index(drop=True)
        if frame.date.duplicated().any() or frame.isna().any().any():
            raise ValueError('Duplicate or missing prices')
        name = symbol.replace('USDT', '_USDT') + '-1d.feather'
        frame.to_feather(folder / name)
        records.append(dict(file=name, rows=len(frame), start=str(frame.date.min()), end=str(frame.date.max())))
    config = dict(
        dry_run=True, dry_run_wallet=10000, trading_mode='spot', margin_mode='',
        max_open_trades=2, stake_currency='USDT', stake_amount='unlimited',
        tradable_balance_ratio=1.0, timeframe='1d', fee=0.001, fiat_display_currency='USD',
        dataformat_ohlcv='feather',
        exchange=dict(name='binance', key='', secret='',
                      ccxt_config={'timeout': 20000, 'options': {'fetchMarkets': {'types': ['spot']}},
                                   'urls': {'api': {'public': 'https://data-api.binance.vision/api/v3'}}},
                      pair_whitelist=['BTC/USDT', 'ETH/USDT'], pair_blacklist=[]),
        pairlists=[{'method': 'StaticPairList'}],
        entry_pricing=dict(price_side='other', use_order_book=False, order_book_top=1,
                           price_last_balance=0.0, check_depth_of_market={'enabled': False, 'bids_to_ask_delta': 1}),
        exit_pricing=dict(price_side='other', use_order_book=False, order_book_top=1),
        unfilledtimeout=dict(entry=10, exit=10, exit_timeout_count=0, unit='minutes'),
        bot_name='Group27 workflow comparison', initial_state='stopped')
    (OUT / 'config.json').write_text(json.dumps(config, indent=2)+'\n', encoding='utf-8', newline='\n')
    (OUT / 'input_manifest.json').write_text(json.dumps(dict(
        source='final_project/input/btc_eth_daily.parquet',
        sha256=hashlib.sha256(source.read_bytes()).hexdigest(), files=records,
        scope='Native Freqtrade workflow exercise; not execution parity with Argo.'), indent=2)+'\n',
        encoding='utf-8', newline='\n')
    for name in ('backtest_results', 'strategies'):
        (OUT / name).mkdir(exist_ok=True)
    print(OUT)


if __name__ == '__main__':
    main()
