"""Data-only wrapper around an unchanged Delivery ZIP and its separate Proof.

Received archives never select a network, executable or trusted configuration.
Extraction uses a new private receipt directory, never extractall().
"""
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import stat
import time
import unicodedata
import uuid
import zipfile

import run_delivery as rd
import run_import as ri
import run_receiver as rr
from review_workflow import ROOT

DELIVERY = 'Research-Delivery.zip'
PROOF = 'Blockchain-Proof.json'
STORE = ROOT / 'build/review-package-receipts'
MAX_ARCHIVE = 256 * 1024 * 1024
MAX_TOTAL = 512 * 1024 * 1024
MAX_FILES = 512
MAX_PROOF = 1024 * 1024


class Budget:
    def __init__(self):
        self.total = self.count = 0
        self.deadline = time.monotonic() + 60

    def consume(self, size):
        self.total += size
        if self.total > MAX_TOTAL or time.monotonic() > self.deadline:
            raise ValueError('ZIP exceeds extraction byte/time limit')


def bounded_file(path, limit=MAX_ARCHIVE):
    with ri.regular(path).open('rb') as source:
        data = source.read(limit + 1)
    if len(data) > limit:
        raise ValueError('Package file exceeds size limit')
    return data


def entries(archive, budget):
    items = archive.infolist()
    budget.count += len(items)
    if budget.count > MAX_FILES or sum(x.file_size for x in items) + budget.total > MAX_TOTAL:
        raise ValueError('ZIP exceeds member count or expanded size limit')
    seen = {}; result = []
    for item in items:
        name = item.filename
        parts = (name[:-1] if item.is_dir() else name).split('/')
        mode = stat.S_IFMT(item.external_attr >> 16)
        if (name != item.orig_filename or len(name) > 1024 or '\\' in name or
                any(not p or p in ('.', '..') or len(p) > 255 or p[-1:] in (' ', '.') or
                    re.search(r'[<>:"|?*\x00-\x1f\x7f]', p) or
                    re.fullmatch(r'(?i:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?', p)
                    for p in parts) or item.flag_bits & 1 or
                item.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) or
                mode not in (0, stat.S_IFREG, stat.S_IFDIR) or
                (mode == stat.S_IFDIR and not item.is_dir()) or
                (mode == stat.S_IFREG and item.is_dir()) or
                item.external_attr & 0x400 or item.file_size > MAX_ARCHIVE):
            raise ValueError('Unsafe or unsupported ZIP entry')
        key = unicodedata.normalize('NFC', '/'.join(parts)).casefold()
        if key in seen or any(key.startswith(k + '/') and not is_dir or
                              k.startswith(key + '/') and not item.is_dir()
                              for k, is_dir in seen.items()):
            raise ValueError('Duplicate or conflicting ZIP paths')
        seen[key] = item.is_dir()
        result.append((item, '/'.join(parts)))
    return result


def copy_member(archive, item, budget, target=None):
    digest = hashlib.sha256(); size = 0
    with archive.open(item) as source:
        while chunk := source.read(1024 * 1024):
            budget.consume(len(chunk)); size += len(chunk); digest.update(chunk)
            if size > item.file_size or size > MAX_ARCHIVE:
                raise ValueError('Invalid expanded ZIP size')
            if target is not None:
                target.write(chunk)
    if size != item.file_size:
        raise ValueError('Truncated ZIP member')
    return digest.hexdigest()


def pack(directory, delivery_zip, proof_bytes, expected_publisher=None):
    """Verify source ZIP against the frozen inventory; wrap exact original bytes."""
    checked = rd.verify(directory)
    if checked['status'] != 'pass' or len(proof_bytes) > MAX_PROOF:
        raise ValueError('Delivery integrity or proof size failed')
    if rr.proof_binding(directory, json.loads(proof_bytes),expected_publisher)['status'] != 'match':
        raise ValueError('Proof does not bind this delivery and trusted profile')
    raw = bounded_file(delivery_zip)
    expected = {e['path']: e['sha256'] for e in rd.read(Path(directory) / 'delivery-manifest.json')['files']}
    expected['delivery-manifest.json'] = checked['manifest_sha256']
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        budget = Budget(); found = {}
        for item, name in entries(archive, budget):
            if not item.is_dir():
                found[name] = copy_member(archive, item, budget)
        if found != expected:
            raise ValueError('Original Delivery ZIP does not match frozen files')
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_STORED) as archive:
        archive.writestr(DELIVERY, raw)
        archive.writestr(PROOF, proof_bytes)
    if output.tell() > MAX_ARCHIVE:
        raise ValueError('Complete Review Package exceeds 256 MiB limit')
    return output.getvalue()


def unpack(path, store=STORE,expected_publisher=None):
    """Return isolated, locally bound inputs; no replay or chain query yet."""
    raw = bounded_file(path)
    base = Path(store).resolve(); base.mkdir(parents=True, exist_ok=True)
    receipt = base / ('received-' + uuid.uuid4().hex)
    receipt.mkdir(exist_ok=False)
    try:
        budget = Budget()
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            members = entries(archive, budget)
            if {n for _, n in members} != {DELIVERY, PROOF} or any(i.is_dir() for i, _ in members):
                raise ValueError('Choose a complete Review Package ZIP containing Delivery ZIP and Proof JSON')
            for item, name in members:
                if name == PROOF and item.file_size > MAX_PROOF:
                    raise ValueError('Proof exceeds size limit')
                with (receipt / name).open('xb') as target:
                    copy_member(archive, item, budget, target)
        directory = receipt / 'delivery'; directory.mkdir()
        with zipfile.ZipFile(receipt / DELIVERY) as archive:
            for item, name in entries(archive, budget):
                target = directory.joinpath(*name.split('/'))
                if not target.resolve().is_relative_to(directory.resolve()):
                    raise ValueError('ZIP path escapes receipt directory')
                if item.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with target.open('xb') as output:
                        copy_member(archive, item, budget, output)
        checked = rd.verify(directory)
        if checked['status'] != 'pass':
            raise ValueError('Received Delivery files do not match manifest')
        proof = receipt / PROOF
        binding = rr.proof_binding(directory, rd.read(proof),expected_publisher)
        if binding['status'] != 'match':
            raise ValueError('Proof mismatch: check delivery, network and independently expected publisher before selecting ZIP again')
        return dict(directory=str(directory), proof=str(proof), delivery_id=checked['delivery_id'],
                    record_id=binding.get('record_id'), package_sha256=hashlib.sha256(raw).hexdigest())
    except Exception as error:
        # Only remove this newly created UUID directory beneath our receipt store.
        if receipt.resolve().parent == base and re.fullmatch(r'received-[0-9a-f]{32}', receipt.name):
            shutil.rmtree(receipt)
        if isinstance(error, (zipfile.BadZipFile, RuntimeError, KeyError, TypeError)):
            raise ValueError('Invalid or damaged Review Package ZIP') from error
        raise
