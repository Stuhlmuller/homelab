---
type: operation
title: "OpenClaw Runtime State"
description: "OpenClaw local SQLite and NFS ownership, Talos subPath mount failures, identity locks, backup checks, and recovery limits."
tags: ["operations", "openclaw", "storage"]
---

# OpenClaw Runtime State

The legacy gateway is stopped and its backup CronJob is suspended. The
retained `openclaw` NFS claim holds configuration, workspace, archived
transcripts and historical SQLite snapshots. A separate NAS claim stages the
retirement archive. The retirement reader mounts the original NAS claim and
three local claims read-only. Those local PVs share one host path tree on
`zimaboard-1` and hold runtime files, global state, agent SQLite databases and
native Codex state. Restoring the versioned off-NAS archive into separate
scratch was verified. The [isolated compatible boot](../evidence/openclaw-enterprise-acceptance.md)
remains unproven.

## Temporary retirement-reader hold

The [retirement reader](../../clusters/homelab/apps/openclaw/retirement-reader.yaml)
is declared at zero replicas for the temporary
[#2467 Cilium capacity window](https://github.com/Stuhlmuller/homelab/issues/2467).
This releases `128Mi` and `25m` of requests on `zimaboard-1` after the Pod
terminates; its physical memory gain must be measured separately. Keep the
legacy gateway stopped and its backup CronJob suspended. Keep all three local
claims, the original `openclaw` NAS claim and `openclaw-retirement-archive`
bound, with their existing contents, retention and access modes intact.

Before stopping this idle reader, check for attached sessions, active
processes and queued or running archive, restore or cache operations. Its
`/private` and `/tmp` share an `emptyDir`. Stop if there are scratch files to
preserve. Require the stopped gateway and backup writer, no other claim
writers and the four read-only source mounts. Match all four PVC and PV
identities against the versioned [off-NAS publication and isolated restore](../evidence/openclaw-enterprise-acceptance.md).
Verify the exact archive version still exists and the private receipt
matches the final digest. Keep version IDs and receipts outside Git.

The [retirement status check](../../scripts/openclaw-retirement-status.py)
reads each mounted root once so the device, inode and owner come from the
same filesystem observation. It also binds the historical application template. The stopped template now
references Harbor at the same digest and has a different assistant checksum.
It fails the historical check even with the original bound volumes. Keep
archive publication, restoration and writer activation blocked until a
reviewed compatibility check reconciles both identities. Preserve the
original evidence and do not substitute a new baseline for a historical one.

After sync, verify zero reader Pods, the five retained bound claims and the
unchanged stopped gateway and backup writer. Retirement status, archive and
cache-transfer tools require one Ready reader and intentionally fail closed
during this hold; do not bypass their checks or start dependent operations.

Resume the reader after the Cilium capacity window closes and before any
dependent operation. Restore only this Deployment to one replica through a
protected PR, first checking `zimaboard-1` has room for its requests, measured
startup demand and current batch/network reservations. Verify GitOps sync,
the Ready reader on `zimaboard-1`, original claim bindings and read-only source
mounts, then capture a fresh retirement-status receipt before resuming an
archive or restore. Preserve `Recreate`, policy and all storage declarations;
resuming the reader does not resume the legacy gateway or backup writer.

## Staged Cilium isolation

The [legacy volume-job overlay](../runbooks/openclaw-cilium-offline.md)
stages tokenless service accounts and Cilium ingress and egress denies for the
reader and runtime backup. The reader streams through Kubernetes exec and the
CI runner handles S3. Both Pods use mounted volumes for data access. The
OpenClaw Argo source still uses the base. Keep the reader at zero replicas and
the backup suspended while switching sources through protected GitOps after
Cilium is verified on the assigned node.

## Direct Mount Identity

Talos kubelet mount namespaces can expose empty overlay directories through
`subPath` even when a host directory contains valid databases. Direct child PVs
mount the existing host directories without `subPath`; bootstrap requires parent
and child views to identify the same database inodes before starting a CLI.
Missing local databases stop startup and require reviewed restoration. Never
silently refill current state from stale NAS data.

The retained bootstrap design verifies the versioned offline backup, database
integrity and mount identity before applying configuration. Its UID-private
Pod-local coordinator keeps identity locks off NFS. Any approved compatible
boot rehearsal must use isolated copies and preserve single-writer ownership.

On 2026-10-06, cleanup-triggered cold starts passed init, database-integrity
and mount-identity gates, but native model-runtime publication repeatedly hit
its 120-second agent-facts deadline during event-loop stalls. The rollout
investigation recorded about 2 GB read and 897 MB written for roughly 204 MB
of databases, including synchronous SQLite snapshot staging. Image and resource
limits were unchanged, configuration was valid, and removed migration guards
had already completed. A retained Codex migration warning coexisted with the
failure; causality is unproven.

The same investigation verified that `/home/node/.cache/openclaw` readonly-v2
snapshots use container overlay, not NFS. Canonical shared and agent databases
use local XFS on `/dev/mmcblk0p4`; only the `/data` root is NFS. Moving that
snapshot cache to `emptyDir` has no demonstrated NFS benefit; no filesystem
change is proposed on this evidence.

Separately, Kubernetes events record two startup-probe kills; one app attempt
ran from 05:09:10 to 05:15:10 UTC before exit 137. The declared startup budget
is now 900 seconds instead of six minutes; readiness and liveness are unchanged.
This removes that premature termination boundary, not the native timeout.
Require actual gateway responsiveness and Pod readiness after deployment.

Source: [OpenClaw runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/openclaw/README.md).
See [OpenClaw bootstrap batching](openclaw-bootstrap-batching.md) for startup timing and configuration gates,
[OpenClaw personal assistant](openclaw-personal-assistant.md) for assistant behavior, and
[Storage And State](../architecture/storage-and-state.md) for backup limits.
