"""Local UI security and async boundary checks. Worker mocks are not calculation evidence."""
import http.client
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import subprocess
import review_server as server
import workbench_api as wb


class WorkbenchTests(unittest.TestCase):
    def test_market_provider_is_reviewer_controlled_and_forwarded(self):
        folder=self.root/'delivery';folder.mkdir();(folder/'delivery-manifest.json').write_text('{}');token=wb.grant(folder,'delivery')['token']
        for bad in ['https://sender.example',True,{},'binance_futures']:
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                wb.prepare('receive',dict(directory=token,market_provider=bad))
        p=wb.prepare('receive',dict(directory=token,market_provider='binance_spot'))
        with patch.object(wb.rr,'audit',return_value={'record':{'audit_id':'audit-'+'a'*32}}) as audit,patch.object(wb,'audit_info',return_value={}):
            wb.work('receive',p)
        self.assertEqual(audit.call_args.kwargs['market_provider'],'binance_spot')
        self.assertIsNone(wb.prepare('receive',dict(directory=token)).get('market_provider'))

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.http=ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        threading.Thread(target=self.http.serve_forever,daemon=True).start()
        self.addCleanup(self.http.server_close);self.addCleanup(self.http.shutdown)

    def request(self,path,body=None,origin=True,host=None):
        c=http.client.HTTPConnection('127.0.0.1',self.http.server_port)
        headers={'Host':host or f'127.0.0.1:{self.http.server_port}'}
        if body is not None:
            headers.update({'Content-Type':'application/json','X-Review-Request':'1'})
            if origin:headers['Origin']=f'http://127.0.0.1:{self.http.server_port}'
        c.request('GET' if body is None else 'POST',path,None if body is None else json.dumps(body),headers)
        r=c.getresponse();data=r.read();status=r.status;c.close();return status,data

    def wait(self,jid):
        for _ in range(100):
            value=wb.get('job/'+jid)
            if value['status']!='running':return value
            time.sleep(.01)
        self.fail('worker did not finish')

    def test_new_root_and_legacy_and_static_navigation(self):
        status,data=self.request('/');self.assertEqual(status,200);self.assertIn(b'workbench.js',data)
        self.assertIn(b'<html lang="en">',data);self.assertNotIn(b'languageToggle',data)
        self.assertNotIn('中文'.encode('utf8'),data)
        self.assertEqual(self.request('/legacy')[0],200)
        self.assertEqual(self.request('/workbench.js')[0],200)
        self.assertEqual(self.request('/api/workbench/download/../../.env')[0],400)
        self.assertEqual(self.request('/api/workbench/review-package/../../.env')[0],400)
        self.assertEqual(self.request('/api/workbench/run/../secret')[0],400)

    def test_host_origin_body_and_command_rejected(self):
        self.assertEqual(self.request('/',host='evil.example')[0],403)
        self.assertEqual(self.request('/api/workbench/pick',{'kind':'proof'},origin=False)[0],403)
        self.assertEqual(self.request('/api/workbench/import',{'directory':'C:/private'})[0],400)
        self.assertEqual(self.request('/api/workbench/pick',{'kind':'proof','command':'evil'})[0],400)
        self.assertEqual(self.request('/api/workbench/anchor',{})[0],400)
        self.assertEqual(self.request('/api/workbench/open_package',{'package':'C:/arbitrary.zip'})[0],400)

    def test_grants_bound_to_explicit_role(self):
        p=self.root/'proof.json';p.write_text('{}');token=wb.grant(p,'proof')['token']
        with self.assertRaises(ValueError):wb.prepare('verify',{'directory':token})
        with self.assertRaises(ValueError):wb.selected('../secret','proof')
        with self.assertRaises(ValueError):wb.prepare('receive',{'directory':'/etc'})

    def test_concurrency_and_timeout_release_lock(self):
        lock=threading.Lock();lock.acquire()
        with self.assertRaises(BlockingIOError):wb.start('pick',{'kind':'proof'},lock)
        lock.release()
        with patch.object(wb,'JOB_STORE',self.root/'jobs'),patch.object(wb.subprocess,'run',side_effect=subprocess.TimeoutExpired('trusted worker',180)):
            job=wb.start('pick',{'kind':'proof'},lock);result=self.wait(job['job_id'])
        self.assertEqual(result['status'],'timeout');self.assertFalse(lock.locked())

    def test_cancelled_native_picker_mock_is_not_success_import(self):
        lock=threading.Lock()
        with patch.object(wb,'JOB_STORE',self.root/'jobs'),patch.object(wb.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout='{"cancelled":true}')) as worker:
            result=self.wait(wb.start('pick',{'kind':'run_results'},lock)['job_id'])
        self.assertEqual(result['status'],'completed');self.assertTrue(result['result']['cancelled'])
        self.assertNotIn('shell',worker.call_args.kwargs)

    def test_registration_preparation_cannot_sign(self):
        info=dict(verification=dict(status='pass',manifest_sha256='a'*64),proof={'record_id':'13'})
        with patch.object(wb,'delivery_info',return_value=info),patch.object(wb.subprocess,'run',side_effect=AssertionError('No subprocess allowed')):
            result=wb.work('registration',{'delivery_id':'delivery-'+'b'*32})
        self.assertIsNone(result['command']);self.assertEqual(result['transactions_sent'],0)

    def test_presentation_keeps_duplicate_imports_distinct(self):
        entries=[dict(run_id='run-'+c*32,native_run_id='same',imported_at=str(n)) for n,c in enumerate('ab')]
        record=dict(strategy=dict(type='ma',parameters=dict(period=60)),tables=dict(market_data=dict(symbols=['BTCUSDT'],date_range=dict(start='2022',end='2026'))),
                    source_completeness=dict(available_roles=['native_stats','trades','market_data','strategy_source']))
        with patch.object(wb.ri,'list_runs',return_value=dict(runs=entries)),patch.object(wb.rd,'read',return_value=record):
            items=wb.run_list()
        self.assertEqual([x['import_number'] for x in items],[1,2]);self.assertEqual(items[0]['import_count'],2)
        self.assertTrue(items[0]['summary']['materials_ready']);self.assertEqual(items[0]['summary']['strategy']['parameters']['period'],60)
        self.assertFalse(wb.run_summary({})['materials_ready'])

    def test_inspection_does_not_trust_self_reported_commitment(self):
        did='delivery-'+'a'*32;folder=self.root/'received';folder.mkdir()
        for name,obj in [('delivery-manifest.json',dict(delivery_id=did,run_id='run-'+'b'*32)),('run-record.json',{}),
                         ('analysis-record.json',dict(completed_at='now',diagnostic=dict(status='pass'),replay=dict(status='pass')))]:
            (folder/name).write_text(json.dumps(obj))
        (self.root/'scripts').mkdir();(self.root/'scripts/chainlab-manifest.json').write_text('{}')
        with patch.object(wb,'ROOT',self.root),patch.object(wb.rd,'verify',return_value=dict(status='pass',manifest_sha256='c'*64)):
            result=wb.inspect_received(folder)
        self.assertIsNone(result['matching_proof']);self.assertNotIn('expected_sha256',result)

    def test_saved_proof_requires_matching_delivery_but_no_sender_store(self):
        did='delivery-'+'a'*32;folder=self.root/'received';folder.mkdir();(folder/'delivery-manifest.json').write_text(json.dumps(dict(delivery_id=did)))
        config=self.root/'scripts/chainlab-manifest.json';config.parent.mkdir();config.write_text(json.dumps(dict(expected_account='0x'+'a'*40)))
        proof=self.root/'proofs/run-deliveries'/(did+'.proof.json');proof.parent.mkdir(parents=True);proof.write_text('{}')
        token=wb.grant(folder,'delivery')['token']
        with patch.object(wb,'ROOT',self.root),patch.object(wb,'delivery_info',side_effect=AssertionError('No sender store')):
            p=wb.prepare('receive',dict(directory=token,saved_proof_delivery_id=did))
            self.assertEqual(p['proof'],str(proof))
            with self.assertRaises(ValueError):wb.prepare('receive',dict(directory=token,saved_proof_delivery_id='delivery-'+'b'*32))
        self.assertIsNone(p['expected_sha256'])

    def test_proof_suggestion_must_match_independent_trust_configuration(self):
        did='delivery-'+'a'*32;rid='run-'+'b'*32;folder=self.root/'received';folder.mkdir()
        for name,obj in [('delivery-manifest.json',dict(delivery_id=did,run_id=rid)),('run-record.json',{}),
                         ('analysis-record.json',dict(completed_at='now',diagnostic=dict(status='pass'),replay=dict(status='pass')))]:
            (folder/name).write_text(json.dumps(obj))
        trust=dict(chain_id='31337',genesis_hash='genesis',contract_address='contract',expected_account='expected')
        (self.root/'scripts').mkdir();(self.root/'scripts/chainlab-manifest.json').write_text(json.dumps(trust))
        proof=dict(delivery_id=did,run_id=rid,target='run-delivery-manifest',sha256='0x'+'c'*64,
                   chain_id='31337',genesis_hash='genesis',contract_address='contract',submitter='wrong')
        path=self.root/'proofs/run-deliveries'/(did+'.proof.json');path.parent.mkdir(parents=True)
        with patch.object(wb,'ROOT',self.root),patch.object(wb.rd,'verify',return_value=dict(status='pass',manifest_sha256='c'*64)):
            path.write_text(json.dumps(proof));self.assertIsNone(wb.inspect_received(folder)['matching_proof'])
            proof['submitter']='expected';path.write_text(json.dumps(proof));self.assertEqual(wb.inspect_received(folder)['matching_proof'],proof)

    def sample_delivery(self):
        # Generated unit fixture; no private run store or real registration is required.
        import test_run_delivery as fixtures
        f=fixtures.RunDeliveryTests();f.setUp();self.addCleanup(f.doCleanups)
        made=f.create();folder=Path(made['directory']);sandbox=f.f.base/'trusted-tool';sandbox.mkdir()
        trust=wb.rd.read(wb.ROOT/'scripts/chainlab-manifest.json')
        (sandbox/'scripts').mkdir();(sandbox/'scripts/chainlab-manifest.json').write_text(json.dumps(trust))
        proof=dict(schema='msbd5017.proof.v1',target='run-delivery-manifest',delivery_id=made['delivery_id'],
                   run_id=made['run_id'],sha256='0x'+made['manifest_sha256'],record_id='0',
                   chain_id=trust['chain_id'],genesis_hash=trust['genesis_hash'],
                   contract_address=trust['contract_address'],submitter=trust['expected_account'])
        path=sandbox/'proofs/run-deliveries'/(made['delivery_id']+'.proof.json');path.parent.mkdir(parents=True)
        path.write_text(json.dumps(proof)+'\n',encoding='utf-8')
        return made,folder,sandbox,path

    def test_proof_download_is_managed_bound_and_original_bytes(self):
        made,folder,sandbox,proof=self.sample_delivery();did=made['delivery_id'];original=proof.read_bytes()
        with patch.object(wb,'ROOT',sandbox),patch.object(wb.rr,'ROOT',sandbox),patch.object(wb.rd,'STORE',folder.parent):
            self.assertEqual(wb.proof_download(did),original)
            with self.assertRaises(ValueError):wb.proof_download('../.env')
            value=json.loads(original);value['delivery_id']='delivery-'+'f'*32;proof.write_text(json.dumps(value))
            with self.assertRaises(ValueError):wb.proof_download(did)
            proof.write_bytes(original);manifest=folder/'delivery-manifest.json';manifest.write_bytes(manifest.read_bytes()+b' ')
            with self.assertRaises(ValueError):wb.proof_download(did)

    def test_selected_proof_inspection_has_no_rpc_and_no_implicit_trust_hash(self):
        made,folder,sandbox,proof=self.sample_delivery()
        token=wb.grant(folder,'delivery')['token'];pt=wb.grant(proof,'proof')['token']
        with patch.object(wb.rr,'chain_check',side_effect=AssertionError('No RPC in inspection')):
            result=wb.work('inspect_proof',wb.prepare('inspect_proof',dict(directory=token,proof=pt)))
        self.assertEqual(result['status'],'match');self.assertFalse(result['rpc_queried']);self.assertNotIn('expected_sha256',result)
        p=wb.prepare('receive',dict(directory=token,proof=pt));self.assertIsNone(p['expected_sha256'])

    def test_proof_download_route_and_invalid_paths(self):
        made,folder,sandbox,proof=self.sample_delivery();did=made['delivery_id']
        with patch.object(wb,'ROOT',sandbox),patch.object(wb.rr,'ROOT',sandbox),patch.object(wb.rd,'STORE',folder.parent):
            status,data=self.request('/api/workbench/proof-download/'+did);self.assertEqual(status,200)
            self.assertEqual(data,proof.read_bytes())
            self.assertEqual(self.request('/api/workbench/proof-download/../../.env')[0],400)
            self.assertEqual(self.request('/api/workbench/proof-download/not-an-id')[0],400)


if __name__=='__main__':unittest.main()
