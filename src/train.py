"""Compare incident routing models on validation data; never evaluate test labels."""
import argparse
import hashlib
from importlib.metadata import version
import os
import platform
import time
from pathlib import Path

import json
from quality_gate import check_candidate

import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from mlflow.models import infer_signature
from sklearn.dummy import DummyClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.ensemble import RandomForestClassifier

ROOT = Path(__file__).resolve().parents[1]
FEATURES = ['category', 'subcategory', 'u_symptom', 'contact_type', 'location']
TARGET = 'assignment_group'
MODEL_NAMES = ['dummy', 'logistic', 'forest', 'catboost']
SEED = 774


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_data(folder):
    """Validate all partition boundaries; use labels only from train/validation."""
    parts, provenance = {}, {}
    for name in ['train', 'validation', 'test']:
        path = Path(folder) / f'{name}.csv'
        # Test labels/predictors are not loaded or scored during development.
        columns = ['number', 'sys_updated_at'] if name == 'test' else None
        data = pd.read_csv(path, dtype=str, usecols=columns)
        if data['number'].isna().any() or data['number'].duplicated().any():
            raise ValueError(f'{name}: missing or duplicate incident IDs.')
        if data.empty:
            raise ValueError(f'{name}: empty partition.')
        data['sys_updated_at'] = pd.to_datetime(data['sys_updated_at'], errors='raise')
        if data['sys_updated_at'].isna().any():
            raise ValueError(f'{name}: missing timestamps.')
        parts[name] = data
        provenance[name] = {'sha256': file_hash(path), 'rows': len(data)}
    for first, second in [('train', 'validation'), ('validation', 'test'), ('train', 'test')]:
        if set(parts[first]['number']) & set(parts[second]['number']):
            raise ValueError('Incident IDs overlap between partitions.')
        if parts[first]['sys_updated_at'].max() >= parts[second]['sys_updated_at'].min():
            raise ValueError('Partition times overlap or are out of order.')
    for name in ['train', 'validation']:
        if not set(FEATURES + [TARGET]).issubset(parts[name].columns):
            raise ValueError(f'{name}: required predictors or target missing.')
        data = parts[name]
        known = data[TARGET].notna() & data[TARGET].fillna('').str.strip().ne('')
        known &= data[TARGET].fillna('').ne('?')
        provenance[name]['missing_labels_excluded'] = int((~known).sum())
        parts[name] = data.loc[known].copy()
        if parts[name].empty:
            raise ValueError(f'{name}: no known routing labels.')
    return parts['train'], parts['validation'], provenance


def build_model(name):
    """All preprocessing is inside the fitted artifact, using five fields only."""
    steps = [('missing', SimpleImputer(strategy='constant', fill_value='Unknown',
                                       keep_empty_features=True))]
    if name == 'catboost':
        classifier = CatBoostClassifier(
            iterations=100, depth=4, learning_rate=0.1, loss_function='MultiClass',
            auto_class_weights='Balanced', cat_features=list(range(len(FEATURES))),
            random_seed=SEED, thread_count=4, verbose=False, allow_writing_files=False)
    else:
        steps.append(('encoding', OneHotEncoder(handle_unknown='ignore')))
        if name == 'dummy':
            classifier = DummyClassifier(strategy='most_frequent')
        elif name == 'logistic':
            classifier = LogisticRegression(C=1.0, class_weight='balanced',
                                             max_iter=2000, random_state=SEED)
        elif name == 'forest':
            classifier = RandomForestClassifier(
                n_estimators=200, min_samples_leaf=2, class_weight='balanced_subsample',
                random_state=SEED, n_jobs=4)
        else:
            raise ValueError(f'Unknown model: {name}')
    return Pipeline(steps + [('model', classifier)])


def top_three_accuracy(labels, probabilities, classes):
    """Unseen targets miss; zero-probability dummy ties are not recommendations."""
    classes = np.asarray(classes)
    order = np.argsort(-probabilities, axis=1, kind='stable')[:, :3]
    matches = classes[order] == np.asarray(labels)[:, None]
    positive = np.take_along_axis(probabilities, order, axis=1) > 0
    return float(np.mean(np.any(matches & positive, axis=1)))


def assess_model(model, inputs, labels):
    predictions = np.asarray(model.predict(inputs)).ravel()
    probabilities = model.predict_proba(inputs)
    # Macro-F1 averages the groups actually present in validation, including unseen ones.
    metrics = {
        'accuracy': float(accuracy_score(labels, predictions)),
        'macro_f1': float(f1_score(labels, predictions, labels=sorted(labels.unique()),
                                    average='macro', zero_division=0)),
        'top3_accuracy': top_three_accuracy(labels, probabilities, model.classes_),
        'unseen_target_records': int((~labels.isin(model.classes_)).sum()),
    }
    report = classification_report(labels, predictions, labels=sorted(labels.unique()),
                                   output_dict=True, zero_division=0)
    return metrics, report


