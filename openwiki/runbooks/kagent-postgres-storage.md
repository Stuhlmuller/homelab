---
type: runbook
title: "Kagent PostgreSQL retained storage preparation"
description: "Inactive QNAP NFSv4.1 writer and isolated recovery claims, with worker containment and data-preserving activation gates."
tags: [kagent, postgresql, storage, recovery]
---

# Kagent PostgreSQL retained storage preparation

The standalone [storage profile](../../clusters/homelab/platform/storage/kagent-postgres-nfs41/kustomization.yaml)
remains outside all active Kustomizations and Applications. It declares
storage and a recovery boundary, without a Pod, Job, Service, Secret, production
Deployment change or local-storage fallback. Do not apply it as an ad hoc
migration. Later activation must connect the maintained profile through reviewed
GitOps and satisfy the gates below. Issue [#2467](https://github.com/Stuhlmuller/homelab/issues/2467)
tracks the rollout. Keep private evidence outside Git.

The [homelab AppProject](../../clusters/homelab/argocd/self-management/appproject.yaml)
permits the in-cluster destination `kagent-postgres-recovery` for this
boundary. Before referencing the profile from `platform-storage`, verify
`argocd-self-management` has synced the reviewed revision, that this single
destination was added, and that there are no existing claims at either name.
This permission creates no Namespace or volume on its own. To roll back before
activation, revert the destination. After activation, preserve the destination
until all retained resources have an independently verified management path.

## Volume identities and isolation

| Claim | Namespace | Purpose |
| --- | --- | --- |
| `kagent-postgres-data-nfs41` | `kagent` | Retained future single-writer target; no consumer |
| `kagent-postgres-restore-nfs41` | `kagent-postgres-recovery` | Independent retained restore and locking scratch |

Both request 5Gi from the existing
[`qnap-nfs41-retain`](../../clusters/homelab/platform/storage/qnap-nfs41-retain.yaml)
class: `Retain`, `nfsvers=4.1`, `hard`, `local_lock=none` and archive-on-delete.
Neither prebinds a PV, clones existing data, specifies a NAS directory, or reuses
an existing claim. Require the provisioner to create fresh distinct directories.
Before writing, record each PVC UID, PV UID/name, claimRef UID, NFS server/path
and effective mount. Reject any reused, equal, nested or aliased target/scratch
path, source data directory, or existing workload directory. Keep evidence private.

The target is `ReadWriteOnce`; this does not fence a second Pod on the same node.
The scratch is `ReadWriteMany` to permit two bounded probes to prove remote
locking across workers. Neither access mode proves PostgreSQL single-writer
safety. Preserve both claims, their PVs and backing directories after failures.
Never delete the source Pod to make room: its current
[`emptyDir`](../../clusters/homelab/apps/kagent/postgres.yaml) contains the database.

The recovery namespace has restricted Pod Security, no ambient enrollment,
deny-all ingress/egress, a tokenless ServiceAccount and no RBAC grants. Its quota
allows at most two Pods, one PVC, 1 CPU/1Gi requested and 2 CPUs/2Gi limited.
The 5Gi storage quota bounds declarations; the NFS provisioner does **not** reserve
or enforce physical space. Inspect actual NAS free capacity and growth headroom.
The profile creates no credential or archive-transfer path.

## Gates before real data or a writer

1. Qualify the current QNAP baseline; no prolonged reliability wait. Require
   each mounted volume to have exactly one effective NFSv4.1 hard mount with
   `local_lock=none`, remote locking, and no `soft`, `nolock` or local fallback.
   Verify fresh volume identity before even creating a test directory. Use only
   the scratch for synthetic integrity, fsync/WAL durability, cross-worker
   lock exclusion, interrupted-write recovery and exclusive writer handoff.
   Test worker `zimaboard-0`, then `zimaboard-1`, one database writer at a time.
   Retain the source if any workload requirement fails; record the failed gate.
2. Before launching PostgreSQL on either worker, compare its materialized
   `profiles/media-postgres-unix-only.json` with the existing
   [Talos profile](../../clusters/homelab/talos/patches/media-postgres-seccomp.yaml).
   Follow the [profile verification and kernel-proof procedure](../../docs/storage-nfs.md).
   Prove AF_UNIX works and AF_INET/AF_INET6 creation fails under that Localhost
   seccomp profile on **each** worker. Do not substitute RuntimeDefault or a
   socket-only PostgreSQL configuration for kernel containment. Any missing
   profile requires separate reviewed Talos delivery before use.
3. A real-data restore must run in the recovery namespace, on one qualified
   worker at a time, with only its scratch claim and the selected verified
   archive. Require tokenless execution as UID/GID 10001, dropped capabilities,
   no privilege escalation, read-only root, no host namespaces/mounts, no
   production credentials or PVCs, and no inherited network descriptors.
   Bound requests/limits within the quota. Start PostgreSQL with
   `listen_addresses=''` and a private Unix socket. Suppress confidential SQL,
   archive and database output from shared logs and termination messages.
   Default-deny policy alone does not prove containment before Cilium enforcement.
4. Use the existing [Kagent backup contract](../../docs/kagent.md#offline-backup-and-restore-support)
   and [application recovery tooling](../../scripts/application-backup.py):
   PostgreSQL-native `globals.sql` without role passwords and full custom-format
   `kagent.dump`, plus checksums. `prepare`, `publish` and `retrieve --app kagent`
   already support this set. Downloader and approved offsite credentials stay
   outside the isolated restore. Prove exact S3 object/version retrieval, hash
   matches and full installed schema, migration, ownership and private
   relationship/checkpoint comparisons. Synthetic fixtures do not establish
   a live backup or S3-prefix authorization. Keep the original database alive.
5. Before activating the target writer, separately review safe ownership,
   persistent single-writer startup and locking, client fencing, capacity,
   credential projection and scoped network policies, backup schedule,
   post-write rollback and application acceptance. Keep this storage-only
   preparation independent of Cilium activation. Fence UI, adapters,
   publishers, controllers and agents before final capture; never stop the
   source PostgreSQL before a verified independent recovery copy exists.

## Source validation

```sh
kubectl kustomize clusters/homelab/platform/storage/kagent-postgres-nfs41
python3 -I scripts/ci/openwiki-check.py
python3 -I scripts/ci/application-backup-test.py
python3 -I scripts/ci/application-backup-restore-test.py
```

These local checks render declarations and exercise authored synthetic data.
They do not provision volumes or prove QNAP locking, worker containment, live
backup, application startup or recovery acceptance. The declared offline and
Conftest entry points remain the delivery gates.
