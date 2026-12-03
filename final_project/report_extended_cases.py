"""Collect report evidence from saved Argo runs by rebuilding shared cash NAV.

Usage: python final_project/report_extended_cases.py --runs RUN_ROOT --prices DATA
       --output docs/evidence/2026-12-03-extended-cases.json
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

CASES = {
    "ma20": "Search/02_ma20/btc_eth_daily",
    "ma60": "Search/03_ma60/btc_eth_daily",
    "ema20": "Search/04_ema20/btc_eth_daily",
    "rsi14": "Search/05_rsi14/btc_eth_daily",
    "williams14": "Search/06_williams14/btc_eth_daily",
    "psy14": "Search/07_psy14/btc_eth_daily",
    "macd": "01_macd/btc_eth_daily",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collect(runs, prices):
    data = pd.read_parquet(prices)
    data["time"] = pd.to_datetime(data["time"], utc=True)
    close = data.pivot(index="time", columns="symbol", values="close").sort_index()
    opens = data.pivot(index="time", columns="symbol", values="open").sort_index()
    if close.isna().any().any() or opens.isna().any().any():
        raise ValueError("Missing price bars")
    result = []
    for name, relative in CASES.items():
        folder = runs / relative
        ledger = folder / "state.db/trades.parquet"
        trades = pd.read_parquet(ledger)
        trades["day"] = pd.to_datetime(trades.executed_at, utc=True)
        trades = trades.sort_values("day", kind="stable")
        if not set(trades.day).issubset(set(close.index)):
            raise ValueError(f"{name}: unknown trade dates")
        grouped = {d: g for d, g in trades.groupby("day", sort=False)}
        cash, positions, values = 10000.0, dict.fromkeys(close.columns, 0.0), []
        error, minimum_cash, fees = 0.0, cash, 0.0
        for day, row in close.iterrows():
            group = grouped.get(day)
            if group is not None:
                for t in group.itertuples():
                    if t.order_type not in ("BUY", "SELL") or t.symbol not in positions:
                        raise ValueError(f"{name}: unknown trade")
                    qty, price, fee = float(t.executed_qty), float(t.executed_price), float(t.commission)
                    if qty <= 0 or abs(price - opens.loc[day, t.symbol]) > 1e-8:
                        raise ValueError(f"{name}: fill price/quantity mismatch")
                    if abs(fee - qty * price * .001) > 1e-6:
                        raise ValueError(f"{name}: fee mismatch")
                    sign = 1 if t.order_type == "BUY" else -1
                    cash -= sign * qty * price + fee
                    positions[t.symbol] += sign * qty
                    error = max(error, abs(cash - float(t.balance)))
                    minimum_cash = min(minimum_cash, cash)
                    fees += fee
                    if error > 1e-6 or cash < -1e-6 or min(positions.values()) < -1e-8:
                        raise ValueError(f"{name}: cash/position reconciliation failed")
            values.append(cash + sum(positions[s] * row[s] for s in positions))
        nav = np.asarray(values)
        orders = folder / "state.db/orders.parquet"
        status_counts = pd.read_parquet(orders).status.value_counts().to_dict()
        result.append(dict(case=name, source_relative_path=relative, fills=len(trades),
                           return_total=float(nav[-1] / 10000 - 1),
                           max_drawdown=float((nav / np.maximum.accumulate(nav) - 1).min()),
                           final_nav=float(nav[-1]), fees=float(fees), nav_days=len(nav),
                           max_cash_error=error, minimum_cash_after_fill=minimum_cash,
                           order_status_counts={str(k): int(v) for k, v in status_counts.items()},
                           ledger_sha256=sha(ledger), orders_sha256=sha(orders),
                           stats_sha256=sha(folder / "stats.yaml"),
                           validation="shared-account reconstruction from saved fills"))
    return dict(schema="group27.extended-case-evidence.v1", price_sha256=sha(prices),
                method="Stable fill order; reconcile every cash balance; next-open prices; 10bp fees; daily close NAV.",
                signal_replay_cases=["ma60", "ema20", "williams14"], cases=result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--prices", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    evidence = collect(args.runs, args.prices)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for c in evidence["cases"]:
        print(f"{c['case']:12} {c['return_total']:+.2%} {c['max_drawdown']:.2%} {c['fills']:4} cash_error={c['max_cash_error']:.2e}")
