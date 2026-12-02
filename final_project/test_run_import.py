"""Isolated run import tests; supplied files are never executed."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import uuid

import pandas as pd
import yaml
import run_import as r


class RunImportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name); self.source = self.base/'native'; self.source.mkdir()
        self.store = self.base/'store'
        self.stats = [dict(id='native-123', symbol='BTCUSDT', timestamp='2026-01-01',
                           strategy=dict(name='A custom strategy'), strategy_config=dict(kind='custom', period=7),
                           backtest_config=dict(fee=0.002), initial_balance=1234,
                           trades_file_path='../../private/trades.parquet')]
        self.save()
        (self.source/'state.db').mkdir()
        pd.DataFrame([dict(symbol='BTCUSDT', executed_at=pd.Timestamp('2025-02-03', tz='UTC'),
                           executed_qty=1)]).to_parquet(self.source/'state.db/trades.parquet')

    def save(self):
        (self.source/'stats.yaml').write_text(yaml.safe_dump(self.stats), encoding='utf8')

    def test_arbitrary_strategy_and_repeated_native_id_have_independent_identity(self):
        first = r.import_run(self.source, self.store); second = r.import_run(self.source, self.store)
        self.assertNotEqual(first['run_id'], second['run_id'])
        self.assertEqual(first['native_run_id'], second['native_run_id'])
        self.assertEqual(first['strategy']['type'], 'custom')
        self.assertEqual(first['execution_config'], dict(fee=0.002))
        self.assertEqual(first['tables']['trades']['rows'], 1)
        self.assertEqual(first['provenance']['build_identity'], 'unknown')
        self.assertEqual(first['checks']['independent_replay'], 'not_run')
        self.assertEqual(len(r.list_runs(self.store)['runs']), 2)
        self.assertEqual(r.show_run(first['run_id'], self.store)['snapshot_integrity'], 'match')

    def test_missing_optional_materials_and_missing_ledger_do_not_fake_completeness(self):
        (self.source/'state.db/trades.parquet').unlink()
        self.stats[0].pop('strategy_config'); self.stats[0].pop('backtest_config'); self.save()
        result = r.import_run(self.source, self.store, market_data=self.base/'absent.parquet')
        states = {e['role']: e['state'] for e in result['files']}
        self.assertEqual(states['trades'], 'missing'); self.assertEqual(states['market_data'], 'missing')
        self.assertEqual(states['strategy_source'], 'not_supplied')
        self.assertFalse(result['source_completeness']['strategy_config_available'])

    def test_unsafe_yaml_and_multiple_runs_rejected(self):
        self.stats.append(dict(self.stats[0], id='other')); self.save()
        with self.assertRaises(ValueError): r.import_run(self.source, self.store)
        (self.source/'stats.yaml').write_text('!!python/object/apply:os.system ["echo BAD"]')
        with self.assertRaises(yaml.YAMLError): r.import_run(self.source, self.store)

    def test_no_supplied_code_or_outside_paths_read(self):
        (self.source/'run.py').write_text('raise RuntimeError("must not execute")')
        result = r.import_run(self.source, self.store)
        self.assertFalse(any('run.py' in e['path'] for e in result['files']))
        self.assertFalse((self.store/result['run_id']/'run.py').exists())
        self.assertEqual(result['tables']['trades']['rows'], 1)

    def test_explicit_sources_are_unverified_not_historical_build_proof(self):
        source = self.base/'source.go'; source.write_bytes(b'package custom\r\n')
        prices = self.base/'prices.parquet'
        pd.DataFrame([dict(time=pd.Timestamp('2025-01-01', tz='UTC'), symbol='BTCUSDT')]).to_parquet(prices)
        result = r.import_run(self.source, self.store, strategy_source=source, market_data=prices)
        self.assertEqual(result['provenance']['source_identity'], 'unverified')
        self.assertEqual(result['provenance']['runtime_input_identity'], 'unverified')
        self.assertEqual(result['tables']['market_data']['rows'], 1)
        self.assertEqual((self.store/result['run_id']/'inputs/strategy-source.go').read_bytes(), source.read_bytes())

    def test_snapshot_tamper_does_not_rewrite_import_record(self):
        result = r.import_run(self.source, self.store); folder = self.store/result['run_id']
        before = (folder/'run.json').read_bytes()
        (folder/'results/state.db/trades.parquet').write_bytes(b'altered')
        self.assertEqual(r.show_run(result['run_id'], self.store)['snapshot_integrity'], 'changed')
        self.assertEqual((folder/'run.json').read_bytes(), before)
        with self.assertRaises(ValueError): r.show_run('../secret', self.store)

    def test_collision_refuses_overwrite(self):
        fixed = uuid.uuid4()
        with patch.object(r.uuid, 'uuid4', return_value=fixed):
            result = r.import_run(self.source, self.store)
            before = (self.store/result['run_id']/'run.json').read_bytes()
            with self.assertRaises(FileExistsError): r.import_run(self.source, self.store)
            self.assertEqual((self.store/result['run_id']/'run.json').read_bytes(), before)

    def test_changed_copy_aborts_and_hidden_staging_is_not_listed(self):
        copy = r.shutil.copyfile
        def corrupt(source, target):
            copy(source, target); Path(target).write_bytes(b'changed')
        with patch.object(r.shutil, 'copyfile', side_effect=corrupt):
            with self.assertRaises(ValueError): r.import_run(self.source, self.store)
        self.assertEqual(r.list_runs(self.store)['runs'], [])

    def test_link_and_size_limit_rejected(self):
        with patch.object(r, 'MAX_FILE', 1):
            with self.assertRaises(ValueError): r.import_run(self.source, self.store)
        with patch.object(Path, 'is_symlink', return_value=True):
            with self.assertRaises(ValueError): r.import_run(self.source, self.store)


if __name__ == '__main__': unittest.main()
