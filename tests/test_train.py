"""Small synthetic tests; no real incident records are committed as fixtures."""
import sys
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from train import FEATURES, assess_model, build_model, load_data, top_three_accuracy


class TrainingTests(unittest.TestCase):
    def test_top_three_counts_unseen_labels_as_misses(self):
        score = top_three_accuracy(['A', 'unseen'], np.array([[0.8, 0.2], [0.8, 0.2]]), ['A', 'B'])
        self.assertEqual(score, 0.5)

    def test_macro_f1_counts_unsupported_groups(self):
        model = SimpleNamespace(
            classes_=np.array(['A', 'B']),
            predict=lambda inputs: np.array(['A', 'A', 'A']),
            predict_proba=lambda inputs: np.array([[1., 0.]] * 3))
        metrics, report = assess_model(model, None, pd.Series(['A', 'B', 'C']))
        self.assertAlmostEqual(metrics['accuracy'], 1 / 3)
        self.assertAlmostEqual(metrics['macro_f1'], 1 / 6)
        self.assertAlmostEqual(report['macro avg']['f1-score'], metrics['macro_f1'])
        self.assertEqual(metrics['unseen_target_records'], 1)

    def test_dummy_zero_probability_ties_do_not_count(self):
        self.assertEqual(top_three_accuracy(['B'], np.array([[1., 0., 0.]]), ['A', 'B', 'C']), 0)

    def test_pipeline_fits_categories_only_on_training(self):
        data = pd.DataFrame({name: ['A', 'B', 'A', 'B', np.nan, 'A'] for name in FEATURES})
        model = build_model('logistic').fit(data, ['X', 'Y', 'X', 'Y', 'X', 'X'])
        categories = model.named_steps['encoding'].categories_
        self.assertTrue(all('future-only' not in values for values in categories))
        future = pd.DataFrame({name: ['future-only', np.nan] for name in FEATURES})
        self.assertEqual(len(model.predict(future)), 2)
        self.assertTrue(all('future-only' not in values for values in categories))

    def test_loader_excludes_missing_labels_and_rejects_overlap(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            for i, name in enumerate(['train', 'validation', 'test']):
                data = pd.DataFrame({column: ['A', 'B'] for column in FEATURES})
                data['assignment_group'] = ['Group 1', None]
                data['number'] = [f'{name}-1', f'{name}-2']
                data['sys_updated_at'] = f'2020-0{i + 1}-01 00:00:00'
                data.to_csv(folder / f'{name}.csv', index=False)
            train, validation, provenance = load_data(folder)
            self.assertEqual((len(train), len(validation)), (1, 1))
            self.assertEqual(provenance['train']['missing_labels_excluded'], 1)
            data = pd.read_csv(folder / 'validation.csv')
            data.loc[0, 'number'] = 'train-1'
            data.to_csv(folder / 'validation.csv', index=False)
            with self.assertRaisesRegex(ValueError, 'overlap'):
                load_data(folder)
            data.loc[0, 'number'] = 'validation-1'
            data['sys_updated_at'] = '2020-01-01 00:00:00'
            data.to_csv(folder / 'validation.csv', index=False)
            with self.assertRaisesRegex(ValueError, 'times overlap'):
                load_data(folder)


if __name__ == '__main__':
    unittest.main()
