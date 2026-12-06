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
scratch was verified. The [isolated compatible boot](../../docs/evidence/openclaw-enterprise-acceptance.md)
remains unproven.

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
