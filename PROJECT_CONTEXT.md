# COM774 current project context

## Scope and source priority
CW1 dataset choice is settled: UCI Incident Management Process Enriched Event Log.
CW2 predicts historical initial assignment_group using category, subcategory,
u_symptom, contact_type and location. Priority was an early alternative, not the
current modeling target. Do not substitute earlier candidate-selection guidance.
Read the original CW2 brief in Downloads before changing coursework scope.

## Preserve CW1
Raw -> noisy -> processed stages remain unchanged. Noise seed 774 changes
formatting and duplicates, preserving labels and date values. The processed master
contains 16,393 incidents and 13 columns after initial-event eligibility rules.
Shared chronological partitions have 11,475/2,459/2,459 rows. Known routing labels
leave 10,889/2,442/2,459 usable records. Initial development reserved the test set. The user has now authorized one final
held-out assessment of the validation-selected frozen model; it is complete. The model target records historical decisions, not optimal
routing. No new features are added.

## CW2 local training implemented — 10 December 2026
src/train.py validates IDs and temporal separation, then loads only known routing
labels for training and validation. Test reads are restricted to IDs/timestamps
and its file hash inside training code. Four candidates: majority dummy, balanced
logistic regression, balanced-subsample random forest, and balanced CatBoost.
Initial settings are fixed, with random seed 774. No validation early stopping or
hyperparameter search. No classification scores were established before these runs.

All candidates save the complete preprocessing/model pipeline to MLflow. Native
categorical CatBoost uses a constant imputer; other candidates also fit one-hot
encoding on training only. Macro-F1 averages validation-observed groups, including
unseen targets; zero-support groups absent from validation are not in that average.
Per-group reports show support. Zero-probability ties do not count for dummy top-3.
Two validation records belong to groups absent in training and remain misses.

MLflow uses results/mlflow.db and its configured artifact folder. comparison.csv
summarises the most recent batch. Existing runs remain. No model registration,
deployment, CI/CD, regression gate, monitoring or retraining implemented yet.
README documents commands. requirements-cw2.txt records core installed versions;
CW1 requirements remain unchanged. pip installed python-dateutil 2.9.0.post0 as a
transitive dependency; the old CW1 requirements pin a different version.

Five unittest checks cover overlap, missing-target exclusion, training-only
categories, unseen inputs, unseen targets and dummy top-3 behaviour. Each successful
training run also checks predictions after actual MLflow artifact reload.
An initial logistic run failed artifact saving under MLflow's skops default due to
numpy.dtype trust checking. The corrected runs explicitly use cloudpickle for our
own trained artifacts; never load untrusted model files. Failed run remains visible.

AI assisted with code/documentation and debugging. Do not fabricate results or
claim cloud execution for these local CW2 runs. No Git commit/push performed.
Generated tracking/model files are ignored. Do not commit raw/derived datasets,
credentials, environments or large artifacts. Keep code and outputs simple.


## Verified first comparison
All four smaller-trial runs completed and their saved sklearn and generic pyfunc
artifacts passed prediction checks. Per-group report macro-F1 matches the primary
metric. Missing and unseen inputs also passed a CatBoost artifact smoke check.
Five unittest tests pass. Master/train/validation/test hashes match the CW1 values.
No test labels were scored; no model registered or deployed.

Validation only, 2,442 labelled incidents:
- Dummy: accuracy 0.438984, macro-F1 0.010519, top-3 0.438984.
- Logistic: accuracy 0.675676, macro-F1 0.567948, top-3 0.834152.
- Forest: accuracy 0.701884, macro-F1 0.553240, top-3 0.825143.
- CatBoost: accuracy 0.623669, macro-F1 0.457966, top-3 0.746519.
Logistic is the current validation macro-F1 candidate, not a final deployed winner.
Fit times for the final batch were approximately 0.10/1.84/1.02/131.16 seconds
(dummy/logistic/forest/catboost), excluding serialization and environment setup.

