"""Evaluate the frozen validation-selected model on test data, without fitting."""
import argparse
import json
from pathlib import Path

import mlflow
import mlflow.sklearn
import pandas as pd

from train import FEATURES, TARGET, assess_model, file_hash, load_data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--provenance', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    # Check the evaluation data is the same immutable split used during selection.
    provenance = json.loads(args.provenance.read_text())
    for name in ['train', 'validation', 'test']:
        if file_hash(args.data / f'{name}.csv') != provenance[name]['sha256']:
            raise ValueError(f'{name} differs from the training run provenance.')
    training, _, _ = load_data(args.data)
    model = mlflow.sklearn.load_model(str(args.model))
    if list(model.feature_names_in_) != FEATURES:
        raise ValueError('Saved model predictor schema differs from the whitelist.')
    manifest = {str(path.relative_to(args.model)): file_hash(path)
                for path in sorted(args.model.rglob('*')) if path.is_file()}

    test = pd.read_csv(args.data / 'test.csv', dtype=str)
    eligible = test[TARGET].notna() & test[TARGET].fillna('').str.strip().ne('')
    eligible &= test[TARGET].fillna('').ne('?')
    labelled = test.loc[eligible]
    if labelled.empty:
        raise ValueError('No known test labels.')
    metrics, report = assess_model(model, labelled[FEATURES], labelled[TARGET])
    metrics.update(test_rows=len(test), labelled_rows=len(labelled),
                   missing_labels_excluded=int((~eligible).sum()))

    # Use a training example for endpoint smoke testing, keeping test scoring separate.
    example = training[FEATURES].head(1).fillna('Unknown')
    request = {'input_data': {'columns': FEATURES, 'index': [0],
                              'data': example.values.tolist()}}
    expected = model.predict(example).ravel().tolist()
    outputs = {'test_metrics.json': metrics, 'test_per_group.json': report,
               'model_manifest.json': manifest, 'sample-request.json': request,
               'expected_prediction.json': expected}
    with mlflow.start_run(run_name='logistic-held-out-test'):
        mlflow.log_params({'selected_training_run': 'cw2-logistic-20261210-2',
                           'selection': 'validation_macro_f1', 'retrained': False,
                           'macro_f1_labels': 'groups observed in test'})
        mlflow.set_tags({'phase': 'final_test', 'task': 'initial_assignment_group'})
        mlflow.log_metrics({f'test_{key}': value for key, value in metrics.items()})
        mlflow.log_artifact(__file__, artifact_path='code')
        mlflow.log_dict(provenance, 'data_provenance.json')
        for name, contents in outputs.items():
            (args.output / name).write_text(json.dumps(contents, indent=2), encoding='utf-8')
            mlflow.log_dict(contents, name)
    assert manifest == {str(path.relative_to(args.model)): file_hash(path)
                        for path in sorted(args.model.rglob('*')) if path.is_file()}
    for name in ['train', 'validation', 'test']:
        assert file_hash(args.data / f'{name}.csv') == provenance[name]['sha256']
    print('HELD-OUT TEST (saved model; no fitting)')
    print(json.dumps(metrics, indent=2))
    print('Model and input files unchanged. Endpoint sample uses a training record.')


if __name__ == '__main__':
    main()
