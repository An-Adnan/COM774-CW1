"""Opt-in live endpoint checks: set RUN_ENDPOINT_TESTS=1 to run."""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.environ.get('RUN_ENDPOINT_TESTS') == '1', 'Live endpoint tests are opt-in.')
class EndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.request = json.loads((ROOT / 'azure/sample-request.json').read_text())
        cls.results = {}

    @classmethod
    def tearDownClass(cls):
        folder = ROOT / 'results/azure'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'endpoint-smoke.json').write_text(json.dumps(cls.results, indent=2))

    def invoke(self, payload):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'request.json'
            path.write_text(json.dumps(payload), encoding='utf-8')
            executable = shutil.which('az.cmd') or shutil.which('az')
            if not executable:
                raise RuntimeError('Azure CLI is required.')
            return subprocess.run([
                executable, 'ml', 'online-endpoint', 'invoke',
                '--name', 'com774-routing-b01071332',
                '--request-file', str(path), '--resource-group', 'practical6',
                '--workspace-name', 'COM774-CW2', '--subscription',
                'a76f6fab-3212-4f88-9e9b-e490af336b2e', '--only-show-errors'
            ], capture_output=True, text=True, timeout=90)

    def test_valid_request_matches_frozen_model(self):
        result = self.invoke(self.request)
        self.assertEqual(result.returncode, 0, result.stderr)
        response = json.loads(result.stdout)
        if isinstance(response, str):
            response = json.loads(response)
        prediction = response.get('predictions', response) if isinstance(response, dict) else response
        self.assertEqual(prediction, ['Group 56'])
        self.results['valid_request_prediction'] = prediction
        self.results['matches_frozen_model'] = True

    def test_missing_field_is_rejected(self):
        request = copy.deepcopy(self.request)
        position = request['input_data']['columns'].index('location')
        request['input_data']['columns'].pop(position)
        request['input_data']['data'][0].pop(position)
        result = self.invoke(request)
        error = (result.stderr + result.stdout).lower()
        self.assertNotEqual(result.returncode, 0)
        if 'location' not in error:
            # Azure's generated scorer hides validation details in its API response.
            executable = shutil.which('az.cmd') or shutil.which('az')
            logs = subprocess.run([
                executable, 'ml', 'online-deployment', 'get-logs',
                '--name', 'logistic-v1', '--endpoint-name', 'com774-routing-b01071332',
                '--container', 'inference-server', '--lines', '100',
                '--resource-group', 'practical6', '--workspace-name', 'COM774-CW2',
                '--subscription', 'a76f6fab-3212-4f88-9e9b-e490af336b2e',
                '--only-show-errors'
            ], capture_output=True, text=True, timeout=90)
            self.assertEqual(logs.returncode, 0, logs.stderr)
            error = logs.stdout.lower()
            self.assertIn("model is missing inputs ['location']", error)
            self.results['validation_detail_source'] = 'inference-server logs'
        self.assertIn('location', error)
        self.assertTrue('missing' in error or 'required' in error, error)
        self.results['missing_field_rejected'] = True
        self.results['missing_field'] = 'location'


if __name__ == '__main__':
    unittest.main()
