import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import agent_harness as h


class HarnessTests(unittest.TestCase):
    def test_denied_tool_and_extra_arguments_never_start_process(self):
        with tempfile.TemporaryDirectory() as tmp:
            tools = h.Tools({'saved':Path('saved.json')}, True, h.Log(Path(tmp)/'log'))
            for name, args in [('shell', {'command':'whoami'}),
                               ('inspect_report', {'report_id':'../../secret'}),
                               ('inspect_report', {'report_id':'saved','network':'all'}),
                               ('inspect_report', {'report_id':'saved','report_id2':'other'})]:
                with patch.object(h.subprocess, 'run') as run:
                    result = tools.call({'id':'call','function':{'name':name,'arguments':json.dumps(args)}})
                    self.assertEqual(result['error'], 'TOOL_NOT_AUTHORIZED')
                    run.assert_not_called()
            tools.enabled = False
            with patch.object(h.subprocess, 'run') as run:
                self.assertEqual(tools.call({'id':'call','function':{'name':'inspect_report',
                    'arguments':'{"report_id":"saved"}'}})['execution_status'], 'error')
                run.assert_not_called()

    def test_duplicate_keys_and_nonfinite_rejected(self):
        for text in ['{"report_id":"a","report_id":"b"}', '{"x":NaN}']:
            with self.assertRaises(ValueError): h.load_json(text)

    def test_cache_unknown_is_not_zero_and_counts_not_added_twice(self):
        self.assertIsNone(h.usage_fields({})['cached_input_tokens'])
        result = h.usage_fields({'prompt_tokens':100,'completion_tokens':7,
            'prompt_cache_hit_tokens':80,'prompt_cache_miss_tokens':20})
        self.assertEqual(result['input_tokens'],100)
        self.assertEqual(result['cached_input_tokens'],80)
        self.assertEqual(h.usage_fields({'prompt_tokens_details':{'cached_tokens':0}})['cached_input_tokens'],0)

    def test_redirects_and_credentials_in_url_rejected(self):
        for url in ['http://host','https://user:secret@host','https://host?api_key=secret']:
            with self.assertRaises(ValueError): h.API(url,'key','model')
        self.assertIsNone(h.NoRedirect().redirect_request(None,None,None,None,None,None))

    def test_secret_redacted(self):
        with tempfile.TemporaryDirectory() as tmp:
            log=h.Log(Path(tmp)/'log','secret-test-key')
            log.event('test',body='echo secret-test-key')
            self.assertNotIn('secret-test-key',(log.path/'events.jsonl').read_text())

    def test_claims_must_match_executed_evidence(self):
        answer=json.dumps({'claims':[{'report_id':'saved','pointer':'/replay/nav_days','value':1765}]})
        evidence=[{'report_id':'saved','facts':{'nav_days':{'pointer':'/replay/nav_days','value':1765}}}]
        self.assertEqual(h.validate_answer(answer,evidence)['status'],'matched')
        self.assertEqual(h.validate_answer(answer,[])['status'],'invalid')

    def test_sessions_have_fresh_messages_and_no_implicit_skills_or_tools(self):
        class Fake:
            model='local-test-only'
            def __init__(self): self.payloads=[]
            def complete(self,payload):
                self.payloads.append(payload)
                return {'choices':[{'message':{'role':'assistant','content':'{"claims":[]}'}}]}
        api=Fake()
        with tempfile.TemporaryDirectory() as tmp:
            h.session(api,{'saved':Path('saved.json')},'C','UNIQUE_SESSION_MARKER','first',h.Log(Path(tmp)/'b'))
            h.session(api,{'saved':Path('saved.json')},'A','','second',h.Log(Path(tmp)/'a'))
        self.assertIn('tools', api.payloads[0])
        self.assertNotIn('tools', api.payloads[1])
        self.assertNotIn('UNIQUE_SESSION_MARKER',json.dumps(api.payloads[1]))
        self.assertEqual(len(api.payloads[1]['messages']),2)

    def test_real_cli_returns_minimal_historical_evidence_without_source_prose(self):
        path=h.ADAPTER.parent.parent/'build/market-data-extension/directory-audit.json'
        if not path.exists(): self.skipTest('Private authorised Williams14 fixture absent')
        with tempfile.TemporaryDirectory() as tmp:
            tools=h.Tools({'saved':path},True,h.Log(Path(tmp)/'log'))
            result=tools.call({'id':'local-call','function':{'name':'inspect_report','arguments':'{"report_id":"saved"}'}})
            self.assertEqual(result['exit_code'],0)
            self.assertEqual(result['facts']['observed_fills']['value'],172)
            self.assertEqual(result['current_freshness'],'NOT CHECKED')
            self.assertNotIn('audit_id',result)
            self.assertNotIn('recorded_at',result)
            self.assertNotIn('findings',result)
            self.assertNotIn(str(path),json.dumps(result))

    def test_saved_not_run_error_and_network_unavailable_are_not_upgraded(self):
        root=h.ADAPTER.parent.parent
        path=root/'build/reviewer-skill-phase2/audits/audit-aae374d7fcfa421f942b3835cb3c488c/record.json'
        if not path.exists(): self.skipTest('Private authorised offline fixture absent')
        with tempfile.TemporaryDirectory() as tmp:
            tools=h.Tools({'offline':path,'missing':Path(tmp)/'absent.json'},True,h.Log(Path(tmp)/'log'))
            call=lambda name:tools.call({'id':name,'function':{'name':'inspect_report',
                'arguments':json.dumps({'report_id':name})}})
            saved=call('offline')
            self.assertEqual(saved['declared_core_status'],'partial')
            self.assertEqual(saved['recorded_checks']['blockchain']['recorded_status'],'not_run')
            self.assertEqual(saved['current_freshness'],'NOT CHECKED')
            missing=call('missing')
            self.assertEqual(missing['exit_code'],2)
            self.assertEqual(missing['execution_status'],'error')
            self.assertNotIn('facts',missing)
            # Label this as a synthetic transport failure, never a real network observation.
            class Unavailable:
                model='local-test-only'
                def complete(self,payload): raise RuntimeError('MODEL_NETWORK_UNAVAILABLE')
            result=h.session(Unavailable(),{'offline':path},'C','test','test',h.Log(Path(tmp)/'network'))
            self.assertEqual(result['status'],'error')
            self.assertEqual(result['error'],'MODEL_NETWORK_UNAVAILABLE')
            self.assertEqual(result['tool_calls'],0)


if __name__=='__main__': unittest.main()