The original CatBoost 300-tree depth-6 trial exceeded ten minutes and was stopped;
its MLflow run is KILLED with a reason tag. The completed comparison uses 100 trees
at depth 4. This is an initial CPU budget comparison, not exhaustive model tuning.
A standalone one-iteration timing diagnostic also completed without evaluation.
One earlier failed logistic serialization run and repeated completed development
runs remain visible for traceability. comparison.csv contains the final four-model
batch. Do not describe a stopped run as a successful iteration.


## Azure training restart — 10 December 2026
User explicitly redirected work to train the models on Azure and reported the old
workspace deleted. Read-only CLI confirmed no workspace remained, with practical6
in spaincentral retained under the Azure for Students subscription. Recreated
COM774-CW2 in that group, registered unchanged data/processed as uri_folder asset
incidents-prepared:1, and created cw2-cpu (Standard_DS3_v2, min 0/max 1, idle 120s).
Added four azure/ YAML files and kept CW1 configuration unchanged. Training uses
artifact_path for MLflow 2/3 compatibility and respects Azure's managed experiment.
Azure pins Python 3.12, MLflow 2.16.2 and azureml-mlflow 1.62.0.post7; sklearn1.5.2,
pandas2.2.3, numpy1.26.4 and scipy1.14.1 are separate from the local environment.
This follows Microsoft's documented Azure model-logging compatibility boundary.
Five local unit tests pass after API adjustment. Azure job cw2-logistic-20261210-1
was submitted and entered Preparing; remote success not yet verified. Submit other
candidates only after confirming this environment and tracking work. One model per
Azure command job. No model endpoints created, no final test evaluation.


### Azure environment preparation workaround
The first job remained Preparing after the environment image built and pushed.
Verified immutable image digest sha256:4fe3a88d59c727eb54e37500b7491bb2f2209ec4b257b291e7ea1daf02b49804
in associated registry 35e23eca4a22409e93040f185046fa6d, repository
azureml/azureml_10273e3be9e67eb3dfa229686ca66cdd. azure/train.yaml now references
that digest directly (without a conda_file) to skip the preparation bottleneck;
azure/environment.yaml retains the dependency specification used to build it.
Canceled first job cw2-logistic-20261210-1, resubmitted cw2-logistic-20261210-2.
The retry reached Queued with a node preparing. Remote training not yet verified.

CLI job stream fails because its artifact-log helper tries to sign a blob SAS
using datastore SAS credentials as an account key (binascii invalid base64).
Read-only direct storage access works. Log datastore is workspaceartifactstore,
storage account com774cwstorage0a6d57e67, container azureml, prefix
ExperimentRun/dcid.<job-name>/. No credentials were printed, saved to the project
or changed. Private debug output was deleted after exception-only inspection.
The downloaded first-build log is under ignored results/azure-logistic/build.log.


## Azure training verified complete
Four cloud jobs completed successfully with separate MLflow runs under experiment
incident-routing-cw2 (experiment ID 533cc7ca-93a7-4cd8-ba3b-eb25a59b07ad):
- cw2-logistic-20261210-2
- cw2-dummy-20261210-1
- cw2-forest-20261210-1
- cw2-catboost-20261210-1
The original preparation-stalled cw2-logistic-20261210-1 is confirmed Canceled.
The direct-image retry worked: node allocated and every model trained in Azure.
All output comparison CSVs downloaded via az ml job download --output-name
training_results into ignored results/azure/<model>/named-outputs/training_results.
Combined cloud-only table is results/azure/comparison.csv. Local table retained
at results/comparison.csv. Each CSV is written only after MLflow model save/load
prediction check succeeds. Model URIs are runs:/<job-name>/model and artifacts
remain in Azure; no model registration or prediction endpoint deployment yet.

Azure validation results (2,442 labelled records) match local scores:
- logistic: accuracy 0.675676, macro-F1 0.567948, top-3 0.834152, fit 1.97s.
- forest: accuracy 0.701884, macro-F1 0.553240, top-3 0.825143, fit 1.11s.
- catboost: accuracy 0.623669, macro-F1 0.457966, top-3 0.746519, fit 101.06s.
- dummy: accuracy 0.438984, macro-F1 0.010519, top-3 0.438984, fit 0.02s.

