"""Scoped adapter contracts; existing receiver/ZIP suites test their algorithms."""
import json
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import audit_tool as tool


def args(*extra):
    return tool.parser().parse_args(['check','--directory','C:\\收到 材料\\交付',*extra])


class PolicyTests(unittest.TestCase):
    def test_default_is_offline_files_only(self):
        p=args()
        self.assertEqual(tool._policy(p,'check'),{'files'})
        self.assertEqual(p.network,'none')

    def test_network_must_match_requested_scope(self):
        bad=[['--scope','files,chain'],['--scope','files,market','--network','chainlab'],
             ['--scope','files','--network','all'],['--scope','chain','--network','chainlab'],
             ['--scope','files,files'],['--scope','files,unexpected']]
        for flags in bad:
            with self.subTest(flags=flags),self.assertRaises(tool.ToolError):tool._policy(args(*flags),'check')
        self.assertEqual(tool._policy(args('--scope','files,chain,market','--network','all'),'check'),{'files','chain','market'})

    def test_audit_local_and_full_policies(self):
        parse=lambda *x:tool.parser().parse_args(['audit','--directory','C:\\收到 材料\\交付',*x])
        self.assertEqual(tool._policy(parse(),'audit'),{'local'})
        self.assertEqual(tool._policy(parse('--scope','full,market','--network','all'),'audit'),{'full','market'})
        for flags in [('--scope','full'),('--scope','local,market','--network','binance'),('--scope','full,local','--network','chainlab')]:
            with self.subTest(flags=flags),self.assertRaises(tool.ToolError):tool._policy(parse(*flags),'audit')

    def test_argument_errors_emit_json_without_stderr(self):
        p=subprocess.run([sys.executable,'-I','-X','utf8',str(Path(tool.__file__)),'audit','--scope','full'],
                         capture_output=True,text=True,encoding='utf8')
        self.assertEqual(p.returncode,2);self.assertEqual(p.stderr,'')
        self.assertEqual(json.loads(p.stdout)['error']['code'],'INVALID_ARGUMENTS')


class CheckAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='审核 ZIP ');self.addCleanup(self.temp.cleanup)
        self.directory=Path(self.temp.name)

    def test_failed_files_block_network_even_when_authorized(self):
        fake_delivery=SimpleNamespace(verify=lambda *x:dict(status='fail'))
        fake_receiver=SimpleNamespace(chain_check=lambda *x: self.fail('chain must be blocked'))
        fake_market=SimpleNamespace(not_run=lambda reason:dict(status='NOT RUN',reason=reason),verify=lambda *x:self.fail('market must be blocked'))
        p=args('--scope','files,chain,market','--network','all')
        with patch.object(tool,'_modules',return_value=(fake_delivery,fake_receiver,None,fake_market,None)),\
             patch.object(tool,'_source',return_value=(self.directory,None,None)):
            data,live=tool._check(p)
        self.assertFalse(live);self.assertEqual(data['status'],'not_verified')
        self.assertEqual(data['checks']['chain']['status'],'blocked')
        self.assertEqual(data['checks']['market']['status'],'NOT RUN')

    def test_scopes_do_not_execute_unrequested_checks(self):
        fake_delivery=SimpleNamespace(verify=lambda *x:dict(status='pass'))
        fake_receiver=SimpleNamespace(chain_check=lambda *x:self.fail('unrequested chain'))
        fake_market=SimpleNamespace(verify=lambda *x:self.fail('unrequested market'))
        with patch.object(tool,'_modules',return_value=(fake_delivery,fake_receiver,None,fake_market,None)),\
             patch.object(tool,'_source',return_value=(self.directory,None,None)):
            data,live=tool._check(args())
        self.assertEqual(data['status'],'pass');self.assertFalse(live)
        self.assertEqual(set(data['checks']),{'files'})

    def test_wrong_publisher_retained_as_failure(self):
        fake_delivery=SimpleNamespace(verify=lambda *x:dict(status='pass'))
        fake_receiver=SimpleNamespace(chain_check=lambda *x:dict(status='publisher_untrusted',rpc_queried=False))
        p=args('--scope','files,chain','--network','chainlab','--expected-publisher','0x'+'1'*40)
        with patch.object(tool,'_modules',return_value=(fake_delivery,fake_receiver,None,None,None)),\
             patch.object(tool,'_source',return_value=(self.directory,self.directory/'proof.json',None)):
            data,live=tool._check(p)
        self.assertEqual(data['status'],'not_verified');self.assertEqual(data['checks']['chain']['status'],'publisher_untrusted')
        self.assertFalse(live)

    def test_market_unavailable_is_not_match(self):
        fake_delivery=SimpleNamespace(verify=lambda *x:dict(status='pass'))
        fake_market=SimpleNamespace(verify=lambda *x:dict(status='UNAVAILABLE',requests=[],reason='Network failure'))
        p=args('--scope','files,market','--network','binance')
        with patch.object(tool,'_modules',return_value=(fake_delivery,None,None,fake_market,None)),\
             patch.object(tool,'_source',return_value=(self.directory,None,None)),\
             patch.object(tool,'_market_input',return_value=self.directory/'market.parquet'):
            data,live=tool._check(p)
        self.assertEqual(data['status'],'not_verified')
        self.assertEqual(data['checks']['market']['status'],'UNAVAILABLE')
        self.assertFalse(live)

    def test_hostile_zip_and_unicode_windows_path_are_rejected(self):
        import io, zipfile
        sys.path.insert(0,str(tool.ROOT/'final_project'))
        import review_package
        candidate=self.directory/'收到 审核包.zip'
        with zipfile.ZipFile(candidate,'w') as archive:
            archive.writestr('../escape.txt','bad')
            archive.writestr('Blockchain-Proof.json','{}')
        with self.assertRaises(ValueError):review_package.unpack(candidate,store=self.directory/'receipts')
        self.assertFalse((self.directory/'escape.txt').exists())


class ActualWilliamsPhase2(unittest.TestCase):
    def test_review_package_local_check(self):
        package=tool.ROOT/'build/step8a/delivery-f6c179681c52453ab723feb226fb24d7.review-package.zip'
        if not package.is_file():self.skipTest('Private accepted Williams14 package unavailable')
        p=tool.parser().parse_args(['check','--package',str(package),'--profile','recovery-20261203'])
        data,live=tool._check(p)
        self.assertEqual(data['status'],'pass');self.assertFalse(live)
        self.assertEqual(data['receipt']['record_id'],'1')
        self.assertEqual(data['details']['files']['manifest_sha256'],'8fc2597dc928b4898a4433d4f72441bd15eb75a09b2edd9fd009cbb3772c1fd4')

    def test_windows_unicode_space_package_cli(self):
        package=tool.ROOT/'build/step8a/delivery-f6c179681c52453ab723feb226fb24d7.review-package.zip'
        if not package.is_file():self.skipTest('Private accepted Williams14 package unavailable')
        with tempfile.TemporaryDirectory(prefix='审核 包 ') as folder:
            received=Path(folder)/'Williams 交付.zip';shutil.copyfile(package,received)
            p=subprocess.run([sys.executable,'-I','-X','utf8',str(Path(tool.__file__)),'check',
                              '--package',str(received),'--profile','recovery-20261203'],
                             capture_output=True,text=True,encoding='utf8',timeout=90)
            self.assertEqual(p.returncode,0,p.stderr)
            result=json.loads(p.stdout)
            self.assertEqual(result['data']['checks']['files']['status'],'pass')
            self.assertEqual(result['network_requests'],0)


if __name__=='__main__':unittest.main()
