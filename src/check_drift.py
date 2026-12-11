"""Compare categorical predictors in two incident batches; never score a model."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FEATURES = ['category', 'subcategory', 'u_symptom', 'contact_type', 'location']
# Demonstration review thresholds, not validated production retraining triggers.
LIMITS = {'total_variation': 0.10, 'missing_change': 0.05, 'unseen_rate': 0.05}


def normalise(value):
    value = (value or '').strip()
    return 'Unknown' if value.casefold() in ('', '?', 'unknown') else value


def read_batch(path):
    records, identifiers, times = [], set(), []
    with path.open(encoding='utf-8-sig', newline='') as file:
        reader = csv.DictReader(file)
        required = set(FEATURES + ['number', 'sys_updated_at'])
        if not required.issubset(reader.fieldnames or []):
            raise ValueError(f'{path.name}: missing required predictors or incident metadata.')
        for row in reader:
            identifier = (row['number'] or '').strip()
            if not identifier or identifier in identifiers:
                raise ValueError(f'{path.name}: missing or duplicate incident ID.')
            identifiers.add(identifier)
            times.append(datetime.fromisoformat(row['sys_updated_at']))
            records.append({feature: normalise(row[feature]) for feature in FEATURES})
    if not records:
        raise ValueError(f'{path.name}: empty batch.')
    metadata = {'path': str(path.resolve()), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                'rows': len(records), 'first_updated': min(times).isoformat(),
                'last_updated': max(times).isoformat()}
    return records, identifiers, metadata


def compare_feature(reference, batch):
    if not reference or not batch:
        raise ValueError('Both samples must be nonempty.')
    first, later = Counter(map(normalise, reference)), Counter(map(normalise, batch))
    categories = first.keys() | later.keys()
    # Total variation = half the sum of absolute differences in category shares.
    distance = sum(abs(first[k] / len(reference) - later[k] / len(batch))
                   for k in categories) / 2
    missing_before = first['Unknown'] / len(reference)
    missing_after = later['Unknown'] / len(batch)
    unseen = {k: count for k, count in later.items() if k not in first and k != 'Unknown'}
    unseen_rate = sum(unseen.values()) / len(batch)
    reasons = []
    if distance >= LIMITS['total_variation']:
        reasons.append('category distribution changed')
    if abs(missing_after - missing_before) >= LIMITS['missing_change']:
        reasons.append('missing information changed')
    if unseen_rate >= LIMITS['unseen_rate']:
        reasons.append('many unseen categories')
    return {'total_variation': distance, 'reference_missing_rate': missing_before,
            'batch_missing_rate': missing_after, 'missing_change': missing_after - missing_before,
            'unseen_rows': sum(unseen.values()), 'unseen_rate': unseen_rate,
            'unseen_categories': unseen, 'review': bool(reasons), 'reasons': reasons,
            'reference_counts': dict(sorted(first.items())), 'batch_counts': dict(sorted(later.items()))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, default=ROOT / 'data/processed/train.csv')
    parser.add_argument('--batch', type=Path, default=ROOT / 'data/processed/validation.csv')
    parser.add_argument('--output', type=Path, default=ROOT / 'results/drift')
    args = parser.parse_args()
    reference, reference_ids, ref_meta = read_batch(args.reference)
    batch, batch_ids, batch_meta = read_batch(args.batch)
    if reference_ids & batch_ids:
        parser.error('Reference and batch incident IDs overlap.')
    if datetime.fromisoformat(ref_meta['last_updated']) >= datetime.fromisoformat(batch_meta['first_updated']):
        parser.error('The comparison batch must be chronologically later than the reference.')
    results = {feature: compare_feature([r[feature] for r in reference], [r[feature] for r in batch])
               for feature in FEATURES}
    now = datetime.now(timezone.utc)
    folder = args.output / now.strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True)
    report = {'created_utc': now.isoformat(), 'reference': ref_meta, 'batch': batch_meta,
              'population': 'All incidents in each CSV, including those without assignment labels.',
              'purpose': 'Batch predictor comparison. The default train/validation example is historical, not live production drift.',
              'thresholds': LIMITS, 'features': results,
              'review_features': [k for k, v in results.items() if v['review']],
              'action': 'Review flagged changes; do not automatically retrain or replace the model.',
              'limitations': 'Heuristic thresholds, different sample sizes and many rare categories. No labels, predictions, significance test or accuracy-drop claim.',
              'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (folder / 'report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    fields = ['feature', 'total_variation', 'reference_missing_rate', 'batch_missing_rate',
              'missing_change', 'unseen_rows', 'unseen_rate', 'review']
    with (folder / 'summary.csv').open('w', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for feature, metrics in results.items():
            writer.writerow({'feature': feature, **{k: metrics[k] for k in fields[1:]}})
            print(f"{feature}: TV={metrics['total_variation']:.3f}, "
                  f"unseen={metrics['unseen_rate']:.1%}, review={metrics['review']}")
    if hashlib.sha256(args.reference.read_bytes()).hexdigest() != ref_meta['sha256'] or hashlib.sha256(args.batch.read_bytes()).hexdigest() != batch_meta['sha256']:
        raise RuntimeError('An input file changed during the check.')
    print('Warnings request review; they do not establish reduced model accuracy.')
    print(f'Results saved to {folder}')


if __name__ == '__main__':
    main()
