"""Exercise real three-case inputs using isolated copies, never originals."""
import copy
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from verify_case_sources import CASES, ROOT, check_case, read_json, sha, source_entries


class CaseSourcesTests(unittest.TestCase):
    def test_all_real_sources_and_each_changed_or_missing_copy(self):
        for case in CASES:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                package_path = ROOT / f'final_project/cases/{case}/audit_package.json'
                entries = source_entries(case, read_json(package_path))
                protected = [ROOT / e['path'] for e in entries] + [package_path, ROOT / f'proofs/chainlab/{case}.proof.json']
                before = {p: sha(p) for p in protected}
                for entry in entries:
                    target = root / entry['path']
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(ROOT / entry['path'], target)
                self.assertEqual(check_case(case, root)['status'], 'pass')
                for entry in entries:
                    with self.subTest(source=entry['name']):
                        target = root / entry['path']
                        original = target.read_bytes()
                        target.write_bytes(original + b'\nchanged copy\n')
                        result = check_case(case, root)
                        self.assertEqual(result['status'], 'fail')
                        self.assertEqual([x['name'] for x in result['files'] if x['status'] == 'changed'], [entry['name']])
                        target.unlink()
                        result = check_case(case, root)
                        self.assertEqual(result['status'], 'fail')
                        self.assertEqual([x['name'] for x in result['files'] if x['status'] == 'missing'], [entry['name']])
                        target.write_bytes(original)
                        self.assertEqual(check_case(case, root)['status'], 'pass')
                self.assertEqual(check_case(case)['status'], 'pass')
                self.assertEqual({p: sha(p) for p in protected}, before)

    def test_missing_hash_does_not_pass(self):
        package = read_json(ROOT / 'final_project/cases/ma60/audit_package.json')
        package['provenance'].pop('builder_sha256')
        with patch('verify_case_sources.read_json', return_value=package):
            result = check_case('ma60')
        self.assertEqual(result['status'], 'fail')
        self.assertEqual(result['files'][-1]['status'], 'not_declared')

    def test_wrong_case_schema_and_hash_rejected(self):
        original = read_json(ROOT / 'final_project/cases/ma60/audit_package.json')
        for field in ('case', 'schema', 'hash'):
            package = copy.deepcopy(original)
            if field == 'case':
                package['experiment']['name'] = 'ema20'
            elif field == 'schema':
                package['schema'] = 'unknown'
            else:
                package['provenance']['builder_sha256'] = 'invalid'
            with self.subTest(field=field), patch('verify_case_sources.read_json', return_value=package):
                with self.assertRaises(ValueError):
                    check_case('ma60')


if __name__ == '__main__':
    unittest.main()
