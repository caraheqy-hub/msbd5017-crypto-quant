import unittest
from unittest.mock import patch
import tempfile
import pathlib
import json
import shutil
import subprocess
import threading
import http.client
from http.server import ThreadingHTTPServer
import unified_audit as u
import review_server as server

class UnifiedTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name) / 'repo'
        self.root.mkdir()
        self.store = pathlib.Path(self.temp.name) / 'records'
        manifest = u.capture_manifest(u.ROOT, 'ma60')
        for x in manifest['files']:
            if x['state'] == 'present':
                target = self.root / x['path']; target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(u.ROOT / x['path'], target)
        self.replay_calls = 0
        self.chain_calls = 0

    def replay(self, snapshot, case):
        self.replay_calls += 1
        return dict(status='pass', selected_case=dict(case=case,trades=168))

    def chain(self, snapshot, case):
        self.chain_calls += 1
        return dict(status='pass', publisher_status='matches_configured_account', evidence_kind='mock_rpc')

    def run_case(self, **kwargs):
        return u.run_audit('ma60', root=self.root, store=self.store,
                           replay_runner=kwargs.get('replay',self.replay), chain_runner=kwargs.get('chain',self.chain))

    def test_A_full_pass_and_canonical_manifest(self):
        d=self.run_case(); r=d['record']
        self.assertEqual((r['overall_status'],d['freshness']),('passed','current'))
        self.assertEqual(len(r['input_fingerprint']),64)
        self.assertEqual(u.fingerprint(r['input_manifest']),r['input_fingerprint'])
        self.assertEqual(r['input_manifest']['replay_cases'],list(u.CASES))
        self.assertTrue(all(r[k]['started_at'] and r[k]['completed_at'] and r[k]['evidence'] for k in ('source_check','replay_check','blockchain_check')))

    def test_B_tampered_package_replay_and_chain_fail(self):
        p=self.root/'final_project/cases/ma60/audit_package.json'; j=u.read_json(p);j['trades'][0]['qty']+=1;p.write_text(json.dumps(j),encoding='utf-8')
        from review_server import chain_check
        # Real independent replay subprocess; chain mismatch is decided before RPC.
        d=self.run_case(replay=u.replay_snapshot,chain=lambda s,c:chain_check(c,root=s,isolated=True))
        self.assertEqual(d['record']['replay_check']['status'],'failed')
        self.assertEqual(d['record']['blockchain_check']['status'],'version_mismatch')
        self.assertEqual(d['record']['overall_status'],'failed')

    def test_C_changed_source_blocks_replay_but_not_chain(self):
        p=self.root/'final_project/input/ledgers/ma60.yaml';p.write_bytes(p.read_bytes()+b' ')
        d=self.run_case();self.assertEqual(d['record']['source_check']['status'],'fail')
        self.assertEqual(d['record']['replay_check']['status'],'blocked');self.assertEqual(self.replay_calls,0);self.assertEqual(self.chain_calls,1)

    def test_D_missing_prices_preserved_in_manifest(self):
        (self.root/'final_project/input/btc_eth_daily.parquet').unlink();d=self.run_case()
        self.assertEqual(d['record']['replay_check']['status'],'blocked')
        self.assertTrue(any(x['state']=='missing' and x['path'].endswith('btc_eth_daily.parquet') for x in d['record']['input_manifest']['files']))
        self.assertEqual(self.chain_calls,1)

    def test_E_network_unavailable_is_partial_not_tampering(self):
        d=self.run_case(chain=lambda s,c:dict(status='network_unavailable'))
        self.assertEqual(d['record']['overall_status'],'partial')
        self.assertEqual(d['record']['blockchain_check']['status'],'network_unavailable')

    def test_F_publisher_untrusted(self):
        p=self.root/'proofs/chainlab/ma60.proof.json';j=u.read_json(p);j['submitter']='0x'+'11'*20;p.write_text(json.dumps(j))
        d=self.run_case(chain=lambda s,c:server.chain_check(c,root=s,isolated=True))
        self.assertEqual(d['record']['blockchain_check']['status'],'publisher_untrusted')
        self.assertEqual(d['record']['overall_status'],'failed')

    def test_G_any_dependency_change_stales_without_rewriting_record(self):
        d=self.run_case();r=d['record'];p=self.store/r['audit_id']/'record.json';before=p.read_bytes()
        for rel in ('final_project/input/ledgers/ema20.yaml','scripts/chainlab-manifest.json','scripts/audit-tools.ts','proofs/chainlab/ma60.proof.json'):
            q=self.root/rel;old=q.read_bytes();q.write_bytes(old+b' ')
            self.assertEqual(u.view_record(r['audit_id'],root=self.root,store=self.store)['freshness'],'stale')
            self.assertEqual(p.read_bytes(),before);q.write_bytes(old)
        self.assertEqual(u.view_record(r['audit_id'],root=self.root,store=self.store)['freshness'],'current')

    def test_H_change_during_run_invalidates_even_if_restored_later(self):
        p=self.root/'final_project/input/ledgers/ema20.yaml';old=p.read_bytes()
        def chain(s,c):p.write_bytes(old+b' ');return dict(status='pass')
        d=self.run_case(chain=chain);self.assertEqual(d['freshness'],'stale');self.assertEqual(d['record']['overall_status'],'unable_to_complete')
        p.write_bytes(old);self.assertEqual(u.view_record(d['record']['audit_id'],root=self.root,store=self.store)['freshness'],'stale')

    def test_I_K_history_two_unique_records_no_overwrite(self):
        a=self.run_case();b=self.run_case();self.assertNotEqual(a['record']['audit_id'],b['record']['audit_id'])
        self.assertEqual(len(u.list_records('ma60',root=self.root,store=self.store)['records']),2)
        with self.assertRaises(FileExistsError):u.atomic_new(self.store/a['record']['audit_id']/'record.json',{})

    def test_L_timeout_and_exceptions_saved_chain_still_runs(self):
        def timeout(s,c):raise subprocess.TimeoutExpired('fixed-command',120)
        d=self.run_case(replay=timeout);self.assertEqual(d['record']['replay_check']['status'],'timeout');self.assertEqual(self.chain_calls,1)
        self.assertTrue((self.store/d['record']['audit_id']/'record.json').is_file())
        def error(s,c):raise RuntimeError('private material must not escape')
        d=self.run_case(chain=error);self.assertEqual(d['record']['blockchain_check']['status'],'error');self.assertNotIn('private material',json.dumps(d))

    def test_interruption_and_journal_recovery(self):
        def stop(s,c):raise KeyboardInterrupt()
        d=self.run_case(replay=stop);self.assertEqual(d['record']['overall_status'],'interrupted');self.assertEqual(d['freshness'],'unknown')
        aid='audit-'+'a'*32;folder=self.store/aid;folder.mkdir()
        r=dict(d['record'],audit_id=aid,overall_status='running',completed_at=None)
        u.atomic_new(folder/'event-0000.json',r)
        self.assertEqual(u.view_record(aid,root=self.root,store=self.store)['record']['overall_status'],'interrupted')
        self.assertFalse((folder/'record.json').exists())

    def test_manifest_undeclared_unreadable_and_snapshot_mutation(self):
        p=self.root/'final_project/cases/ma60/audit_package.json';j=u.read_json(p);j['provenance'].pop('builder_sha256');p.write_text(json.dumps(j))
        m=u.capture_manifest(self.root,'ma60');self.assertTrue(any(d['declaration']=='not_declared' for x in m['files'] for d in x.get('declarations',[])))
        self.assertEqual(u.inspect_file(self.root,'../outside')['state'],'unreadable')
        def chain(s,c):p=s/'scripts/audit-tools.ts';p.write_bytes(p.read_bytes()+b' ');return dict(status='pass')
        self.assertEqual(self.run_case(chain=chain)['freshness'],'stale')
        def remove_snapshot(s,c):
            (s/'scripts/audit-tools.ts').unlink();return dict(status='pass')
        self.assertEqual(self.run_case(chain=remove_snapshot)['freshness'],'stale')

    def test_missing_proof_is_not_registered(self):
        (self.root/'proofs/chainlab/ma60.proof.json').unlink()
        d=self.run_case(chain=lambda s,c:server.chain_check(c,root=s,isolated=True))
        self.assertEqual(d['record']['blockchain_check']['status'],'not_registered');self.assertEqual(d['record']['overall_status'],'partial')

    def test_unapproved_program_never_executed(self):
        p=self.root/'final_project/independent_replay.py';p.write_bytes(p.read_bytes()+b' ')
        with patch.object(u.subprocess,'run') as run:
            d=self.run_case(replay=u.replay_snapshot)
            self.assertEqual(d['record']['replay_check']['status'],'blocked');run.assert_not_called()

    def test_chain_command_is_empty_wallet_snapshot_no_compile(self):
        with patch.object(server.shutil,'which',return_value='bun'),patch.object(server.subprocess,'run') as run:
            run.return_value.returncode=0;run.return_value.stdout='CHAINLAB VERIFICATION PASSED';run.return_value.stderr=''
            result=server.chain_check('ma60',root=self.root,isolated=True)
            self.assertEqual(result['status'],'pass');args=run.call_args.args[0]
            self.assertIn('--no-compile',args);self.assertIn('scripts/verify-chainlab.ts',args)
            self.assertNotIn('PRIVATE_KEY',run.call_args.kwargs['env'])
            self.assertEqual(run.call_args.kwargs['cwd'],self.root)

    def test_L_http_security_concurrency_and_record_refresh(self):
        d=self.run_case();aid=d['record']['audit_id']
        httpd=ThreadingHTTPServer(('127.0.0.1',0),server.Handler);thread=threading.Thread(target=httpd.serve_forever,daemon=True);thread.start()
        self.addCleanup(httpd.server_close);self.addCleanup(httpd.shutdown)
        def request(method,path,headers=None):
            c=http.client.HTTPConnection('127.0.0.1',httpd.server_port);c.request(method,path,headers=headers or {});r=c.getresponse();body=r.read();c.close();return r.status,json.loads(body)
        with patch.object(u,'ROOT',self.root),patch.object(u,'STORE',self.store),patch.object(u,'capture_manifest',wraps=lambda root,c:u.capture_manifest_original(self.root,c)):
            self.assertEqual(request('GET','/api/audits/ma60')[1]['records'][0]['audit_id'],aid)
            self.assertEqual(request('GET','/api/audit-record/'+aid)[1]['freshness'],'current')
            self.assertEqual(request('GET','/api/audit-record/../../secret')[0],400)
            self.assertEqual(request('GET','/api/audit-record/audit-'+'b'*32)[0],404)
            self.assertEqual(request('POST','/api/audit/ma60')[0],403)
            headers={'Origin':f'http://127.0.0.1:{httpd.server_port}','X-Review-Request':'1'}
            self.assertEqual(request('POST','/api/audit/other',headers)[0],404)
            with server.LOCK:self.assertEqual(request('POST','/api/audit/ma60',headers)[0],409)
        with u.RUN_LOCK:
            with self.assertRaises(BlockingIOError):self.run_case()

u.capture_manifest_original=u.capture_manifest
if __name__=='__main__':unittest.main()
