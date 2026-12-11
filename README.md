

## Validation release gate

src/quality_gate.py checks the candidate against src/quality_policy.json.
Macro-F1 must reach the current logistic baseline (0.5679478474). Accuracy and
top-3 accuracy may fall at most 0.02 below that baseline (floors 0.6556756757
and 0.8141523342). These retrospective coursework policy choices are not business
requirements or an independent performance guarantee. Review policy changes in PRs.
The validation CSV SHA-256 must match, metrics must be finite numbers in [0,1],
and evidence must identify the training run and its saved model URI.

Training writes release_candidate.json for the best validation macro-F1 candidate
and exits unsuccessfully if the gate fails. Results and MLflow runs remain for
diagnosis. Azure train.yaml already uploads src/, so future training jobs include
the gate and policy. No new training was required to implement this change.

CI checks metrics/release_candidate.json, a small snapshot of the existing Azure
logistic run's validation scores. It contains no tickets or test metrics. It
demonstrates the current candidate passing; CI does not query Azure or recompute
scores. For a new release, copy the new training output release_candidate.json
into metrics/ in the same reviewed change as the candidate's deployment reference.
The JSON is reviewable evidence, not cryptographic proof of Azure lineage.

Run locally: python src/quality_gate.py --candidate metrics/release_candidate.json

The gate is integrated into unit-test CI and future Azure training jobs, but
deployment is still manual: this workflow does not yet enforce Azure registration
or deployment permissions. Do not claim a complete automated CD pipeline.
The held-out test scores are never gate inputs. Future changes made using this
validation baseline still require fresh independent evaluation for strong claims.


## GitHub submits Azure training (Lab 6)

.github/workflows/azure-training.yml calls the existing tests workflow first.
Only after tests and the existing candidate gate pass does it sign into Azure,
submit azure/train.yaml, and wait for the job's terminal state. A failed training
job or its new validation gate fails GitHub too. Jobs are tagged with the source
commit SHA. Saved metrics/models remain in Azure, not GitHub artifacts. This does
not register a replacement model, redeploy, or evaluate held-out test labels.

Triggers: pushes to staging, or Run workflow on main/staging. Other branches can
run ordinary tests but cannot use this Azure identity. Training runs are serialized.
Timeout/cancellation attempts to cancel the Azure job; confirm Azure job status
after cancellation. Training is billable when requested.

Azure resources configured 10 December 2026:
- Identity cw2-github-training trusts repo:An-Adnan/COM774-CW1 main and staging.
- AzureML Data Scientist role scoped to COM774-CW2 workspace.
- cw2-ci-cpu: Standard_F4s_v2, min 0/max 1, idle scale-down 120 seconds.
This separate family avoids the DSv2 quota used by the live endpoint.
Training YAML is overridden only for compute, so direct local submissions retain
the existing cw2-cpu default.

Authentication uses GitHub OIDC with a managed identity, an alternative to Lab 6's
client-secret service principal. No client password is created or committed.
See https://learn.microsoft.com/en-us/azure/developer/github/connect-from-azure-openid-connect

One-time GitHub setup: Settings > Secrets and variables > Actions > Secrets >
New repository secret. Add these exact names and values:

| Secret name | Value |
|---|---|
| AZURE_CLIENT_ID | 34be16da-5688-4432-9726-0e311a365251 |
| AZURE_TENANT_ID | 6f0b9487-4fa8-42a8-aeb4-bf2e2c22d4e8 |
| AZURE_SUBSCRIPTION_ID | a76f6fab-3212-4f88-9e9b-e490af336b2e |

These are identity identifiers, not passwords. They are stored as GitHub secrets
to follow the Azure Login setup convention. No AZURE_CREDENTIALS JSON is needed.
Push the workflows and source to main, then Actions > Azure training > Run workflow
(select main) for the first run. Or push the ready code to staging. Inspect the
Azure job name in the workflow summary and its logs/outputs in Azure ML Studio.
Local tests and YAML checks passed; GitHub OIDC login and job submission cannot
be claimed successful until this first remote workflow run completes.

Implementation deliberately leaves training outputs in Azure. Automatic approval
review rejected a proposed GitHub artifact-upload step because outputs might include
model artifacts; that step was removed before execution.

