"""Portable single-run delivery tests; no supplied code or network execution."""
import json
from pathlib import Path
import shutil
import unittest
from unittest.mock import patch
import zipfile
import yaml

import test_run_analysis as fixtures
import run_delivery as d


class RunDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.RunAnalysisTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.out=self.f.base/'deliveries'
        self.run=self.f.receive();self.result=self.f.execute(self.run)
        self.aid=self.result['record']['analysis_id']

    def create(self,run=None,aid=None):
        return d.create((run or self.run)['run_id'],aid or self.aid,self.f.runs,self.f.results,self.out)

    def test_zip_portable_without_original_directories(self):
        made=self.create();extracted=self.f.base/'received';extracted.mkdir()
        with zipfile.ZipFile(made['zip']) as z:
            for member in z.namelist():d.safe_path(extracted,member)
            z.extractall(extracted)
        self.f.runs.rename(self.f.base/'unavailable-runs');self.f.results.rename(self.f.base/'unavailable-analysis')
        with patch.object(d.analysis,'state',side_effect=AssertionError('Must not access researcher')):
            result=d.verify(extracted,made['manifest_sha256'])
        self.assertEqual(result['status'],'pass')
        audit=d.read(extracted/'audit-material.json')
        self.assertEqual(audit['provenance'],self.run['provenance'])
        self.assertEqual(audit['full_audit_status'],'not_claimed')
        self.assertEqual(d.read(extracted/'run-record.json')['run_id'],self.run['run_id'])

    def test_wrong_pair_and_stale_analysis_rejected(self):
        other=self.f.receive()
        with self.assertRaisesRegex(ValueError,'different run'):self.create(other)
        target=self.f.runs/self.run['run_id']/'inputs/market-data.parquet';target.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'stale'):self.create()

    def test_file_modified_missing_and_manifest_tamper(self):
        made=self.create();folder=Path(made['directory']);p=folder/'reports/replay.json';before=p.read_bytes()
        p.write_bytes(before+b' ');self.assertEqual(d.verify(folder,made['manifest_sha256'])['status'],'fail')
        p.unlink();self.assertEqual(d.verify(folder)['status'],'fail');p.write_bytes(before)
        manifest=folder/'delivery-manifest.json';manifest.write_bytes(manifest.read_bytes()+b' ')
        self.assertEqual(d.verify(folder,made['manifest_sha256'])['status'],'fail')
        self.assertEqual(d.verify(folder)['commitment'],'not_authenticated')

    def test_duplicate_and_traversal_and_unexpected_script_rejected(self):
        made=self.create();folder=Path(made['directory']);p=folder/'delivery-manifest.json';original=d.read(p)
        changed=json.loads(json.dumps(original));changed['files'].append(changed['files'][0]);p.write_text(json.dumps(changed))
        with self.assertRaises(ValueError):d.verify(folder)
        changed=json.loads(json.dumps(original));changed['files'][0]['path']='../private';p.write_text(json.dumps(changed))
        with self.assertRaises(ValueError):d.verify(folder)
        p.write_text(json.dumps(original));(folder/'evil.py').write_text('raise RuntimeError("do not execute")')
        self.assertEqual(d.verify(folder)['status'],'fail')

    def test_limited_blocked_and_unsupported_deliveries(self):
        missing=self.f.receive(prices=False);blocked=self.f.execute(missing)
        made=self.create(missing,blocked['record']['analysis_id'])
        self.assertEqual(made['replay'],'blocked');self.assertEqual(made['computation_status'],'limited')
        self.assertEqual(d.verify(made['directory'],made['manifest_sha256'])['status'],'pass')
        native=self.f.source/'stats.yaml';stats=yaml.safe_load(native.read_text())
        for s in stats:s['strategy_config']['kind']='rsi'
        native.write_text(yaml.safe_dump(stats));unsupported=self.f.receive();result=self.f.execute(unsupported)
        made=self.create(unsupported,result['record']['analysis_id'])
        self.assertEqual(made['replay'],'unsupported');self.assertEqual(made['full_audit_status'],'not_claimed')

    def test_repeated_delivery_is_unique_and_never_overwrites(self):
        first=self.create();folder=Path(first['directory']);before=d.sha(folder/'delivery-manifest.json')
        second=self.create();self.assertNotEqual(first['delivery_id'],second['delivery_id'])
        self.assertEqual(d.sha(folder/'delivery-manifest.json'),before)
        self.assertTrue(Path(first['zip']).is_file())

    def test_input_change_during_freeze_rejected(self):
        inventory=d.inventory
        def mutate(folder):
            result=inventory(folder)
            target=self.f.runs/self.run['run_id']/'inputs/strategy-source.go';target.write_bytes(b'changed')
            return result
        with patch.object(d,'inventory',side_effect=mutate):
            with self.assertRaises(ValueError):self.create()
        self.assertFalse(list(self.out.glob('delivery-*.zip')))


if __name__=='__main__':unittest.main()
