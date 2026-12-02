"""Boundary tests for the local web adapter; no live network requests."""
import http.client
import threading
import unittest
from unittest.mock import patch
from http.server import ThreadingHTTPServer

import review_server as server


class ServerTests(unittest.TestCase):
    def test_replay_does_not_execute_when_sources_changed(self):
        with patch.object(server, 'check_case', return_value={'status': 'fail'}), patch.object(server.subprocess, 'run') as run:
            result = server.replay_check()
            self.assertEqual(result['status'], 'blocked')
            self.assertTrue(all(c['status'] == 'not_run' for c in result['cases']))
            run.assert_not_called()

    def test_three_case_parameters_and_version_records(self):
        for case, kind, period in [('ma60', 'ma', 60), ('ema20', 'ema', 20), ('williams14', 'williams', 14)]:
            with self.subTest(case=case):
                result = server.overview(case)
                experiment = result['experiment']
                self.assertEqual(experiment['indicator_config']['kind'], kind)
                self.assertEqual(experiment['indicator_config']['period'], period)
                self.assertEqual(experiment['fee_per_side'], 0.001)
                self.assertEqual(experiment['deploy_fraction'], 0.45)
                self.assertEqual(experiment['quantity_decimal_places'], 2)
                self.assertEqual(experiment['execution'], 'signal at bar t close, fill at bar t+1 open')
                versions = result['versions']
                self.assertEqual(versions['historical_engine_commit'], '23f1418')
                self.assertNotEqual(versions['historical_engine_commit'], versions['handoff_baseline'])
                self.assertEqual(len(versions['source_hashes']), 5)
                self.assertIsNone(versions['native_run_id'])
                if case == 'williams14':
                    self.assertEqual(experiment['indicator_config']['overbought'], -20)
                    self.assertEqual(experiment['indicator_config']['oversold'], -80)

    def test_unknown_routes_and_cross_origin_actions_are_rejected(self):
        httpd = ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            connection = http.client.HTTPConnection('127.0.0.1', httpd.server_port)
            with patch.object(server, 'chain_check') as check:
                connection.request('POST', '/api/chain/ma60')
                response = connection.getresponse()
                self.assertEqual(response.status, 403)
                response.read()
                connection.request('POST', '/api/anchor/ma60', headers={
                    'Origin': f'http://127.0.0.1:{httpd.server_port}', 'X-Review-Request': '1'})
                response = connection.getresponse()
                self.assertEqual(response.status, 404)
                response.read()
                check.assert_not_called()
            connection.close()
        finally:
            httpd.shutdown()
            httpd.server_close()
            thread.join()

    def test_success_uses_only_fixed_readonly_command(self):
        with patch.object(server.shutil, 'which', return_value='bun'), patch.object(server.subprocess, 'run') as run:
            run.return_value.returncode = 0
            run.return_value.stdout = 'CHAINLAB VERIFICATION PASSED'
            run.return_value.stderr = ''
            result = server.chain_check('ma60')
            self.assertEqual(result['status'], 'pass')
            self.assertEqual(result['publisher_status'], 'matches_configured_account')
            self.assertEqual(run.call_args.args[0], ['bun', 'run', 'chainlab:verify'])
            self.assertNotIn('AUDIT_VERIFY_FILE', run.call_args.kwargs['env'])

    def test_network_error_is_not_reported_as_tampering(self):
        with patch.object(server.shutil, 'which', return_value='bun'), patch.object(server.subprocess, 'run') as run:
            run.return_value.returncode = 1
            run.return_value.stdout = ''
            run.return_value.stderr = 'connect ECONNREFUSED'
            result = server.chain_check('ma60')
            self.assertEqual(result['status'], 'network_unavailable')
            self.assertEqual(result['publisher_status'], 'not_confirmed')


if __name__ == '__main__':
    unittest.main()
