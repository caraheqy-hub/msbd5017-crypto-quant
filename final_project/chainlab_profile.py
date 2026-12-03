"""Trusted local launch profile; never selected by a received package or HTTP request."""
import os
from pathlib import Path

def active_name():
    name=os.environ.get('ARGO_CHAINLAB_PROFILE','legacy')
    if name not in ('legacy','recovery-20261203'):raise ValueError('Unknown trusted Chainlab profile')
    return name

def trust_path(root):
    name='chainlab-manifest.json' if active_name()=='legacy' else 'chainlab-recovery-20261203.json'
    return Path(root)/'scripts'/name

def proof_path(root,delivery_id):
    from research_delivery import valid_id
    valid_id(delivery_id)
    base=Path(root)/'proofs/run-deliveries'
    if active_name()!='legacy':base=base/active_name()
    return base/(delivery_id+'.proof.json')
