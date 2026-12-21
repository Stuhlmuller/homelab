---
type: runbook
title: "Terragrunt pipelines and recovery"
description: "How Gruntwork selects changes, how homelab gates plans and applies, and what blocks the native CLI cutover."
tags: [terragrunt, opentofu, ci, recovery]
---

# Terragrunt pipelines and recovery

The [Terragrunt Gate](../../.github/workflows/terragrunt-plan.yml) runs offline
HCL formatting checks and generates and validates stacks for IaC changes.
This keeps validation independent of the live planner. On pushes to `main`,
[Terragrunt Apply](../../.github/workflows/terragrunt-apply.yml) requires
the gate and [repository validation](../../.github/workflows/validate.yml)
to succeed for the same commit before entering `homelab-production`. Pull requests cannot deploy.

The sorted [unit list](../../.github/workflows/templates/apply.filters)
defines production scope. Review new entries separately. Exclude bootstrap,
operator units, paused registrations and apps awaiting capacity or onboarding.
Missing or paused registrations block the run. Each selected unit needs
both an encrypted plan and its JSON rendering. Conftest checks KMS framing
and plan policy. Checkov scans the JSON. Only the same runner can replay
the checked binaries. No artifacts are uploaded. Four units can plan concurrently using the provider cache.
Writes stay serial. Inspect unit outcomes and fixed error categories in
the job summary steps. Raw output stays in the private runner directory. If a check fails, correct the
cause and rerun current main. To suspend deployment, remove the production job
through a PR. Reverting the workflow cannot undo completed writes.

The [root apply hooks](../../IaC/root.hcl) use Git directly because the
previous shell guard was deleted. Fetch the canonical main branch into
the isolated worktree immediately before apply. Both ancestry checks must
pass, and tracked files must match the reviewed revision. A hosted run
must identify this repository and its full commit SHA. Local operators
use HEAD. Use a dedicated worktree without concurrent fetches. If main
moves, refresh the checkout and regenerate and rescan the saved plan.
Never reuse an older plan after a revision change. A failed lookup stops
the apply. The separate bootstrap
Helm post-render check still needs its own repair before hosted bootstrap.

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
Require peer review and the checks below before expanding production scope.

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
- Require peer review and `Terragrunt Gate` under ruleset 14700233. Re-plan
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
- Replace the [per-write guard](../../IaC/root.hcl) and
  [bootstrap post-render guard](../../IaC/terragrunt-catalog/units/bootstrap/argocd/terragrunt.hcl)
  with equivalent native controls. Test a main advance between two writes.
  A job-start SHA check alone is insufficient.
- Confirm exact-revision static checks, one-day ciphertext retention, KMS plan
  encryption, lock permissions, environment review and required check names.
  Update workflow contract tests and callers together. Test fork denial,
  policy failure, stale revisions, a harmless trusted plan and protected
  apply, then verify no remaining diff.
- Replace both top-level files together after peer review. GitHub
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
Checkov runs only its `terraform_plan` framework. Neither scanner receives
source trees, state, supplemental data or backend credentials as input.
Keep raw provider output private because even sensitive values appear in
JSON. Public logs show stack generation, proxy setup, Conftest findings,
Checkov summaries and failed check IDs. Terragrunt's JSON run report
supplies unit names, commands, results and timestamps even after a failed
run if it produced a report. Cleanup removes the private logs with the plans.

Conftest also checks the encrypted OpenTofu envelope directly with its JSON
parser and the [encryption rule](../../.github/workflows/templates/plan-policy/encrypted.rego).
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

The [registration rules](../../.github/workflows/templates/plan-policy/identity.rego)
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
plan. Keep the user, environment and trust unchanged while this blocks
[#2848](https://github.com/Stuhlmuller/homelab/issues/2848). Require fresh
full plans for both role units before cutover. Do not suppress the finding or
apply a partial plan.

## Validate replacement workflows

The replacement must use pinned official actions and direct CLI calls.
Retain the [plan filters](../../.github/workflows/templates/plan.filters),
[apply filters](../../.github/workflows/templates/apply.filters), and
[saved-plan policies](../../.github/workflows/templates/plan-policy/).
Before adding a hosted entrypoint, verify that it fails closed on missing
checks, preserves the separate protected identities, keeps plan JSON and logs
private, and applies only the exact scanned binaries on the same runner.

### Controller-owned Image Updater finalizer

The [registration check](../../.github/workflows/templates/plan-policy/identity.rego)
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