GitHub login correction (10 December 2026): the first remote run passed tests but
failed Azure login with AADSTS700213. The token used immutable subject IDs, while
Azure trusted the older name-only subject. Updated both existing trust records to:
repo:An-Adnan@335632505/COM774-CW1@1447864722:ref:refs/heads/main
repo:An-Adnan@335632505/COM774-CW1@1447864722:ref:refs/heads/staging
Azure confirmed both subjects. No workflow/secret change is required for this fix;
rerun failed jobs in GitHub to verify remote sign-in. Login is not yet verified.


## Locust load test (Lab 11)

locustfile.py sends the anonymised sample ticket to the deployed frozen model.
Each user pauses 0.5-1.5 seconds between requests. HTTP errors, malformed JSON or
a result other than Group 56 count as failures. This checks the API and prediction
consistency for one example, not classification accuracy or varied ticket traffic.

Use an isolated Python 3.12 environment so model dependencies stay unchanged:

```powershell
py -3.12 -m venv .venv-loadtest
.\.venv-loadtest\Scripts\python.exe -m pip install -r requirements-loadtest.txt
.\.venv-loadtest\Scripts\python.exe src/run_load_test.py
```

The runner uses the existing Azure CLI login, obtains the endpoint key in memory
and passes it only to the child process environment. No key is written to disk,
printed or supplied as a command-line argument. Do not enable HTTP debug logging.
Reports stay in ignored results/loadtest/. No Azure resources are resized.

It runs a 10-second one-user warm-up, then 60-second stages at 1, 5 and 10 users,
spawning one user per second. Each stage includes its ramp-up. Any failed stage
stops the higher loads. CSVs, HTML charts and run.json record results/configuration.
Report median/p95 latency, request count, requests/second and failure rate.
One short pass per load is descriptive evidence, not a capacity or SLA guarantee.
Results include local network/TLS, the Azure gateway and inference; they are not
pure model timings. The users pause, so this is not a maximum-throughput test.

For the lab-style browser interface:

```powershell
.\.venv-loadtest\Scripts\python.exe src/run_load_test.py --ui
```

Open http://127.0.0.1:8089. Start with 1, then 5, then 10 users; spawn rate 1.
Stop each run after about 60 seconds. Keep the UI local and stop with Ctrl+C.
Do not compare stages to the lab's local-server request rates: this is a remote
Azure endpoint. Distributed generators, longer stability tests and mixed workloads
are future extensions; watch generator CPU before attributing saturation to Azure.

Verified load test — 10 December 2026, 23:47-23:50 UTC/London:

| Users | Requests | Failures | Median (ms) | p95 (ms) | Requests/s |
|---:|---:|---:|---:|---:|---:|
| 1 | 59 | 0 | 53 | 86 | 1.00 |
| 5 | 276 | 0 | 51 | 69 | 4.64 |
| 10 | 528 | 0 | 51 | 65 | 8.89 |

Evidence: results/loadtest/20261210T234734Z/ (summary.csv, per-stage CSVs,
HTML reports and metadata). An additional ten warm-up requests passed and are
excluded from this table. All successful responses matched Group 56.
The lower p95 at higher user counts is descriptive sample variation, not evidence
that load improves performance. No maximum throughput or autoscaling was tested.
The measured configuration was one DS2_v2 instance, server concurrency limit 1,
5-second Azure request timeout. Client timeout 15 seconds, one repeated ticket,
0.5-1.5s pauses, one 60s run per user count including ramp-up; p95 is approximate.
The summary writer was added after the live run; the initial summary was derived
directly from its saved Locust CSVs. Both use the same fields. The live result
metadata hashes identify the original workload/request files used during this run.

### Five-minute stability test — 10–11 December 2026

Command: .\.venv-loadtest\Scripts\python.exe src/run_load_test.py --users 10 --seconds 300
After a separate 10-request warm-up, the measured run sent 2,761 requests:
2,750 succeeded and 11 returned HTTP 429 (0.398% failure rate). Median latency
was 53 ms, approximate p95 71 ms, aggregate throughput 9.21 requests/second.
The single-instance configuration and 0.5–1.5s user pauses were unchanged.
All successful predictions matched the known sample; throttling is not a model
accuracy failure. Aggregate latency statistics include all measured requests.

Evidence: results/loadtest/20261210T235614Z/users-10.html, failures/history CSVs,
run.json and summary.csv. The final HTML and console agree on 2,761 requests;
the periodic stats CSV stopped at 2,756 because five requests finished afterwards.
The runner now derives summary.csv from final HTML (Locust 2.47.0) and writes it
for failed stages too. Offline verification on both saved runs preserved their
final report totals. No extra traffic was needed to fix the summary writer.

