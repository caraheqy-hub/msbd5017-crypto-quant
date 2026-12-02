"""Receiver recalculates received data, never sender replay claims or stores."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import pandas as pd
import yaml
import test_run_delivery as fixtures
import run_receiver as r
import run_delivery as d


class ReceiverTests(unittest.TestCase):
    def test_readonly_worker_uses_active_python_and_does_not_forward_secrets(self):
        import sys
        import os
        from types import SimpleNamespace
        proof=self.f.f.base/'python-test-proof.json';proof.write_text('{}')
        with patch.object(r,'proof_binding',return_value=dict(status='match')),patch.object(r.shutil,'which',return_value='node'),patch.dict(os.environ,{'PRIVATE_KEY':'TEST_SENTINEL_NOT_A_KEY'}),patch.object(r.subprocess,'run',return_value=SimpleNamespace(stdout='RUN_CHAIN_RESULT {"status":"network_unavailable"}')) as worker:
            result=r.chain_check(self.folder,proof)
        env=worker.call_args.kwargs['env']
        self.assertEqual(env['RUN_DELIVERY_PYTHON'],sys.executable)
        self.assertNotIn('PRIVATE_KEY',env)
        self.assertEqual(result['status'],'network_unavailable')

    def setUp(self):
        self.f=fixtures.RunDeliveryTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.made=self.f.create();self.folder=Path(self.made['directory']);self.store=self.f.f.base/'reviewer'

    def audit(self, digest=None, **kw):
        return r.audit(self.folder,digest or self.made['manifest_sha256'],store=self.store,**kw)

    def rehash(self):
        run=d.read(self.folder/'run-record.json')
        for e in run['files']:
            if e['state']=='present':e['sha256']=d.sha(self.folder/'materials'/e['path'])
        (self.folder/'run-record.json').write_text(json.dumps(run))
        a=d.read(self.folder/'analysis-record.json');a['input_manifest']['run_json_sha256']=d.sha(self.folder/'run-record.json')
        (self.folder/'analysis-record.json').write_text(json.dumps(a))
        manifest=d.read(self.folder/'delivery-manifest.json')
        for e in manifest['files']:e['sha256']=d.sha(self.folder/e['path'])
        (self.folder/'delivery-manifest.json').write_text(json.dumps(manifest))
        return d.sha(self.folder/'delivery-manifest.json')

    def test_independent_replay_after_sender_stores_removed(self):
        self.f.f.runs.rename(self.f.f.base/'sender-runs-unavailable')
        self.f.f.results.rename(self.f.f.base/'sender-analysis-unavailable')
        original=r.analysis.state
        def guard(run,store):
            self.assertTrue(Path(store).resolve().is_relative_to(self.store.resolve()))
            return original(run,store)
        with patch.object(r.analysis,'state',side_effect=guard):result=self.audit()
        record=result['record'];self.assertEqual(record['replay']['status'],'pass',record['errors'])
        self.assertNotEqual(record['receiver_run_id'],record['sender_run_id'])
        self.assertEqual(record['blockchain']['status'],'not_registered')
        self.assertEqual(result['freshness'],'current')
        self.assertFalse(record['full_historical_origin_authenticated'])

    def test_sender_pass_does_not_override_actual_bad_trades(self):
        ledger=self.folder/'materials/results/state.db/trades.parquet';data=pd.read_parquet(ledger)
        data.loc[0,'executed_qty']+=1;data.to_parquet(ledger)
        digest=self.rehash()
        self.assertEqual(d.read(self.folder/'reports/replay.json')['status'],'pass')
        result=self.audit(digest)['record']
        self.assertEqual(result['file_check']['status'],'pass')
        self.assertEqual(result['replay']['status'],'fail')

    def test_same_time_file_and_manifest_replacement_rejected_by_original_pin(self):
        (self.folder/'reports/replay.json').write_text('{"status":"fail"}')
        self.rehash();result=self.audit()['record']
        self.assertEqual(result['file_check']['status'],'fail');self.assertEqual(result['replay']['status'],'blocked')

    def test_missing_file_rejected_and_old_record_stales_without_overwrite(self):
        first=self.audit();p=self.store/first['record']['audit_id']/'record.json';before=p.read_bytes()
        (self.folder/'materials/results/state.db/trades.parquet').unlink()
        self.assertEqual(r.view(first['record']['audit_id'],self.store)['freshness'],'stale')
        self.assertEqual(self.audit()['record']['replay']['status'],'blocked')
        self.assertEqual(p.read_bytes(),before)

    def test_missing_materials_and_unknown_strategy_remain_limited(self):
        missing=self.f.f.receive(prices=False);a=self.f.f.execute(missing)
        made=self.f.create(missing,a['record']['analysis_id'])
        result=r.audit(made['directory'],made['manifest_sha256'],store=self.store)['record']
        self.assertEqual(result['replay']['status'],'blocked')
        stats=self.folder/'materials/results/stats.yaml';rows=yaml.safe_load(stats.read_text())
        for row in rows:row['strategy_config']['kind']='rsi'
        stats.write_text(yaml.safe_dump(rows))
        digest=self.rehash();result=self.audit(digest)['record']
        self.assertEqual(result['replay']['status'],'unsupported')
        self.assertEqual(result['metadata_check']['status'],'fail')

    def test_mock_publisher_and_network_outcomes_separate_from_calculation(self):
        for status in ['publisher_untrusted','network_unavailable','verification_failed']:
            result=self.audit(chain_runner=lambda *args,s=status:dict(status=s,evidence='mock RPC result'))['record']
            self.assertEqual(result['replay']['status'],'pass')
            self.assertEqual(result['blockchain']['status'],status)
            self.assertEqual(result['overall_status'],'partial' if status=='network_unavailable' else 'failed')

    def test_sender_provenance_not_trusted_and_mid_audit_change_stales(self):
        run=d.read(self.folder/'run-record.json');run['provenance']={'build_identity':'verified','source_identity':'verified'}
        (self.folder/'run-record.json').write_text(json.dumps(run));digest=self.rehash()
        first=self.audit(digest)['record'];self.assertEqual(first['provenance']['build_identity'],'unknown')
        def change(*args):
            p=self.folder/'reports/replay.json';p.write_bytes(p.read_bytes()+b' ')
            return dict(status='not_registered',evidence='mock no-proof')
        later=self.audit(digest,chain_runner=change)
        self.assertEqual(later['freshness'],'stale');self.assertFalse(later['record']['inputs_stable'])

    def test_local_prerequisite_failures_never_start_rpc_process(self):
        trusted=r.delivery.read(r.ROOT/'proofs/run-deliveries/delivery-e4fefeb784984cd9962924a90386280f.proof.json')
        p=self.f.f.base/'proof.json';p.write_text(json.dumps(trusted))
        self.assertEqual(r.proof_binding(self.folder,[])['status'],'verification_failed')
        with patch.object(r.subprocess,'run',side_effect=AssertionError('No chain process for local failure')):
            wrong=r.chain_check(self.folder,p)
            self.assertEqual(wrong['status'],'verification_failed');self.assertFalse(wrong['rpc_queried'])
            (self.folder/'reports/replay.json').write_bytes(b'changed')
            bad=r.chain_check(self.folder,p)
            self.assertEqual(bad['status'],'blocked');self.assertEqual(bad['stage'],'file_integrity');self.assertFalse(bad['rpc_queried'])


if __name__=='__main__':unittest.main()
