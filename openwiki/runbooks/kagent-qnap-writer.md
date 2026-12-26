---
type: runbook
title: "Kagent QNAP PostgreSQL writer"
description: "Inactive single-writer component, independent seed approvals, POSIX exclusion and physically fenced recovery."
tags: [kagent, postgresql, storage, recovery]
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T06:36:40.477Z
sources:
  - id: openwiki-source-41738fe6f6e5509f8b21ebde
    resource: repo://clusters/homelab/platform/storage/kagent-postgres-nfs41/kustomization.yaml
generated: { by: "codex", at: "2026-12-26T06:36:40.477Z" }
---

# Kagent QNAP PostgreSQL writer
> **Retired.** Preserve the two offline QNAP claims and existing backups. The procedures below describe the former deployment and require the archived revision. Do not resume writers.


The [writer component](https://github.com/Stuhlmuller/homelab/blob/c72c83fcbd0dc7661fcc54a45ba5343f1abd1aa5/clusters/homelab/apps/kagent/qnap-writer/kustomization.yaml)
is not referenced by the active Kagent base. It adds a distinct headless Service,
tokenless writer ServiceAccount, PDB, network controls and a stable
startup-guard ConfigMap. It excludes the new database from the general
same-namespace ingress policy. Only the controller and backup service accounts
can use its database port through the mesh. The [database chart](https://github.com/Stuhlmuller/homelab/blob/c72c83fcbd0dc7661fcc54a45ba5343f1abd1aa5/clusters/homelab/apps/kagent/database-chart/Chart.yaml)
renders no writer by default. `writer.enabled=true` requires an explicitly
supplied digest-pinned Harbor mirror PostgreSQL **18 bookworm** `image.ref`;
the staged StatefulSet still has zero replicas. There is no automatic switch,
data transfer, initialization, ownership repair, backup schedule or credential
projection. The original PostgreSQL Deployment, template and Service remain
unchanged. Current clients never select the new writer labels or Service.

## Prerequisites and independent approval

Use the retained `kagent/kagent-postgres-data-nfs41` target from the
[storage preparation](kagent-postgres-storage.md). Verify it is independent of
the live database and restore scratch, with adequate physical NAS capacity.
Do not reuse a source or scratch directory. Prove the pinned image's Perl
modules, Linux amd64 POSIX-lock ABI and guard behavior on isolated synthetic
storage before real data. Local tests are not this image or QNAP proof.

Only after verified offsite backup, isolated restore, complete data comparisons,
capacity and physical fencing, an authorized operator may seed the target and
create an **immutable nonsecret** ConfigMap `kagent-postgres-qnap-approval` in
`kagent`. It is not produced by Git or this component. Its `contract.json` must
contain exactly these fields:

| Field | Required value |
| --- | --- |
| `format`, `state` | `kagent-postgres-qnap-v1`, `approved` |
| `approval_id`, `fence_id` | New UUIDs identifying the reviewed approval and physical-fencing evidence |
| `pvc_uid`, `pv_uid` | Independently verified target binding UIDs |
| `volume_id` | Unique UUID for this target's private volume marker |
| `system_identifier` | Decimal PostgreSQL system identifier of the **seeded target** |
| `nfs_source` | Exact effective target NFS server/export path |
| `seed_sha256` | SHA-256 of the verified private seed/recovery receipt |

Keep identifiers, paths, evidence and approval contents outside Git. These are
not credentials. The tokenless guard cannot query Kubernetes bindings or prove
physical fencing: the operator independently verifies them before issuing this
contract. A copied marker alone is not approval. Missing approval blocks startup.

The mount root must be the reviewed writable NFS directory owned by
`65534:65534`; its provisioner/export mode is preserved and need not be `0700`.
The private children `.kagent-qnap`, `18`, `18/docker` and PostgreSQL's
`global`, `pg_wal`, `pg_tblspc` directories must be owned by `65534:65534` with
mode `0700`. Seed `.kagent-qnap/approved.json` with the exact contract and an
empty `.kagent-qnap/writer.lock`, each single-link regular file mode `0600`.
`PG_VERSION` must be `18`; `pg_control` must have the expected identifier and
clean `shut down` state. The three PostgreSQL configuration files must be
private owned single-link files too. The command fixes the data/config/HBA/ident
paths, preventing configuration from redirecting the writer to another cluster.
External tablespaces, symlinks at checked paths, backup/recovery markers,
an existing `postmaster.pid`, active marker or an
unseeded directory block startup. The official image initialization entrypoint
is never invoked; `initdb` is never a fallback.
Absence requires a successful `lstat` absence result with `ENOENT`; permission,
I/O and non-directory errors are not treated as missing markers.

The guard requires exactly one writable NFSv4.1 mount at `/var/lib/postgresql`,
the approved source, `hard` and `local_lock=none`, without `soft`, `nolock`,
local-only locking or nested/subpath mounts. No fsGroup/chown operation rewrites
the NFS data. Verify the guard ConfigMap bytes against reviewed source before
activation; its stable name does not independently trigger a Pod rollout.

## Writer lifetime and recovery

The [supervisor](https://github.com/Stuhlmuller/homelab/blob/c72c83fcbd0dc7661fcc54a45ba5343f1abd1aa5/clusters/homelab/apps/kagent/qnap-writer/writer.pl) acquires
a nonblocking inter-worker POSIX record lock on the existing lock inode. It
creates and syncs a durable `active.json` before starting PostgreSQL, and keeps
the lock open in the parent until the server exits. Never replace or unlink the
lock file: doing so permits different processes to lock different inodes.

SIGTERM/SIGINT to the supervisor sends PostgreSQL SIGINT for a fast, orderly
shutdown. It waits for the child and rechecks clean control state and identity
before removing its own active marker and releasing the lock. There is no
shutdown timeout that silently releases ownership; a hard-mount I/O stall can
outlast Kubernetes' 120-second termination grace. Forced termination leaves the
marker, and startup fails closed. Supervisor SIGKILL can leave an orphan server
after its POSIX lock is released; `active.json` and `postmaster.pid` prevent an
automatic new writer even if the lock is obtainable.
Startup explicitly fixes `fsync=on`, `synchronous_commit=on` and
`full_page_writes=on`. PostgreSQL output and control-command errors are not
forwarded to shared logs; the supervisor emits only a fixed blocked message.
Use aggregate health and an approved private diagnostic path when investigating
failure. Kernel/NAS write durability still requires the storage qualification.

The StatefulSet tolerates not-ready/unreachable node taints indefinitely and its
PDB requires one available writer. These preserve ownership, not availability.
Do not force-delete a lost-node Pod or clear either guard based only on API
NotReady, an expired lease, a free lock, failed ping or NFS connectivity. Prove
the old process and node cannot access the volume, record physical fencing,
recover and verify the cluster in isolation, then issue a fresh approval/fence
identity and matching marker through the operator recovery procedure. Only then
may an operator clear stale active/PID files. Do not delete valid database state.

After the first accepted write, the old database copy is stale. Rollback must
preserve/recover the new committed state; changing the Service back alone is
not rollback. Retain both volumes, all backups and the private acceptance record.

## Network and activation boundary

The writer stays ambient-enrolled with strict mTLS. An explicit Istio DENY
overrides broader namespace ALLOW rules: only `kagent-controller` and
`kagent-postgres-backup` identities in `kagent` may reach destination port 5432.
The NetworkPolicy admits their labeled Pods over HBONE 15008 and grants no
egress. No alternate plaintext 5432 network-policy grant is added. Verify these
controls on a policy-enforcing primary network before activation; Flannel alone
does not enforce Kubernetes NetworkPolicy. The backup component owns
`kagent-postgres-backup` and its credential projection. This component adds only
its same-namespace egress grant to the QNAP writer over HBONE 15008. Original
database/DNS grants and the capture target stay unchanged. The writer component
alone does not authorize or schedule capture.

Before a later reviewed activation, verify worker placement/capacity, guard
failure cases, two-worker lock exclusion, orphan recovery and graceful shutdown
using the admitted exact image. Preserve existing clients while exercising the
separate Service. Keep the source writer fenced through final capture and
comparison. The component does not authorize client cutover or an automatic
node-loss takeover.

Offline validation:

Rendered Checkov and existing policy checks remain required delivery gates.
Synthetic digest references used only for rendering are not admitted images.
