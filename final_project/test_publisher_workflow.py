"""Public address trust, safe Windows command adaptation and ZIP compatibility."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import chainlab_profile as profile
import review_package as rp
import run_receiver as receiver
import workbench_api as wb

A='0x'+'a'*40
B='0x'+'b'*40


class PublisherTests(unittest.TestCase):
    def sample_delivery(self):
        # Generated binding fixture, not a private run or real-chain Proof.
        import test_run_delivery as fixtures
        fixture=fixtures.RunDeliveryTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        made=fixture.create();folder=Path(made['directory'])
        trust=rp.rd.read(profile.trust_path(rp.ROOT))
        proof=dict(schema='msbd5017.proof.v1',target='run-delivery-manifest',
                   delivery_id=made['delivery_id'],run_id=made['run_id'],sha256='0x'+made['manifest_sha256'],
                   chain_id=trust['chain_id'],genesis_hash=trust['genesis_hash'],contract_address=trust['contract_address'],
                   submitter=trust['expected_account'],record_id='0')
        return folder,Path(made['zip']),proof
    def test_signing_override_never_becomes_reviewer_default(self):
        default=profile.reviewer_account(wb.ROOT)
        with patch.dict(os.environ,ARGO_PUBLISHER_ADDRESS=B):
            self.assertEqual(profile.signing_account(wb.ROOT),B)
            self.assertEqual(profile.reviewer_account(wb.ROOT),default)
            self.assertEqual(profile.reviewer_account(wb.ROOT,A),A)
        for value in ('0x'+'0'*40,'0x12',"'; echo injected",[],123):
            with self.subTest(value=value),self.assertRaises(ValueError):profile.public_address(value)

    def test_proof_self_report_is_not_the_expected_publisher(self):
        with patch.dict(os.environ,ARGO_CHAINLAB_PROFILE='recovery-20261203',ARGO_PUBLISHER_ADDRESS=B):
            folder,archive,proof=self.sample_delivery()
            self.assertEqual(receiver.proof_binding(folder,proof)['status'],'match')
            self.assertEqual(receiver.proof_binding(folder,proof,B)['status'],'publisher_untrusted')
            proof['submitter']=B
            self.assertEqual(receiver.proof_binding(folder,proof)['status'],'publisher_untrusted')
            self.assertEqual(receiver.proof_binding(folder,proof,B)['status'],'match')
            # Matching metadata alone still is not a chain query.
            self.assertFalse(receiver.proof_binding(folder,proof,B)['rpc_queried'])
            with patch.object(receiver.subprocess,'run',side_effect=AssertionError('Must reject before RPC')):
                p=Path(tempfile.gettempdir())/('untrusted-proof-'+os.urandom(12).hex()+'.json')
                try:
                    p.write_text(json.dumps(proof))
                    self.assertEqual(receiver.chain_check(folder,p,A)['status'],'publisher_untrusted')
                finally:p.unlink(missing_ok=True)

    def test_reviewer_choice_is_validated_before_worker_and_propagated_readonly(self):
        from types import SimpleNamespace
        with self.assertRaises(ValueError):wb.prepare('open_package',dict(package='bad',expected_publisher='not an address'))
        with patch.object(receiver.delivery,'verify',return_value=dict(status='pass')),patch.object(receiver.delivery,'read',return_value={}),patch.object(receiver,'proof_binding',return_value=dict(status='match')) as binding,patch.object(receiver.shutil,'which',return_value='node'),patch.dict(os.environ,ARGO_PUBLISHER_ADDRESS=A,PRIVATE_KEY='TEST_SENTINEL_NOT_A_KEY'),patch.object(receiver.subprocess,'run',return_value=SimpleNamespace(stdout='RUN_CHAIN_RESULT {"status":"pass"}')) as worker:
            self.assertEqual(receiver.chain_check(Path('received'),Path('proof'),B)['status'],'pass')
            self.assertEqual(binding.call_args.args[2],B)
            env=worker.call_args.kwargs['env']
            self.assertEqual(env['RUN_EXPECTED_PUBLISHER'],B)
            self.assertNotIn('ARGO_PUBLISHER_ADDRESS',env);self.assertNotIn('PRIVATE_KEY',env)
            self.assertNotIn('RUN_DELIVERY_APPROVAL',env)

    def test_zip_can_use_explicit_publisher_without_weaker_checks(self):
        with patch.dict(os.environ,ARGO_CHAINLAB_PROFILE='recovery-20261203'),tempfile.TemporaryDirectory() as tmp:
            folder,archive,proof=self.sample_delivery();proof['submitter']=B
            # Synthetic Proof for local binding tests only; no real registration claimed.
            raw=rp.pack(folder,archive,json.dumps(proof).encode(),B)
            package=Path(tmp)/'package.zip';package.write_bytes(raw)
            with self.assertRaises(ValueError):rp.unpack(package,Path(tmp)/'receipts')
            result=rp.unpack(package,Path(tmp)/'receipts',B)
            self.assertEqual(result['delivery_id'],proof['delivery_id'])
            changed=json.loads(Path(result['proof']).read_bytes());self.assertEqual(changed['submitter'],B)
            self.assertEqual(rp.rd.verify(result['directory'])['status'],'pass')

    @unittest.skipUnless(os.name=='nt','PowerShell path adaptation is Windows-only')
    def test_generated_command_handles_spaces_unicode_quotes_and_restores_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/"researcher's project 中文";folder.mkdir()
            with patch.object(wb,'ROOT',folder):command=wb.registration_command('delivery-'+'a'*32,'b'*64,B)
            # Execute only with a local stub function; Hardhat and signing never run.
            prefix="""[Console]::OutputEncoding=[Text.UTF8Encoding]::new();$env:ARGO_PUBLISHER_ADDRESS='prior';$argoStart=(Get-Location).Path
function bunx { Write-Output ('OBSERVED=' + (@{publisher=$env:ARGO_PUBLISHER_ADDRESS;python=$env:RUN_DELIVERY_PYTHON;path=(Get-Location).Path} | ConvertTo-Json -Compress));$global:LASTEXITCODE=0 }
"""
            suffix="\nif($env:ARGO_PUBLISHER_ADDRESS -ne 'prior'){throw 'Environment not restored'};if((Get-Location).Path -ne $argoStart){throw 'Location not restored'};if(Test-Path Env:RUN_DELIVERY_APPROVAL){throw 'Approval retained'}"
            result=subprocess.run(['powershell','-NoProfile','-NonInteractive','-Command',prefix+command+suffix],capture_output=True,text=True,encoding='utf8')
            self.assertEqual(result.returncode,0,result.stderr)
            # Force UTF-8 console output for inspecting Unicode paths in the child.
            self.assertIn('OBSERVED=',result.stdout)
            observed=json.loads(next(line.removeprefix('OBSERVED=') for line in result.stdout.splitlines() if line.startswith('OBSERVED=')))
            self.assertEqual(observed['path'],str(folder))
            self.assertEqual(observed['python'],str(Path(wb.sys.executable).resolve()))
            self.assertIn(B,result.stdout)
            self.assertIn('Set-Location -LiteralPath',command)
            self.assertIn("researcher''s project 中文",command)
            self.assertIn(str(Path(wb.sys.executable).resolve()),command)


if __name__=='__main__':unittest.main()
