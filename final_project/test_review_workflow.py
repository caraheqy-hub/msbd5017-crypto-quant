"""Boundary tests for source and package verification; no network or wallet."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import review_workflow as workflow
from review_workflow import safe_path, verify_sources, check_package, write_new_json


class VerificationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)

    def manifest(self):
        p=self.root/'strategy.go';p.write_text('original',encoding='utf-8')
        return {'files':[{'path':'strategy.go','sha256':hashlib.sha256(p.read_bytes()).hexdigest()}]}

    def package(self):
        folder=self.root/'final_project/cases/ma60';folder.mkdir(parents=True)
        p=folder/'audit_package.json';p.write_text('{"qty":1}',encoding='utf-8')
        h=hashlib.sha256(p.read_bytes()).hexdigest()
        (folder/'case_summary.json').write_text(json.dumps({'package_sha256':h}))
        proofs=self.root/'proofs/chainlab';proofs.mkdir(parents=True)
        (proofs/'ma60.proof.json').write_text(json.dumps({'sha256':'0x'+h}))
        return p

    def test_original_source_matches(self):
        self.assertEqual(verify_sources(self.root,self.manifest())['status'],'pass')

    def test_changed_source_is_detected(self):
        m=self.manifest();(self.root/'strategy.go').write_text('modified')
        self.assertEqual(verify_sources(self.root,m)['files'][0]['status'],'changed')

    def test_missing_source_is_not_tampering_pass(self):
        m=self.manifest();(self.root/'strategy.go').unlink()
        self.assertEqual(verify_sources(self.root,m)['files'][0]['status'],'missing')

    def test_untrusted_paths_rejected(self):
        for p in ('../outside','/outside','D:/outside','a/../../outside','a\\..\\outside',''):
            with self.subTest(path=p), self.assertRaises(ValueError):safe_path(self.root,p)

    def test_empty_manifest_rejected(self):
        with self.assertRaises(ValueError):verify_sources(self.root,{'files':[]})

    def test_duplicate_manifest_entries_rejected(self):
        m=self.manifest();m['files']*=2
        with self.assertRaises(ValueError):verify_sources(self.root,m)

    def test_original_package_matches_saved_proof_without_online_claim(self):
        self.package();r=check_package(self.root,'ma60')
        self.assertEqual(r['status'],'pass');self.assertEqual(r['online_check'],'not_run')
        self.assertEqual(r['publisher_identity'],'not_independently_verified')

    def test_trade_tampering_detected(self):
        p=self.package();p.write_text('{"qty":2}')
        self.assertEqual(check_package(self.root,'ma60')['status'],'fail')

    def test_modified_proof_is_detected(self):
        self.package();(self.root/'proofs/chainlab/ma60.proof.json').write_text(json.dumps({'sha256':'0x'+'0'*64}))
        self.assertEqual(check_package(self.root,'ma60')['status'],'fail')

    def test_missing_proof_not_online_pass(self):
        self.package();(self.root/'proofs/chainlab/ma60.proof.json').unlink()
        self.assertEqual(check_package(self.root,'ma60')['saved_proof_status'],'not_registered')

    def test_undeclared_source_bindings_not_pass(self):
        self.package()
        self.assertEqual(check_package(self.root,'ma60')['source_bindings_status'],'incomplete_or_changed')

    def test_package_source_binding_detects_changed_config(self):
        p=self.package()
        config=self.root/'final_project/input/ledgers/ma60.yaml'
        config.parent.mkdir(parents=True)
        config.write_text('period: 60')
        p.write_text(json.dumps({'provenance':{'indicator_config_sha256':hashlib.sha256(config.read_bytes()).hexdigest()}}))
        r=check_package(self.root,'ma60')
        self.assertEqual(next(x for x in r['source_bindings'] if x['name']=='indicator_config')['status'],'match')
        config.write_text('period: 20')
        r=check_package(self.root,'ma60')
        self.assertEqual(next(x for x in r['source_bindings'] if x['name']=='indicator_config')['status'],'changed')

    def test_altered_chain_configuration_is_not_accepted(self):
        self.package()
        path=self.root/'scripts/chainlab-manifest.json';path.parent.mkdir()
        path.write_text(json.dumps({'chain_id':'999'}))
        self.assertEqual(check_package(self.root,'ma60')['trusted_chain_configuration'],'mismatch')

    def test_review_records_cannot_be_overwritten(self):
        p=self.root/'report.json';write_new_json(p,{'one':1})
        with self.assertRaises(FileExistsError):write_new_json(p,{'two':2})
        self.assertEqual(json.loads(p.read_text()),{'one':1})

    def prepare_fixture(self):
        manifest=self.root/'manifest.json'
        manifest.write_text(json.dumps(self.manifest()))
        for case in workflow.CASES:
            d=self.root/f'final_project/cases/{case}';d.mkdir(parents=True)
            for name in ('case_summary.json','regime_summary.json'):
                (d/name).write_text('{}')
        d=self.root/'final_project/diagnostics';d.mkdir()
        (d/'return_diagnostics.json').write_text(json.dumps({'cases':[{'case':c} for c in workflow.CASES]}))
        return manifest

    def test_changed_source_blocks_script_execution(self):
        m=self.prepare_fixture();(self.root/'strategy.go').write_text('changed')
        with patch.object(workflow,'ROOT',self.root), patch.object(workflow,'MANIFEST',m), \
             patch.object(workflow,'check_package',return_value={'status':'pass','source_bindings_status':'pass'}), \
             patch.object(workflow,'metadata',return_value={}), patch.object(workflow.subprocess,'run') as run:
            self.assertEqual(workflow.prepare(self.root/'out'),1)
            run.assert_not_called()
        report=json.loads(next((self.root/'out').glob('*/report.json')).read_text())
        self.assertEqual(report['calculation_check']['status'],'blocked')
        self.assertTrue(all(c['return_diagnostics'] is None for c in report['cases']))

    def test_skip_replay_does_not_report_calculation_pass(self):
        m=self.prepare_fixture()
        with patch.object(workflow,'ROOT',self.root), patch.object(workflow,'MANIFEST',m), \
             patch.object(workflow,'check_package',return_value={'status':'pass','source_bindings_status':'pass'}), \
             patch.object(workflow,'metadata',return_value={}), patch.object(workflow.subprocess,'run') as run:
            run.return_value=type('Result',(),{'returncode':0,'stdout':'','stderr':''})()
            self.assertEqual(workflow.prepare(self.root/'out',skip_replay=True),0)
            self.assertEqual(run.call_count,1)
        report=json.loads(next((self.root/'out').glob('*/report.json')).read_text())
        self.assertEqual(report['calculation_check']['status'],'not_run')


if __name__=='__main__':unittest.main()
