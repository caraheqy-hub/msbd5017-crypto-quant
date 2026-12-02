"""Write original project prices in LEAN's native daily crypto ZIP format."""
import hashlib
import json
from pathlib import Path
import shutil
import zipfile
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'build/quantconnect-study'
LEAN = ROOT / 'build/quantconnect-src'


def main():
    source = ROOT / 'final_project/input/btc_eth_daily.parquet'
    data = pd.read_parquet(source)
    target = OUT / 'data/crypto/binance/daily'
    target.mkdir(parents=True, exist_ok=True)
    for name in ('market-hours', 'symbol-properties'):
        shutil.copytree(LEAN / 'Data' / name, OUT / 'data' / name, dirs_exist_ok=True)
    for symbol, frame in data.groupby('symbol', sort=True):
        lines = []
        for row in frame.sort_values('time').itertuples():
            lines.append(','.join([row.time.strftime('%Y%m%d %H:%M'),
                *(str(getattr(row, c)) for c in ('open', 'high', 'low', 'close', 'volume'))]))
        with zipfile.ZipFile(target / (symbol.lower() + '_trade.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
            entry = zipfile.ZipInfo(symbol.lower()+'.csv', date_time=(1980, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(entry, '\n'.join(lines)+'\n')
    payload = dict(source='final_project/input/btc_eth_daily.parquet',
                   sha256=hashlib.sha256(source.read_bytes()).hexdigest(), rows=len(data),
                   format='Native LEAN crypto/binance/daily/<ticker>_trade.zip, UTC start timestamps, unscaled OHLCV')
    (OUT / 'input_manifest.json').write_text(json.dumps(payload, indent=2)+'\n', encoding='utf-8', newline='\n')
    shutil.copyfile(Path(__file__).with_name('Group27CryptoResearchAlgorithm.cs'),
                    LEAN / 'Algorithm.CSharp/Group27CryptoResearchAlgorithm.cs')
    print(OUT)


if __name__ == '__main__':
    main()
