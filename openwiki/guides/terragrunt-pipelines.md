---
type: runbook
title: "Terragrunt pipelines and recovery"
description: "How Gruntwork selects changes, how homelab gates plans and applies, and what blocks the native CLI cutover."
tags: [terragrunt, opentofu, ci, recovery]
generated: { by: "codex", at: "2026-12-26T07:52:08.601Z" }
sources:
  - id: openwiki-source-885831275c8e751281369a80
    resource: repo://.github/workflows/terragrunt-plan.yml
  - id: openwiki-source-cb3a8a3b9e69747d8a6feacf
    resource: repo://.policy.yml
  - id: openwiki-source-8037e2358a2c4f9b2c722a11
    resource: repo://AGENTS.md
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T07:52:08.601Z
---

# Terragrunt pipelines and recovery

Plan and Apply read Terragrunt and OpenTofu versions from the root
[`mise.toml`](../../mise.toml). Both provider cache keys include that file.

The required [Terragrunt Plan](../../.github/workflows/terragrunt-plan.yml)
job includes Conftest and Checkov on per-unit JSON plans. The separate
[repository check](../../.github/workflows/validate.yml) validates workflow
contracts. See [CI checks](ci-cd.md#terragrunt-plan-verification).

The current [main workflow](../../.github/workflows/terragrunt-apply.yml)
applies units changed since the previous push SHA serially. OpenTofu computes
changes during apply and waits up to five minutes for the state lock.
The production job does not replay the PR plan or run policy scanners.

The [root apply hooks](../../IaC/root.hcl) use Git directly because the
previous shell guard was deleted. Fetch the canonical main branch into
the isolated worktree immediately before apply. Both ancestry checks must
pass, and tracked files must match the reviewed revision. A hosted run
must identify this repository and its full commit SHA. Local operators
use HEAD. Use a dedicated worktree without concurrent fetches. If main
moves, refresh the checkout and regenerate and rescan the saved plan.
Never reuse an older plan after a revision change. A failed lookup stops
the apply. The [root registration check](#argo-cd-root-registration) repeats
the revision comparison after the controller upgrade.

During a multi-source Argo CD sync, the Application can temporarily contain
`operation.sync.sources`. In [Radarr Apply](https://github.com/Stuhlmuller/homelab/actions/runs/50746326733)
the Kubernetes provider failed to convert three source objects to its
single-element tuple schema while refreshing the plan. The same registration
[applied after sync](https://github.com/Stuhlmuller/homelab/actions/runs/50747292738).

The [shared Application unit](../../IaC/terragrunt-catalog/units/live/argocd-app/terragrunt.hcl)
retries only that additional diagnostic during `plan`, up to three attempts
30 seconds apart. Existing Terragrunt retries remain unchanged. For a failed
apply, check `kubectl -n argocd get app APP -o jsonpath='{.operation}'`.
Wait for the operation to clear and verify the last sync succeeded. Inspect
partial changes and refresh only the affected unit from current `main`.
Generate the stack, run a fresh plan, review the diff and repeat policy checks
before applying through the normal protected path. If `main` moved, use a
fresh reviewed change for that unit. Do not replay the stale run or skip
refresh. Investigate a persistent mismatch against the live CRD and state.

Keep the retry limit and backoff factor in [shared Application defaults](../../IaC/stack-defaults.hcl)
as integers. The Kubernetes API rejects quoted values in Application
manifests even when HCL validation and plan policy checks pass. After
generating the stack, compare the saved plan to live state and server
dry-run the planned manifest. Retain application-specific retry overrides
where the values differ. Roll out one approved unit at a time.

The Tailscale access unit reads the [tailnet policy](../../scripts/config/tailscale-policy.json)
during HCL validation. Keep this input when cleaning up scripts. For a
policy-only change, run `terragrunt stack generate` in `IaC/`, then
`terragrunt hcl validate` in `IaC/homelab/us-west-2/` because the policy
lives outside the gate's IaC path. Review the live policy diff before
any operator apply.

The scripted workflow candidates were retired. The native CLI cutover remains
tracked in [#2848](https://github.com/Stuhlmuller/homelab/issues/2848).
Complete the checks below before expanding production scope.

## How Gruntwork makes a deployment decision

1. In the [execution flow](https://docs.gruntwork.io/2.0/docs/pipelines/architecture/execution-flow/), the orchestrator compares revisions and
   classifies changes. Executors act on the selected units. The
   [actions](https://docs.gruntwork.io/2.0/docs/pipelines/architecture/actions/) map PRs to plans and deploy-branch merges to
   applications or destruction. Review the actual unit list and every
   replacement before approving a merge.
2. The hosted [CI workflows](https://docs.gruntwork.io/2.0/docs/pipelines/architecture/ci-workflows/) use reusable workflows. Account
   Factory uses the root variant. Ordinary infrastructure uses the standard
   variant. Pin reviewed versions. Homelab uses the official CLIs directly
   because it needs environment-scoped identities and a private API route.
   No Gruntwork App, Account Factory or hosted drift job is assumed.
3. Hosted configuration uses [HCL](https://docs.gruntwork.io/2.0/docs/pipelines/concepts/hcl-config-language/) in `.gruntwork/`.
   A labeled environment contains a path filter and authentication block.
   Map every eligible unit to one intended account. With [AWS OIDC](https://docs.gruntwork.io/2.0/docs/pipelines/concepts/cloud-auth/aws/),
   separate read-only plan access from deploy-branch writes. Follow the
   [security controls](https://docs.gruntwork.io/2.0/docs/pipelines/architecture/security-controls/) for short-lived credentials, protected
   branches and GitHub App access. Protect workflow changes like infra changes.
   Here the two environments resolve `AWS_ROLE_TO_ASSUME_HOMELAB` independently.
   Check the actual trust and permissions before rollout.

## What needs a plan

| Input | Expected review |
| --- | --- |
| Added or edited unit | Plan that unit and check dependencies. |
| Removed or renamed unit | Compare old and new state keys. Review the old unit's destroy plan and data retention. Stop automatic removal here. |
| Shared include, HCL, data or catalog | Check all readers, including units outside the changed directory. |
| Stack or stack values | Generate both revisions and compare the unit inventories and inputs. |
| Account request | Isolate account provisioning from workload changes. Homelab keeps bootstrap local. |

See [change types](https://docs.gruntwork.io/2.0/docs/pipelines/architecture/change-types/) for classification order. Apply
[ignore patterns](https://docs.gruntwork.io/2.0/docs/pipelines/guides/ignore-files-directories/) relative to the repo root before discovery.
`*` stays inside one directory and `**` crosses directories. Limit exclusions
to proven non-inputs. A README at the root and nested READMEs need separate
patterns. List syntax requires Pipelines Workflows 4.29.0 or later.

For [stacks](https://docs.gruntwork.io/2.0/docs/pipelines/guides/stacks/), commit definitions and versioned sources.
Keep generated units out of Git. Preserve `no_dot_terragrunt_stack` and the
[backend mapping](../../IaC/root.hcl). A remote source edit alone may never
trigger regeneration. Update its stack reference. Here local catalog changes
can also escape Git-only filters. The candidate plans the entire allowed
workload set to cover shared changes. Check time and API load before adoption.

## Homelab operating model

- A trusted PR plans in `homelab-plan`. Forks get no cloud access. Keep
  secret materialization, SSM declarations and Langfuse storage out of PRs.
  Operator units stay local except the existing backup-storage plan exception.
- Follow the [required PR checks and squash merge rules](ci-cd.md#security-model). Re-plan
  from the validated current main revision in `homelab-production`. Serialize
  writes. Use [the same scope and output directory](https://docs.terragrunt.com/reference/cli/commands/run/#out-dir)
  for plan and apply. Pass every JSON plan through Conftest before writing.
  Reject unexpected deletes. Preserve S3 locks and [KMS encryption](../operations/state-encryption.md).
  Keep JSON ephemeral and private. Never post plans or provider logs in PRs.
  Follow [Rule 5](repo-rules.md#5-plan-artifacts) for public encrypted binaries.
- Gruntwork [after and error hooks](https://docs.gruntwork.io/2.0/docs/pipelines/guides/hooks/hook-types/) run in declaration
  order for their selected commands. After hooks normally require success.
  Error hooks match failure patterns. Keep credentials and timeouts narrow.
  Activation requires removal of custom hooks and wrapper scripts. A Terragrunt
  hook inherited from the root also counts.

## Drift and recovery

Hosted [drift detection](https://docs.gruntwork.io/2.0/docs/pipelines/concepts/drift-detection/) plans deployed units against Git and opens a
remediation PR. GitHub [installation](https://docs.gruntwork.io/2.0/docs/pipelines/guides/installing-drift-detection/) requires the Gruntwork App
and the appropriate entitlement. For [running drift checks](https://docs.gruntwork.io/2.0/docs/pipelines/guides/running-drift-detection/), begin with
one directory, then widen the comma-separated path filters and schedule
infrequently. A later run can update the open drift PR. Review it again.
Merge to restore Git intent, or edit the code and re-plan to adopt intended
changes. Verify an empty follow-up plan. No schedule or dispatch is added here.

For a local check from current main with operator SSO, generate the stack,
then run the following in the intended generated unit in a private terminal.

```sh
nix develop --command terragrunt run -- plan -detailed-exitcode -lock-timeout=5m
```

## Activation checklist

For expansion beyond the reviewed list, demonstrate the relevant controls below.

- Reproduce the Tailscale identity, proxy generation and write-denial checks,
  plus Mastodon, LiteLLM and Descheduler capacity and activation checks.
- Prove Argo registration identity, deletion and finalizer safety. Compare
  base and head generated inventories, including moves, before permitting a
  missing unit. Verify dependency order for new units and production secrets.
- Verify the [per-write guard](../../IaC/root.hcl) and
  [bootstrap revision guard](../../IaC/terragrunt-catalog/units/live/argocd-control-plane/terragrunt.hcl)
  by testing a main advance between two writes.
  A job-start SHA check alone is insufficient.
- Confirm exact-revision static checks, one-day ciphertext retention, KMS plan
  encryption, lock permissions, environment review and required check names.
  Update workflow contract tests and callers together. Test fork denial,
  policy failure, stale revisions, a harmless trusted plan and protected
  apply, then verify no remaining diff.
- Replace both top-level files together in one PR. GitHub
  [does not load subdirectory workflows](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows).
  If verification fails, stop writes, review state and revert the cutover PR.
  Reverting source cannot undo an infrastructure write.

## Saved plan policy

Use Terragrunt's native multi-unit output. Each unit gets a binary
`plan.out/<unit>/tfplan.tfplan` and a matching
`plan.out/<unit>/tfplan.json` from OpenTofu `show -json`. Both scanners
derive each JSON path from its binary so missing reports fail. Never regenerate
a plan between scanning and applying. Use fresh runner-private directories
and fail on missing output. Only [Conftest](https://www.conftest.dev/) and
[Checkov](https://www.checkov.io/7.Scan%20Examples/Terraform%20Plan%20Scanning.html)
evaluate those JSON files. Conftest loads the existing plan rules and
candidate rules for malformed plans, destructive actions, imports and moves.
Checkov runs only its `terraform_plan` framework. The [PR workflow](../../.github/workflows/terragrunt-plan.yml#L139-L142)
binds application backup plans to their owning module for source enrichment.
The only local exception here is the [retired publisher metadata check](operator-infrastructure.md#retired-publisher-metadata-grants).
Keep other plans JSON-only and never provide state or backend credentials to scanners.
Keep raw provider output private because even sensitive values appear in
JSON. Public logs show stack generation, proxy setup, Conftest findings,
Checkov summaries and failed check IDs. Terragrunt's JSON run report
supplies unit names, commands, results and timestamps even after a failed
run if it produced a report. Cleanup removes the private logs with the plans.

The following checks describe the retired workflow templates. The
[archived encryption rule](https://github.com/Stuhlmuller/homelab/blob/beea0d8de24ae420ba6df7d6451680a356225cff/.github/workflows/templates/plan-policy/encrypted.rego)
parsed the encrypted OpenTofu envelope as JSON.
Plain ZIP plans fail parsing. Require version v0, the AWS KMS metadata alias
and nonempty encoded metadata and ciphertext. This checks the format.
OpenTofu decrypts the plan when rendering JSON. The backend configuration
and IAM policy control which key it can use. Keep both forms on the runner
and delete them on exit. After both scanners pass, the staged jobs use
[upload-artifact](https://github.com/actions/upload-artifact) to retain only
`plan.out/**/tfplan.tfplan` for one day. The binaries are public ciphertext.
Reject symlinks, extra envelope fields and invalid KMS metadata before upload.
JSON reports, provider logs and state stay private. Never download artifacts
for apply. Inspect a successful run for only the expected unit filenames and
expiration. If the boundary fails, stop promotion and delete the artifact.

The [archived registration rules](https://github.com/Stuhlmuller/homelab/blob/beea0d8de24ae420ba6df7d6451680a356225cff/.github/workflows/templates/plan-policy/identity.rego)
compare the saved unit directory, manifest variable, proposed resource and
refreshed object. Require one owned Application in `argocd`, consistent
ImageUpdater identity and unchanged finalizers. Reject pending deletion,
unknown identity and new cascading finalizers. A missing unit produces no
plan, so compare the generated base and head inventories before planning.
Any removed path requires operator review. Compare the selected paths with
the saved binaries before scanning. This checks paths, not backend key changes.

## Staging evidence and hold

For IAM state maintenance require `terragrunt run -- plan -detailed-exitcode`
to return 0 before and after the handoff. The initial resource-only comparison
missed two output deletions from [#1872](https://github.com/Stuhlmuller/homelab/pull/1872).
The [policy outputs](../../IaC/terragrunt-catalog/modules/aws-github-actions-role-policy/outputs.tf)
preserve both stored ARNs. Keep them until the policy unit can reconcile
their removal independently. Never apply an output cleanup during role migration.

The replacement must verify proxy readiness, the endpoint, and the scoped tag,
then exercise an empty JSON patch. Plan must succeed in server dry run and
receive the specific admission denial otherwise. Apply requires administrative
access. Test these commands with both protected identities before promotion.
Verify condition generations, live workload capacity and backup freshness
separately. Saved plans cannot prove those live facts.

The [plan role](../../IaC/terragrunt-catalog/modules/aws-github-actions-plan-role/main.tf)
has a separate operator state because the read-only identity and the existing
production trust have different deployment and recovery steps. Its full
encrypted plan passed both scanners with exactly three creates. The
[production role handoff](operator-infrastructure.md#role-state-handoff)
separates trust and attachment from policy administration. The original
unit planned zero changes before the split. Checkov 3.2.529 still rejects its unchanged External
Secrets IAM user under `CKV_AWS_273`. Its source exception is absent from the
plan. Keep the user, environment and trust unchanged. Require fresh full
plans for both role units before cutover. The publisher cleanup exception
does not authorize suppressing this finding during cutover or applying a partial plan.

## Validate replacement workflows

The replacement must use pinned official actions and direct CLI calls.
Compare replacement behavior with the archived
[plan filters](https://github.com/Stuhlmuller/homelab/blob/beea0d8de24ae420ba6df7d6451680a356225cff/.github/workflows/templates/plan.filters),
[apply filters](https://github.com/Stuhlmuller/homelab/blob/beea0d8de24ae420ba6df7d6451680a356225cff/.github/workflows/templates/apply.filters) and
[saved-plan policies](https://github.com/Stuhlmuller/homelab/tree/beea0d8de24ae420ba6df7d6451680a356225cff/.github/workflows/templates/plan-policy/).
Before adding a hosted entrypoint, verify that it fails closed on missing
checks, preserves the separate protected identities, keeps plan JSON and logs
private, and applies only the exact scanned binaries on the same runner.

### Controller-owned Image Updater finalizer

The [former registration check](https://github.com/Stuhlmuller/homelab/blob/beea0d8de24ae420ba6df7d6451680a356225cff/.github/workflows/templates/plan-policy/identity.rego)
rejected a saved NORA plan on December 21 even though OpenTofu reported
no changes. Image Updater had added its own finalizer to the observed object.
The desired manifest omitted that field before and after refresh.

Require the exact ImageUpdater identity and single observed controller
finalizer. A no-op must have identical records and no unknowns. The n8n
registry handoff also required a spec update. Allow that case only when
the desired spec changes, both records remain identical outside their
specs and only the observed spec has unknown values. An explicit empty
finalizer list, ownership changes and replacements still fail. If
the controller changes its finalizer, inspect a new private plan before
changing the check. Never remove a live finalizer to satisfy a plan check.

Run the workflow and policy checks locally:

```sh
actionlint
conftest verify --policy policy --policy .github/workflows/templates/plan-policy
conftest test --policy policy --namespace main .github/workflows/*.yml
```

## Argo CD root registration

The [bootstrap unit](../../IaC/terragrunt-catalog/units/live/argocd-control-plane/terragrunt.hcl)
rechecks GitHub's public main ref after the controller release in hosted
applies. This covers the time since the native Git hooks ran. OpenTofu
defers the HTTP read to apply. A stale revision, lookup failure or invalid
response prevents root registration. Inspect the protected run and compare
its SHA with main before retrying. The old post-render script was removed
and cannot run in Terragrunt's isolated checkout.