def train_model(name, train, validation, provenance):
    model = build_model(name)
    with mlflow.start_run(run_name=name) as run:
        mlflow.set_tags({'task': 'initial_assignment_group', 'evaluation': 'validation_only',
                         'ai_assistance': 'code and debugging; reviewed and tested'})
        mlflow.log_params({'model': name, 'seed': SEED, 'features': ','.join(FEATURES),
                           'target': TARGET, 'train_rows': len(train),
                           'validation_rows': len(validation), 'python': platform.python_version(),
                           'macro_f1_labels': 'groups observed in validation'})
        mlflow.log_params({f'classifier_{k}': str(v)
                           for k, v in model.named_steps['model'].get_params().items()})
        mlflow.log_dict(provenance, 'data_provenance.json')
        # Keep a source snapshot even when the working folder has no Git commit.
        mlflow.log_artifact(str(Path(__file__).resolve()), artifact_path='code')
        started = time.perf_counter()
        model.fit(train[FEATURES], train[TARGET])
        fit_seconds = time.perf_counter() - started
        metrics, report = assess_model(model, validation[FEATURES], validation[TARGET])
        mlflow.log_metrics({f'validation_{k}': v for k, v in metrics.items()})
        mlflow.log_metric('fit_seconds', fit_seconds)
        mlflow.log_dict(report, 'validation_per_group.json')
        example = train[FEATURES].head(3).fillna('Unknown')
        signature = infer_signature(example, np.asarray(model.predict(example)).ravel())
        info = mlflow.sklearn.log_model(
            model, artifact_path='model', signature=signature, input_example=example,
            serialization_format='cloudpickle',
            pip_requirements=[f'{package}=={version(package)}' for package in
                              ['mlflow', 'pandas', 'numpy', 'catboost', 'scikit-learn',
                               'scipy', 'cloudpickle', 'joblib', 'threadpoolctl']])
        # Check the actual saved artifact, including preprocessing, can be reused.
        restored = mlflow.sklearn.load_model(info.model_uri)
        np.testing.assert_array_equal(np.asarray(model.predict(example)).ravel(),
                                      np.asarray(restored.predict(example)).ravel())
        mlflow.log_metric('reload_prediction_match', 1)
        mlflow.set_tag('artifact_reload_check', 'passed')
        return {'model': name, **metrics, 'fit_seconds': fit_seconds,
                'run_id': run.info.run_id, 'model_uri': info.model_uri}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=ROOT / 'data/processed')
    parser.add_argument('--models', nargs='+', choices=MODEL_NAMES, default=MODEL_NAMES)
    parser.add_argument('--output', type=Path, default=ROOT / 'results')
    parser.add_argument('--tracking-uri', default=os.environ.get('MLFLOW_TRACKING_URI'))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    tracking = args.tracking_uri or 'sqlite:///' + (args.output / 'mlflow.db').resolve().as_posix()
    mlflow.set_tracking_uri(tracking)
    # Azure supplies the job experiment and active run ID.
    if not os.environ.get('AZUREML_RUN_ID'):
        mlflow.set_experiment('incident-routing-cw2')
    train, validation, provenance = load_data(args.data)
    original_hashes = {p: file_hash(p) for p in args.data.glob('*.csv')}
    print(f'Training: {len(train):,}; validation: {len(validation):,}; test labels not loaded.', flush=True)
    results = []
    for name in args.models:
        print(f'Training {name}...', flush=True)
        result = train_model(name, train, validation, provenance)
        results.append(result)
        print(f"  Accuracy {result['accuracy']:.3f} | Macro-F1 {result['macro_f1']:.3f}"
              f" | Top-3 {result['top3_accuracy']:.3f}", flush=True)
    comparison = pd.DataFrame(results).sort_values(['macro_f1', 'accuracy'], ascending=False)
    comparison.to_csv(args.output / 'comparison.csv', index=False)
    assert all(file_hash(p) == digest for p, digest in original_hashes.items())
    print('\nVALIDATION COMPARISON')
    print(comparison[['model', 'accuracy', 'macro_f1', 'top3_accuracy']].to_string(index=False,
                                                                                float_format='%.3f'))
    print('Best in this batch by validation macro-F1:', comparison.iloc[0]['model'])
    candidate = comparison.iloc[0].to_dict()
    candidate.update(split='validation', validation_sha256=provenance['validation']['sha256'])
    (args.output / 'release_candidate.json').write_text(json.dumps(candidate, indent=2))
    policy = json.loads(Path(__file__).with_name('quality_policy.json').read_text())
    failures = check_candidate(candidate, policy)
    if failures:
        raise SystemExit('QUALITY GATE FAILED: ' + '; '.join(failures))
    print('QUALITY GATE PASSED. Candidate saved; no deployment or test evaluation.')


if __name__ == '__main__':
    main()
