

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