The short run had no failures, but the longer run revealed intermittent HTTP429.
Locust correctly exited nonzero. This is not a zero-failure stability pass or a
maximum-capacity finding. Investigate throttling using Azure request metrics and
concurrency settings before increasing load; no server setting was changed during
this test, and no 20/50-user tests were started. No autoscaling was configured.

Throttling investigation (11 December 2026): Azure metrics independently show
HTTP429 with modelStatusCode=0. In the queried 23:56–00:02 UTC interval, CPU samples
peaked at 8% and memory samples were 4%. These coarse samples do not show sustained
resource saturation or rule out short bursts. The deployment has one instance,
max_concurrent_requests_per_instance=1 and no explicit WORKER_COUNT override.
Azure documents a pending/in-flight admission limit related to twice concurrency
multiplied by instance count; this conservative setting is the leading explanation.
It is an inference, not a confirmed per-request rejection reason. Endpoint traffic
logs were not enabled, so ResponseCodeReason cannot be recovered for these requests.
Azure metric samples differ from complete client event counts: retain Locust's
final 11/2761 as the measured failure rate. Evidence is saved beside the run as
azure-throttling-diagnostics.json. No new traffic or Azure changes during diagnosis.

Suggested next experiment: enable traffic diagnostics for the next run, then compare
WORKER_COUNT=2 and max_concurrent_requests_per_instance=2 on the same instance with
the same five-minute workload. These settings remain proposals; no fix is verified.
Do not increase the router limit alone without matching inference worker capacity.
Reference: https://learn.microsoft.com/en-us/azure/machine-learning/how-to-troubleshoot-online-endpoints
Reference: https://learn.microsoft.com/en-us/azure/machine-learning/reference-yaml-deployment-managed-online


### Saved tuning comparison — 11 December 2026

Updated azure/deployment.yaml: WORKER_COUNT=2 and request concurrency=2, preserving
one DS2_v2 instance and the same registered model. Deployment succeeded; both
workers were healthy and the sample returned Group 56. Enabled only request-metadata
traffic logs (AmlOnlineEndpointTrafficLog), using azure/traffic-logging.json and
diagnostic setting cw2-request-traffic in the existing Log Analytics workspace.
Model-input/output collection is still not configured.

Repeated the same 300s/10-user test. Baseline vs tuned: 2761 vs 2788 requests,
11 vs 0 failures, median53 vs53ms, p9571 vs62ms, throughput9.21 vs9.31 requests/s.
Results are retained locally under results/loadtest/20261211T001952Z/.
Before/after settings, CSV/JSON comparison and interpretation are retained under
results/loadtest/tuning-20261211T001456Z/. The original baseline is preserved.

The runner now saves warmup and stage logs plus worker count and runner hash,
in addition to the existing HTML/CSV reports and metadata. Credentials remain
in memory only. Generated results stay ignored by Git and are not uploaded.
Traffic-log queries returned no ingested rows when checked; their responses and
query are saved without treating empty telemetry as proof of no errors. Azure CPU
and memory metric responses are saved too. Use final Locust statistics for counts.

The new result supports concurrency tuning as a practical improvement for this
workload. One before/after comparison is not proof of universal reliability, and
workers/concurrency were changed together; no maximum-load claim is justified.
The tuned configuration remains live. No further load test is currently running.

## Azure service monitoring — verified 11 December 2026

Dashboard: COM774 - Incident routing monitoring, resource com774-routing-monitoring.
Open: https://portal.azure.com/#dashboard/arm/subscriptions/a76f6fab-3212-4f88-9e9b-e490af336b2e/resourceGroups/practical6/providers/Microsoft.Portal/dashboards/com774-routing-monitoring

Four live charts show request volume, reported P50/P95 latency, deployment CPU/memory
and HTTP429 throttling. Only the throttling tile filters statusCode=429; the other
charts are not restricted to failed traffic. Visually verified in signed-in Edge.
Default range is the last hour; select a historical interval for the saved load tests.
Five-minute auto-refresh was selected for this portal user; it is a per-user preference.

Two enabled, auto-resolving warning rules evaluate every minute over five minutes:
- cw2-routing-throttling: average RequestsPerMinute where statusCode429 > 0.
- cw2-routing-latency: average reported RequestLatency_P95 > 500 ms.
These are coursework early-warning thresholds, not business SLAs. Rules appear in
Azure Monitor Alerts. No notification action group/email/SMS is configured and no
firing/delivery test has been performed. Enabling rules is not proof alerts fired.

