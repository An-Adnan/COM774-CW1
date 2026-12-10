"""Validation-only release check; no fitting or held-out test access."""
import argparse
import json
import math
from pathlib import Path


def check_candidate(candidate, policy):
    if candidate.get('split') != 'validation':
        raise ValueError('Only validation evidence is allowed.')
    if candidate.get('validation_sha256') != policy['validation_sha256']:
        raise ValueError('Validation split differs from the frozen baseline.')
    run_id = candidate.get('run_id')
    if not run_id or candidate.get('model_uri') != f'runs:/{run_id}/model':
        raise ValueError('Candidate must identify its saved model and training run.')
    failures = []
    for metric, minimum in policy['minimum_metrics'].items():
        value = candidate.get(metric)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f'Missing or invalid metric: {metric}')
        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError(f'Invalid metric range: {metric}')
        if value < minimum:
            failures.append(f'{metric}: {value:.4f} < {minimum:.4f}')
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--policy', type=Path,
                        default=Path(__file__).with_name('quality_policy.json'))
    args = parser.parse_args()
    try:
        failures = check_candidate(json.loads(args.candidate.read_text()),
                                   json.loads(args.policy.read_text()))
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, f'QUALITY GATE FAILED: {error}\n')
    if failures:
        parser.exit(1, 'QUALITY GATE FAILED: ' + '; '.join(failures) + '\n')
    print('QUALITY GATE PASSED: validation metrics meet the frozen release policy.')


if __name__ == '__main__':
    main()
