"""Transport safety tests; actual Williams fixture tests do not run a backtest."""
import io
import json
from pathlib import Path
import stat
import tempfile
import unittest
import zipfile
from unittest.mock import patch

import review_package as rp
import workbench_api as wb


def archive_bytes(items):
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, value in items:
            if isinstance(name,str):
                # ZipInfo's Windows constructor otherwise normalizes backslashes,
                # hiding malicious names from the reader under test.
                item=zipfile.ZipInfo('placeholder');item.filename=item.orig_filename=name
                item.compress_type=zipfile.ZIP_DEFLATED;name=item
            archive.writestr(name, value)
    return output.getvalue()


class PackageSafetyTests(unittest.TestCase):
    def test_unsafe_names_duplicates_and_parent_conflicts(self):
        for names in [('../outside',), ('/absolute',), ('C:/outside',), ('a\\outside',),
                      ('a/../outside',), ('a//file',), ('A.json', 'a.json'),
                      ('file', 'file/child'), ('file/child', 'file'),
                      ('name.',), ('name ',), ('name:stream',), ('NUL.json',),
                      ('cafe\u0301.json', 'caf\u00e9.json')]:
            with self.subTest(names=names), zipfile.ZipFile(io.BytesIO(archive_bytes([(n,b'x') for n in names]))) as archive:
                with self.assertRaises(ValueError):rp.entries(archive,rp.Budget())

    def test_symlink_and_special_files_rejected(self):
        for mode in (stat.S_IFLNK,stat.S_IFIFO,stat.S_IFSOCK):
            item=zipfile.ZipInfo('link');item.create_system=3;item.external_attr=(mode|0o777)<<16
            with zipfile.ZipFile(io.BytesIO(archive_bytes([(item,b'../../outside')])) ) as archive:
                with self.assertRaises(ValueError):rp.entries(archive,rp.Budget())

    def test_size_count_and_time_limits(self):
        raw=archive_bytes([('a',b'x'*100),('b',b'y')])
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            with patch.object(rp,'MAX_TOTAL',50), self.assertRaises(ValueError):rp.entries(archive,rp.Budget())
            with patch.object(rp,'MAX_FILES',1), self.assertRaises(ValueError):rp.entries(archive,rp.Budget())
            budget=rp.Budget();budget.deadline=0
            with self.assertRaises(ValueError):rp.copy_member(archive,archive.infolist()[0],budget)

    def test_encryption_and_unsupported_compression_rejected(self):
        with zipfile.ZipFile(io.BytesIO(archive_bytes([('a',b'x')]))) as archive:
            item=archive.infolist()[0];item.flag_bits|=1
            with self.assertRaises(ValueError):rp.entries(archive,rp.Budget())
            item.flag_bits=0;item.compress_type=zipfile.ZIP_LZMA
            with self.assertRaises(ValueError):rp.entries(archive,rp.Budget())

    def test_partial_or_unexpected_outer_package_cleaned(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'package.zip';store=Path(tmp)/'receipts'
            for items in [[(rp.DELIVERY,b'x')],[(rp.DELIVERY,b'x'),(rp.PROOF,b'{}'),('extra',b'x')],
                          [(rp.DELIVERY,b'not a zip'),(rp.PROOF,b'{}')]]:
                path.write_bytes(archive_bytes(items))
                with self.assertRaises(ValueError):rp.unpack(path,store)
                self.assertEqual(list(store.iterdir()),[])

    def test_inner_zip_slip_and_duplicate_rejected_without_outside_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'package.zip';store=Path(tmp)/'receipts'
            for names in [('../../../outside',),('A','a')]:
                path.write_bytes(archive_bytes([(rp.DELIVERY,archive_bytes([(n,b'x') for n in names])),(rp.PROOF,b'{}')]))
                with self.assertRaises(ValueError):rp.unpack(path,store)
                self.assertEqual(list(store.iterdir()),[])
                self.assertFalse((Path(tmp)/'outside').exists())

    def test_native_picker_capability_required(self):
        with self.assertRaises(ValueError):wb.prepare('open_package',dict(package='C:/arbitrary.zip'))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'proof.json';path.write_text('{}')
            token=wb.grant(path,'proof')['token']
            with self.assertRaises(ValueError):wb.prepare('open_package',dict(package=token))

    def test_crc_corruption_rejected_and_cleanup_is_local(self):
        output=io.BytesIO()
        with zipfile.ZipFile(output,'w',zipfile.ZIP_STORED) as archive:
            archive.writestr(rp.DELIVERY,b'UNIQUE_PAYLOAD')
            archive.writestr(rp.PROOF,b'{}')
        raw=output.getvalue().replace(b'UNIQUE_PAYLOAD',b'CORRUPT_BYTES!')
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'package.zip';path.write_bytes(raw)
            sentinel=Path(tmp)/'keep';sentinel.write_text('unchanged')
            with self.assertRaises(ValueError):rp.unpack(path,Path(tmp)/'receipts')
            self.assertEqual(sentinel.read_text(),'unchanged')
            self.assertEqual(list((Path(tmp)/'receipts').iterdir()),[])


class WilliamsTransportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.did='delivery-f6c179681c52453ab723feb226fb24d7'
        cls.folder=rp.ROOT/'build/run-deliveries'/cls.did
        cls.zip=cls.folder.with_suffix('.zip')
        cls.proof=rp.ROOT/'proofs/run-deliveries/recovery-20261203'/(cls.did+'.proof.json')
        if not cls.zip.exists():raise unittest.SkipTest('Accepted local Williams delivery is not present')
        cls.profile=patch.dict('os.environ',ARGO_CHAINLAB_PROFILE='recovery-20261203');cls.profile.start()
        cls.addClassCleanup(cls.profile.stop)
        cls.raw=rp.pack(cls.folder,cls.zip,cls.proof.read_bytes())

    def test_exact_original_zip_and_proof_bytes(self):
        with zipfile.ZipFile(io.BytesIO(self.raw)) as archive:
            self.assertEqual(archive.namelist(),[rp.DELIVERY,rp.PROOF])
            self.assertEqual(archive.read(rp.DELIVERY),self.zip.read_bytes())
            self.assertEqual(archive.read(rp.PROOF),self.proof.read_bytes())

    def test_safe_receive_identifies_record_one_without_chain_or_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'package.zip';path.write_bytes(self.raw)
            with patch.object(rp.rr,'chain_check',side_effect=AssertionError('No chain query during selection')),patch.object(rp.rr,'audit',side_effect=AssertionError('No automatic audit')):
                result=rp.unpack(path,Path(tmp)/'receipts')
            self.assertEqual(result['delivery_id'],self.did);self.assertEqual(result['record_id'],'1')
            self.assertEqual(rp.rd.verify(result['directory'])['status'],'pass')
            self.assertEqual(Path(result['proof']).read_bytes(),self.proof.read_bytes())
            self.assertNotIn('expected_sha256',result)

    def test_mismatched_proof_rejected(self):
        proof=json.loads(self.proof.read_bytes());proof['delivery_id']='delivery-'+'0'*32
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'package.zip'
            path.write_bytes(archive_bytes([(rp.DELIVERY,self.zip.read_bytes()),(rp.PROOF,json.dumps(proof).encode())]))
            with self.assertRaises(ValueError):rp.unpack(path,Path(tmp)/'receipts')
            self.assertEqual(list((Path(tmp)/'receipts').iterdir()),[])

    def test_changed_delivery_zip_rejected_at_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'changed.zip'
            path.write_bytes(archive_bytes([('delivery-manifest.json',b'{}')]))
            with self.assertRaises(ValueError):rp.pack(self.folder,path,self.proof.read_bytes())


if __name__=='__main__':unittest.main()
