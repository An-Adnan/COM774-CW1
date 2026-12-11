"""Known-answer drift checks use synthetic values, not real ticket fixtures."""
import csv
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from check_drift import FEATURES, compare_feature, read_batch


class DriftTests(unittest.TestCase):
    def test_identical_distributions_have_no_change(self):
        result = compare_feature(['A', 'B'], ['A', 'B', 'A', 'B'])
        self.assertEqual(result['total_variation'], 0)
        self.assertFalse(result['review'])

    def test_known_distance_and_unseen_rate(self):
        result = compare_feature(['A', 'B'], ['B', 'C'])
        self.assertEqual(result['total_variation'], 0.5)
        self.assertEqual(result['unseen_rate'], 0.5)
        self.assertEqual(result['unseen_categories'], {'C': 1})
        self.assertTrue(result['review'])

    def test_missing_is_separate_from_new_category(self):
        result = compare_feature(['A', 'A'], ['', '?', None, ' unknown '])
        self.assertEqual(result['total_variation'], 1)
        self.assertEqual(result['batch_missing_rate'], 1)
        self.assertEqual(result['missing_change'], 1)
        self.assertEqual(result['unseen_rows'], 0)

    def test_missing_decrease_can_trigger_review(self):
        result = compare_feature(['Unknown'] * 10, ['A'] * 10)
        self.assertEqual(result['missing_change'], -1)
        self.assertIn('missing information changed', result['reasons'])

    def test_empty_sample_is_rejected(self):
        with self.assertRaises(ValueError):
            compare_feature([], ['A'])

    def test_duplicate_incidents_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'sample.csv'
            fields = FEATURES + ['number', 'sys_updated_at']
            with path.open('w', newline='') as file:
                writer = csv.DictWriter(file, fieldnames=fields)
                writer.writeheader()
                row = {f: 'A' for f in FEATURES}
                row.update(number='same-incident', sys_updated_at='2020-01-01 00:00:00')
                writer.writerows([row, row])
            with self.assertRaisesRegex(ValueError, 'duplicate incident'):
                read_batch(path)
