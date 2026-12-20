---
type: runbook
title: "Terragrunt pipelines and recovery"
description: "How Gruntwork selects changes, how homelab gates plans and applies, and what blocks the native CLI cutover."
tags: [terragrunt, opentofu, ci, recovery]
---

# Terragrunt pipelines and recovery

The [active plan](../../.github/workflows/terragrunt-plan.yml) and
[active apply](../../.github/workflows/terragrunt-apply.yml) still use the
[existing CI path](ci-cd.md#security-model). The replacement is staged under
`.github/workflows/templates/` for [#2848](https://github.com/Stuhlmuller/homelab/issues/2848).
Keep both entrypoints unchanged until all acceptance checks below pass.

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

Exit 0 is clean, 2 indicates changes and 1 indicates failure. Resolve
authentication or locking errors before interpreting drift. Follow the
[unit unlock skill](../../.agents/skills/terragrunt-state-unlock/SKILL.md)
for [state unlock](https://docs.gruntwork.io/2.0/docs/pipelines/guides/unlock/) and the
[pipeline secrets skill](../../.agents/skills/homelab-pipeline-secrets/SKILL.md)
for identity changes.

## Activation checklist

Keep the candidates inactive until a reviewed PR demonstrates all of these.

- Reproduce the Tailscale identity, proxy generation and write-denial checks,
  plus Mastodon, LiteLLM and Descheduler capacity and activation checks.
- Prove Argo registration identity, deletion and finalizer safety. Compare
  base and head generated inventories, including moves, before permitting a
  missing unit. Verify dependency order for new units and production secrets.
- Exercise the staged [per-unit guard](../../IaC/root.hcl) and replace the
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

The candidates wait for proxy readiness, check the endpoint and scoped tag,
then exercise an empty JSON patch. Plan must succeed in server dry run and
receive the specific admission denial otherwise. Apply requires administrative
access. Test these commands with both protected identities before promotion.
Verify condition generations, live workload capacity and backup freshness
separately. Saved plans cannot prove those live facts.

The [plan role](../../IaC/terragrunt-catalog/modules/aws-github-actions-plan-role/main.tf)
has a separate operator state because the read-only identity and the existing
production trust have different deployment and recovery steps. Its full
encrypted plan passed both scanners with exactly three creates. The original
unit planned zero changes. Checkov 3.2.529 still rejects its unchanged External
Secrets IAM user under `CKV_AWS_273`. Its source exception is absent from the
plan. Keep the user, environment and trust unchanged while this blocks
[#2848](https://github.com/Stuhlmuller/homelab/issues/2848). Require fresh
full plans for both units before cutover. Do not suppress the finding or
apply a partial plan.

## Test the staged candidates

The [PR candidate](../../.github/workflows/templates/terragrunt-plan.yml)
plans all [allowed units](../../.github/workflows/templates/plan.filters)
on every same-repository PR to main. The gate fails closed on forks.
The [apply candidate](../../.github/workflows/templates/terragrunt-apply.yml)
waits for the validation run for that main push before entering production.
A missing run fails closed. It uses the same
[production filters](../../.github/workflows/templates/apply.filters)
for saving and applying plans. It omits bootstrap and operator work.
The AWS action supplies temporary credentials only to Terragrunt steps.
The GitHub token reads run and revision metadata. No new secrets are needed.
Only the staged `terragrunt-apply` write step supplies `GH_REPO` and
`GH_TOKEN` together. This selects a direct `gh api` lookup of the fixed main
ref in the inherited Terragrunt before hook. Each unit must match the repository,
ref and event SHA. An API error or stale SHA stops the write. Other callers
retain the existing guard until their own migration. The hook cannot stop
an OpenTofu operation already in progress. Bootstrap is excluded.

For a local rehearsal use two disposable `terraform_data` units with the
same hook and no remote backend. Save both plans before replay. In a
simulated apply job, check one against the current commit and the next
against a stale commit. Expect a single local state and a nonzero result
for the second unit. A live protected run is still required for acceptance.

Run these checks from the repo root. Both workflow files should pass only
in the inactive directory. The [workflow policy](../../policy/workflows.rego)
checks the inactive directory, trigger, environment, OIDC scope, actions
and scanner order. The active workflow contracts remain separate.

```sh
actionlint .github/workflows/templates/*.yml
conftest verify -p policy -p .github/workflows/templates/plan-policy
conftest test -p policy .github/workflows/templates/*.yml
```
