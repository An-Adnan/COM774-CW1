"""Run Locust with Azure credentials held only in process memory."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
AZ = shutil.which('az.cmd') or shutil.which('az')
SCOPE = ['--resource-group', 'practical6', '--workspace-name', 'COM774-CW2',
         '--subscription', 'a76f6fab-3212-4f88-9e9b-e490af336b2e']
ENDPOINT = 'com774-routing-b01071332'


def azure(*args):
    if not AZ:
        raise SystemExit('Azure CLI is required; sign in with az login.')
    result = subprocess.run([AZ, 'ml', *args, *SCOPE, '--only-show-errors', '-o', 'json'],
                            capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def write_summary(folder):
    # The final HTML includes shutdown completions; periodic CSVs may lag slightly.
    summary = []
    for report in sorted(folder.glob('users-*.html')):
        text = report.read_text(encoding='utf-8')
        data, _ = json.JSONDecoder().raw_decode(text.rsplit('window.templateArgs =', 1)[1].lstrip())
        row = next(item for item in data['requests_statistics'] if item['name'] == 'Aggregated')
        count, failures = row['num_requests'], row['num_failures']
        summary.append({'users': int(report.stem.split('-')[1]), 'requests': count,
                        'failures': failures,
                        'failure_percent': round(100 * failures / count, 3) if count else None,
                        'median_ms': row['median_response_time'],
                        'p95_ms': row['response_time_percentile_0.95'],
                        'requests_per_second': round(row['total_rps'], 2)})
    if summary:
        with (folder / 'summary.csv').open('w', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=summary[0].keys())
            writer.writeheader()
            writer.writerows(sorted(summary, key=lambda item: item['users']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ui', action='store_true', help='Open the local Locust web interface.')
    parser.add_argument('--users', nargs='+', type=int, choices=[1, 5, 10], default=[1, 5, 10])
    parser.add_argument('--seconds', type=int, default=60)
    args = parser.parse_args()
    if not 10 <= args.seconds <= 300:
        parser.error('--seconds must be between 10 and 300.')
    endpoint = azure('online-endpoint', 'show', '--name', ENDPOINT)
    deployment = azure('online-deployment', 'show', '--name', 'logistic-v1',
                       '--endpoint-name', ENDPOINT)
    if deployment['provisioning_state'] != 'Succeeded':
        raise SystemExit('Deployment is not ready; no load test started.')
    url = endpoint['scoring_uri']
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or not parsed.hostname.endswith('.inference.ml.azure.com'):
        raise SystemExit('Expected the Azure ML HTTPS scoring endpoint.')
    env = os.environ.copy()
    env['AZURE_ENDPOINT_URL'] = url
    env['AZURE_ENDPOINT_KEY'] = azure('online-endpoint', 'get-credentials',
                                      '--name', ENDPOINT)['primaryKey']
    command = [sys.executable, '-m', 'locust', '-f', str(ROOT / 'locustfile.py')]
    if args.ui:
        print('Locust UI: http://127.0.0.1:8089 (Ctrl+C to stop)', flush=True)
        raise SystemExit(subprocess.call(command + ['--web-host', '127.0.0.1'], cwd=ROOT, env=env))
    folder = ROOT / 'results/loadtest' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    folder.mkdir(parents=True)
    metadata = {'started_utc': datetime.now(timezone.utc).isoformat(),
                'endpoint': ENDPOINT, 'deployment': deployment['name'],
                'model': deployment['model'], 'instance_type': deployment['instance_type'],
                'instance_count': deployment['instance_count'],
                'request_settings': deployment['request_settings'],
                'worker_count': deployment.get('environment_variables', {}).get('WORKER_COUNT', 'default'),
                'seconds_per_stage_including_ramp': args.seconds, 'users': args.users,
                'spawn_rate': 1, 'wait_seconds': [0.5, 1.5],
                'locust_version': version('locust'),
                'sha256': {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest()
                           for p in ['locustfile.py', 'src/run_load_test.py', 'azure/sample-request.json']}}
    (folder / 'run.json').write_text(json.dumps(metadata, indent=2))
    print('Warming up with one user for 10 seconds...', flush=True)
    result = subprocess.call(command + ['--headless', '-u', '1', '-r', '1', '-t', '10s',
                                       '--stop-timeout', '15', '--only-summary',
                                       '--logfile', str(folder / 'warmup.log')], cwd=ROOT, env=env)
    if result:
        raise SystemExit('Warm-up failed; higher loads were not started.')
    for users in args.users:
        prefix = folder / f'users-{users}'
        print(f'Testing {users} users for {args.seconds} seconds...', flush=True)
        result = subprocess.call(command + ['--headless', '-u', str(users), '-r', '1',
                                 '-t', str(args.seconds), '--stop-timeout', '15', '--only-summary',
                                 '--csv', str(prefix), '--csv-full-history',
                                 '--html', str(prefix) + '.html', '--logfile', str(prefix) + '.log'], cwd=ROOT, env=env)
        if result:
            write_summary(folder)
            raise SystemExit(f'Load stage failed. Reports kept at {folder}; higher loads stopped.')
    write_summary(folder)
    print(f'Reports saved to {folder}', flush=True)


if __name__ == '__main__':
    main()
