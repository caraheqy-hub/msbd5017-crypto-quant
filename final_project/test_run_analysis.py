"""Single-run calculations on isolated data; no chain, Go or other case input."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
import yaml
import independent_replay
import run_analysis as a
import run_import as imports
from review_workflow import ROOT


class RunAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name);self.source=self.base/'native';self.source.mkdir()
        self.runs=self.base/'runs';self.results=self.base/'results'
        self.prices=self.base/'prices.parquet';self.code=self.base/'strategy.go'
        shutil.copyfile(ROOT/'final_project/input/ledgers/strategy_search.go',self.code)
        dates=pd.date_range('2024-01-01',periods=65,tz='UTC')
        rows=[]
        for s in independent_replay.SYMBOLS:
            for n,t in enumerate(dates):
                close=100+np.sin(n/2)*15+(3 if s=='ETHUSDT' else 0)
                rows.append(dict(time=t,symbol=s,open=close,close=close,high=close+2,low=close-2))
        self.data=pd.DataFrame(rows);self.data.to_parquet(self.prices)
        self.config=dict(kind='ma',period=3)
        self.engine=dict(broker='binance',decimal_precision=2,initial_capital=10000,
                         next_bar_execution=True,portfolio_calculation='average_cost',market_data_cache_size=1000)
        self.write_native()

    def write_native(self, flat=False):
        if flat:
            self.data.loc[:,['open','close','high','low']]=100.;self.data.to_parquet(self.prices)
        fills,_,_=independent_replay.simulate(self.data,self.config)
        ledger=pd.DataFrame(columns=['executed_at','symbol','order_type','executed_qty','executed_price','commission','balance'])
        if len(fills):
            ledger=pd.DataFrame(dict(executed_at=pd.to_datetime(fills.day,utc=True),symbol=fills.symbol,
                                     order_type=fills.side,executed_qty=fills.qty,executed_price=fills.price,
                                     commission=fills.fee,balance=fills.cash_after))
        (self.source/'state.db').mkdir(exist_ok=True);ledger.to_parquet(self.source/'state.db/trades.parquet')
        stats=[dict(id='same-native-run',timestamp='2026-01-01',symbol=s,strategy=dict(name='Example'),
                    strategy_config=self.config,backtest_config=self.engine,initial_balance=10000,
                    portfolio_calculation='average_cost',final_balance=12345) for s in independent_replay.SYMBOLS]
        (self.source/'stats.yaml').write_text(yaml.safe_dump(stats),encoding='utf8')

    def receive(self, prices=True):
        return imports.import_run(self.source,self.runs,market_data=self.prices if prices else None,strategy_source=self.code)

    def execute(self, run, mode='analyze'):
        return a.execute(run['run_id'],mode,self.runs,self.results)

    def test_nonhistorical_dates_period_and_count_pass_without_other_cases(self):
        run=self.receive();result=self.execute(run);r=result['record']
        self.assertEqual(r['diagnostic']['status'],'pass',r['errors'])
        self.assertEqual(r['replay']['status'],'pass');self.assertEqual(result['freshness'],'current')
        self.assertEqual(r['replay']['nav_days'],65)
        self.assertNotIn(r['replay']['observed_fills'],[168,390,172,730])
        self.assertNotEqual(r['account']['final_nav'],12345)
        self.assertNotEqual(r['account']['final_nav'],24690)
        self.assertEqual(r['provenance'],run['provenance'])
        self.assertIsNone(r['diagnostic']['metrics']['post2022_wealth_slice'])
        self.assertEqual([p.name for p in self.runs.iterdir()],[run['run_id']])

    def test_missing_prices_blocked_and_custom_strategy_unsupported(self):
        result=self.execute(self.receive(prices=False))
        self.assertEqual(result['record']['replay']['status'],'blocked')
        self.config['kind']='rsi'
        stats=yaml.safe_load((self.source/'stats.yaml').read_text())
        for s in stats:s['strategy_config']=self.config
        (self.source/'stats.yaml').write_text(yaml.safe_dump(stats))
        result=self.execute(self.receive());self.assertEqual(result['record']['replay']['status'],'unsupported')
        self.assertEqual(result['record']['file_integrity'],'match')

    def test_execution_rules_and_source_are_not_guessed(self):
        self.engine['next_bar_execution']=False;self.write_native()
        result=self.execute(self.receive());self.assertEqual(result['record']['replay']['status'],'unsupported')
        self.engine['next_bar_execution']=True;self.write_native();self.code.write_text('different code')
        result=self.execute(self.receive());self.assertEqual(result['record']['replay']['status'],'unsupported')

    def test_tampered_import_is_blocked_and_earlier_result_becomes_stale(self):
        run=self.receive();result=self.execute(run);old=result['record'];folder=self.runs/run['run_id']
        record_bytes=(self.results/old['analysis_id']/'record.json').read_bytes()
        (folder/'inputs/market-data.parquet').write_bytes(b'changed')
        self.assertEqual(a.show_result(old['analysis_id'],self.results)['freshness'],'stale')
        later=self.execute(run);self.assertEqual(later['record']['replay']['status'],'blocked')
        self.assertEqual((self.results/old['analysis_id']/'record.json').read_bytes(),record_bytes)

    def test_change_during_calculation_never_current(self):
        run=self.receive();compute=a.compute
        def mutate(*args):
            result=compute(*args)
            target=self.runs/run['run_id']/'inputs/strategy-source.go';target.write_bytes(target.read_bytes()+b' ')
            return result
        with patch.object(a,'compute',side_effect=mutate):result=self.execute(run)
        self.assertEqual(result['record']['replay']['status'],'pass')
        self.assertFalse(result['record']['inputs_stable']);self.assertEqual(result['freshness'],'stale')

    def test_valid_file_but_wrong_trade_fails_calculation(self):
        ledger=self.source/'state.db/trades.parquet';df=pd.read_parquet(ledger)
        df.loc[0,'executed_qty']+=1;df.to_parquet(ledger)
        result=self.execute(self.receive())
        self.assertEqual(result['record']['file_integrity'],'match')
        self.assertEqual(result['record']['replay']['status'],'fail')

    def test_zero_trades_and_separate_operations_and_unique_records(self):
        self.write_native(flat=True);run=self.receive()
        first=self.execute(run,'diagnose');self.assertEqual(first['record']['diagnostic']['status'],'pass',first['record']['errors'])
        self.assertEqual(first['record']['replay']['status'],'not_run')
        second=self.execute(run,'replay');self.assertEqual(second['record']['replay']['status'],'pass',second['record']['errors'])
        self.assertEqual(second['record']['replay']['observed_fills'],0)
        self.assertEqual(second['record']['diagnostic']['status'],'not_run')
        self.assertNotEqual(first['record']['analysis_id'],second['record']['analysis_id'])

    def test_invalid_result_id_and_error_record_saved(self):
        with self.assertRaises(ValueError):a.show_result('../secret',self.results)
        with patch.object(a,'compute',side_effect=RuntimeError('test unexpected failure')):
            result=self.execute(self.receive())
        self.assertEqual(result['record']['replay']['status'],'fail')
        self.assertTrue((self.results/result['record']['analysis_id']/'record.json').is_file())


if __name__=='__main__':unittest.main()