Recreate the resource configuration with the signed-in Azure CLI:

```powershell
az deployment group create --name cw2-monitoring --resource-group practical6 --template-file azure/monitoring.json --subscription a76f6fab-3212-4f88-9e9b-e490af336b2e
```

The source template uses the current portal-generated MonitorChartPart format.
The older documented MetricsChartPart format caused rendering errors; these were
resolved and verified visually before recording completion. Saved exports/evidence:
results/monitoring/dashboard-resource.json, alert-rules.json, verification.json,
traffic-snapshot.json, latency-snapshot.json and resources-snapshot.json. Earlier
seed exports remain for traceability. Results are generated locally and Git-ignored.

Azure latency metrics describe service telemetry; Locust includes client/network
costs. An average of reported p95 samples is not an exact p95 over every request in
a longer window. Missing samples/no traffic do not establish zero latency/failures.
This monitors service health/performance, not live classification accuracy or data
drift. Those need separate data, labels and monitoring decisions. No model, endpoint
capacity or training settings changed while completing the dashboard.


## Predictor drift review and retraining

Run: python src/check_drift.py

The standard-library script compares train.csv with validation.csv by default.
For another prepared batch use --batch path/to/batch.csv. Both CSVs must contain
the five predictors plus number and sys_updated_at. It checks unique/disjoint
incident IDs and chronological separation. No target labels are used. It compares
all rows, including missing assignment labels (the model itself trained only on
known labels), so this is a predictor-population check rather than model scoring.
It never opens test.csv, fits preprocessing, changes data or submits training.

For each predictor it measures total variation distance (half the sum of absolute
category-share differences, from 0 for identical distributions to 1 for disjoint
distributions), missing-information rates and unseen categories. Blank/?/Unknown
are one missing bucket; new missing information is not counted as a novel category.
Formatting is normalised for this comparison only; input files remain untouched.

Heuristic review flags: TV >= 0.10, absolute missing-rate change >= 0.05 (five
percentage points), or unseen-category row rate >= 0.05. These are chosen coursework
thresholds, not significance tests or validated production triggers. Rare categories
and different sample sizes can produce differences without an operational problem.
A warning returns exit0 and requests review; invalid input fails.

Each check saves timestamped report.json and five-row summary.csv under ignored
results/drift/, recording input hashes, row counts, date ranges, category counts,
thresholds and reasons. The final demonstration also retains the script snapshot.
The current GitHub unittest workflow discovers the added tests automatically.

Verified historical demonstration: 11,475 training incidents (29 February–4 May2016)
versus 2,459 validation incidents (4–17 May2016). This is not production monitoring.

| Predictor | TV distance | Unseen rows | Review |
|---|---:|---:|---|
| category | 0.146 | 1 | Yes |
| subcategory | 0.170 | 10 | Yes |
| u_symptom | 0.170 | 28 | Yes |
| contact_type | 0.003 | 0 | No |
| location | 0.154 | 4 | Yes |

All four flags were caused by distribution distance. No feature crossed the
missing-change or unseen-rate thresholds. Symptom missingness was23.63% versus22.20%.
The contact-type distribution remained below the rules. These observations do not
prove concept drift, poor routing accuracy, or a need to replace the deployed model.
Final evidence: results/drift/20261211T010338656858Z/. Input hashes were checked
after execution and remained unchanged.

Retraining response (human reviewed):
1. Inspect flagged fields for data-quality problems, cohort differences and expected
   changes in reporting. Review sufficient batch size before drawing conclusions.
2. When trustworthy routing labels arrive, evaluate performance and per-group support.
   Predictor drift alone does not establish an accuracy decline.
3. If retraining is justified, prepare/version new data with chronological partitions
   and train-only preprocessing. Reserve fresh future hold-out data. Do not retune
   against the previously scored test set.
4. Compare candidate and incumbent on the same labelled validation window. Our current
   quality policy pins the original validation hash. For a new window, explicitly
   review a new incumbent baseline and policy; do not compare scores across different
   cohorts or silently bypass the hash safeguard.
5. Update the Azure data-asset version/input and run the existing Azure training
   GitHub workflow manually on main (or via staging), after code tests. It logs the
   experiment in MLflow and applies the reviewed validation gate. The existing YAML
   still points to incidents-prepared:1; this example does not invent a new batch.
6. Approve and register the exact passing artifact, deploy and run endpoint checks.
   Keep the previous registered model/configuration for rollback. No automatic
   deployment or retraining is triggered by the drift report.

