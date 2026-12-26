---
type: runbook
title: "Talos Control-Plane Maintenance"
description: "Authenticated Talos maintenance, etcd snapshot integrity, macOS backup scheduling, retention, offsite publication, and recovery limits."
tags: ["runbook", "talos", "maintenance"]
sources:
  - id: openwiki-source-827cecf9eca9139ac8e7367a
    resource: repo://clusters/homelab/apps/langfuse/values.yaml
  - id: openwiki-source-5eb041b69ecfffa36cf7ffbb
    resource: repo://clusters/homelab/apps/n8n/values.yaml
  - id: openwiki-source-4d2fadfab8ad487c08b7b73c
    resource: repo://IaC/terragrunt-catalog/units/live/argocd-control-plane/terragrunt.hcl
  - id: openwiki-source-e784d7ab9b51fa7390780719
    resource: repo://scripts/ci/etcd-offline-restore-check-test.py
generated: { by: "codex", at: "2026-12-26T05:18:26.107Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T06:10:05.694Z
---

# Talos Control-Plane Maintenance

Canonical runbook: [`openwiki/guides/talos-control-plane-maintenance.md`](../guides/talos-control-plane-maintenance.md)

Separate historical patch audits from current recovery evidence. The
[offline restore tests](../../scripts/ci/etcd-offline-restore-check-test.py)
check source preservation and reject inconsistent metadata before publication.
They do not start a control plane. The former upgrade dispatch is retired.

The incident-specific November 2 worker helper and its fixtures have been
removed. That cleanup does not establish incident recovery; current incidents
need fresh evidence and the maintained [maintenance runbook](../guides/talos-control-plane-maintenance.md).

Live validation on 2026-09-07 UTC saved private off-node snapshots with Talos
`v1.11.3`; embedded and full-file checksum checks passed. The separately
[validated offline restore](../operations/etcd-offline-restore-validation.md)
preserved one post-upgrade snapshot's revision and MVCC key count. That
database check did not start a control plane or verify an offsite copy.
The first scheduled snapshot separately passed
[manual S3 publication and retrieval](../operations/etcd-offsite-publication.md)
of exact versions with independent checksum checks. That downloaded copy has
not undergone a database restore.

Render and validate Talos configuration before applying it. Use
`talosctl validate --mode metal --strict`, authenticated access after bootstrap,
and repository-owned patches for control-plane changes.
Emergency recovery does not permit live machineconfig edits followed by
backfilling; use the validated patch workflow first.
Use mutual TLS and the [direct Talos endpoint](../guides/talos-control-plane-maintenance.md#operator-talos-access)
from the LAN. Off-LAN use requires an approved and accepted Tailscale subnet
route plus an authenticated Talos check on the client. The protected CI
Kubernetes proxy has separate credentials and serves Kubernetes requests.

For remote ZimaBoard recovery, the canonical runbook maps each worker to its
Talos address and uses authenticated `talosctl reboot`; reboot one worker at a
time only from a healthy cluster, verify node and cluster-wide workload
readiness, and never fall back to `--insecure`.
The control-plane issuer cutover also requires an explicit all-node Ready wait
before rebooting the sole control-plane node.
After Acer returns, defer the global Pod gate only for verified old-issuer CNI
failures: reboot `zimaboard-2`, `zimaboard-1`, then `zimaboard-0`, require
target-local Pod readiness after each, and restore the global gate after the
last worker. Before each reboot, require the full node/Talos/etcd preflight and
allowlist every unready Pod only after its failure is positively traced to an
old-issuer CNI authorization error on an unrebooted worker. Rebuild the
UID-and-node-bound exact allowlist at every step; any missing, stale,
duplicate, or unlisted entry stops the sequence. A fixed worker-name mapping
and fail-closed checks require every non-dashboard Talos service to report
running and healthy before reboot. This exception does not apply to unrelated
degraded workloads.

The 2026-09-02 issuer incident has a narrower stalled-worker recovery. Stale
CNI authentication caused Pod churn, then memory, eMMC, and NFS pressure wedged
the `zimaboard-1` kubelet. `zimaboard-2` showed severe pressure and a concurrent
kubelet stall, but its exact cause is unverified. Acer and `zimaboard-0` stayed
healthy. Because API-deleted NFS Pods may still execute, the worker reboot is
writer fencing. After validating the healthy cluster, preserve but stop the
known Cordium Workspace `v64` through its native lifecycle API; `ws-v64` is its
generated Kubernetes name. Reject an ephemeral Workspace, prove the exact PVC
remains bound, require its ConfigMap, Service, and Deployment to disappear,
and allow only zero-replica controller remnants or deleting Pods. Then recover
`zimaboard-1` once and require a new boot ID, fresh lease, healthy services and
Pods, no fresh issuer errors, and 31 clean one-minute pressure samples before
recovering `zimaboard-2`. A timeout permits physical power only
after the same boot ID and healthy remainder of the cluster are revalidated;
never submit a second remote reboot. Keep `zimaboard-0` running when healthy.
The required 30-minute soak checks each minute for over 20% available memory,
no blocked processes, less than 1% full memory or I/O stall time over avg60,
no Pod replacement, container-set change, restart or OOM growth, and no active
Cordium workspace on `zimaboard-1`. This duration covers the incident's
observed 18–30 minute failure lag.

On 2026-10-10, `zimaboard-2` twice lost kubelet heartbeats under memory and
I/O pressure. During the first stall an Argo CD application controller used
about 658 MiB and NFS-backed n8n PostgreSQL and NOFX Pods were still bound to
the node, so the no-PVC remote-reboot exception below did not apply. Talos
became unreachable; a physical power-cycle of that exact worker restored it.
The second stall followed a Langfuse worker of about 495 MiB landing beside a
634 MiB Argo controller. Kubernetes later moved the heavy Pods and kubelet
recovered without another manual mutation. The repository excludes this
undersized worker from Argo CD components and the Langfuse worker through
required node affinity. Verify the deployed Helm release, Argo Application,
Pod nodes and node pressure before treating that mitigation as live. The
[Argo reconciliation incident](../guides/argocd-node-pressure-2026-10-10.md)
records the second stall's exact timeline.

The [n8n controller](../../clusters/homelab/apps/n8n/values.yaml) prefers
`zimaboard-1` with weight 100. The scheduler can still place it on another
worker. Compare the 768 MiB request and 2 GiB limit with current allocatable
memory and observed peaks before maintenance. Check the webhook route before
a Recreate rollout because startup can register active hooks.

The earlier capacity review measured requests at 82% of allocatable memory
on `zimaboard-1` and limits at 627%. That workload mix included retired
services. Measure current pressure before changing resource budgets.

The canonical runbook also owns the dated 2026-08-25 corrupt-object recovery.
That recovery is exact-key and snapshot-first, with a Talos snapshot-restore
rollback; do not generalize it into a routine etcd mutation path.

## Staged Enterprise platform maintenance

The standalone upgrade and canary dispatch has been retired.

See [Cluster Topology](../architecture/cluster-topology.md) and [Validation](validation.md).
