"""Recovery selection stays local and cannot trust package-supplied network paths."""
import json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import chainlab_profile as p
import run_receiver as r
from review_workflow import sha

class ProfileTests(unittest.TestCase):
 def test_fixed_profiles_and_safe_proof_paths(self):
  root=Path('trusted');did='delivery-'+'a'*32
  with patch.dict(os.environ,{'ARGO_CHAINLAB_PROFILE':'legacy'}):
   self.assertEqual(p.trust_path(root),root/'scripts/chainlab-manifest.json')
   self.assertEqual(p.proof_path(root,did),root/'proofs/run-deliveries'/(did+'.proof.json'))
  with patch.dict(os.environ,{'ARGO_CHAINLAB_PROFILE':'recovery-20261203'}):
   self.assertEqual(p.trust_path(root),root/'scripts/chainlab-recovery-20261203.json')
   self.assertEqual(p.proof_path(root,did),root/'proofs/run-deliveries/recovery-20261203'/(did+'.proof.json'))
   with self.assertRaises(ValueError):p.proof_path(root,'../.env')
  with patch.dict(os.environ,{'ARGO_CHAINLAB_PROFILE':'../../untrusted'}):
   with self.assertRaises(ValueError):p.active_name()
 def test_new_proof_and_legacy_proof_do_not_cross_networks(self):
  with tempfile.TemporaryDirectory() as temp:
   root=Path(temp);(root/'scripts').mkdir();folder=root/'delivery';folder.mkdir()
   did='delivery-'+'a'*32;rid='run-'+'b'*32
   (folder/'delivery-manifest.json').write_text(json.dumps(dict(delivery_id=did,run_id=rid)))
   trust=dict(chain_id='31337',genesis_hash='old',contract_address='oldcontract',expected_account='publisher')
   (root/'scripts/chainlab-manifest.json').write_text(json.dumps(trust));trust.update(genesis_hash='new',contract_address='newcontract')
   (root/'scripts/chainlab-recovery-20261203.json').write_text(json.dumps(trust))
   proof=dict(schema='msbd5017.proof.v1',target='run-delivery-manifest',delivery_id=did,run_id=rid,sha256='0x'+sha(folder/'delivery-manifest.json'),chain_id='31337',genesis_hash='new',contract_address='newcontract',submitter='publisher',record_id='0')
   with patch.object(r,'ROOT',root),patch.dict(os.environ,{'ARGO_CHAINLAB_PROFILE':'recovery-20261203'}):
    self.assertEqual(r.proof_binding(folder,proof)['status'],'match')
    proof.update(genesis_hash='old',contract_address='oldcontract')
    self.assertEqual(r.proof_binding(folder,proof)['status'],'configuration_mismatch')
   with patch.object(r,'ROOT',root),patch.dict(os.environ,{'ARGO_CHAINLAB_PROFILE':'legacy'}):
    self.assertEqual(r.proof_binding(folder,proof)['status'],'match')
 def test_recovery_worker_forces_readonly_action_and_strips_secrets(self):
  from types import SimpleNamespace
  with patch.dict(os.environ,{'ARGO_CHAINLAB_PROFILE':'recovery-20261203','CHAINLAB_RECOVERY_ACTION':'anchor','RUN_DELIVERY_APPROVAL':'untrusted','PRIVATE_KEY':'sentinel'}),patch.object(r.delivery,'verify',return_value={'status':'pass'}),patch.object(r.delivery,'read',return_value={}),patch.object(r,'proof_binding',return_value={'status':'match'}),patch.object(r.shutil,'which',return_value='node'),patch.object(r.subprocess,'run',return_value=SimpleNamespace(stdout='RECOVERY_VERIFICATION {"status":"pass"}')) as worker:
   self.assertEqual(r.chain_check(Path('received'),Path('receipt'))['status'],'pass')
   env=worker.call_args.kwargs['env'];self.assertEqual(env['CHAINLAB_RECOVERY_ACTION'],'verify')
   self.assertNotIn('PRIVATE_KEY',env);self.assertNotIn('RUN_DELIVERY_APPROVAL',env)
   self.assertIn('scripts/recover-run-delivery-20261203.ts',worker.call_args.args[0])
if __name__=='__main__':unittest.main()
