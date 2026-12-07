"""Offline provider fixtures: no backtests, chain transactions, or live API dependency."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse
import urllib.error

import pandas as pd
import market_data_verification as m


def candles(data):
    def transport(url):
        u=urlparse(url);assert u.hostname=='data-api.binance.vision' and u.path=='/api/v3/klines'
        q=parse_qs(u.query);symbol=q['symbol'][0]
        assert q['interval']==['1d'] and q['timeZone']==['0']
        start,end=int(q['startTime'][0]),int(q['endTime'][0])
        selected=data[(data.symbol==symbol)&(data.time>=pd.to_datetime(start,unit='ms',utc=True))&(data.time<=pd.to_datetime(end,unit='ms',utc=True))].sort_values('time').head(int(q['limit'][0]))
        rows=[]
        for row in selected.itertuples():
            ts=int(row.time.value//1_000_000)
            rows.append([ts,*[str(getattr(row,f)) for f in m.FIELDS],ts+m.DAY_MS-1,'0',1,'0','0','0'])
        return json.dumps(rows).encode()
    return transport


class MarketTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.path=self.root/'prices.parquet'
        self.data=self.frame(3);self.data.to_parquet(self.path)
        self.transport=candles(self.data.copy())
        self.count=0

    def frame(self, days):
        return pd.DataFrame([dict(time=t,symbol=s,open=100.,high=102.,low=99.,close=101.,volume=10.)
                             for t in pd.date_range('2022-01-01',periods=days,tz='UTC') for s in m.SYMBOLS])

    def verify(self, transport=None, provider='binance_spot'):
        self.count+=1
        return m.verify(self.path,self.root/str(self.count),provider,transport=transport or self.transport)

    def test_original_exact_coverage_and_response_evidence(self):
        before=self.path.read_bytes();r=self.verify()
        self.assertEqual(r['status'],'MATCH');self.assertEqual(r['matching_bars'],6)
        self.assertEqual(r['decimal_equal_values'],30);self.assertTrue(r['coverage']['complete'])
        self.assertEqual(self.path.read_bytes(),before)
        for request in r['requests']:
            self.assertEqual(m.digest(self.root/str(self.count)/request['raw_file']),request['sha256'])

    def test_changed_price_and_volume_and_nonfinite_are_mismatch(self):
        for field, value in [('close',100.99),('volume',10.00000001),('open',float('nan'))]:
            with self.subTest(field=field):
                data=self.data.copy();data.loc[0,field]=value;data.to_parquet(self.path)
                r=self.verify();self.assertEqual(r['status'],'MISMATCH')
                self.assertEqual(r['mismatches'][0]['field'],field)

    def test_missing_and_duplicate_bars(self):
        self.data.drop(index=2).to_parquet(self.path)
        r=self.verify();self.assertEqual(r['status'],'MISMATCH');self.assertEqual(r['mismatches'][0]['kind'],'missing_local_bar')
        pd.concat([self.data,self.data.iloc[[0]]]).to_parquet(self.path)
        r=self.verify();self.assertEqual(r['status'],'MISMATCH');self.assertEqual(r['mismatches'][0]['kind'],'duplicate_local_bar')

    def test_pagination_1001_days_and_exact_end_boundary(self):
        data=self.frame(1001);data.to_parquet(self.path)
        r=self.verify(candles(data))
        self.assertEqual(r['status'],'MATCH');self.assertEqual(r['matching_bars'],2002)
        self.assertEqual(len(r['requests']),4)
        for request in r['requests']:
            self.assertEqual(request['parameters']['endTime'],int(data.time.max().value//1_000_000))
        first,second=r['requests'][:2]
        self.assertEqual(second['parameters']['startTime']-first['parameters']['startTime'],1000*m.DAY_MS)

    def test_decimal_format_and_exact_float64_roundtrip_no_loose_tolerance(self):
        data=self.data.copy();data.loc[:,list(m.FIELDS)]=.1;data.to_parquet(self.path)
        original=candles(data)
        def transport(url):
            rows=json.loads(original(url))
            for row in rows:
                for i in range(1,6):row[i]='0.100000000000000001'
            return json.dumps(rows).encode()
        r=self.verify(transport);self.assertEqual(r['status'],'MATCH');self.assertEqual(r['float64_roundtrip_values'],30)
        data.loc[0,'volume']=.10000000000000002;data.to_parquet(self.path)
        self.assertEqual(self.verify(transport)['status'],'MISMATCH')

    def test_network_failure_and_429_are_unavailable_not_match(self):
        for error in [TimeoutError('offline'),urllib.error.HTTPError(m.BinanceSpot.endpoint,429,'limited',{},None)]:
            with self.subTest(error=error),patch.object(m.time,'sleep'):
                def unavailable(url):raise error
                r=self.verify(unavailable);self.assertEqual(r['status'],'UNAVAILABLE')
                self.assertFalse(r['coverage']['complete']);self.assertEqual(len(r['requests']),2)

    def test_partial_empty_duplicate_out_of_range_and_bad_responses(self):
        valid=json.loads(self.transport(m.BinanceSpot.endpoint+'?symbol=BTCUSDT&startTime=1640995200000&endTime=1641168000000&limit=1000&interval=1d&timeZone=0'))
        bads=[b'[]',b'{}',b'not-json',json.dumps([valid[0],valid[0]]).encode(),json.dumps(valid[1:]).encode(),b'x'*(m.MAX_RESPONSE+1)]
        for raw in bads:
            with self.subTest(raw=raw[:30]):self.assertEqual(self.verify(lambda url:raw)['status'],'UNAVAILABLE')
        def partial(url):
            return json.dumps(valid[:1]).encode() if 'startTime=1640995200000' in url else b'[]'
        self.assertEqual(self.verify(partial)['status'],'UNAVAILABLE')

    def test_unsupported_source_symbols_timezone_interval_dtype_and_open_bar(self):
        self.assertEqual(self.verify(provider='sender-url')['status'],'UNSUPPORTED')
        for change in ['symbol','timezone','interval','dtype','open_bar']:
            data=self.data.copy()
            if change=='symbol':data.loc[0,'symbol']='BTCUSD'
            if change=='timezone':data['time']=data.time.dt.tz_localize(None)
            if change=='interval':data['time']+=pd.Timedelta(hours=1)
            if change=='dtype':data['open']=data.open.astype('float32')
            if change=='open_bar':data['time']+=pd.Timestamp.now(tz='UTC').normalize()-data.time.max()
            data.to_parquet(self.path)
            with self.subTest(change=change):self.assertEqual(self.verify()['status'],'UNSUPPORTED')

    def test_input_changes_during_fetch_are_unavailable(self):
        def changing(url):
            raw=self.transport(url);self.data.iloc[:-1].to_parquet(self.path);return raw
        self.assertEqual(self.verify(changing)['status'],'UNAVAILABLE')

    def test_evidence_directory_cannot_overwrite_previous_record(self):
        r=self.verify();path=self.root/str(self.count)/'result.json';before=path.read_bytes()
        with self.assertRaises(FileExistsError):m.verify(self.path,path.parent,transport=self.transport)
        self.assertEqual(path.read_bytes(),before)


if __name__=='__main__':unittest.main()
