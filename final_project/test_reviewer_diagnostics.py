"""Reviewer charts use only the receiver report and hash-verified receiver snapshots."""
import copy
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import workbench_api as wb


class ReviewerDiagnosticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Actual accepted report, optional on machines without private evidence.
        cls.aid='audit-8ba532410f0646df81587a507310c970'
        cls.accepted=wb.ROOT/'build/market-data-extension/receiver-audits'/cls.aid
        if not cls.accepted.exists():raise unittest.SkipTest('Accepted local Williams14 audit unavailable')
        cls.report=wb.rd.read(cls.accepted/'record.json')
        cls.analysis=cls.report['receiver_analysis_id']
        cls.original=cls.accepted/'receiver-analysis'/cls.analysis
        cls.own=wb.rd.read(cls.original/'record.json')

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.store=Path(self.temp.name)
        self.folder=self.store/self.aid/'receiver-analysis'/self.analysis;self.folder.mkdir(parents=True)
        shutil.copyfile(self.original/'record.json',self.folder/'record.json')
        for e in self.own['input_manifest']['files']:
            if e['role'] in ('market_data','trades'):
                target=self.folder/'snapshot'/e['path'];target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(self.original/'snapshot'/e['path'],target)
        self.value=dict(record=copy.deepcopy(self.report),freshness='current')

    def render(self):
        with patch.object(wb.rr,'audit',side_effect=AssertionError('Display cannot run an audit')),patch.object(wb.ra,'execute',side_effect=AssertionError('Display cannot recalculate diagnostics')):
            return wb.audit_info(self.aid,self.store,self.value)

    def test_actual_williams_metrics_drawdown_and_all_four_checks_preserved(self):
        before=copy.deepcopy(self.value['record']);v=self.render();dto=v['return_diagnostics']
        self.assertEqual(v['record'],before);self.assertEqual(dto['status'],'available')
        self.assertEqual(len(dto['charts']),1765);self.assertEqual(len(dto['trades']),172)
        self.assertAlmostEqual(min(row['drawdown'] for row in dto['charts']),before['diagnostic']['metrics']['max_drawdown'])
        self.assertAlmostEqual(dto['charts'][-1]['nav'],before['account']['final_nav'])
        self.assertEqual(dto['source'],'Receiver-recomputed diagnostics')
        self.assertEqual(before['market_data_verification']['status'],'MATCH')

    def test_changed_snapshot_never_falls_back_to_sender(self):
        market=next(e for e in self.own['input_manifest']['files'] if e['role']=='market_data')
        (self.folder/'snapshot'/market['path']).write_bytes(b'changed')
        dto=self.render()['return_diagnostics'];self.assertEqual(dto['status'],'unavailable');self.assertEqual(dto['charts'],[])

    def test_receiver_analysis_disagreement_is_not_displayed_as_verified(self):
        own=copy.deepcopy(self.own);own['account']['final_nav']+=1
        (self.folder/'record.json').write_text(json.dumps(own),encoding='utf8')
        self.assertEqual(self.render()['return_diagnostics']['status'],'unavailable')

    def test_legacy_missing_analysis_and_failed_diagnostic_are_explicit(self):
        self.value['record'].pop('receiver_analysis_id')
        self.assertEqual(self.render()['return_diagnostics']['status'],'unavailable')
        self.value['record']=copy.deepcopy(self.report);self.value['record']['diagnostic']={'status':'unsupported'}
        self.assertEqual(self.render()['return_diagnostics']['status'],'unavailable')

    def test_researcher_and_reviewer_share_identical_chart_builder(self):
        expected=wb.diagnostic_visuals(self.report,self.folder/'snapshot',self.own['input_manifest']['files'])
        dto=self.render()['return_diagnostics']
        self.assertEqual(dto['charts'],expected['charts']);self.assertEqual(dto['trades'],expected['trades'])


if __name__=='__main__':unittest.main()
