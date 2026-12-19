---
type: reference
title: "Workload isolation and portability"
description: "Track ownership, stage and evidence in [#2467](https://github.com/Stuhlmuller/homelab/issues/2467)."
tags: ['exec-plan', 'planning']
verified:
  - by: openwiki/0.7.0
    at: "2026-12-18T00:00:00.000Z"
---


# Workload isolation and portability

Track ownership, stage and evidence in [#2467](https://github.com/Stuhlmuller/homelab/issues/2467).
Use one live writer and change one workload or node at a time. Keep DNS,
networking, authentication, Harbor, GitOps, monitoring, backups and an
independent operator access route available. Preserve data and original claims.
Temporarily pause nonessential workloads only while capacity requires it. Keep
held workloads inactive and obtain owner approval for any permanent removal.
Use the existing hardware and native controllers. Do not add iSCSI or a
language-package proxy. Keep manual bootstrap and recovery outside CI/CD.

## Inventory and capacity gate

1. At the reviewed `main` revision, compare Git and Terragrunt declarations
   with live Argo Applications, rendered workloads and their running Pods.
   Include system and host-network components, init and ephemeral containers,
   hooks, scheduled Jobs, operators and explicitly held apps. Add the service
   owner, activation state, dependency order and service probes to each record.
2. Record each eligible node's allocatable resources, current physical
   headroom and requested reservations. Account for overlapping backup and
   maintenance Jobs, rollout surge, replacement Pod placement, PDBs,
   affinities and hardware constraints. Measure during representative load and
   check the actual destination before each live change. A scheduling estimate
   alone cannot establish physical fit.
3. For each workload, map its service accounts, actual ingress and egress
   peers, protocols and ports. Include DNS, identity, webhooks, NAS and
   monitoring. Record each image source, Harbor route and reader, release
   channel, sole runtime version owner and prior known-good digest. For each
   writer, record its database and journal mode, claims and mount options,
   archive, restore target and recovered-data checks. Keep raw inventory and
   receipts private. Link sanitized summaries to the issue.
4. If capacity is short, choose the smallest reversible suspension that
   addresses the measured shortage. Verify a current independent backup first,
   then converge the declared pause. Prove the workload stopped, expected
   monitoring changed and claims, backup schedules and critical services
   remain healthy. Recalculate headroom before considering another pause.

[Bazarr](https://github.com/Stuhlmuller/homelab/pull/2563),
[Cleanuparr](https://github.com/Stuhlmuller/homelab/pull/2561) and
[Maintainerr](https://github.com/Stuhlmuller/homelab/pull/2562) released 448 MiB of
scheduler reservations in the [first capacity window](https://github.com/Stuhlmuller/homelab/issues/2467#issuecomment-7710084465). The corrected Cleanuparr
backup path restored all three databases from QNAP and matched logical content.
Maintainerr's isolated QNAP restore passed integrity, foreign-key and row
checks. [Closed WAL backup fix](https://github.com/Stuhlmuller/homelab/pull/2565).

### Capacity holds and recovery

Pausing the [Immich server](https://github.com/Stuhlmuller/homelab/pull/2564)
released 768 MiB after queue, upload and backup checks. PostgreSQL, Valkey,
the library and backups stayed in place. The next two holds,
[Radarr](https://github.com/Stuhlmuller/homelab/pull/2568) and
[Sonarr](https://github.com/Stuhlmuller/homelab/pull/2572), released 192 MiB
each. The six holds released 1,600 MiB of memory requests on `zimaboard-0`.
Compass and the incoming canary consumed 128 MiB and 8 MiB respectively,
leaving a net gain of 1,464 MiB. These figures describe reservations.
Measure physical headroom separately.

On December 14, 2026 the 20:00 UTC run found no underutilized node.
After the Sonarr hold the [20:30 run](https://github.com/Stuhlmuller/homelab/issues/2467#issuecomment-7713298120)
moved the single eligible canary from `zimaboard-1` to `zimaboard-0`.
The replacement kept the same image and passed its probe. The balancing
plugin reported 128 MiB less than the scheduling calculation, which also
includes the Deluge restartable init container. Retain the stricter live
capacity check. A single successful move leaves node-loss capacity unproven.

At 23:00 UTC Renovate and Descheduler ran on separate nodes. During Renovate,
`acer` fell up to 145 MiB short of the 4,192 MiB physical headroom check in
the sampled intervals. The check keeps a full exclusive batch slot available
even when occupied. Repeat it during execution and after completion. Keep the
reservation and avoid using idle measurements alone to enroll more workloads.

Before lifting a hold, check [NAS health](../../storage-nfs.md#check-the-nas-during-the-same-interval),
backup freshness, actual node fit
and room for the next batch and replacement Pod. Restore one application and
its monitors together using the [workload inventory](../../../openwiki/workloads/inventory.md).
Preserve later changes to backup identities and policies. Verify the next
scheduled backup. On Radarr startup check the RSS refresh that overlapped
shutdown and let Radarr reconcile it. Check pending imports against Deluge
before resuming dependent tools. Follow the
[Immich recovery checks](../../../clusters/homelab/apps/immich/README.md#capacity-pause)
for uploads and queued work. Keep previously paused workloads inactive.

Separate permanent retirement from these holds. Crossplane is already at
zero replicas. The empty `live` Argo registration has no workload. Removing
the OpenWiki viewer would release only 16 MiB and retire its public route.
Preserve the wiki, the suspended media upload resources and all recovery data.
Obtain the owner's decision before removing anything.

## Serial rollout and acceptance

Read-only inventory, isolated restore rehearsals and offline policy or image
qualification can run in parallel when they use independent resources.
Serialize live registration, policy, workload, node, storage and eviction
changes. After each merge, verify the exact reconciled revision and convergence
with [the GitOps verifier](../../autonomous-task-lifecycle.md#verify-the-deployed-behavior),
run the functional checks and verify the revision again. Keep the canary
evidence scoped to the workload, node, mount and repository tested.

1. **Portable state.** Use retained QNAP NFSv4.1 targets. The independent
   cross-worker canary established remote locks, sync, rename and interrupted
   rollback-journal recovery. Qualify the workload's actual database and journal
   mode on disposable data, including the writer and failure scenarios it
   requires. Keep the smallest documented local exception where integrity
   cannot be guaranteed and record what would allow its removal. Fence writers,
   restore a fresh backup in isolation, then cut over to the validated copy.
   Compare application data and exercise the service after rescheduling to a
   second node. Prove recovery on each remaining eligible node.
   Test exclusive writer fencing, crash recovery and node loss separately.
   The rollback-journal test does not establish WAL safety.
   Use [application recovery](../../application-recovery.md)
   for the restore contract. Keep the original claim and archive.
2. **Registry and updates.** Use Harbor as the sole steady-state Kubernetes OCI
   source. For each route, prove a fresh authenticated miss, full platform
   pull, scan and repeat pull, and verify findings reach monitoring before
   enrollment. Resolve the latest stable release, including majors, with one
   runtime owner per dependency. Require a verified backup before stateful
   upgrades. Use direct Argo CD Image Updater write-back where supported.
   Use Renovate or a native updater elsewhere under the same contract.
   Only Harbor may contact approved upstream registry destinations. Verify that a
   cold recreate resolves the approved stable channel and runs the immutable
   digest.
   Qualify ordinary GitOps and Terragrunt reconciliation before removing
   workload version pins. They must preserve the sole owner's runtime choice
   without version write-back to Git or Terraform. Prove admission, runtime
   pulls without fallback and direct-registry denial separately. Harbor Core
   has a [verified native write-back example](https://github.com/Stuhlmuller/homelab/issues/2467#issuecomment-7709624371).
   Use the [Harbor runbook](../../harbor-image-mirroring.md) and
   [Image Updater enrollment](../../argocd-image-updater.md#enroll-a-workload)
   for other workloads. Verify the [Compass renderer handoff](https://github.com/Stuhlmuller/homelab/pull/2513)
   in its own window.
3. **Network migration and isolation.** Follow the
   [Cilium checkpoints](../../../clusters/homelab/platform/cilium/README.md).
   Require a passing protected route receipt, qualified secondary address
   range and node fit. Coordinate with the AgentBox owner on the isolated
   acer pilot. Verify the private receipt and temporary reader cleanup
   before the wider rollout. Preserve Multus attachments. Migrate Flannel
   one node at a time and qualify kube-proxy
   replacement separately. Check DNS, API, ingress, NAS and cross-node traffic
   after each step. After endpoint coverage is verified, enforce native per-workload
   Cilium ingress and egress default deny and Istio authorization with strict
   mTLS where supported. Use the workload inventory to stage allow rules
   first. Prove necessary connections and denied same-namespace, cross-namespace,
   direct-IP, alternate-port and external traffic. Document narrowly scoped
   dynamic internet exceptions in Git and verify they cannot reach private
   destinations or bypass registry controls.
4. **Bounded eviction.** Descheduler runs every 30 minutes. Suspend before
   changing storage or enrollment and repeat the live
   [capacity check](../../../scripts/ci/descheduler-release-check.py)
   for scheduled Jobs and every eligible destination before reactivation.
   Include the runner and restartable init containers in the calculation.
   Distinguish a successful cycle with no destination from a verified eviction.
   Keep the one-eviction-per-cycle cap, node fit and PDB enforcement. Enroll only
   verified restart-tolerant and portable workloads. Exclude critical
   infrastructure and active database writers. Verify the replacement Pod
   fits, the service recovers and the next scheduled cycle obeys the limits.
   Follow the [profile runbook](../../../clusters/homelab/apps/descheduler/README.md).

## Stop and recover

Stop at loss of management connectivity, suspected data damage, failed upgrade
or a critical health regression. Retain evidence and recover only the affected
scope. Restore a capacity pause and its monitoring together when measured fit
permits. For state, fence the affected writer and retain both copies. If the new
copy accepted writes, reconcile them or recover from a fresh verified backup
before switching back. Pause a failing image updater and recover the previous
verified digest with the [image recovery procedure](../../application-recovery.md#image-automation-pause-and-recovery-controls).
Use the documented Cilium rollback on the current node and verify management
and workload traffic before touching another. Suspend Descheduler on failed
replacement or health checks.

For cold start or disaster recovery, use the operator LAN and
[onboarding](../../../ONBOARDING.md) with the
[registry recovery procedure](../../harbor-image-mirroring.md#bootstrap-and-recovery).
Inventory missing network, storage, ingress and Harbor dependencies before
opening access. Allow required upstream pulls only for the affected nodes and
duration of manual recovery. Restore Harbor and its data, prove an authenticated
cold pull, reapply the reviewed no-fallback configuration one node at a time
and revoke temporary access. Verify direct pulls fail before reopening
workloads. Keep operator credentials and raw receipts outside Git.

Close the issue after all in-scope workload and node checks pass, temporary
recovery access is revoked and capacity suspensions are resolved. Record
continuing local or internet exceptions with their scope and removal condition.
Move this plan to `docs/exec-plans/completed/` with the acceptance evidence.
