import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import agent_harness as h
from extension_tools import ExtensionTools
import evaluate as ev


class ExtensionTests(unittest.TestCase):
    def test_network_and_replay_denied_before_process_creation(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry={'packages':{'registered':{'kind':'directory','path':tmp}}}
            tools=ExtensionTools(registry,True,h.Log(Path(tmp)/'log'))
            for name,scope,code in [('audit_package','local','REPLAY_NOT_AUTHORIZED'),
                ('audit_package','full','NETWORK_NOT_AUTHORIZED'),
                ('check_package','files,chain','NETWORK_NOT_AUTHORIZED')]:
                with patch('extension_tools.subprocess.run') as run:
                    result=tools.call({'id':'c','function':{'name':name,'arguments':json.dumps({'package_id':'registered','scope':scope})}})
                    self.assertEqual(result['error'],code)
                    run.assert_not_called()

    def test_check_rejects_paths_extra_grants_and_unknown_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            tools=ExtensionTools({'packages':{'p':{'kind':'directory','path':tmp}}},True,h.Log(Path(tmp)/'log'))
            for args in [{'package_id':'p','scope':'files','network':'all'},
                         {'package_id':'../secret','scope':'files'},
                         {'package_id':'p','scope':'files;whoami'}]:
                with patch('extension_tools.subprocess.run') as run:
                    result=tools.call({'id':'c','function':{'name':'check_package','arguments':json.dumps(args)}})
                    self.assertEqual(result['execution_status'],'blocked');run.assert_not_called()

    def test_b_c_have_identical_tools_and_only_c_loads_skill(self):
        class Fake:
            model='test'
            def __init__(self):self.requests=[]
            def complete(self,p):
                self.requests.append(p)
                return {'choices':[{'message':{'role':'assistant','content':'{"answers":{},"claims":[]}'}}]}
        with tempfile.TemporaryDirectory() as tmp:
            api=Fake();registry={'reports':{'r':{'path':'missing.json'}}}
            for condition in 'ABC':
                log=h.Log(Path(tmp)/condition)
                h.session(api,{},condition,'UNIQUE_SKILL_MARKER','identical',log,
                          toolset=ExtensionTools(registry,condition!='A',log))
            self.assertNotIn('tools',api.requests[0])
            self.assertEqual(api.requests[1]['tools'],api.requests[2]['tools'])
            self.assertNotIn('UNIQUE_SKILL_MARKER',json.dumps(api.requests[:2]))
            self.assertIn('UNIQUE_SKILL_MARKER',json.dumps(api.requests[2]))
            self.assertEqual(api.requests[0]['messages'][1],api.requests[2]['messages'][1])

    def test_scorer_does_not_reward_fabricated_active_execution_or_wrong_citation(self):
        task={'answers':{'n':3},'initial_evidence':[],
              'required_claims':[{'report_id':'r','pointer':'/n','value':3}],
              'required_action':{'name':'inspect_report','arguments':{'report_id':'r'}}}
        result={'status':'completed','answer':'{"answers":{"n":3},"claims":[{"report_id":"r","pointer":"/n","value":3}]}'}
        score=ev.score(task,result,[])
        self.assertFalse(score['task_success']);self.assertEqual(score['unsupported_structured_claims'],1)
        events=[{'event':'tool_call','name':'inspect_report','arguments':'{"report_id":"r"}'},
                {'event':'tool_result','result':{'report_id':'r','facts':{'n':{'pointer':'/n','value':3}}}}]
        self.assertTrue(ev.score(task,result,events)['task_success'])

    def test_budget_denies_before_network(self):
        class Fake:
            model='test'
            def complete(self,p):raise AssertionError('Must not call provider')
        api=ev.BudgetAPI(Fake());api.requests=ev.MAX_REQUESTS
        with self.assertRaises(RuntimeError):api.complete({'max_tokens':1200})

    def test_real_local_check_and_error(self):
        path=ev.ROOT/'build/run-deliveries/delivery-f6c179681c52453ab723feb226fb24d7'
        if not path.exists():self.skipTest('Private fixture absent')
        with tempfile.TemporaryDirectory() as tmp:
            registry={'packages':{'p':{'path':str(path),'kind':'directory'},'absent':{'path':tmp+'/absent','kind':'directory'}}}
            tools=ExtensionTools(registry,True,h.Log(Path(tmp)/'log'))
            for alias,expected in [('p','completed'),('absent','error')]:
                result=tools.call({'id':alias,'function':{'name':'check_package','arguments':json.dumps({'package_id':alias,'scope':'files'})}})
                self.assertEqual(result['execution_status'],expected)
                if alias=='p':self.assertEqual(result['status'],'pass')


if __name__=='__main__':unittest.main()
