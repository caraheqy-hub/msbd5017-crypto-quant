"""Publication boundaries for the static historical reviewer example."""
import copy
import json
from pathlib import Path
import sys
import unittest

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE))
from build_reviewer_demo import public_report, AUDIT_SHA256


class StaticReviewerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.output=HERE/'dist/public'
        cls.report=json.loads((cls.output/'data/williams14-reviewer-demo.json').read_text())

    def test_saved_checks_and_actual_williams_diagnostics(self):
        r=self.report;self.assertTrue(r['historical_replay']);self.assertFalse(r['live_checks_performed'])
        self.assertEqual(r['source_record_sha256'],AUDIT_SHA256)
        self.assertEqual([r['checks'][k]['status'] for k in ['file_integrity','blockchain','independent_replay','market_data']],['pass','pass','pass','MATCH'])
        self.assertEqual(r['checks']['independent_replay']['observed_fills'],172)
        self.assertEqual(r['checks']['market_data']['matching_bars'],3530)
        d=r['diagnostics'];self.assertEqual(len(d['series']),1765)
        self.assertAlmostEqual(d['series'][-1]['nav'],d['final_nav'])
        self.assertAlmostEqual(min(x['drawdown'] for x in d['series']),d['metrics']['max_drawdown'])

    def test_no_raw_materials_local_paths_or_transaction_arrays(self):
        denied={'top_trades','trades','fills','orders','logs','strategy_source','strategy_wasm','engine_binary','received_directory','proof_path','run_store','input_manifest','requests','raw_file','open','high','low','close','volume','qty','price','cash_after'}
        def walk(value):
            if isinstance(value,dict):
                self.assertFalse(set(value)&denied,set(value)&denied)
                for item in value.values():walk(item)
            elif isinstance(value,list):
                for item in value:walk(item)
            elif isinstance(value,str):
                self.assertNotRegex(value,r'(?i)([a-z]:[\\/]|/users/|/home/|private_key|keystore|password)')
        walk(self.report)
        self.assertTrue(all(set(x)=={'day','nav','benchmark','drawdown'} for x in self.report['diagnostics']['series']))
        self.assertTrue(all(set(x)=={'day','exposure','cost'} for x in self.report['diagnostics']['monthly']))

    def test_source_allowlist_ignores_private_canaries(self):
        path=ROOT/'build/reviewer-diagnostics/williams14-view.json'
        if not path.exists():self.skipTest('Private accepted receiver DTO unavailable')
        v=json.loads(path.read_text(encoding='utf8'));r=copy.deepcopy(v['record'])
        r['private_key']='CANARY_PRIVATE';r['diagnostic']['metrics']['top_trades']=[{'secret':'CANARY_PRIVATE'}]
        visual=copy.deepcopy(v['return_diagnostics']);visual['trades']=[{'secret':'CANARY_PRIVATE'}]
        self.assertNotIn('CANARY_PRIVATE',json.dumps(public_report(r,visual)))
        r['market_data_verification']['status']='UNAVAILABLE'
        with self.assertRaises(ValueError):public_report(r,visual)

    def test_demo_is_same_origin_static_without_upload_or_rpc(self):
        html=(self.output/'reviewer-demo.html').read_text(encoding='utf8')
        self.assertIn("connect-src 'self';",html)
        script=(self.output/'reviewer-demo.js').read_text(encoding='utf8')
        self.assertNotIn('verifyChain',script);self.assertNotIn('type="file"',script)
        self.assertIn('Historical results replay',script);self.assertIn('not a live audit',script)
        forbidden={'.parquet','.go','.wasm','.exe','.py','.env','.zip'}
        self.assertFalse([str(p) for p in self.output.rglob('*') if p.is_file() and p.suffix.lower() in forbidden])


if __name__=='__main__':unittest.main()
