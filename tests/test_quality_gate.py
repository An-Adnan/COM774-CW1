"""Release policy tests use synthetic metrics, never incident records."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from quality_gate import check_candidate


class QualityGateTests(unittest.TestCase):
    def setUp(self):
        self.policy = {'validation_sha256': 'same-split', 'minimum_metrics':
                       {'macro_f1': 0.5, 'accuracy': 0.6, 'top3_accuracy': 0.8}}
        self.candidate = {'split': 'validation', 'validation_sha256': 'same-split',
                          'run_id': 'synthetic', 'model_uri': 'runs:/synthetic/model',
                          'macro_f1': 0.5, 'accuracy': 0.6, 'top3_accuracy': 0.8}

    def test_exact_thresholds_pass(self):
        self.assertEqual(check_candidate(self.candidate, self.policy), [])

    def test_each_metric_can_block_release(self):
        for metric in self.policy['minimum_metrics']:
            with self.subTest(metric=metric):
                candidate = dict(self.candidate)
                candidate[metric] -= 0.01
                failures = check_candidate(candidate, self.policy)
                self.assertEqual(len(failures), 1)
                self.assertIn(metric, failures[0])

    def test_wrong_split_or_model_is_rejected(self):
        for field, value in [('split', 'test'), ('validation_sha256', 'other'),
                             ('model_uri', 'runs:/other/model')]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                check_candidate({**self.candidate, field: value}, self.policy)

    def test_missing_and_invalid_metrics_are_rejected(self):
        for value in [None, float('nan'), float('inf'), -0.1, 1.1, True, '0.9']:
            with self.subTest(value=value), self.assertRaises(ValueError):
                check_candidate({**self.candidate, 'macro_f1': value}, self.policy)

    def test_cli_failure_blocks_pipeline(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            candidate = {**self.candidate, 'macro_f1': 0.1}
            (folder / 'candidate.json').write_text(json.dumps(candidate))
            (folder / 'policy.json').write_text(json.dumps(self.policy))
            result = subprocess.run([sys.executable, str(ROOT / 'src/quality_gate.py'),
                                     '--candidate', str(folder / 'candidate.json'),
                                     '--policy', str(folder / 'policy.json')],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn('QUALITY GATE FAILED', result.stderr)
