"""Independent, read-only comparison with current official market observations.

No engine execution, signing, sender-selected URLs or changes to received files.
"""
import argparse
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
from pathlib import Path
import time
import urllib.error
import urllib.parse
import urllib.request

import pandas as pd
from run_import import regular

FIELDS = ('open', 'high', 'low', 'close', 'volume')
SYMBOLS = ('BTCUSDT', 'ETHUSDT')
DAY_MS = 86_400_000
MAX_BARS = 10_000
MAX_RESPONSE = 2_000_000
SCOPE = ('Agreement of supplied market data with official data observed at verification time. '
         'Does not authenticate historical engine inputs, source/build identity, strategy validity, or prevent p-hacking.')
PRECISION = ('Decimal equality first; otherwise require exact equality to the official decimal rounded '
             'to IEEE-754 float64. No absolute/relative tolerance is applied.')


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    return hashlib.sha256(regular(path).read_bytes()).hexdigest()


class Unsupported(ValueError):
    pass


class Unavailable(ValueError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class BinanceSpot:
    """Small provider contract: fetch(symbol, start_ms, end_ms, evidence, requests).

    Returns rows keyed by UTC opening milliseconds, with Decimal OHLCV values.
    Transport injection is for offline fixtures; production always uses HTTPS.
    """
    endpoint = 'https://data-api.binance.vision/api/v3/klines'
    version = 'binance-spot-utc-daily-v1'

    def __init__(self, transport=None, deadline_seconds=90):
        self.transport = transport or self._get
        self.deadline = time.monotonic() + deadline_seconds

    def _get(self, url):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise Unavailable('Provider time budget exceeded')
        request = urllib.request.Request(url, headers={'User-Agent': 'ArgoIndependentMarketVerification/1.0'})
        # Redirects are rejected, not followed to a sender-controlled destination.
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=min(8, remaining)) as response:
            if response.status != 200:
                raise Unavailable('Official endpoint did not return HTTP 200')
            return response.read(MAX_RESPONSE + 1)

    def fetch(self, symbol, start, end, evidence, requests):
        if symbol not in SYMBOLS:
            raise Unsupported('Only BTCUSDT and ETHUSDT Spot are supported')
        result = {}
        cursor = start
        while cursor <= end:
            if time.monotonic() >= self.deadline or len(requests) >= 24:
                raise Unavailable('Provider request/time budget exceeded')
            params = dict(symbol=symbol, interval='1d', startTime=cursor, endTime=end, limit=1000, timeZone='0')
            url = self.endpoint + '?' + urllib.parse.urlencode(params)
            raw = None
            for attempt in range(2):
                if len(requests) >= 24 or time.monotonic() >= self.deadline:
                    raise Unavailable('Provider request/time budget exceeded')
                observation = dict(url=url, parameters=params, observed_at=now(), attempt=attempt + 1)
                requests.append(observation)
                try:
                    raw = self.transport(url)
                    if not isinstance(raw, bytes) or len(raw) > MAX_RESPONSE:
                        raise Unavailable('Invalid or oversized official response')
                    name = f'response-{len(requests):03d}.json'
                    with (evidence / name).open('xb') as stream:
                        stream.write(raw)
                    observation.update(http_status=200, raw_file=name, bytes=len(raw),
                                       sha256=hashlib.sha256(raw).hexdigest())
                    break
                except (OSError, ValueError) as error:
                    observation['error'] = str(error)[:200]
                    if isinstance(error, urllib.error.HTTPError):
                        observation['http_status'] = error.code
                        retry = error.code == 429 or error.code >= 500
                    else:
                        retry = isinstance(error, (OSError, TimeoutError))
                    if attempt or not retry:
                        raise Unavailable(observation['error']) from error
                    time.sleep(.25)
            try:
                rows = json.loads(raw)
                if not isinstance(rows, list) or not 1 <= len(rows) <= 1000:
                    raise ValueError('Empty, oversized or non-array Kline page')
                previous = cursor - DAY_MS
                for row in rows:
                    if not isinstance(row, list) or len(row) != 12:
                        raise ValueError('Invalid Kline schema')
                    opened, closed = row[0], row[6]
                    if type(opened) is not int or type(closed) is not int:
                        raise ValueError('Kline timestamps must be milliseconds')
                    if opened != previous + DAY_MS or not cursor <= opened <= end or opened % DAY_MS or closed != opened + DAY_MS - 1:
                        raise ValueError('Missing, duplicate, unordered or out-of-range official daily bar')
                    if any(not isinstance(v, str) for v in row[1:6]):
                        raise ValueError('Kline OHLCV must be decimal strings')
                    values = dict(zip(FIELDS, map(Decimal, row[1:6])))
                    if not valid_values(values):
                        raise ValueError('Invalid official OHLCV')
                    result[opened] = values
                    previous = opened
                cursor = previous + DAY_MS
            except (ValueError, TypeError, InvalidOperation, OverflowError) as error:
                raise Unavailable('Invalid/incomplete official data: ' + str(error)) from error
        return result


# Add future suppliers here; never resolve an endpoint from a research package.
PROVIDERS = {'binance_spot': BinanceSpot}


def valid_values(values):
    return (all(v.is_finite() for v in values.values()) and
            all(values[f] > 0 for f in FIELDS[:4]) and values['volume'] >= 0 and
            values['low'] <= min(values['open'], values['close']) <= max(values['open'], values['close']) <= values['high'])


def not_run(reason='Reviewer did not request independent market verification'):
    return dict(status='NOT RUN', reviewer_selected_source=None, reason=reason, scope=SCOPE)


