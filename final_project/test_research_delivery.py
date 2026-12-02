"""Delivery boundary tests on isolated copies; no Go build/network/received code execution."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import research_delivery as d
import delivery_review as review
from unified_audit import atomic_new
from review_workflow import ROOT,CASES,sha,read_json

class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name);self.bundle=self.base/'bundle';self.bundle.mkdir();self.store=self.base/'received'
        rels=['final_project/build_cases.py','final_project/input/btc_eth_daily.parquet','final_project/input/ledgers/engine_config.yaml','final_project/input/ledgers/strategy_search.go']
        for c in CASES:rels += [f'final_project/input/ledgers/{c}.yaml',f'final_project/input/ledgers/{c}.parquet',f'final_project/cases/{c}/audit_package.json']
        for rel in rels:
            target=self.bundle/rel;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/rel,target)
        for rel in ['execution/argo-backtest.exe','execution/strategy_search.wasm','reports/diagnostics.json','reports/historical-comparison.json']:
            p=self.bundle/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('{}')
        run=dict(schema_version='group27.run-manifest.v1',delivery_id='delivery-'+'a'*32,status='completed',build=dict(engine_sha256=sha(self.bundle/'execution/argo-backtest.exe'),wasm_sha256=sha(self.bundle/'execution/strategy_search.wasm')),input_snapshot=[],cases=[])
        for c in CASES:
            rel=f'final_project/input/ledgers/{c}.parquet'
            run['cases'].append(dict(case_id=c,native_run_id='mock-'+c,stats_path='reports/diagnostics.json',stats_sha256=sha(self.bundle/'reports/diagnostics.json'),ledger_path=rel,ledger_sha256=sha(self.bundle/rel)))
        atomic_new(self.bundle/'run-manifest.json',run)
        for c in CASES:
            p=self.bundle/f'final_project/cases/{c}/audit_package.json';j=read_json(p);j['provenance']['run_manifest_sha256']=sha(self.bundle/'run-manifest.json');p.write_text(json.dumps(j),encoding='utf-8')
        self.freeze()
    def freeze(self):
        p=self.bundle/'delivery-manifest.json';p.write_text(json.dumps(dict(schema_version='group27.delivery.v1',delivery_id='delivery-'+'a'*32,cases=list(CASES),files=d.inventory(self.bundle))),encoding='utf-8')
    def test_receive_intact_no_overwrite(self):
        r=d.receive(self.bundle,self.store);self.assertEqual(r['integrity']['status'],'pass')
        with self.assertRaises(FileExistsError):d.receive(self.bundle,self.store)
    def test_changed_deleted_and_undeclared(self):
        p=self.bundle/'final_project/input/btc_eth_daily.parquet';old=p.read_bytes();p.write_bytes(old+b'x')
        self.assertEqual(d.check_delivery(self.bundle)['status'],'fail')
        p.unlink();self.assertTrue(any(x['status']=='missing' for x in d.check_delivery(self.bundle)['files']))
        with self.assertRaises(ValueError):d.receive(self.bundle,self.store)
    def test_package_tamper_detected_and_not_relabelled_registered(self):
        p=self.bundle/'final_project/cases/ma60/audit_package.json';j=read_json(p);j['trades'][0]['qty']+=1;p.write_text(json.dumps(j))
        self.assertEqual(d.check_delivery(self.bundle)['status'],'fail')
    def test_duplicate_traversal_and_case_alias_rejected(self):
        p=self.bundle/'delivery-manifest.json';original=read_json(p)
        for rel in ['../outside','C:/outside','a\\b','./run-manifest.json','run-manifest.json']:
            j=json.loads(json.dumps(original));j['files'].append(dict(path=rel,sha256='0'*64));p.write_text(json.dumps(j))
            with self.assertRaises(ValueError):d.check_delivery(self.bundle)
        p.write_text(json.dumps(original));j=read_json(p);j['files'].append(dict(path='RUN-MANIFEST.JSON',sha256='0'*64));p.write_text(json.dumps(j))
        with self.assertRaises(ValueError):d.check_delivery(self.bundle)
    def test_delivered_tools_are_rejected_never_executed(self):
        p=self.bundle/'scripts/evil.py';p.parent.mkdir();p.write_text("raise RuntimeError('must never run')")
        self.freeze()
        with self.assertRaises(ValueError):d.receive(self.bundle,self.store)
    def test_reviewer_uses_independent_programs_and_config(self):
        work=self.base/'work';review.prepare_review(self.bundle,work)
        self.assertEqual(sha(work/'scripts/chainlab-manifest.json'),sha(ROOT/'scripts/chainlab-manifest.json'))
        self.assertEqual(sha(work/'final_project/independent_replay.py'),sha(ROOT/'final_project/independent_replay.py'))
        self.assertFalse((work/'execution/argo-backtest.exe').exists())
    def test_run_binding_detects_manifest_rehash_attack(self):
        p=self.bundle/'final_project/input/ledgers/ma60.parquet';p.write_bytes(p.read_bytes()+b'x');self.freeze()
        self.assertTrue(any(x['status']=='run_binding_mismatch' for x in d.check_delivery(self.bundle)['files']))
    def test_partial_public_material_not_a_review_pass(self):
        (self.bundle/'final_project/input/ledgers/ema20.parquet').unlink()
        with self.assertRaises(ValueError):d.receive(self.bundle,self.store)
        self.assertEqual(d.check_delivery(self.bundle)['status'],'fail')
    def test_real_receiver_replay_guard_and_history_stale(self):
        import unified_audit as u
        d.receive(self.bundle,self.store)
        with patch.object(review,'RECEIVED',self.store), patch.object(review,'INDEX',self.base/'index'), patch.object(review,'AUDIT_STORE',self.base/'audits'):
            first=review.audit_delivery('delivery-'+'a'*32,'ma60')
            self.assertEqual(first['record']['replay_check']['status'],'pass')
            self.assertEqual(first['record']['blockchain_check']['status'],'not_registered')
            self.assertEqual((first['record']['overall_status'],first['freshness']),('partial','current'))
            self.assertEqual(u.list_records('ma60',store=review.AUDIT_STORE)['records'],[])
            target=self.store/('delivery-'+'a'*32)/'final_project/input/ledgers/ma60.yaml'
            target.write_bytes(target.read_bytes()+b' ')
            self.assertEqual(review.delivery_record(first['record']['audit_id'])['freshness'],'stale')
            second=review.audit_delivery('delivery-'+'a'*32,'ma60')
            self.assertEqual(second['record']['source_check']['status'],'fail')
            self.assertEqual(second['record']['replay_check']['status'],'blocked')

    def test_registration_policy_changes_during_review_block_current_result(self):
        import delivery_registration as reg
        d.receive(self.bundle,self.store)
        calls=[]
        def state(_):
            calls.append(1);return 'before' if len(calls)==1 else 'after'
        with patch.object(review,'RECEIVED',self.store),patch.object(review,'INDEX',self.base/'index'),patch.object(review,'AUDIT_STORE',self.base/'audits'),patch.object(reg,'registration_state',side_effect=state):
            result=review.audit_delivery('delivery-'+'a'*32,'ma60')
            self.assertEqual(result['record']['replay_check']['status'],'blocked')
            self.assertEqual(result['freshness'],'stale')
    def test_invalid_delivery_identifier(self):
        for value in ['../secret','delivery-123','C:/x']:
            with self.assertRaises(ValueError):d.valid_id(value)

class SourceCaptureTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.repo=Path(self.temp.name)/'argo';self.repo.mkdir()
        self.destination=Path(self.temp.name)/'snapshot'
        subprocess.run(['git','init','--quiet',str(self.repo)],check=True)
        (self.repo/'cmd').mkdir()
        (self.repo/'cmd/main.go').write_bytes(b'package main\r\n')
        (self.repo/'go.mod').write_bytes(b'module example\n')
        subprocess.run(['git','add','--','cmd/main.go','go.mod'],cwd=self.repo,check=True)
        (self.repo/'extra.go').write_bytes(b'package extra\n')
        (self.repo/'personal.txt').write_text('not a build source')

    def test_snapshot_copies_actual_bytes_and_keeps_source_inventory(self):
        before=d.capture_sources(self.repo)
        captured=d.capture_sources(self.repo,self.destination)
        self.assertEqual(captured,before)
        self.assertEqual({x['path'] for x in captured},{'cmd/main.go','go.mod','extra.go'})
        for entry in captured:
            copied=self.destination/entry['path']
            self.assertEqual(copied.read_bytes(),(self.repo/entry['path']).read_bytes())
            self.assertEqual(sha(copied),entry['sha256'])
        self.assertFalse((self.destination/'personal.txt').exists())
        self.assertEqual(d.capture_sources(self.repo),before)

    def test_changed_copy_is_rejected(self):
        copy=shutil.copyfile
        def corrupt(source,target):
            copy(source,target);Path(target).write_bytes(b'changed')
        with patch.object(d.shutil,'copyfile',side_effect=corrupt):
            with self.assertRaisesRegex(ValueError,'Source changed during copy'):
                d.capture_sources(self.repo,self.destination)

if __name__=='__main__':unittest.main()
