"""Frozen MA-period checks using the Python reference, not a new Argo run."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from independent_replay import simulate

HERE=Path(__file__).resolve().parent


def main():
    data=pd.read_parquet(HERE/'input/btc_eth_daily.parquet')
    rows=[]
    for period in (54,60,66,75):
        fills,nav,rejects=simulate(data,{'kind':'ma','period':period})
        if not np.isfinite(nav).all() or (nav<=0).any():raise ValueError('Invalid NAV')
        rows.append(dict(period=period,total_return=float(nav[-1]/10000-1),
                         max_drawdown=float(np.min(nav/np.maximum.accumulate(nav)-1)),
                         trades=len(fills),fees=float(fills.fee.sum()),rejects=rejects,
                         first_signal_possible_bar=period))
    baseline=json.loads((HERE/'cases/ma60/case_summary.json').read_text(encoding='utf-8'))
    reference=next(x for x in rows if x['period']==60)
    if abs(reference['total_return']-baseline['return'])>1e-8:raise ValueError('MA60 baseline changed')
    out=HERE/'diagnostics/parameter_sensitivity.json'
    out.write_text(json.dumps(dict(schema='group27.reference-sensitivity.v1',
        method='Python reference, frozen periods 54/60/66/75; same prices and costs; natural period-specific warmup.',
        limitations=['Previously observed historical sample; not unseen holdout.',
                     'Not a new Go engine run or proof of general parameter robustness.',
                     'Different periods have different first eligible signal dates.'],rows=rows),indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({'output':str(out),'rows':rows}))


if __name__=='__main__':main()
