"""Trusted local launch profile; never selected by a received package or HTTP request."""
import os
import re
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


def public_address(value):
    if not isinstance(value,str) or not re.fullmatch(r'0x[0-9a-fA-F]{40}',value) or int(value[2:],16)==0:
        raise ValueError('Expected a nonzero public publisher address (0x + 40 hex digits)')
    return value.lower()


def reviewer_account(root,explicit=None):
    # Blank means the unchanged tool default, NOT the researcher's environment.
    if explicit is not None and explicit!='':return public_address(explicit)
    import json
    return json.loads(trust_path(root).read_text(encoding='utf8'))['expected_account']


def signing_account(root):
    value=os.environ.get('ARGO_PUBLISHER_ADDRESS')
    return public_address(value) if value is not None else reviewer_account(root)
