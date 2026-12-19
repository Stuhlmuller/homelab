---
type: reference
title: "Move Renovate into the homelab"
description: "The hourly cluster runner is declared and has completed scheduled full dry"
tags: ['exec-plan', 'planning']
verified:
  - by: openwiki/0.7.0
    at: "2026-12-18T00:00:00.000Z"
---


# Move Renovate into the homelab

The hourly cluster runner is declared and has completed scheduled full dry
runs. Writer cutover and the seven-day acceptance window are open. Use the
[operator runbook](../../renovate.md) for the current system.

## Decision

Move dependency discovery from a daily GitHub Actions job to an hourly
Kubernetes CronJob so eligible updates can be proposed sooner. Reuse the
existing GitHub App, PR identities, global policy, and repository overrides.
Use owner-filtered discovery with optional repository config and no onboarding
PRs. Keep the 40-minute run deadline below the installation token lifetime.

Use an on-disk rebuildable cache and ephemeral clones. Keep Renovate's default
expiry and refresh settings. The move from a shared NFS cache to retained local
storage on `acer` addressed observed tail latency without adding another
service. Keep the old NFS claim for rollback. Local storage has no quota or
failover guarantee. The dedicated QNAP claim is a separate capacity and
recovery option.

Use file-backed credentials from SSM via External Secrets. The one-time
companion workflow used a temporary exact-scope OIDC role to populate the two
parameters. Capture the SSM versions and Ready projection, then retire the
role. The existing App lacks repository Administration read. A historical
auto-merge demonstrates current grants can work with rulesets. Verify effective
policy at the first write-enabled run, particularly for private repositories or
overrides that rely on legacy branch protection. [Permission decision](https://github.com/Stuhlmuller/homelab/pull/1453)

## Recorded verification

- **Credential transfer and retirement.** Both SecureStrings reached version
  2 and the ExternalSecret refreshed Ready. A private plan removed only the
  temporary role and policy. IAM confirmed the role absent and a fresh
  full-unit plan was a no-op.
  [Transfer run](https://github.com/Stuhlmuller/renovate/actions/runs/39196912858)
  [Operator receipt](../../operator-infrastructure.md#renovate-app-credential-transfer-and-role-retirement)
- **Owner coverage and existing PR identity.** The October 27 public aggregate
  recorded 18 owned repositories, nine eligible and nine archived. Two dry
  runs each finished nine of nine. The restricted comparison matched 16 of
  16 distinct existing PR update pairs. Installation-token enumeration,
  effective repository overrides and new-proposal parity remained open.
  An earlier inventory found eight eligible. A credential-free fixture proved
  config-free add/remove behavior for a synthetic ownership change.
- **Cache hit and refresh.** Two distinct scheduled Pods hit the same public
  canary key on the same bound claim. After the protected v0.0.2 release, the
  later dry run refreshed the key and selected the new proposal. Companion
  and config cleanup removed the temporary canary and log remap. The result
  covers that key and storage path.
  [Companion cleanup](https://github.com/Stuhlmuller/renovate/pull/53) ·
  [Runtime cleanup](https://github.com/Stuhlmuller/homelab/pull/1579)
- **Alerts and recovery.** One Job logged three Docker lookup errors for one
  repository and exited 1 despite its final repository summary. Failed-Job
  and incomplete-cycle alerts fired and the next slot recovered. A separate
  missed-slot drill alerted at 03:20:47 UTC and a restored 04:00 UTC Job
  completed successfully. The logs attributed the error to the repository.
  [Fault](https://github.com/Stuhlmuller/homelab/pull/1459) ·
  [Recovery](https://github.com/Stuhlmuller/homelab/pull/1460)
- **Local-cache rollout.** Both Argo Applications synced at the merged
  revision. Read-only checks verified exact PV/PVC binding, the retained old
  claim, and the initializer's real ownership change. Two distinct October 30
  Pods on `acer` each processed nine of nine discovered repositories with
  zero errors or mutex markers. Runtime was 304/267 seconds versus
  1,679/1,566 on the sampled NFS runs. Cleanup fell from about 518/415 to
  13/14 seconds, including a populated run that removed 607 orphaned contents.
  Storage and node placement changed together. The mutex holder and isolated
  NFS contribution remain unknown.
  [Local-cache change](https://github.com/Stuhlmuller/homelab/pull/1755)
- **Cache-failure fixtures.** Credential-free fixtures cover recovery from
  missing and malformed entries and stopping before GitHub access on a
  failed cache write probe. Capacity or corruption recovery of the live
  dedicated NAS claim still needs scheduled Job evidence.

The October 21–25 legacy scheduled failures left no successful contemporaneous
new-proposal baseline for the October 27 inventory. The companion workflow was
still active when checked on December 13, 2026, and its five latest listed
runs had failed. That observation establishes the workflow state, while the
cluster config establishes dry-run intent. Neither establishes a recent
successful writer. [Companion workflow history](https://github.com/Stuhlmuller/renovate/actions/workflows/renovate.yml)

The [original migration records](https://github.com/Stuhlmuller/homelab/tree/33f38517/specs/004-run-renovate-in-cluster)
retain the dated logs inventory, Job and Pod identifiers, comparison
measurements, implementation decisions, and acceptance contracts at a fixed
revision. Keep any subsequent accepted evidence and open decisions here.

## Remaining verification

1. **Close parity and storage acceptance.** Compare owner and App coverage
   including forks, private and config-free repositories, archive skips,
   effective overrides, new proposal or policy deferral, and registry
   outcomes. Verify Docker lookup success through the
   [scoped Harbor registry route](../../../openwiki/operations/harbor-oci.md#renovate-docker-lookup-gap-2026-10-19-utc).
   Exercise missing, corrupt, and full-cache recovery with the
   declared backing storage and prove the next scheduled run recovers. A
   successful isolated tmpfs drill or a faster run cannot establish that
   recovery. Keep the first real owner add/remove transition as a follow-up
   until observed.
2. **Transfer writer ownership.** After full parity, remove the entire old
   companion workflow through a PR and verify all scheduled and manual runs
   have drained, including queued, pending, requested, and waiting runs.
   Run the guarded companion `scripts/retire-renovate-actions-key.py` at
   current reviewed `main`. Its receipt must show both transferred
   SecureStrings beyond the placeholders, a later Ready ExternalSecret,
   absence of a same-name organization or environment key, repository key
   absent, and zero nonterminal legacy runs. Repeat if companion `main`
   changes. Historical workflow runs can still be rerun from their original
   revision. Enable writes through a separate reviewed GitOps change only
   after the receipt. Verify a scheduled eligible proposal or timestamped
   policy deferral, existing App identity, effective merge policy and no
   overlap. Record the interval with no writer.
3. **Measure seven healthy days.** Verify `acer` is Ready with at least
   80 GiB free, the separate 64 GiB ledger has the expected binding,
   and the ownership initializer succeeded with UID 12021 and mode 0700.
   Use the reviewed [acceptance tool](../../../scripts/renovate-acceptance-review.py)
   to seed a preregistered sample spanning each active datasource and
   public/private inputs when present. Retire the one-shot input Secret
   after the inventory Job succeeds. The read-only observer polls every
   15 minutes with separate credentials and no production cache access.
   Join private last-absent/first-present timestamps to PR or explicit
   deferral evidence. Use the conservative last-absent bound. Deduplicate
   the same datasource, registry, package and version across repositories,
   count missing eligible outcomes, and report outages and ambiguous
   intervals. Fewer than ten eligible natural releases, node loss, or
   unproven observation slots can leave the result inconclusive. Report
   the public canary separately. Demonstrate 95% of hourly starts within
   15 minutes, zero overlap, and 95% of eligible sampled releases proposed
   or deferred within four hours. Publish only aggregates.
4. **Retire acceptance artifacts.** After aggregate review, remove the
   reporter patch, drain reporting Jobs and suspend the observer suite.
   Use the declared cleanup Job to erase the ledger and verify the retained
   local path is empty. Retire the dedicated Jobs, CronJobs, network and RBAC
   resources, storage and projected acceptance Secret through GitOps.
   Obtain owner authorization for deletion of the dedicated GitHub App,
   verify its installation is absent, and use a reviewed SSM plan to remove
   only the two acceptance parameters. Preserve production App and SSM
   access. Move this plan under `completed/` once the migration outcome is
   established and keep the operating instructions in the runbook.
