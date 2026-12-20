---
type: runbook
title: "CI/CD"
description: "Trusted Terragrunt plan and exact-SHA apply workflows, Policy Bot merge rules, environment approvals, and credential recovery."
tags: ["runbook", "ci", "github-actions"]
sources:
  - id: openwiki-source-28a7f340da431caf1c218c7d
    resource: repo://.github/workflows/cordium-runner-canary.yml
  - id: openwiki-source-36db39acd9400bc022704939
    resource: repo://.github/workflows/cordium-runner-credentials.yml
  - id: openwiki-source-d63f608fcb391d5edcf496e7
    resource: repo://.github/workflows/cordium-runner-images.yml
  - id: openwiki-source-ae9e276e4f1f0876814f04a2
    resource: repo://.github/workflows/harbor-native-chainguard-receipt-provenance.yml
  - id: openwiki-source-2ab88915e37908e92fe8ef01
    resource: repo://.github/workflows/lint.yml
  - id: openwiki-source-3b8a5a1dece086403bc8ab75
    resource: repo://.github/workflows/nofx-images.yml
  - id: openwiki-source-66763af1d94960a2aaf14e95
    resource: repo://.github/workflows/openclaw-config.yml
  - id: openwiki-source-db6cf97d787f19eab7b1a68b
    resource: repo://.github/workflows/openclaw-enterprise-images.yml
  - id: openwiki-source-664c834cf8c51093d63fbef4
    resource: repo://.github/workflows/openclaw-enterprise-model-credential.yml
  - id: openwiki-source-885831275c8e751281369a80
    resource: repo://.github/workflows/terragrunt-plan.yml
  - id: openwiki-source-cd4f78e3208dc4d64a31699a
    resource: repo://builds/openclaw-enterprise/build-operator.sh
  - id: openwiki-source-ce0cca7cf82efeb87c709d2b
    resource: repo://clusters/homelab/apps/tailscale/ci-rbac.yaml
  - id: openwiki-source-e0d1dba87aa9213350b1234a
    resource: repo://openwiki/guides/ci-cd.md
  - id: openwiki-source-df5b234ace5ca38a67ae3b6b
    resource: repo://openwiki/evidence/openclaw-enterprise-acceptance.md
  - id: openwiki-source-b3b14c71f8a81de8a3b71c02
    resource: repo://openwiki/examples/octelium/homelab-services.yaml
  - id: openwiki-source-f2b6230f4caf06e7eab9bc66
    resource: repo://openwiki/guides/harbor-image-mirroring.md
  - id: openwiki-source-2170f836209310971c5e7b70
    resource: repo://openwiki/guides/secrets-aws-ssm.md
  - id: openwiki-source-bdda46b717c2e2415e19e8f3
    resource: repo://IaC/root.hcl
  - id: openwiki-source-d15d8af567654cd0f94c3158
    resource: repo://IaC/terragrunt-catalog/units/bootstrap/argocd/terragrunt.hcl
  - id: openwiki-source-fdad4f74fd023e19134fcc88
    resource: repo://policy/workflows_test.rego
  - id: openwiki-source-8853fb993dc68b93d8f20498
    resource: repo://policy/workflows.rego
  - id: openwiki-source-6044cd3de00b52da78c6cf44
    resource: repo://scripts/ci/harbor-native-chainguard-receipt-import.py
  - id: openwiki-source-d9d387d4c8e269e62340179d
    resource: repo://scripts/ci/harbor-publish.sh
  - id: openwiki-source-a176afce8833edc1068e3844
    resource: repo://scripts/ci/octelium-private-kubernetes-apply-test.py
  - id: openwiki-source-2b445535596913b662665f3c
    resource: repo://scripts/ci/octelium-private-kubernetes-apply.sh
  - id: openwiki-source-c7852b586f8f1a45684f7ab4
    resource: repo://scripts/ci/offline-checks.sh
  - id: openwiki-source-d0de55404aabd71445d94e5a
    resource: repo://scripts/ci/openclaw-enterprise-download.py
  - id: openwiki-source-8483d28614308625b1073872
    resource: repo://scripts/ci/openclaw-enterprise-full-sync.sh
  - id: openwiki-source-b3bdcadf54edf75020440bdd
    resource: repo://scripts/ci/openclaw-enterprise-operations.sh
  - id: openwiki-source-38f54948f5bf90d0cb9bddb7
    resource: repo://scripts/ci/openclaw-enterprise-stage.sh
  - id: openwiki-source-379810dcab1205ffb941d2cb
    resource: repo://scripts/ci/platform-maintenance-stage.sh
  - id: openwiki-source-8564baaf10e1673a998e5188
    resource: repo://scripts/ci/terragrunt-apply.sh
  - id: openwiki-source-181c84b7cc75d240ee7654cc
    resource: repo://scripts/ci/terragrunt-current-main.sh
  - id: openwiki-source-d4c5f4ea43a9c10ac5e00082
    resource: repo://scripts/ci/terragrunt-plan-stage-test.py
  - id: openwiki-source-60b00db0363e7f9e27d7fa7f
    resource: repo://scripts/ci/terragrunt-plan.sh
  - id: openwiki-source-13711977c9ca794932b4c8ee
    resource: repo://scripts/config/platform-maintenance.json
  - id: openwiki-source-87a43c568d1aa897dc611cdf
    resource: repo://scripts/config/tailscale-policy.json
  - id: openwiki-source-79ade26d1f528d349dc08fed
    resource: repo://scripts/network-policy-canary-node.py
  - id: openwiki-source-1d91dece74882a3fae04c364
    resource: repo://scripts/network-policy-cleanup.py
  - id: openwiki-source-ba849f5dbd0942cee0b0087d
    resource: repo://scripts/network-policy-ownership.py
  - id: openwiki-source-fdfe98760ed73d2ac287a83c
    resource: repo://scripts/openclaw-enterprise-startup.py
