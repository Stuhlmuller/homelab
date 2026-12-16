---
type: runbook
title: "Kagent PostgreSQL retained storage preparation"
description: "Retained QNAP NFSv4.1 writer and isolated recovery claims, with worker containment and data-preserving activation gates."
tags: [kagent, postgresql, storage, recovery]
---

# Kagent PostgreSQL retained storage preparation

The [platform-storage root](../../clusters/homelab/platform/storage/kustomization.yaml)
includes the [Kagent profile](../../clusters/homelab/platform/storage/kagent-postgres-nfs41/kustomization.yaml).
Argo manages two retained claims and an isolated recovery namespace with its
own quota, tokenless service account and default-deny policy. There is no
consumer in this profile. The original database is held at zero replicas after
the [offline handoff](../../docs/kagent.md#offline-source-handoff).
Restoring its old replica count alone would start an empty database.
Track the rollout in [#2467](https://github.com/Stuhlmuller/homelab/issues/2467)
and keep volume identities, backup versions and database results private.

The [homelab AppProject](../../clusters/homelab/argocd/self-management/appproject.yaml)
must allow the in-cluster destination `kagent-postgres-recovery` before first
sync. Verify the reviewed `argocd-self-management` revision and check for
conflicts at both claim names. After sync, verify `platform-storage` is Synced
and Healthy at the intended revision. Compare the previous bindings and check
the two new volumes below before mounting either claim.

On a fresh installation, verify the [Kagent namespace](../../clusters/homelab/apps/kagent/identity.yaml)
has reconciled from its own Application. Within `platform-storage`, the
recovery namespace precedes wave 0. Wave 0 includes the quota, default-deny
policy, StorageClass and provisioner Application. Both claims use wave 1 so
they cannot block creation of their prerequisites. Check the provisioner
leader and actual bindings even after the Application is Healthy.

If provisioning fails, stop before mounting or starting any writer. Preserve
the namespace, destination, both claims and all backing data. Correct the
provisioning fault through Git. Do not prune or recreate the claims. The
source needs no switchback while both claims have no consumers.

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
   archive. Use UID/GID 65534 for the isolated probe and restore because the
   [QNAP export](../../docs/storage-nfs.md) maps all writes to the guest account.
   Verify a newly created private directory has that owner and mode 0700 on
   both workers before initializing PostgreSQL. Stop if ownership differs.
   Preserve the existing source Pod identity and NAS export rules.
   Require tokenless execution, dropped capabilities,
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
   a live backup or S3-prefix authorization. Keep the original database alive
   through verification of the final recovery point.
5. Before activating the target writer, separately review safe ownership,
   persistent single-writer startup and locking, client fencing, capacity,
   credential projection and scoped network policies, backup schedule,
   post-write rollback and application acceptance. Keep this storage-only
   preparation independent of Cilium activation. Fence UI, adapters,
   publishers, controllers and agents before final capture; never stop the
   source PostgreSQL before a verified independent recovery copy exists.

## Client maintenance during the network cutover

Before merging the client hold, record the synced Application spec and
revision privately. Check the existing source Pod UID, restart count and
`emptyDir`. Verify the last independent backup and a tested recovery path.
Pause automated sync for this Application only. Keep it held while
reconciling one resource at a time from reviewed main. Stop on drift or
if the source Pod changes.

1. Wait for any publication in progress to complete. Stop the
   [PR publisher](../../clusters/homelab/apps/kagent/pr-resolver.yaml)
   in `automation`, then the [alert adapter](../../clusters/homelab/apps/kagent/alert-adapter.yaml)
   and [UI](../../clusters/homelab/apps/kagent/values.yaml) in `kagent`.
   Check zero replicas and no Pods after each selective sync. Leave
   monitoring, routes, credentials and the rest of GitOps intact.
2. With the controller running, reconcile the resolver Agent, then the
   [assistant](../../clusters/homelab/apps/kagent/agent.yaml). For each,
   verify the Agent accepts zero replicas, its owned Deployment has
   converged and its Pods are absent. If the controller restores replicas,
   stop and investigate. Never patch the generated Deployment.
3. Keep PostgreSQL and the controller at one replica in this phase.
   Verify all five clients remain stopped through a fresh comparison.
   Restore the saved sync settings after validating the Application
   identity, exact desired revision and absence of unrelated changes.
   The client hold alone cannot establish a database writer fence.

### Controller maintenance

After all five clients have stopped, reconcile the separate
[controller hold](../../clusters/homelab/apps/kagent/values.yaml) from reviewed
main. Expect zero controller replicas and no remaining controller Pod. Stop if
the original database Pod changes, restarts or gains another client. Leave
its Deployment at one replica. Run this read-only check on that exact Pod
before and after capturing the final backup. Expect zero on both checks.

```sh
kubectl -n kagent exec "$pod" -c postgres -- psql -X -w -U kagent -d kagent \
  -v ON_ERROR_STOP=1 -Atc "SELECT count(*) FROM pg_stat_activity
    WHERE datname = current_database() AND pid <> pg_backend_pid()
    AND backend_type = 'client backend';"
```

Repeat the [offsite and restore checks](../../docs/kagent.md#offline-backup-and-restore-support).
Record the exact recovery point privately. Do not replace the database Pod
before verifying the independent copy and isolated restore.

For rollback before any target write, confirm the original Pod still
owns the verified database. Restore the controller first if needed.
Reverse the client hold through review, one resource at a time, and check
agent readiness, private UI, adapter and publisher health. After target
writes, use the [writer recovery procedure](kagent-qnap-writer.md).

## Source validation

```sh
kubectl kustomize clusters/homelab/platform/storage
kubectl kustomize clusters/homelab/platform/storage/kagent-postgres-nfs41
python3 -I scripts/ci/openwiki-check.py
python3 -I scripts/ci/application-backup-test.py
python3 -I scripts/ci/application-backup-restore-test.py
```

These local checks render declarations and exercise authored synthetic data.
They do not provision volumes or prove QNAP locking, worker containment, live
backup, application startup or recovery acceptance. The declared offline and
Conftest entry points remain the delivery gates.