Remote logistic data_provenance.json independently verified byte-identical hashes
for train, validation and test against local CW1 splits; missing label exclusions
586 training and 17 validation. Shared registered data asset is version 1 for all
four jobs. Two unseen validation targets remain misses. No test scoring.
Current leading candidate by predefined validation macro-F1 is logistic regression.
Remaining CW2 work includes final model selection/test evaluation, registry and
inference deployment, CI/CD, regression gates, monitoring/retraining and load tests.
Cluster stays min0/max1 with idle shutdown configured; workspace resources remain
for further coursework. No resources deleted, no secrets exposed, no Git push.


## Held-out evaluation and deployment — 10 December 2026
User explicitly authorized the proposed selected-model test/registration/deployment
step. This supersedes the earlier development-only restriction on test scoring.
Selected logistic regression before opening test results, based on validation
macro-F1. Added src/evaluate.py and azure/evaluate.yaml. The evaluation only loads
the frozen trained pipeline: no fit or retraining. Inputs are registered prepared
split folder, model artifact and original training data_provenance.json. Job input
URIs require the resolved datastore paths here; job-output URIs were rejected
before job submission. One actual scoring job cw2-logistic-test-20261210-1 completed.

Held-out results: 2,459 labelled test incidents, no missing labels excluded,
accuracy 0.6754778365189101, macro-F1 0.5426686494649318, top-3 0.8336722244814966;
2 records have target groups absent from training. Test results were not used to
change model choice or parameters. Source model and data hashes checked unchanged.
Outputs are under results/azure/final-test/named-outputs/evaluation, with metrics,
per-group report, full model manifest, sample request and expected response.
The API example is from a training row, expected prediction Group 56.

Registered incident-routing-logistic:1 from runs:/cw2-logistic-20261210-2/model/.
Registry resolves to the unchanged original artifact path in workspaceartifactstore.
Verified model.pkl SHA-256 against held-out manifest:
7c7765e49788317eb2e93ad382060730af481639e82285d7f16d6b7b5f94b89f.
Temporary downloaded pickle used only for hashing, never loaded locally, then deleted.
Added azure/model.yaml, endpoint.yaml, deployment.yaml and sample-request.json.
Endpoint com774-routing-b01071332 created successfully with key auth; no key exposed.
Deployment logistic-v1 targets registered version 1, Standard_DS2_v2, one instance,
Application Insights enabled. First deployment rejected: training cluster still
used 4/6 regional cores and endpoint needed 4 including upgrade reserve. No failed
deployment instance remained. Training cluster observed resizing from one to zero;
retry waits for zero before allocating inference. Deployment success not yet verified.
Unlike training compute, deployed inference stays running until explicitly removed.


### Current serving deployment status
Training cluster confirmed Steady/current0/target0. Retried deployment logistic-v1;
Azure accepted it and reports Creating. It uses incident-routing-logistic:1,
Standard_DS2_v2, one instance and Application Insights enabled. CLI create call
is still polling; prediction/invalid-request checks remain pending. Do not claim
endpoint readiness until provisioning succeeds and invoke returns the expected result.
The regional DSv2 quota is 6 cores, and managed serving reserves upgrade capacity:
one 2-core endpoint instance needs 4 quota cores. The 4-core training cluster
therefore cannot coexist in that same family while serving is reserved. For later
concurrent retraining, use another supported VM family or request more quota.
Do not silently schedule retraining on the existing cluster with the endpoint active.


### Endpoint smoke checks prepared
Added tests/test_endpoint.py: two opt-in live tests controlled by RUN_ENDPOINT_TESTS=1,
using Azure CLI cached authentication, temporary request files and a fixed training
example (expected Group 56). They check prediction consistency and missing-location
rejection. They do not touch test dataset labels. Success evidence goes under
results/azure/endpoint-smoke.json. The Python subprocess Azure CLI client invocation
was verified via az version; live endpoint tests have not run yet because deployment
still reports Creating. Active CLI deployment poll session remains in progress.