def verify(path, evidence_directory, provider='binance_spot', *, transport=None):
    """Create new evidence only; caller must supply an unused output directory."""
    evidence = Path(evidence_directory)
    evidence.mkdir(parents=True, exist_ok=False)
    record = dict(schema_version='argo.market-verification.v1', status='NOT RUN', started_at=now(),
                  reviewer_selected_source=provider, package_source_claim='Not used to select or authenticate provider',
                  market='Spot', interval='1d', timezone='UTC', fields=list(FIELDS), precision_policy=PRECISION,
                  scope=SCOPE, requests=[], mismatches=[], mismatch_count=0, matching_bars=0,
                  compared_bars=0, decimal_equal_values=0, float64_roundtrip_values=0,
                  max_abs_difference={f:'0' for f in FIELDS}, coverage=dict(expected_bars=0, official_bars=0, complete=False))
    try:
        if provider not in PROVIDERS:
            raise Unsupported('Unsupported reviewer-selected data provider')
        path = regular(path)
        before = digest(path)
        record['input_sha256'] = before
        data = pd.read_parquet(path)
        if not {'time', 'symbol', *FIELDS}.issubset(data.columns) or data.empty:
            raise Unsupported('Nonempty time/symbol/OHLCV Parquet required')
        if set(data.symbol.unique()) != set(SYMBOLS):
            raise Unsupported('Expected BTCUSDT and ETHUSDT Spot; provider is selected by reviewer, not inferred from package claims')
        if not isinstance(data.time.dtype, pd.DatetimeTZDtype) or str(data.time.dt.tz) != 'UTC':
            raise Unsupported('Timezone-aware UTC opening timestamps required')
        if data.time.isna().any() or not (data.time == data.time.dt.normalize()).all():
            raise Unsupported('Only UTC daily opening timestamps are supported')
        if any(str(data[f].dtype) != 'float64' for f in FIELDS):
            raise Unsupported('OHLCV must use float64, matching the validated Argo import format')
        start, end = data.time.min(), data.time.max()
        start_ms, end_ms = start.value // 1_000_000, end.value // 1_000_000
        days = (end_ms - start_ms) // DAY_MS + 1
        if days * len(SYMBOLS) > MAX_BARS or len(data) > MAX_BARS:
            raise Unsupported('Daily verification exceeds the 10,000-bar limit')
        if end >= pd.Timestamp.now(tz='UTC').normalize():
            raise Unsupported('Only fully closed UTC daily bars can be verified')
        record['coverage'].update(start=start.isoformat(), end=end.isoformat(), symbols=list(SYMBOLS),
                                  supplied_bars=len(data), expected_bars=days * len(SYMBOLS))
        adapter = PROVIDERS[provider](transport=transport)
        record['adapter_version'] = adapter.version
        maxima = {f:Decimal(0) for f in FIELDS}

        def mismatch(kind, symbol, opened, **details):
            record['mismatch_count'] += 1
            if len(record['mismatches']) < 50:
                record['mismatches'].append(dict(kind=kind, symbol=symbol, time=pd.to_datetime(opened, unit='ms', utc=True).isoformat(), **details))

        for symbol in SYMBOLS:
            official = adapter.fetch(symbol, start_ms, end_ms, evidence, record['requests'])
            if set(official) != set(range(start_ms, end_ms + DAY_MS, DAY_MS)):
                raise Unavailable('Provider did not cover every requested daily opening time')
            record['coverage']['official_bars'] += len(official)
            local = data[data.symbol == symbol]
            groups = {int(ts.value // 1_000_000):group for ts, group in local.groupby('time')}
            for opened, remote in official.items():
                group = groups.get(opened)
                if group is None:
                    mismatch('missing_local_bar', symbol, opened)
                    continue
                if len(group) != 1:
                    mismatch('duplicate_local_bar', symbol, opened, rows=len(group))
                    continue
                record['compared_bars'] += 1
                matches = True
                for field in FIELDS:
                    actual = float(group.iloc[0][field])
                    if not math.isfinite(actual):
                        mismatch('invalid_local_value', symbol, opened, field=field)
                        matches = False
                        continue
                    delta = abs(Decimal(str(actual)) - remote[field])
                    maxima[field] = max(maxima[field], delta)
                    record['max_abs_difference'][field] = str(maxima[field])
                    if Decimal(str(actual)) == remote[field]:
                        record['decimal_equal_values'] += 1
                    elif actual == float(remote[field]):
                        record['float64_roundtrip_values'] += 1
                    else:
                        mismatch('value_difference', symbol, opened, field=field, supplied=str(actual), official=str(remote[field]), abs_difference=str(delta))
                        matches = False
                record['matching_bars'] += int(matches)
        record['max_abs_difference'] = {f:str(value) for f,value in maxima.items()}
        record['coverage']['complete'] = record['coverage']['official_bars'] == record['coverage']['expected_bars']
        record['status'] = 'MISMATCH' if record['mismatch_count'] else 'MATCH'
        record['input_unchanged'] = digest(path) == before
        if not record['input_unchanged']:
            record.update(status='UNAVAILABLE', reason='Market input changed during verification')
    except Unsupported as error:
        record.update(status='UNSUPPORTED', reason=str(error))
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as error:
        record.update(status='UNAVAILABLE', reason=str(error)[:300])
    finally:
        record['completed_at'] = now()
        with (evidence / 'result.json').open('x', encoding='utf8') as stream:
            json.dump(record, stream, indent=2, allow_nan=False)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--market-data', type=Path, required=True)
    parser.add_argument('--evidence-directory', type=Path, required=True, help='New, unused output directory')
    parser.add_argument('--provider', default='binance_spot', choices=list(PROVIDERS))
    args = parser.parse_args()
    result = verify(args.market_data, args.evidence_directory, args.provider)
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result['status'] == 'MATCH' else 1


if __name__ == '__main__':
    raise SystemExit(main())
