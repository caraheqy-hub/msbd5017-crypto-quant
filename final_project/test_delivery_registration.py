import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import shutil
import subprocess
from review_workflow import verify_sources,ROOT,read_json,sha
import delivery_registration as reg

class RegistrationTests(unittest.TestCase):
    def test_explicit_raw_profiles_never_normalize_unapproved_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);p=root/'text';lf=b'alpha\nbeta\n';crlf=lf.replace(b'\n',b'\r\n')
            manifest={'files':[dict(path='text',sha256=hashlib.sha256(lf).hexdigest(),approved_raw_sha256=[hashlib.sha256(crlf).hexdigest()])]}
            for raw in (lf,crlf):
                p.write_bytes(raw);r=verify_sources(root,manifest);self.assertEqual(r['status'],'pass');self.assertEqual(r['files'][0]['actual_sha256'],hashlib.sha256(raw).hexdigest())
            for raw in (b'alpha\r\nbeta\n',lf+b' ',crlf+b' '):p.write_bytes(raw);self.assertEqual(verify_sources(root,manifest)['status'],'fail')
            p.write_bytes(crlf);self.assertEqual(verify_sources(root,{'files':[dict(path='text',sha256=hashlib.sha256(lf).hexdigest())]})['status'],'fail')
    def test_all_trusted_sources_and_four_profiles(self):
        m=read_json(ROOT/'config/review-sources.json');self.assertEqual(verify_sources(ROOT,m)['status'],'pass')
        profiles=[e for e in m['files'] if 'approved_raw_sha256' in e];self.assertEqual(len(profiles),4)
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name);self.did='delivery-'+'a'*32
        for rel in ['config/review-sources.json','scripts/chainlab-manifest.json',*reg.PROGRAMS]:
            t=self.root/rel;t.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/rel,t)
        (self.root/'final_project/cases/ma60').mkdir(parents=True);(self.root/'delivery-manifest.json').write_text('{}');(self.root/'final_project/cases/ma60/audit_package.json').write_text('{}')
        self.entry=dict(manifest_sha256=sha(self.root/'delivery-manifest.json'),package_sha256={'ma60':sha(self.root/'final_project/cases/ma60/audit_package.json')},proof_path=f'proofs/deliveries/{self.did}.manifest.proof.json')
        (self.root/reg.PLAN).write_text(json.dumps(dict(schema_version='group27.delivery-registrations.v1',deliveries={self.did:self.entry})))
        t=read_json(self.root/'scripts/chainlab-manifest.json')
        self.proof=dict(schema='msbd5017.proof.v1',target='delivery-manifest',delivery_id=self.did,chain_id=t['chain_id'],genesis_hash=t['genesis_hash'],contract_address=t['contract_address'],submitter=t['expected_account'],sha256='0x'+self.entry['manifest_sha256'])
    def test_external_receipt_attach_is_unverified_and_immutable(self):
        source=self.root/'incoming.json';source.write_text(json.dumps(self.proof))
        with patch.object(reg,'ROOT',self.root):
            before=reg.registration_state(self.did);self.assertEqual(reg.registration_summary(self.did),'not_registered');r=reg.attach(self.did,source);self.assertEqual(r['status'],'attached_unverified');self.assertNotEqual(before,reg.registration_state(self.did));self.assertEqual(reg.registration_summary(self.did),'proof_available_unverified')
            with self.assertRaises(FileExistsError):reg.attach(self.did,source)
            bad=dict(self.proof,submitter='0x'+'11'*20);source.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):reg.attach(self.did,source)
    def test_pending_journal_is_blocked_not_registered_or_tampered(self):
        p=self.root/(self.entry['proof_path']+'.pending.json');p.parent.mkdir(parents=True);p.write_text('{}')
        with patch.object(reg.subprocess,'run') as run:
            self.assertEqual(reg.check_registration(self.root,self.did,'ma60')['status'],'blocked');run.assert_not_called()
    def test_new_receipt_reads_structured_readonly_statuses(self):
        self.assertEqual(reg.check_registration(self.root,self.did,'ma60')['status'],'not_registered')
        p=self.root/self.entry['proof_path'];p.parent.mkdir(parents=True);p.write_text(json.dumps(self.proof))
        for status in ['pass','network_unavailable','version_mismatch','publisher_untrusted','verification_failed']:
            with self.subTest(status=status),patch.object(reg.subprocess,'run') as run:
                run.return_value.stdout='DELIVERY_VERIFICATION '+json.dumps(dict(status=status));run.return_value.returncode=0 if status=='pass' else 1
                r=reg.check_registration(self.root,self.did,'ma60');self.assertEqual(r['status'],status)
                self.assertIn('--no-compile',run.call_args.args[0]);self.assertNotIn('PRIVATE_KEY',run.call_args.kwargs['env'])
        with patch.object(reg.subprocess,'run',side_effect=subprocess.TimeoutExpired('fixed',55)):
            self.assertEqual(reg.check_registration(self.root,self.did,'ma60')['status'],'network_unavailable')
        (self.root/'delivery-manifest.json').write_text('{"changed":true}')
        self.assertEqual(reg.check_registration(self.root,self.did,'ma60')['status'],'version_mismatch')

if __name__=='__main__':unittest.main()