### Serving startup dependency diagnosed and corrected
Initial automatic serving deployment failed its liveness probe (HTTP 502).
A direct-image update was started before the original failure surfaced. Logs then
showed the concrete cause in Azure's generated mlflow_score_script.py:
`from azureml.ai.monitoring import Collector` -> ModuleNotFoundError: No module
named azureml. Generated Conda spec contained inference-server-http but omitted
azureml-ai-monitoring. This was a serving dependency omission, not model/test failure.

Added azure/serving-environment.yaml preserving model package versions and adding
azureml-inference-server-http==1.4.1 (the server already observed in logs) and
azureml-ai-monitoring==1.0.0 (published PyPI stable; only requires pandas/requests).
Deployment YAML now explicitly uses the same pinned curated MLflow Python 3.12
base image and this corrected Conda spec. No model artifact/registry version or
held-out score changed. Latest deployment update was submitted and is polling.
Original create poll exited Failed; earlier direct-image update may still poll.
Latest update, not that uncorrected image, is the intended serving configuration.
No API smoke checks have run yet. Continue until deployment is healthy and tests pass.

### Serving folder correction — current status
The recreated deployment using azureml:cw2-routing-serving:1 passed the monitoring
import but failed startup because MLFLOW_MODEL_FOLDER was absent. Azure's generated
scorer joins it to AZUREML_MODEL_DIR; the missing value caused TypeError.
Storage initializer logs confirm MLmodel/model.pkl under the nested model/ folder.
Added environment_variables.MLFLOW_MODEL_FOLDER: model to deployment.yaml and
submitted an update. Azure accepted this exact setting and reports Updating.
No retraining, model change or repeat held-out evaluation. Live tests still pending.

### Verified live deployment — 10 December 2026, 22:22 London
Deployment logistic-v1 Succeeded after explicitly setting MLFLOW_MODEL_FOLDER=model.
Endpoint com774-routing-b01071332 Succeeded with 100% traffic to logistic-v1.
Registered frozen model incident-routing-logistic:1 and serving environment
cw2-routing-serving:1 are unchanged. No retraining/repeated held-out scoring.
Live tests: 2 passed. Valid training example returned ["Group 56"]. Missing location
was rejected; server logs explicitly say Model is missing inputs ['location'].
The generated scorer returns generic HTTP 500 rather than a helpful HTTP 400 for
invalid input. Test initially expected field detail in the response and failed;
it now verifies specific validation evidence in inference-server logs when needed.
Evidence: results/azure/endpoint-smoke.json. No credentials saved to source.
Application Insights is enabled; model input/output data collection is NOT enabled.
Generated scorer emits nonfatal collector logging errors; do not claim full data
monitoring. Health and prediction still return HTTP 200. Endpoint remains billable.
No CLI operations remain. Next coursework stages (not completed): CI/CD gates,
load testing, drift/retraining design and improved client-facing validation.

### GitHub Actions CI added — 10 December 2026
.github/workflows/tests.yml triggers on push, pull_request and workflow_dispatch.
Ubuntu runner uses Python 3.12; requirements-ci.txt pins Azure model dependencies
without the Azure tracking connector. Read-only contents permission, 15min timeout,
pip cache, pip check and unittest discovery. RUN_ENDPOINT_TESTS=0 explicitly.
Verified workflow YAML structure locally. Fresh temporary Python 3.12 environment:
pip check passed; 5 unit tests passed, 2 paid live endpoint tests skipped.
Existing Python 3.14 environment also passed the same unit tests.
No datasets, models, scores or Azure resources changed. This implements CI only,
not automated model quality gates or CD. Files are not committed or pushed;
GitHub-hosted execution is not yet verified. src/train.py and tests/ are also
untracked and must be included with the workflow in a reviewed commit.
README explains triggers, scope and how to view the first GitHub Actions run.
