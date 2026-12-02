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
        self.assertEqual(self.request('/legacy')[0],200)
        self.assertEqual(self.request('/workbench.js')[0],200)
        self.assertEqual(self.request('/api/workbench/download/../../.env')[0],400)
        self.assertEqual(self.request('/api/workbench/run/../secret')[0],400)

    def test_host_origin_body_and_command_rejected(self):
        self.assertEqual(self.request('/',host='evil.example')[0],403)
        self.assertEqual(self.request('/api/workbench/pick',{'kind':'proof'},origin=False)[0],403)
        self.assertEqual(self.request('/api/workbench/import',{'directory':'C:/private'})[0],400)
        self.assertEqual(self.request('/api/workbench/pick',{'kind':'proof','command':'evil'})[0],400)
        self.assertEqual(self.request('/api/workbench/anchor',{})[0],400)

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


if __name__=='__main__':unittest.main()