Implemented: batch drift script, saved historical results/tests and the existing
manual training workflow. Future live batch ingestion, delayed-label performance
monitoring, approved new data/policy versions and automatic scheduling are not
implemented. No new training or deployment occurred during this demonstration.

## Governance

| Area | Project control and evidence |
|---|---|
| Ownership | Adnan Anjar reviews and approves the coursework implementation and release decisions. |
| Data lineage | Azure data asset incidents-prepared:1; separate raw/noisy/processed files, hashes and documented transformations. Synthetic noise is identified as student-generated. |
| Model lineage | incident-routing-logistic:1, from training run cw2-logistic-20261210-2; frozen-model evaluation run cw2-logistic-test-20261210-1. Registry tags and azure/model.yaml record the model hash. MLflow retains settings, metrics and artifacts. |
| Access | GitHub uses OIDC identity cw2-github-training, restricted to this repository's main/staging subjects. Its verified AzureML Data Scientist role is scoped to COM774-CW2, not the whole subscription. This is not a custom training-only role. |
| Credentials | The endpoint uses key authentication. Keys must remain outside code, Git, reports and screenshots. The load-test runner obtains its key in memory. Review tracked/staged files before commits; ignore rules alone are not a credential audit. |
| Release control | Tests precede Azure training; the validation gate checks metrics and the validation hash. Deployment remains human controlled. Required branch protections, separate approvers and permission-enforced deployment approval are not implemented or verified. |

Code traceability: HEAD observed during this check was
00408c23ac23c671205e96d067f869d914d1ea38, with uncommitted monitoring, drift and
load-test changes. It does not identify the complete current working tree or prove
the original model's training commit. Review and commit the final source; retain
source snapshots/hashes where commit linkage is unavailable.

Release and rollback: approve an exact model/environment version, review its
candidate evidence against the deployment reference, and run endpoint checks after
deployment. Keep the incumbent artifact and configuration for rollback. Model v1 is
the current incumbent; no older registered model or rollback rehearsal is claimed.
Saved before/after worker settings support configuration rollback. Passing CI alone
does not enforce approval or automatically replace the endpoint.

Evaluation limits: historical assignments may be wrong, and rare/unseen groups have
limited support. These results do not establish optimal routing or fairness. A real
service would require representative validation and a human fallback. Do not tune
against the previously assessed test set. New data needs chronological splits,
train-only preprocessing, incumbent/candidate comparison on the same validation
window, a reviewed baseline policy and fresh future hold-out data.

Monitoring limits: the dashboard and portal-only alerts monitor service health, not
live model accuracy. No alert email/SMS or firing/delivery test is configured. The
historical training/validation drift check uses heuristic review thresholds; a warning
does not prove accuracy loss or automatically trigger retraining/deployment.

AI assistance: AI assisted with explanations, Python code, tests, Azure/GitHub
configuration, debugging and documentation. Disclose this accurately. Distinguish
executed checks and saved measurements from future plans. The student remains
responsible for understanding/reviewing the work and following module requirements.

## CW2 readiness audit - 11 December 2026

Checked against the original CW2 brief. Saved details: `results/audit/cw2-readiness.json`; the second Azure run's downloaded metrics are under `results/audit/ci-iteration/` (generated evidence stays outside Git).

The original logistic training run and GitHub-triggered run `cw2-ci-48671916190-2` both completed. Both validation results are accuracy 0.675676, macro-F1 0.567948 and top-3 accuracy 0.834152. This demonstrates a repeatable automated training iteration, not an improvement in model quality. The local MLflow database contains 10 runs; displaying its UI remains a demonstration step.

Core implementation evidence is saved: model comparison, frozen held-out evaluation, registered Azure deployment, tests and quality gate, load-test comparison, service monitoring, retrospective predictor drift and governance documentation. Recent source/configuration changes still need review and commit before claiming GitHub contains the final implementation.

Submission work remains: approximately 12 content slides plus title, an embedded five-minute demonstration, references and accurate AI acknowledgement. Appraise Azure hosting versus separately managed containers, explain costs/scalability and limitations, verify video playback, and confirm the Blackboard deadline time and submission location. The brief gives 11 December 2026.

Do not claim automatic deployment, retraining on new data, tested alert delivery, rehearsed rollback, live production drift detection or maximum endpoint capacity. These are limitations or future work. No additional model training or held-out scoring was performed for this audit.