generated: { by: "codex", at: "2026-10-31T22:18:24.858Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-10-31T22:40:48.699Z
---

# CI/CD

Canonical runbook: [`openwiki/guides/ci-cd.md`](../guides/ci-cd.md)

The [shared setup action](../../.github/actions/setup-ci/action.yml) installs
CI tools before validation and protected operations. The
[runner lockfile](../../.github/actions/setup-ci/mise.lock) records the URLs and
checksums verified at install time. Repository validation
runs the [offline suite](../../scripts/ci/offline-validation.sh) directly on
GitHub-hosted runners.

Pull requests always emit the aggregate `Terragrunt Gate`; only trusted changes
to live inputs enter the protected plan environment. An operator dispatches the
protected apply for the exact current `main` SHA. AWS,
Azure, Kubernetes, and Octelium credentials remain GitHub environment inputs,
while desired state stays in repository-owned files.

The production apply rejects a dispatch whose SHA is no longer current `main`.
It rechecks `main` before each live import or apply. Terragrunt's root hook
repeats the check for each unit in a multi-unit apply. A failed lookup stops
the apply. The Argo CD install unit orders the controller release before the
root registration release and rechecks `main` before submitting the root resources.
On failure, [Terragrunt Apply](../../.github/workflows/terragrunt-apply.yml)
reports the last recognized phase from a fixed list. The underlying CLI
output stays private and the runner deletes it on step exit.

The full apply checkpoint advances after a successful `Full apply @ <sha>`
dispatch. Earlier runs still provide a baseline when their workflow proves
they covered the full scope. The `Existing Argo CD @ <sha>` layout mode stays
scoped to registered Applications. New registrations require the reviewed
targeted dispatch before the full apply can include them in its checkpoint.

Terragrunt uses GitHub OIDC to enroll in Tailscale. Kubernetes impersonates
the job's scoped identity through the operator API proxy. The plan verifies
read and dry-run access plus the live-write admission denial. Protected apply
verifies the separate administration identity.
The protected AFFiNE, Langfuse PostgreSQL, and n8n checkpoint workflows use
the same administration identity and verify it before opening their capture
or recovery paths.

An AzureAD stack, shared root, or plan-input change requires
`AZUREAD_CLIENT_ID` and `AZUREAD_TENANT_ID` in `homelab-plan` plus a complete
GitHub OIDC session. Missing inputs fail `Terragrunt Plan`. Restore the plan
identity through the [Entra provider runbook](../guides/entra-terraform-provider.md),
rerun the protected PR plan, and verify `Terragrunt Gate` before merging.
Scope detection reads both paths of a rename and fails when it cannot read the
PR base diff. Retired units with nonempty state must produce readable saved
plans and pass Conftest before the live plan can succeed.

Policy Bot automatically approves PRs through `requires.count: 0` in
[`.policy.yml`](../../.policy.yml); human and Codex reviews are optional.

The pull-request `Lint` job reports its own conclusion without commit-status
write permission. The static gate rejects that permission in any PR workflow;
the [native Chainguard receipt verifier](../../.github/workflows/harbor-native-chainguard-receipt-provenance.yml)
uses trusted `main` code to publish its provenance status. When a
pull-request `Terragrunt Plan` run completes, the verifier checks its exact head
if that SHA still belongs to an open PR targeting `main`. On `main` pushes it
compares each open head's receipt entries against current `main`. Changed
entries and unreadable or missing receipt maps require verification. Unchanged
heads keep their prior status.
Required GitHub checks and explicit Stuhlmuller organization-member disapproval
still block merges. The policy takes effect from the target branch after merge;
revert `.policy.yml` to restore review requirements.

Read-only GitHub inspection on 2026-10-17 UTC confirmed that `main` ruleset
`14700233` still requires the seven documented checks. `homelab-plan` has no
environment protection rules; `homelab-production` has its branch policy and
no required reviewer. The older October 6 reviewer snapshot is superseded.
Re-read live settings before changing environment or branch protections.

NOFX image builds and OpenClaw native configuration checks run on matching
`main` pushes or manual dispatches. The dedicated image updater and legacy
proposal workflows were removed. The offline suite still validates the image
catalog and runtime ownership policy.

The protected [Enterprise images workflow](../../.github/workflows/openclaw-enterprise-images.yml)
builds the stock controller, runtime, and CLI plus the source-bound journal
operator from exact current `main`. The operator build and non-root smoke checks
run before registry credentials; publication signs and completely pulls all
four images. Protected
[run `40056484158`](https://github.com/Stuhlmuller/homelab/actions/runs/40056484158)
passed all four authenticated pulls and signatures from source `fda0d68`; its
operator digest is pinned in the disabled declaration. A failed run
reports only a fixed publication phase in its job summary; private transport
and registry output remains encrypted. A failure produces no accepted image
receipt. Retry from current `main` after resolving that phase.

The separate [OpenClaw Enterprise model-credential workflow](../../.github/workflows/openclaw-enterprise-model-credential.yml)
accepts only an exact current-`main` dispatch into `homelab-production`. Its
protected job validates the owner-supplied OpenRouter key, then writes only the
new Enterprise SSM parameter. It has not run because the key is not yet supplied;
this source change does not activate Enterprise.

The standalone OpenClaw Enterprise startup and operations workflows have been retired.

For legacy `publish-archive`, the workflow reports fixed public pre-upload and
post-upload phases while withholding private diagnostics. Run `39466313228`
completed bounded upload but failed under the former broad
`publication-version` phase; that attempt produced no final receipt.

Detached archive worker `39366476872` produced the private source result.
Protected [publication run `39501240221`](https://github.com/Stuhlmuller/homelab/actions/runs/39501240221)
used that worker and succeeded after versioned offsite upload, restore, archive
verification and private final receipt. Later retries `39700564687` and
`39908653791` incorrectly used the publication run as the source worker; both
failed before upload, with the latter reporting `publication-archive-result`.
The separate [verify run `39910018168`](https://github.com/Stuhlmuller/homelab/actions/runs/39910018168)
succeeded at 2026-10-23 09:52 UTC against publication reference
`9f64b56a15c8a1c1b81606e0fa751157b09f47fb/39501240221`. Its protected
stage retrieved the exact versioned archive and receipt and restored the full
local/NAS trees, both SQLite databases and historical backups. T013 is complete;
compatible legacy boot remains open under T014.

Merged [PR #1436](https://github.com/Stuhlmuller/homelab/pull/1436) added the fixed
legacy `prepare-restore` choice to the protected operations workflow. Dispatch
requires the exact current `main` SHA and the successful publication SHA/run ID
as `archive_ref`. The worker rechecks stopped writers and source identities,
fetches the recorded S3 object versions and retains a separate verified tree
and private symlink report under `/archive/private/rehearsal-<RUN_ID>`. Its first
[protected run `39942297939`](https://github.com/Stuhlmuller/homelab/actions/runs/39942297939)
left an incomplete, unverified archive in scratch. The [retry
`39951803625`](https://github.com/Stuhlmuller/homelab/actions/runs/39951803625)
failed in fixed `verification-archive-download`; neither reached receipt
download or the restore worker. The [third run
`39966041305`](https://github.com/Stuhlmuller/homelab/actions/runs/39966041305)
failed in the same broad phase, before receipt download or worker start. It did
not identify whether the source range, reader transfer or finalization failed;
those three runs produced no accepted copy. The source
repair fetches pinned S3 versions in at most 128 MiB ranges, validates version,
interval and length, then uploads at most 8 MiB reader slices with SHA-256
checks. Interrupted appends roll back; full size and digest checks precede
no-clobber promotion. Future failures report fixed source-range,
reader-transfer or finalization subphases for either versioned download, plus
the restore phase, without private diagnostics. Guarded
[`resume-restore` run `40050057926`](https://github.com/Stuhlmuller/homelab/actions/runs/40050057926)
later verified the cached archive and receipt and prepared a separate private
NAS scratch recovery tree. That copy did not boot or accept the old gateway;
T014 remains open.

The startup and operations [workflow policy](../../policy/workflows.rego) rules
accept only `workflow_dispatch`. Regression fixtures reject an added
`workflow_call` event, so another workflow cannot reuse those protected jobs
without manual dispatch. They also reject unreviewed workflow or job run
defaults and environment, step shell or working-directory overrides, and
`BASH_ENV` or `ENV` on any step. The credentialed legacy stage binds its exact
eight-variable environment. This is source validation, not a live execution
receipt.

The standalone platform maintenance workflow has been retired.

See [Validation Gates](../operations/validation-gates.md) and [GitOps Flow](../architecture/gitops-flow.md).

The remote Cordium CI workflows and staged runner pool were retired. See
[Cordium CI retirement](../guides/cordium-ci.md#rollback) for cleanup of the
separate native identity.

## Credential recovery: 2026-09-26

Protected plan
[35564778374](https://github.com/Stuhlmuller/homelab/actions/runs/35564778374)
failed after static checks. Both CI secrets were last updated August 26,
matching the documented 30-day credential lifetime. The pinned operator CLI's
callback login failed on the public path, then succeeded with the same client
and temporary home through the existing TLS-preserving `native_transport` in
`scripts/octelium-nofx-reconcile.py`.

The existing credential helper passed Bash, ShellCheck, and dry-run checks,
then rotated the `homelab-plan` and `homelab-production` environment secrets
at 18:19:53 and 18:19:54 UTC. Protected read-only
[diagnostics 36262232916](https://github.com/Stuhlmuller/homelab/actions/runs/36262232916)
at main `c3181b5adf867ae52c8f80733f7bf3fed67d89eb` passed authenticated
Kubernetes API and Grafana readiness checks. Operator logout succeeded and
the temporary home and transport were removed. No production apply ran.

The next planned rotation was October 17, 2026, under the old 21-day
schedule. The clientless credential path retired in December.
See the [current CI access procedure](../guides/ci-cd.md#kubernetes-ci-access)
for the Tailscale identity and authenticated verification.
