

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
