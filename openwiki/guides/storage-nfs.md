---
type: runbook
title: "NFS Storage"
description: "NFS Storage for the homelab."
tags: [homelab, guides]
sources:
  - id: openwiki-source-586287701f5fb195660044ae
    resource: repo://clusters/homelab/apps/bazarr/values.yaml
  - id: openwiki-source-ad3afa64bb7c2940c7e027a0
    resource: repo://clusters/homelab/apps/deluge/backup-cronjob.yaml
  - id: openwiki-source-dc1c9947098d0808e10cea04
    resource: repo://clusters/homelab/apps/deluge/media-storage.yaml
  - id: openwiki-source-debc152465ad88e8bede1ff7
    resource: repo://clusters/homelab/apps/deluge/prepare-restore-rehearsal.py
  - id: openwiki-source-da0580e7105031c273de370a
    resource: repo://clusters/homelab/apps/deluge/restore-verification.yaml
  - id: openwiki-source-653e94c230cb8a02b742f512
    resource: repo://clusters/homelab/apps/deluge/values.yaml
  - id: openwiki-source-57ae8a9600db5322502dd569
    resource: repo://clusters/homelab/apps/langfuse/backup/backup.yaml
  - id: openwiki-source-7d61bf12236892372d9894ad
    resource: repo://clusters/homelab/apps/langfuse/identity-chart/templates/datastores.yaml
  - id: openwiki-source-3a62d87075f123b82d7e0038
    resource: repo://clusters/homelab/apps/langfuse/identity-chart/templates/local-storage.tpl
  - id: openwiki-source-499e30612cf955b856393a82
    resource: repo://clusters/homelab/apps/litellm/database/storage.yaml
  - id: openwiki-source-6e922ce7182002d7ec94bae1
    resource: repo://clusters/homelab/apps/media-postgres/local-storage.yaml
  - id: openwiki-source-4562f382946d7ff31c02d502
    resource: repo://clusters/homelab/apps/media-postgres/statefulset.yaml
  - id: openwiki-source-6813c0ef0ae86abaeb225df1
    resource: repo://clusters/homelab/apps/media-postgres/verify-restore.sh
  - id: openwiki-source-96ea6d2065ec7eb8d95f3ffc
    resource: repo://clusters/homelab/apps/n8n-postgres/pvc.yaml
  - id: openwiki-source-c96446cc3f9fca597f351531
    resource: repo://clusters/homelab/apps/openclaw/assistant/runtime-storage.py
  - id: openwiki-source-00d374aa17b82a33b8b28024
    resource: repo://clusters/homelab/apps/openclaw/runtime-backup.yaml
  - id: openwiki-source-b26876230e53fd853d7bcbea
    resource: repo://clusters/homelab/apps/openclaw/values.yaml
  - id: openwiki-source-92474bde813160a39df91250
    resource: repo://clusters/homelab/apps/prowlarr/values.yaml
  - id: openwiki-source-388fb95e4f3a9c19fdab4173
    resource: repo://clusters/homelab/apps/radarr/media-storage.yaml
  - id: openwiki-source-3b0a58333ed8fdbb630f45c5
    resource: repo://clusters/homelab/apps/shelfmark/deployment.yaml
  - id: openwiki-source-6d41066c2bd1605a335981ac
    resource: repo://clusters/homelab/apps/sonarr/media-storage.yaml
  - id: openwiki-source-3e203a00323f8ed0fc26d26c
    resource: repo://clusters/homelab/argocd/self-management/renovate-priority.yaml
  - id: openwiki-source-04538005944e7adc2f3ba989
    resource: repo://clusters/homelab/components/postgres-backup-restore/kustomization.yaml
  - id: openwiki-source-c50ee69ce892e92668474b0d
    resource: repo://clusters/homelab/platform/image-policy/backup-ownership.yaml
  - id: openwiki-source-b8e8b7405b7234a1ce62dc56
    resource: repo://clusters/homelab/platform/storage/nfs-subdir-external-provisioner-application.yaml
generated: { by: "codex", at: "2026-12-29T06:22:20.961Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-12-29T06:22:20.961Z
---

# NFS Storage

Stateful apps use the default QNAP-backed NFS StorageClass named `nfs-default`
unless an app-specific exception is documented here. New volumes use NFSv4.1.
Existing PVs keep their recorded mount options, so check the PV before
assuming a claim uses NFSv4.1. The isolated cross-worker storage canary uses the nondefault,
retained `qnap-nfs41-qualification` class with `nfsvers=4.1,hard`.

`media-postgres` is the first database exception: its active PostgreSQL data is
on a static node-local volume on `acer`. The retained NFS claim stores verified
nightly logical backups at 03:00 `America/Los_Angeles` with 14-day retention.
The nominal RPO is 24 hours, but the actual RPO is the age of the newest
verified set and can exceed that.

The Octelium PostgreSQL backup schedule ended with the workload's retirement.
Any retained QNAP archives still depend on the NAS. For approved recovery
from a historical QNAP or S3 set, see
[Retained Octelium archives](application-recovery.md#retained-octelium-archives).

## Langfuse daily backups

Langfuse uses retained single-writer volumes on the Acer SSD for PostgreSQL
(20Gi), Valkey (8Gi) and ClickHouse (100Gi). Check that each
`langfuse-<store>-local` claim mounts XFS on Acer under
`/var/lib/kubelet/langfuse-<store>-local`. Capacity is not a quota. Fresh
directories must be empty, owned by 65534:65534 and mode 0700 before restore.
Keep the original `langfuse-<store>-data` NFS claims offline. They become
stale with the first local write. Loss of Acer stops all three services.

PostgreSQL uses `langfuse-postgres-debian13-local` (20Gi). The server runs
`postgres` directly and requires a restored cluster. Initialize fresh storage
with the matching PostgreSQL major, locale and credentials before restoring.
Keep `langfuse-postgres-local` intact and offline. It becomes stale as soon
as the new writer accepts writes.

The [backup CronJob](../../clusters/homelab/apps/langfuse/backup/backup.yaml)
runs at 19:35 UTC on Acer. Check `kubectl -n langfuse get cronjob langfuse-backup`
and the latest Job. Investigate missed runs, scheduling pressure or restore
failures before relying on the nominal 24-hour recovery point. To repeat
outside the scheduled window with no other run active, use

```sh
kubectl -n langfuse create job "langfuse-check-$(date +%s)" \
  --from=cronjob/langfuse-backup --dry-run=client -o json |
  jq 'del(.metadata.ownerReferences) | .spec.ttlSecondsAfterFinished = 3600' |
  kubectl -n langfuse create -f -
```

Only the CronJob controller may attach a `-backup` or `-restore-verification`
CronJob owner to a Job. Detach manual runs as above so they cannot advance
the scheduled success timestamp. Detached Jobs bypass CronJob concurrency
limits. Leave enough time to finish before the next scheduled run.

Inspect the clickhouse, valkey and backup container logs. A successful
Job restores all three archives in scratch and publishes a timestamped
`langfuse-YYYYMMDDTHHMMSSZ` directory on `langfuse-backup-nfs41`.
It rotates sets older than 14 full days after success. Ignore hidden staging.
These online snapshots are sequential. Reconcile queued work against
database state before restarting workers. Use a fenced copy for cutovers.

**Recover a daily set.** Stop writers as below. Mount the retained QNAP
claim read-only and run `sha256sum -c SHA256SUMS` in one complete set.
Use `database.dump` and `clickhouse.zip` with the restore steps below.
For Valkey, place `dump.rdb` in an empty data directory. Start isolated
with AOF disabled and only a Unix socket. Confirm key counts, enable AOF
with `CONFIG SET appendonly yes` and wait for a successful rewrite in
`INFO persistence`. Stop cleanly, then verify a restart with the production
AOF settings before admitting traffic. Never mix an old AOF with this RDB.

**Manual Langfuse recovery.** Pause Langfuse Argo CD auto-sync, stop web
then worker and verify no app clients remain. Preserve the matching secret
versions, images and S3 objects. Export PostgreSQL with `pg_dump -Fc` as
`langfuse`, run ClickHouse `BACKUP DATABASE default` to a unique ZIP under
its allowed backups directory, and stop Valkey cleanly before copying all of
`/data` including the multipart AOF. Keep a private, checksummed set off
Acer. Verify copies against their sources. Recovery is limited to the last tested
set. Raw events expire from
S3 after 30 days and cannot replace database backups.

Stop existing database writers before changing claims. Restore into empty
volumes with the same pinned images and app clients still stopped. Use
`pg_restore --single-transaction --exit-on-error` into a fresh Langfuse
database, `RESTORE DATABASE default` from the matching ZIP and a complete
Valkey directory copy before startup. Check table and project counts,
event counts and timestamps, AOF integrity, queue persistence and readiness.
Before accepting writes, a failed restore can return to the untouched source
claims. After writes resume, fence again and restore a fresh set to new
volumes. Never revert to stale claims or overwrite the last good copy.
Reconcile Git, restore auto-sync, verify web and worker, then check trace
ingestion and queue errors.

The retained 1Gi `langfuse-migration-recovery` claim stores private recovery
artifacts. Preserve it independently of application rollout and cleanup; it
shares the QNAP failure domain with the original claims. The SSD cutover
set under `acer-3617/` contains `langfuse.pg`, `clickhouse.zip`, `valkey/`
and `SHA256SUMS`. Mount it read-only and run `sha256sum -c SHA256SUMS`
from that directory. Check the AOF manifest on a writable scratch copy.

## Bazel build cache

The [Bazel cache](../../clusters/homelab/apps/public-tunnel/bazel-cache/resources.yaml)
keeps up to 2 GB of reproducible build content on the retained 3 GiB
bazel-cache-data claim in public-tunnel. Use one Recreate writer. The
NFSv4.1 claim has no node affinity. Only the container layer and logs use
node storage, capped at 128 MiB. A cold cache scan took about 19 seconds,
so the startup probe allows three minutes before normal liveness checks.

During qualification a loopback-only instance wrote a test CAS object on
one worker. After it stopped, a second worker read the same bytes using
the production image and UID. After rollout verify the Ready endpoint,
the same object through the public CAS route and denial of unauthenticated
writes. The public status path must remain closed. The Pod template opts
into [Descheduler](../runbooks/descheduler.md#temporary-enrollment-hold).
During enrollment, keep balancing suspended until the replacement has the
same image digest, the same bound claim and a successful CAS read.

Cache objects are disposable and have no backup requirement. For recovery,
stop the writer, retain the old PV and attach a fresh claim. Builds refill
the cache. To revert to local scratch, restore the previous volume and
resource settings while keeping the PVC declared so Argo cannot prune it.

## NAS Configuration

| Setting | Value |
| --- | --- |
| NAS | QNAP TS-451+ |
| NAS address | `10.1.0.2` |
| QTS version at setup | `5.2.9.3451` |
| Storage pool | `Storage Pool 1` |
| Pool layout | RAID 5 across four 2 TB disks |
| Snapshot reserve | 10% |
| Kubernetes volume | `Homelab (System)` |
| Kubernetes shared folder | `homelab` |
| NFS export path | `/homelab` |
| Media shared folder | `Media` |
| Media NFS export path | `/media` |

NFS is enabled from QTS at Control Panel > Network & File Services >
Win/Mac/NFS/WebDAV > NFS Service. A read-only QNAP check on 2026-12-13
verified the NAS advertises NFSv3, NFSv4.0, and NFSv4.1.

Security audit note from 2026-05-25: read-only `rpcinfo -p 10.1.0.2` showed
the NAS advertising both NFSv2 and NFSv3. The newer QNAP check also found
NFSv4.0 and NFSv4.1. Kubernetes does not need NFSv2.
NFSv2 retirement remains open in [#868](https://github.com/Stuhlmuller/homelab/issues/868).
First inventory all clients and establish a reviewed, repository-owned QNAP
management path or a documented emergency recovery route.
Include verification and rollback before any authorized protocol change.

Retain before/after `rpcinfo -p 10.1.0.2` evidence privately. Protocol
retirement requires a complete client inventory and a reviewed management
path. Existing workloads stay on NFSv3 unless separately migrated through
reviewed changes.

The `homelab` shared folder grants NFS read/write access only to the Talos node
addresses. The `Media` shared folder uses the same node allow-list:

| Node | Address | Access |
| --- | --- | --- |
| `acer` | `10.1.0.199` | read/write |
| `zimaboard-0` | `10.1.0.200` | read/write |
| `zimaboard-1` | `10.1.0.201` | read/write |
| `zimaboard-2` | `10.1.0.202` | read/write |

The QNAP NFS rules use `sys` security and squash all users to the NAS `guest`
identity. This keeps client-side UIDs from becoming trusted NAS identities and
works with the provisioner-created per-PVC directories. If a workload needs a
specific POSIX owner or mode, document that beside the workload before changing
the NAS export behavior.

Verify the export path and allow-list from an operator workstation:

```sh
showmount -e 10.1.0.2
```

The existing exports should appear before and after the dedicated Renovate
setup; line and client order may vary:

```text
Exports list on 10.1.0.2:
/media 10.1.0.202 10.1.0.201 10.1.0.200 10.1.0.199
/homelab 10.1.0.202 10.1.0.201 10.1.0.200 10.1.0.199
```

After direct owner authorization and merge of the reviewed staging PR, create
the `renovate-cache` share on a separate 20 GiB thick volume in Storage Pool 1.
Export it over NFSv3 with `sys` security, guest all-squash, and read/write access
for exactly the four Talos node addresses above. Verify the volume and export
before activating the staged PV and PVC through reviewed GitOps. Leave the
storage pool and existing exports intact.

## Dedicated synchronous export for databases

The existing `/homelab` export used `async` in the QTS configuration,
export tables and active kernel records on 2026-12-20. A hard client
mount cannot correct that. [PostgreSQL's NFS guidance](https://www.postgresql.org/docs/18/creating-cluster.html#CREATING-CLUSTER-NFS)
requires hard mounts and recommends server-side synchronous exports.

Use the operator's signed-in QTS session for this one-time setup. Keep
it out of CI. Record the current export list, pool and snapshot headroom,
RAID health and current mounts privately. A volume's free space alone
does not establish available pool capacity.

1. Create an empty top-level shared folder `homelab-sync` on the existing
   Homelab volume. Use a new path outside every existing export. Deny guest
   network share access and keep non-NFS access restricted to administrators.
   Do not resize the pool, change protocol settings or edit other exports.
2. In **Shared Folders → Edit Shared Folder Permissions → NFS host access**,
   enable [sync](https://docs.qnap.com/operating-system/qts/5.2.x/en-us/configuring-nfs-service-settings-4A850D3A.html).
   Grant only the four individual Talos addresses above read/write access
   with `sys`, squash all users and UID/GID 65534. Check the NFSv4 path
   `/homelab-sync`. Keep the existing default storage class unchanged.

Use a fresh backup and isolated restore. Test exclusion from a second
client, abrupt process loss on the disposable copy, recovery, checksums,
application reads and the original entry point. A sync flag alone cannot
prove stable storage after power loss or fence a partitioned writer.
Leave production on the original volume until the workload passes.
On failure, keep the target offline and retained. Fence the target before
returning to the original and reconcile any newer writes first. Never
delete source directories, snapshots or backups during rollback.

### Cross-node rehearsal on the dedicated export

Confirm no matching PV, PVC, Pod or directory exists. On the NAS create
only the new `$name` directory under the verified share with mode 0700.
Grant numeric UID 65534 access to that directory alone with
`setfacl -m u:65534:rwx`. Check the effective ACL and empty directory.
Stop on any mismatch. Check that the storage namespace still denies both
directions for this canary and the live probe ConfigMap matches Git.

Check both bound volume UIDs and the exact source. Start away from a UTC
hour boundary because the existing probe uses an hourly filename. The Pods
wait for nine minutes and never start a probe automatically.

```bash
kubectl -n storage exec "$name-writer" -- python3 /opt/canary/probe.py \
  write --expected-nfs-version 4.1 &
pid=$!
kubectl -n storage exec "$name-reader" -- python3 /opt/canary/probe.py \
  read "$writer" --expected-nfs-version 4.1
wait "$pid"
```

Require successful exit from both commands, the cross-node payload check
and the lock and rollback recovery message. The probe interrupts a process
inside the test Pod. It does not interrupt a node or production writer.
On failure keep the directory and evidence for diagnosis. After both
processes exit, verify the recorded Pod UIDs and remove only those two
test Pods with UID preconditions. Keep the prebound PV, claim and scratch
path for review. Repeat with a fresh ID for the second pair.

## GitOps Desired State

`IaC/homelab/us-west-2/apps/platform-storage/stack.hcl` registers the parent
`platform-storage` Application through the Terragrunt catalog. That parent
points at `clusters/homelab/platform/storage` and auto-syncs by default.

`clusters/homelab/platform/storage/nfs-subdir-external-provisioner-application.yaml`
creates a child Argo CD Application for the upstream
`nfs-subdir-external-provisioner` Helm chart. The child Application creates the
default StorageClass used by stateful workloads.

Important settings:

| Setting | Value | Reason |
| --- | --- | --- |
| Helm chart | `nfs-subdir-external-provisioner` `4.0.18` | Dynamic subdirectory provisioning on the QNAP export |
| Namespace | `storage` | Keeps storage controller resources out of app namespaces |
| `nfs.server` | `10.1.0.2` | QNAP NAS address |
| `nfs.path` | `/homelab` | Export path verified with `showmount` |
| `nfs.mountOptions` | `nfsvers=4.1,hard,local_lock=none` | Applies to the default class and the provisioner's own PV |
| StorageClass | `nfs-default` | Stable class name for homelab PVCs |
| `defaultClass` | `true` | Allows ordinary PVCs to bind without per-app overrides |
| `provisionerName` | `k8s-sigs.io/qnap-nfs` | Stable provisioner identity |
| `accessModes` | `ReadWriteMany` | NFS can support multi-node mounts |
| `reclaimPolicy` | `Retain` | Protects workload data from accidental PVC deletion |
| `allowVolumeExpansion` | `false` | The provisioner cannot resize PVCs |

The [pinned 4.0.18 provisioner](https://github.com/kubernetes-sigs/nfs-subdir-external-provisioner/blob/nfs-subdir-external-provisioner-4.0.18/cmd/nfs-subdir-external-provisioner/provisioner.go)
copies each StorageClass's mount options to generated PVs; the
[chart documentation](https://github.com/kubernetes-sigs/nfs-subdir-external-provisioner/blob/nfs-subdir-external-provisioner-4.0.18/charts/nfs-subdir-external-provisioner/README.md)
documents NFS mount options. The nondefault
`qnap-nfs41-qualification` class applies `nfsvers=4.1` and `hard` only to the
disposable canary claim. The probe first
checks the effective mounted filesystem and rejects wrong versions, soft
mounts, `nolock`, missing `local_lock=none`, or local-only locking. It requires
exactly one mount record for `/probe`. It then runs the existing cross-worker
SQLite lock, interrupted-transaction recovery, integrity, and persistence
checks. The retained v3 canary claim remains unchanged. The hourly writer stays on `zimaboard-0`; the scheduled reader
returns to the already qualified `zimaboard-1`. This removes its recurring
16Mi memory request and 32Mi limit from the smallest worker, `zimaboard-2`,
without changing the minute-17 cadence, shared claim or verification logic.
The earlier worker-2 qualification and independent four-node evidence remain
valid historical evidence; the hourly pair does not continuously test every node.
Before rollout, refresh worker-1 requested and actual headroom, including the
[Cilium agent, Envoy and operator reservations](../../clusters/homelab/platform/cilium/values-steady.yaml)
and overlapping scheduled Jobs. Keep the protected capacity checks intact.
The reader and writer each use a tokenless ServiceAccount without
RBAC bindings and share a deny-all NetworkPolicy. See the
[canary record](../architecture/storage-and-state.md#qnap-pvc-canary)
for current worker and claim details.

The nondefault retained `qnap-nfs41-retain` class applies
`nfsvers=4.1`, `hard`, and `local_lock=none` to the isolated
`media-postgres-restore-nfs41` claim. The scheduled restore verifier checks
that `/target` has exactly one effective NFS mount record with NFSv4.1, `hard`,
and explicit `local_lock=none` before creating restore data or publishing a
receipt. A mismatch fails the Job without writing to the target. The active
database uses `media-postgres-dhi18`. The pre-existing retained
`media-postgres-qnap` claim and nightly backup claim remain separate and
unchanged. The verifier's private `.restore-verification` receipt now belongs
to `media-postgres-restore-nfs41`.

The media backup and isolated verifier use the shared exclusive-batch
component, which prevents their Pods from sharing a worker across namespaces.
Only the backup selects nodes labeled `batch-memory=6gi-plus`; the verifier
keeps its required `zimaboard-1` selector and Localhost seccomp profile. The
Pod labels and anti-affinity are checked in the rendered manifests.

For a major-version rehearsal, wait for the scheduled verifier to finish.
Follow the [isolation checks](#media-postgresql-restore-isolation). Generate a
standalone Job from the live CronJob with `kubectl create job --from=cronjob/media-postgres-restore-verification --dry-run=client -o json`
and a unique name in `media`. Remove the CronJob owner reference and manual
instantiation annotation so the rehearsal cannot count as scheduled success.
Use the reviewed Harbor candidate digest. Give the verifier a `POD_UID`
environment variable from `metadata.uid` and set only the target mount's
`subPathExpr` to `pg18-$(POD_UID)` for PostgreSQL 18. Preserve the read-only
backup, scratch claim, isolation and batch settings. Check the server dry run.

On 2026-12-26 the PostgreSQL 18.6 rehearsal restored the PostgreSQL 14
dumps and passed crash recovery and integrity checks. After Job completion,
read both receipts privately through a read-only mount. Require the same
backup ID in `pg18-<pod-uid>/.restore-verification` and the scheduled
receipt at the claim root. Verify the scheduled receipt stayed byte-identical.
The rehearsal does not qualify application compatibility or NAS power-loss
durability. Keep the old writer and its claim intact until cutover.

Read the average and maximum times in milliseconds. With
[rate-limited pgbench](https://www.postgresql.org/docs/14/pgbench.html),
`scheduled_latency` includes the time waiting to start (`schedule_lag`).
The [report](../../clusters/homelab/apps/media-postgres/transaction-times.awk)
subtracts that delay for each row to calculate `transaction`, the time from
actual start to completion. This includes client and database work as well
as storage. Older receipts named the combined times `commit_average_ms`
and `commit_max_ms`. Compare those with scheduled latency. Missing samples
or impossible timings fail the verifier before it replaces the last receipt.

The `media-postgres-data-nfs41` claim reserves a distinct name for the future
writer on `qnap-nfs41-retain`. No workload mounts it. The active database stays
on `acer`, and the existing backup, NFSv3 and isolated restore claims stay intact.

Before loading data, verify NAS capacity, latency, mount behavior and durability.
Verify a fresh backup through an isolated restore, then fence and stop all
clients and the writer. Check the copied data and test rollback before switching
the writer. Preserve both copies. After cutover, keep the local volume for
rollback and verify placement without a permanent node selector.

The pinned [NFS subdir provisioner](https://github.com/kubernetes-sigs/nfs-subdir-external-provisioner/blob/nfs-subdir-external-provisioner-4.0.18/README.md#nfs-provisioner-limitationspitfalls)
does not enforce requested PVC sizes or support resize. A claim's requested
capacity neither reserves NAS space nor limits that claim's usage. Restore a
full export through a declared NAS-capacity path; changing a PVC request does
not restore free space.

The parent `platform-storage` Application auto-syncs by default. Treat it as a
readiness gate anyway: verify the QNAP export is visible and the child
provisioner Application is healthy before relying on stateful workload PVCs.

## Require claims for NFS mounts

Kubelet mounts NFS for Pods. Network policy on the workload alone cannot
restrict which directory kubelet mounts. The [native admission policies](../../clusters/homelab/platform/storage/nfs-volume-admission.yaml)
reject inline NFS on new Pods, including read-only mounts. Only the storage
provisioner's service account in `storage` may mount its export-root claim.
Keep workload creation and service account selection in that namespace
restricted to trusted administrators and controllers.

Only the NFS provisioner and Argo CD application controller may publish NFS
PVs using service accounts. This keeps local provisioners from creating
aliases for private directories. Existing RBAC still governs manual operator
restores. The rules grant no new access. Existing volumes, binding updates,
local PVs and snapshots stay unchanged. Check direct NAS traffic, other
volume drivers, privileged hosts and writer fencing separately.

Hold `platform-storage` auto-sync before delivery. Check the live Pods and
controller templates for inline NFS and confirm the provisioner identity,
root claim and PV creation roles. Sync each policy separately with pruning
off. Verify observed generation and empty type warnings before binding
one rule at a time. Use server dry runs on a Pod with a read-only inline
volume, a different storage account requesting the root claim, and a
control Pod without NFS. Require rejection of the first two and admission
of the control and the provisioner template. Verify a local provisioner
cannot publish an NFS PV and check the next scheduled canary cycle.
Restore sync only after confirming existing workloads and claims are
unchanged. For rollback revert the binding first, then its policy through
GitOps. Preserve the claims and the application-specific admission rules.

## Read-only NFS latency triage

Capture a short interval on each Talos node during a slowdown:

The helper reads `/proc/1/mountinfo` and `/proc/1/mountstats` twice through
`talosctl`, keeps snapshots in memory, and prints aggregate counters without
mount paths or NFS export names. It groups NFSv3 and NFSv4.1 separately and
counts shared RPC counters once per mountinfo device ID, even when bind mounts
expose the same filesystem repeatedly. RPCs can finish between bind-mount
records. The helper takes the last reading for each device and rejects
decreasing counters or mismatched operations. It checks mount coverage against
the mountinfo lookup directly to avoid copying the mount paths. Repeat on
affected nodes near the same time; discard failed samples and retry after mount changes, counter resets, or
intervals with no operations.

Compare average RPC RTT with execute time. RTT is measured from request send to
reply and includes network transit plus time waiting for the NFS server's
response. Execute time includes RTT plus client-side queuing or scheduling
effects, so neither metric alone proves physical disk latency. Retransmissions
are transmissions beyond completed operations; major timeouts indicate RPC
recovery events.
These are node-wide aggregates, not per-PVC attribution. Correlate them with
application write latency and independent NAS capacity, pool, and device health
evidence before resuming a storage cutover. Talos does not include `nfsiostat`;
the helper uses only Python's standard library and `talosctl`.

### Check the NAS during the same interval

In QTS, check Storage Pool 1 for alerts, unallocated physical space, snapshot
reserve and thin provisioning commitments. Free space inside a share alone
cannot establish room for a second copy. Compare all four bays in
[QTS disk health](https://docs.qnap.com/operating-system/qts/5.2.x/en-us/disk-health-63ACC54A.html).
Record the current summary, last test result, SMART warnings and any changes
in pending, reallocated or uncorrectable sectors. Use existing observations
during an incident. Avoid starting tests, benchmarks or scrubs under load.

From an authorized QNAP shell, capture the bay mapping and data array first.
This example uses the TS-451+ layout. Match the devices to the current
`/proc/mdstat` listing and adjust the filter if they differ. Keep raw output
private. Do not assume drive letters stay mapped to the same bays.

```sh
date -u
qcli_storage -d | awk 'NR > 1 {print $1, $2, $3}'
cat /proc/mdstat
for sample in 1 2; do
  date -u
  awk '$3 ~ /^(sd[a-d]|md1)$/ {print $3, $4, $7, $8, $11, $12}' /proc/diskstats
  if [ "$sample" = 1 ]; then sleep 10; fi
done
```

For the four-member data array, expect `[4/4] [UUUU]` with no recovery in
progress. For each device the columns after its name are completed reads,
read milliseconds, completed writes, write milliseconds and current I/O in
flight. Subtract the first four counters from their second readings. Divide
the sum of the two time differences by the total number of completed reads
and writes in that interval. Skip resets, remapped devices and intervals with
zero completions. Compare repeated windows across members. An outlier is a
reason to investigate the bay. Confirm drive health separately. See the
[Linux I/O counter definitions](https://docs.kernel.org/admin-guide/iostats.html).

### Decide whether a workload can move

Use the current QNAP latency and reliability as the operating baseline.
Do not wait for a faster backup window. A slow sample or pool warning
triggers investigation of the affected operation. Stop if free physical
space cannot cover the copy and rollback, writes fail, a critical service
loses coverage or data integrity is uncertain. Keep snapshots, original
claims and backups intact.

For [the cutover](https://github.com/Stuhlmuller/homelab/issues/2467), use
existing hardware and retained NFSv4.1 targets. Exclude iSCSI. Move one
workload at a time and record the evidence against the reviewed revision.

1. Verify the source and target claim UIDs, separate backing paths, actual
   NFSv4.1 mount options and available physical space. Check a fresh
   independent backup by restoring it in isolation and validating the
   application's data.
2. Prove remote lock exclusion, a single writer across restarts, crash
   recovery and safe handoff after loss of the original writer. Exercise
   the workload's actual storage engine and journal format. The SQLite
   rollback-journal canary cannot establish WAL or node-loss safety.
3. Fence writers before the final copy. Verify consistency and rollback
   before reopening writes. Check service health and retained state on each
   eligible node, one placement at a time. Once the target accepts writes,
   fence it and reconcile those writes before returning to an older copy.
4. If a check fails before cutover, keep the source authoritative. After
   cutover, preserve both copies and identify the latest committed state
   before recovery. Record the workload, failed check, smallest necessary
   local path, backup and recovery method, owner and retest condition.
   Continue with the next independent workload. Keep paused applications
   inactive.

## Static And Local Volume Exceptions

Use `qnap-nfs41-retain` for qualified migrations. Existing NFSv3 claims
keep their original mounts until their individual cutover. Changing a
StorageClass does not migrate bound volumes.

### Retained backup archives

For an idle, dynamically provisioned `nfs-default` archive, preserve the
claim and directory. This procedure covers backup destinations only. Use
the workload cutover above for active data, including database files.

1. Work between scheduled runs, one volume at a time. Confirm `Bound`,
   `Retain`, the expected claim UID, provisioner, export and path. Save the
   PV privately. Check for other consumers and aliases of the same path.
2. Mount the archive read-only with the backup identity. Record completed
   filenames and SHA-256 digests privately. Verify dump checksums and
   catalogs or test each tarball and extract its configuration. Stop on
   any error. Confirm the reader has exited and no Pod or node still
   mounts the directory.
3. Use a JSON Patch testing the PV UID, resource version and original spec.
   Replace only `/spec/mountOptions` with the [default class settings](#gitops-desired-state).
   Require the server dry run to preserve the binding, path and every
   other spec field. Recheck inactivity before submitting the same patch.
4. On another node, verify the effective read-only mount has `vers=4.1`,
   `hard` and `local_lock=none`. Repeat the checks and compare the complete
   inventory. Verify the next scheduled write and restore separately.
   A detached read cannot establish either.
5. On mount or readback failure, stop consumers and verify unmounts.
   Restore the saved options using fresh preconditions against the changed
   PV, then repeat the original read. Stop on identity or content drift.
   Never rebind the claim or change the NAS export for this operation.

### Local writers and retest conditions

Keep only the listed application state local while the corresponding test
is outstanding. The application owner runs the linked recovery procedure
before switching the writer. Keep the original claim and all backups.
A backup on the same NAS does not protect against loss of the NAS.

| Workload and retained state | Current node | Evidence needed before moving the writer |
| --- | --- | --- |
| [Home Assistant](../architecture/storage-and-state.md#home-assistant-state) `/config` | `zimaboard-0` | The [stopped QNAP copy](../runbooks/home-assistant.md#encrypted-qnap-checkpoint) passed isolated startup and recorder history checks. Keep SQLite WAL local until an external recorder can preserve that history. |
| [Seerr](../runbooks/seerr.md#state-and-recovery) `/app/config` | `zimaboard-0` | Paired restores and a scratch interruption test passed. The live database uses SQLite WAL. Rehearse PostgreSQL migration and exclude stale writers before handoff. |
| [Uptime Kuma](../architecture/storage-and-state.md#cross-node-kuma-restore) SQLite and config | `acer` | Cross-node recovery and history checks passed. The live database uses SQLite WAL. Keep it local until a supported database migration and single-writer handoff pass. |
| [Media PostgreSQL](#media-postgresql-restore-isolation) data | `acer` | The restore verifier targets scratch. Require durable writes, WAL recovery and old-writer exclusion on a distinct production target. |
| [Immich PostgreSQL](../architecture/storage-and-state.md#immich) data | `acer` | Verify the dump with the deployed extensions, catalog and media references. Check durability and fence the original writer. Leave the media library on QNAP. |
| [Mastodon PostgreSQL](../../clusters/homelab/apps/mastodon/storage.yaml) data | `zimaboard-1` | Verify the backup on an isolated retained database target, then prove durable writes, WAL recovery and fencing. Redis targets cannot serve this purpose. |
| [Mastodon Redis](#redis-verification-and-local-storage-exception) queue data | `zimaboard-1` | The writer has no remote lease. Replay the complete archive and verify that a disconnected writer cannot resume after handoff. Keep clients paused. |
| [Prometheus](#prometheus-local-storage-exception) TSDB | `acer` | Keep the supported local TSDB. Reassess only with a supported storage layout and a verified recovery procedure. |
| [Grafana](../workloads/inventory.md#grafana-sqlite-storage) SQLite | `acer` | NFS locking stalled queries and readiness. Restore the verified QNAP archive and prove concurrent dashboard reads and writes with a supported database before moving the writer. |
| [DevLake](../workloads/inventory.md#devlake-delivery-metrics) MySQL | `acer` | Schema creation stalled on NFS. The original NFS claim has no production history. Before an upgrade, verify an isolated restore of both schemas with the matching encrypted Secret. There is no scheduled dump. |
| Bazarr configuration | `zimaboard-0` | Treat the SQLite claim as live even between backup Jobs. Repeat the [stopped-state comparison](#paused-media-backup-recovery) against a fresh archive before moving it. |
| Deluge configuration | `zimaboard-0` | Verify restored torrent and session state with the original writer stopped. Check the VPN and kill switch on the destination before resuming transfers. |
| [OpenClaw runtime](../operations/openclaw-personal-assistant.md) | `zimaboard-1` | Fence the gateway and its init containers before copying the runtime, shared state, Matrix device and agent claims. Test SQLite recovery together with the matching NAS configuration. |
| [AgentBox pilot workspace](agentbox-pilot.md) | `acer` | Verify isolated restore, ownership and private file modes before moving the workspace. Keep the separate data claim intact. |

Join local and hostPath PVs to running and starting Pods and unsuspended
CronJob templates by namespace and claim name. Count initialization as use.
Never release a claim based only on absence of a running Pod.

The December 26 inventory also found these retention needs.

- Keep Cleanuparr and Maintainerr config and the Immich recovery volume
  intact. Recheck their owners and recovery plans before reuse.
- Two Cordium workspaces on `zimaboard-1` and two AgentBox pilot volumes
  on `acer` have [individual retention holds](repo-rules.md#protect-existing-local-workspace-volumes).
  Require private ownership and file mode checks before changing storage.
- Harbor PostgreSQL, Renovate, Radarr and Sonarr now use QNAP. Keep their
  local rollback copies separate from current data. The older Prometheus
  `tsdb-local` claim is also unused.
- The [signer PV](../../clusters/homelab/platform/storage/codex-cloud-signer.yaml)
  on `acer` reserves a path for `automation/codex-cloud-signer-state`.
  It was Available with no PVC. Check the claim and signing recovery
  requirements before reuse. The reservation does not prove files exist.

Deluge also mounts the host's `/dev/net/tun` device for Gluetun.
Check it separately from storage. In `kube-system` and `istio-system`,
keep node networking, kernel interfaces,
kubelet state, control-plane configuration, credentials and audit logs
on their owning node. Recheck direct mounts separately from PVCs.

### Paused media backup recovery

On December 21, 2026, the scheduled QNAP archives matched the stopped
writers on `zimaboard-0`. Bazarr had 17 SQLite tables and two configuration
files. Cleanuparr had 31 application, 13 event and six user tables plus
two configuration files. Maintainerr's archive contained its 20-table
database only. All five databases also passed a scratch write and reopen
on `zimaboard-1` with only the corresponding backup PVC mounted.

1. Stop the relevant writer before comparing its archive. Use each backup's tokenless account,
   isolated Pod labels and exclusive batch placement one at a time. Mount
   both config and backup claims read-only. Use a private, bounded
   `emptyDir` for the restored files and a separate copy of the stopped
   source including any WAL or rollback journal.
2. Require a fresh completed archive. Extract only regular files and
   directories within scratch. Run SQLite `PRAGMA integrity_check` on
   both copies and compare hashes of logical dumps and configuration
   files privately. Never print configuration or dump contents.
3. On another worker, repeat with the same read-only archive and no local
   claim. Verify integrity and table counts, then commit and read back a
   scratch write after reopening each copy. Remove both test Pods.

Keep backups pointed at the authoritative local state until a separate
writer cutover. These restores do not establish SQLite locking on NFS
or application startup. Recheck both before switching storage.

### Cache and media claims

- Renovate runs on the retained [NFSv4.1 cache](renovate.md#portable-qnap-cache)
  with a nonblocking exclusive lock. The `renovate-cache-local` claim on
  `acer` and the previous `renovate-cache` NFSv3 claim remain for rollback.
  The local 20 GiB request is advisory. Never run a fill test on Talos
  `EPHEMERAL`. A portable cache does not qualify a node for the runner.
  Check its full batch reservation and one incoming eviction first.
- Renovate's proposed `renovate-cache-dedicated` static claim on a separate
  20 GiB QTS thick volume and `/renovate-cache` NFS export. The PV, PVC, and
  read-only claim probe remain outside their live Kustomizations. The owner
  authorized one QTS setup after the staging PR merges; verify the separate
  volume and exact export before activating the PV, then the PVC and probe,
  through separate reviewed GitOps changes. The retained `renovate-cache`
  continues to use `nfs-default` but is no longer the active runner cache. See
  [Renovate runbook](renovate.md).
- `media-postgres-local`, a retained static `hostPath` PV pinned to `acer` and
  backed by `/var/lib/media-postgres` on the Talos `EPHEMERAL` filesystem.
  This holds the PostgreSQL 14 rollback copy.
  PostgreSQL 18 uses the separate 20 GiB `media-postgres-dhi18` claim at
  `/var/lib/media-postgres-dhi18`. Keep the original volume intact for rollback
  and retain off-node backups because both paths share a disk.
  The retained `media-postgres-qnap` claim remains an NFSv3 rehearsal target.
  The separate retained `media-postgres-restore-nfs41` claim is used only by
  the daily isolated restore verifier under the
  `qnap-nfs41-retain` class. Keep both claims and the
  `data-media-postgres-0` backup claim. The verifier fails before writing if
  `/target` does not have one effective hard NFSv4.1 mount with remote locking.
  It reports completion through Kubernetes and writes its private
  `.restore-verification` receipt at the root of the NFSv4.1 rehearsal claim.
  Match the UTC backup ID and completion time to the Job. Use a Git revert to
  stop the daily verifier while retaining both target claims and the last
  receipt.
- `deluge-config-local`, a retained static `hostPath` PV on `zimaboard-0`
  for the single Deluge writer. Keep it authoritative until transfer
  verification and recovery pass. Preserve its NFS archives.
- `deluge-config-nfs41` is a retained 5 GiB `ReadWriteOnce` target with no
  workload consumer. `deluge-restore-scratch-nfs41` is a separate retained
  1 GiB claim reserved for an operator-run isolated NFSv4.1 restore rehearsal.
  The scheduled verifier uses `deluge-daily-restore-nfs41`. It requires
  read-only `/backup` and writable `/scratch` on hard NFSv4.1 with
  `local_lock=none`. The operator flag `--require-nfs41` also requires
  empty scratch. Preserve the original `deluge-restore-scratch` claim.
  The archive PV for `deluge-config` now uses NFSv4.1 on its original
  path. The separate `deluge-config-qnap` target stays on NFSv3.
  Keep all source and target claims when revisiting #2287.
- `radarr-config-local` and `sonarr-config-local` are retained static
  `hostPath` PVs on `zimaboard-0` from the previous configuration layout.
  The active Radarr and Sonarr configuration uses QNAP. See
  [Radarr and Sonarr configuration recovery](#radarr-and-sonarr-configuration-recovery).
- Bazarr config uses a retained local PV on `zimaboard-0` with a separate NFS
  backup claim. SQLite remains on local storage.
- The static media volumes mount the QNAP `/media` export with NFSv4.1,
  hard mounts and remote locking. After changing mount options, restart each
  consumer and verify the effective mount on its worker.

| Claim | Owned by | Mounted in apps | Media subdirectory |
| --- | --- | --- | --- |
| `media-downloads` | `clusters/homelab/apps/deluge/media-storage.yaml` | Deluge, Radarr, Sonarr, Shelfmark (read-only) | `/media/downloads` |
| `media-movies` | `clusters/homelab/apps/radarr/media-storage.yaml` | Radarr, Bazarr | `/media/movies` |
| `media-tv` | `clusters/homelab/apps/sonarr/media-storage.yaml` | Sonarr, Bazarr | `/media/tv` |

The media apps own bounded directory-setup Jobs that create the required
`/media` subdirectories and set guest-compatible permissions without copying
existing data. QNAP squashes client UIDs to its guest identity; access is
constrained by the NAS export allow-list and Kubernetes namespace.

Deluge gives its backup and restore verification CronJobs and its downloads
directory setup Job separate ServiceAccounts with token automount disabled
and no RBAC bindings. Each has a Kubernetes NetworkPolicy with no Pod ingress
or egress allowances. NFS mounts use the node network. Restore verification
still uses loopback inside its Pod.

### Mastodon Redis recovery

Keep the three Mastodon clients paused. The scheduled PostgreSQL backup
does not cover Redis queues. Keep `mastodon-redis-local` authoritative until
the separate Redis restore, locking and recovery checks pass.

1. Compare the [storage declarations](../../clusters/homelab/apps/mastodon/storage.yaml)
   with `kubectl -n mastodon get pvc` and `kubectl get pv`. Require independent
   retained backing paths for `mastodon-redis-restore-nfs41` and
   `mastodon-redis-data-nfs41`. Provisioning must leave both unmounted and
   the [Redis writer](../../clusters/homelab/apps/mastodon/redis.yaml) unchanged.
2. Before copying data, stop Redis cleanly and fence the original writer.
   Keep an independent verified backup of the entire Redis data directory,
   including the multipart append-only file manifest, base and incremental
   files and any snapshots. Preserve the original local volume.
3. Use only the restore claim for isolated replay. Verify the hard NFSv4.1
   mount and remote locking, then use the same Redis image and UID 65534
   with TCP disabled and a private Unix socket. Check the manifest and
   snapshots without repair. Compare key counts, expirations and queue
   contents against the stopped source. Verify AOF rewrite, crash recovery
   and exclusive writer handoff after node loss before using the data claim.
4. On rehearsal failure, keep both targets isolated and restart only the
   original Redis writer. After any target writes, fence it and reconcile
   newer data before rollback. Never run both writers or resume application
   clients as part of a storage check.

#### Redis verification and local storage exception

Keep only the active Redis data directory on the retained 1 GiB local claim.
The single StatefulSet replica does not hold a remote writer lease.
[Kubernetes access modes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#access-modes)
do not fence an old NFS client after a partition. The advisory lock test
covers cooperating clients. Redis does not participate in that test lock.
Before moving the writer, demonstrate that a disconnected node cannot
resume writes after its replacement starts. Never force-delete a Pod to
simulate fencing. Keep the data target unused until that test passes.

Use a new private directory outside the database backup rotation on the
retained Mastodon backup claim for every offline Redis archive. Check for
a clean exit, AOF fsync and successful snapshot before mounting the source
read-only. Hash every file and the complete archive. Verify both from a
different node before replaying into an empty directory on the restore claim.
The two QNAP claims share a failure domain. Keep the source and independent
backups. The database schedule does not refresh this Redis archive.

Run the checks below only from the isolated restore directory. Use the
writer's image and UID, no credentials, no Service and a private socket.

```sh
redis-check-aof appendonlydir/appendonly.aof.manifest
redis-check-rdb dump.rdb
redis-server --dir "$PWD" --port 0 --unixsocket /tmp/redis.sock \
  --unixsocketperm 700 --appendonly yes --aof-load-truncated no \
  --appendfsync everysec --daemonize yes --logfile /tmp/redis-check.log
redis-cli -s /tmp/redis.sock PING
redis-cli -s /tmp/redis.sock INFO persistence
```

Expect PONG and successful persistence status. Compare all keys, types,
values and absolute expirations with the independent shutdown snapshot.
Stop the private server with `SHUTDOWN NOSAVE` between replays. For the
snapshot pass, disable append-only loading and automatic saves and select
`dump.rdb` explicitly. Sort hash fields and set members before comparing.
Preserve list order and sorted-set scores. Binary `DUMP` output varied across
identical logical replays. Keep hashes and key material private.

The [cutover record](https://github.com/Stuhlmuller/homelab/issues/2467)
tracks the isolated rewrite, fsynced marker, process crash recovery and
sequential four-node replay. Verify the original Service and logical contents
after restart. Remove only temporary verifier Pods and leave the three
application clients paused.

### Deluge isolated recovery on NFSv4.1

Use a fresh `deluge-restore-scratch-nfs41` claim and a successful archive
from today (UTC). Keep both configuration targets and the original scratch
claim intact. Confirm the running CronJob matches the reviewed revision and
both its archive mounts and volumes are read-only. Check bindings and jobs
from the operator host before preparing the restore.

```bash
set -euo pipefail
scratch=deluge-restore-scratch-nfs41
claims=(deluge-config-local deluge-config deluge-config-qnap deluge-config-nfs41
        deluge-downloads media-downloads deluge-restore-scratch
        deluge-daily-restore-nfs41 "$scratch")
kubectl -n media get pvc "${claims[@]}" -o json |
  jq -se --arg target "$scratch" '
    .[0].items as $claims | .[1].items as $pvs |
    [$claims[] as $c | $pvs[] |
      select(.metadata.name == $c.spec.volumeName and
             .spec.claimRef.namespace == "media" and
             .spec.claimRef.name == $c.metadata.name and
             .spec.claimRef.uid == $c.metadata.uid and
             .status.phase == "Bound" and $c.status.phase == "Bound" and
             (.metadata.deletionTimestamp == null) and ($c.metadata.deletionTimestamp == null))
    ] as $bound |
    [$bound[] | select(.spec.claimRef.name == $target)] as $dest |
    ($bound | length) == 9 and ([$bound[].metadata.uid] | unique | length) == 9 and
    ([$bound[].spec.claimRef.uid] | unique | length) == 9 and ($dest | length) == 1 and
    $dest[0].spec.storageClassName == "qnap-nfs41-retain" and
    $dest[0].spec.persistentVolumeReclaimPolicy == "Retain" and
    ($dest[0].spec.nfs.path | startswith("/homelab/")) and
    all($bound[];
      if .spec.claimRef.name == "deluge-config-local" then
        .spec.hostPath.path == "/var/lib/deluge"
      else
        .spec.nfs.server == "10.1.0.2" and (.spec.nfs.path | startswith("/")) and
        (.spec.claimRef.name == $target or
          ((.spec.nfs.path + "/") as $a | ($dest[0].spec.nfs.path + "/") as $b |
           (($a | startswith($b)) or ($b | startswith($a)) | not)))
      end)' - <(kubectl get pv -o json)
kubectl -n media get jobs,pods -o json |
  jq -e --arg target "$scratch" '
    all(.items[];
      if .kind == "Job" then
        ((.metadata.name | startswith("deluge-")) | not) or
        any(.status.conditions[]?; (.type == "Failed" or .type == "Complete") and .status == "True")
      else
        all(.spec.volumes[]?; .persistentVolumeClaim.claimName != $target)
      end)'
```

Stop on a failed check or an unverified binding. Preview a clone of the
scheduled Job in a private directory. For optional online checks, use the
non-preempting [batch priority](../../clusters/homelab/argocd/self-management/renovate-priority.yaml)
so the rehearsal waits for capacity instead of interrupting Renovate.
Check Pod admission separately because Job admission alone cannot verify
the effective priority. Leave the scheduled template unchanged.

```bash
umask 077
work=$(mktemp -d)
kubectl get priorityclass renovate-batch -o json |
  jq -e '.value == -1 and .preemptionPolicy == "Never"'
kubectl -n media create job "deluge-nfs41-$(date -u +%Y%m%d%H%M%S)" \
  --from=cronjob/deluge-config-restore-verification --dry-run=client -o json |
  jq -e --arg target "$scratch" '
    del(.metadata.ownerReferences) |
    .spec.template.spec.priorityClassName = "renovate-batch" |
    (.spec.template.spec.volumes[] | select(.name == "scratch").persistentVolumeClaim.claimName) = $target |
    (.spec.template.spec.initContainers[] | select(.name == "restore-archive").command) += ["--require-nfs41"]
  ' > "$work/restore.json"
kubectl -n media create --dry-run=server -f "$work/restore.json" -o name
jq '.metadata.name as $name | .spec.template |
    .apiVersion = "v1" | .kind = "Pod" | .metadata.name = $name' "$work/restore.json" |
  kubectl -n media create --dry-run=server -f - -o json |
  jq -e '.spec.priority == -1 and .spec.preemptionPolicy == "Never"'
```

Verify the isolated network, retained scratch binding, absence of live config
mounts and current batch capacity. Repeat the checks just before creating
the reviewed Job with `kubectl -n media create -f "$work/restore.json"`.
Require successful extraction, matching torrent count, loopback RPC and HTTP
before accepting recovery. The helper rejects a nonempty mount and creates
an exclusive `.rehearsal-started` directory before extraction. Preserve the
claim and marker even after a failure. Stop only the test Job on error.
The rehearsal leaves the real configuration and schedule unchanged.

The scheduled helper validates extraction before rotating a marked scratch
copy. If interrupted during rotation, it refuses to overwrite `.previous`.
Stop scheduled verification before inspecting both directories. Preserve
both copies, verify the archive independently and use fresh scratch if
the prior state cannot be established.

To compare torrent metadata from the selected private archive with the restored
scratch config, run the repository helper on an authorized operator host with
both inputs read-only and no active scratch writer.

```sh
python3 -IB clusters/homelab/apps/deluge/compare-torrent-catalog.py \
  /private/path/to/verified-backup.tar.gz \
  /private/path/to/restored-config
```

It compares the complete set of 40-character torrent identity filenames and
SHA-256 of each `.torrent` file, then prints only the count and a stable
aggregate digest. It never deserializes the catalog or extracts files. It
rejects links, traversal, oversized archives and invalid identities. Keep the
receipt private. Independently verify downloaded payloads, fast-resume state,
crash recovery, locking and exclusive writer fencing.

#### Verify completed v1 torrent payloads

On an authorized operator host, use the verified private offline backup from
the cutover checkpoint. Pick a known completed torrent ID from that backup.
Use the torrent's verified save directory on a read-only snapshot, or stop
writes to its files and mount the directory read-only. The save directory
contains the top-level filename or directory named in the original torrent.
Set a byte limit appropriate for the selected torrent.

```sh
python3 -IB clusters/homelab/apps/deluge/compare-torrent-catalog.py \
  /private/verified-backup.tar.gz /readonly/downloads/complete \
  --torrent-id "$torrent_id" --max-bytes "$approved_byte_limit"
```

The verifier checks the saved torrent's raw info hash against the selected
ID. It streams the payload against the v1 piece hashes in file order,
including pieces that cross file boundaries. It reports only piece, file and
byte counts. Paths are confined to the chosen root. Run it for each selected
torrent. Renamed, moved or missing files fail verification. This mode
supports canonical v1 metainfo and original-layout payloads. It rejects v2,
hybrid and padding files. It provides no findings about unselected torrents or fast-resume
state. No daemon or network connection is required.

### Deluge offline checkpoint and single-writer cutover

Keep the app and backup on `deluge-config-local` during qualification. The
conflicting [NFSv3 proposal](https://github.com/Stuhlmuller/homelab/pull/2287)
uses `deluge-config-qnap`. The retained NFSv4.1 destination is
`deluge-config-nfs41`. The isolated verifier mounts only its separate
`deluge-restore-scratch-nfs41` claim.

1. Capture the current source, destination and archive PVC/PV UIDs. Confirm
   each NFS backing path is distinct and does not contain another. Verify
   `Retain` and the effective hard NFSv4.1 mount with remote locking for
   both new targets. Preserve all claims and the last independent backup.
2. Through protected GitOps, suspend both Deluge schedules and scale the
   writer to zero. Wait for active Jobs and the writer Pod to exit. Confirm
   no Pod still mounts the source or destination and the source node is
   reachable and reports the writer stopped. Stop if fencing is uncertain.
3. Clone the reviewed backup CronJob once after shutdown, keeping the
   local config mount read-only. Exclude both retention deletions in the
   temporary Job to preserve every existing archive during the cutover.
   Compare its mount and UID with the stopped source before running it.
   Keep the new archive and private checksum independently of QNAP. Use
   `--require-nfs41 --archive-name <UTC archive filename> --archive-sha256
   <reviewed SHA-256>` on the isolated restore clone so it rehearses the
   exact offline backup. Keep the scratch evidence. Verify the catalog,
   fast-resume and known downloaded files with Deluge's loopback checks,
   then separately qualify locking, interrupted writes and recovery.
4. Stage and verify the target from that same offline backup. Reconcile
   the Deployment and backup reader to the validated target together.
   Verify the QNAP guest UID can read private configuration and that the
   backup writer still uses the existing archive claim. Resume the app
   first and verify VPN, UI, RPC, catalog and payload integrity. Confirm
   one writer and a fresh backup before restoring both schedules.
   For a failed cutover, fence the destination first. If it accepted
   writes, take and verify its final archive and reconcile newer data
   before restarting the original. Keep both targets and all backups.

### Radarr and Sonarr configuration recovery

Both applications mount the `active` directory of a QNAP PVC at `/config`.
The backup CronJobs write the contents of that directory to `local-backups/`
on separate NFS claims in the `media` namespace.

Both backup CronJobs and the movie and TV directory sync hooks use dedicated
ServiceAccounts with API token automount disabled and no RBAC bindings. The
jobs work through their mounted claims. Each has a workload-scoped Kubernetes
NetworkPolicy with no Pod ingress or egress allowances. The policies depend
on the network plugin for enforcement.

| App | Archive claim | Destination claim and directory |
| --- | --- | --- |
| Radarr | `radarr-config` | `radarr-config-qnap`, `active/` |
| Sonarr | `sonarr-config` | `sonarr-config-qnap`, `active/` |

The [Sonarr backup](../../clusters/homelab/apps/sonarr/backup-cronjob.yaml) joins
the cross-namespace exclusive batch group and selects nodes labeled
`batch-memory=6gi-plus`. It reads the active QNAP config claim read-only and
writes the separate archive claim. The Sonarr application keeps its placement.

1. Select a completed UTC-named `.tar.gz` archive from `local-backups/`. For
   recovery after NAS loss, first retrieve an independently retained copy.
   Pair the archive with the relevant media PostgreSQL recovery point if the
   database also needs restoration.
2. Fence the affected app writer and its config backup schedule through
   reviewed GitOps changes. Verify its Pod and any in-flight backup Job have
   stopped. Mount the archive source read-only for restoration. Extract the
   archive in isolated scratch and validate the configuration without
   printing it. Its `./config.xml` belongs directly under `active/` on the
   destination claim.
3. Stage the validated contents in a separate directory on the destination
   claim. Preserve the existing `active/` privately for rollback, then move
   the staged directory into place while the writer is fenced. The app's
   init container requires `active/` to be a real directory owned by UID/GID
   `65534:65534` in mode `0700`. Keep `config.xml` private. For a fresh install
   with no saved configuration, the normal init container creates `active/`.
4. Verify the PostgreSQL dependency and the selected config in place before
   resuming the app through GitOps. Check its readiness, library and download
   paths, then verify its integrations using the restored configuration.
   Resume the backup schedule and verify a fresh archive. Preserve the former
   local configuration and the previous QNAP copy until recovery is accepted.

See the [Radarr](../../clusters/homelab/apps/radarr/values.yaml) and
[Sonarr](../../clusters/homelab/apps/sonarr/values.yaml) chart inputs for the exact
mount and startup contract. [Application recovery](application-recovery.md)
covers paired database recovery and independent retention.

### Media PostgreSQL restore isolation

Scheduled backups and restore verification each use a dedicated ServiceAccount
with token automount disabled and no RBAC bindings. The backup NetworkPolicy
allows cluster DNS on port 53 and media PostgreSQL on TCP 5432. The restore
verification policy allows no ingress or egress. Enforcement requires a
policy-capable CNI. Argo CD applies the accounts and policies before both
schedules, including when the recovery overlay suspends them.

The QNAP restore rehearsal uses a [Talos seccomp declaration](../../clusters/homelab/talos/patches/media-postgres-seccomp.yaml)
whose delivery is scoped to `acer`, `zimaboard-0`, `zimaboard-1` and
`zimaboard-2` for isolated recovery testing. Every target must match its
reviewed Kubernetes node name, InternalIP and role, report
Talos 1.11.3, containerd 2.1.4, Linux kernel `6.12.52-talos`,
`amd64`, and no node pressure. The helper rechecks those facts and boot
identity before and after an apply. The profile permits Unix sockets for local
PostgreSQL and Valkey checks and blocks IP socket creation. Its content and pinned digest
are unchanged. The nix-builder profile remains restricted to `zimaboard-0` and
`zimaboard-1`, and refuses `zimaboard-2`. Profile delivery does not install or
start a workload and does not qualify PostgreSQL recovery.

The scheduled restore remains on `zimaboard-1` at its existing time. Profile
delivery to `zimaboard-0` and `zimaboard-2` only prepares separate isolated
cross-worker recovery tests. Do not change the production database, scheduled
restore destination, network settings or other profiles as part of delivery.
Check destination capacity, backup freshness and the exclusive batch slot;
serialize rehearsal writers and retain the original data and backups.

Preview a target's machine configuration with authenticated access and a Talos
1.11.3 client. Replace the executable path with the installed client path.

The preview validates `zimaboard-2`'s rendered machine configuration without
applying it. After protected merge, use a clean checkout of exact current
`main` and the same node argument:

The helper preserves active/persistent config equality, the reviewed profile
hash, strict metal validation, current-main and boot/config race checks. It
uses `no-reboot`, preserves unrelated config and waits for the materialized
profile to match.

An unchanged STATE-only boot can expose only active `v1alpha1` at integer
resource version `1`, without a `persistent` resource. Talos 1.11.3's
[acquisition controller](https://github.com/siderolabs/talos/blob/v1.11.3/internal/app/machined/pkg/controllers/config/acquire.go#L188-L193)
does not republish config already loaded solely from STATE; its pinned
[COSI runtime](https://github.com/cosi-project/runtime/blob/v1.10.7/pkg/state/impl/inmem/collection.go#L128-L198)
creates version `1` and increments every update. As in the existing Harbor
operator helper, only that exact initial version is accepted without a
persistent counterpart. Missing, malformed or later versions fail closed.
When both resources exist, every normalized document must match. After any
configuration mutation, both resources are mandatory and must match the
candidate; the boot exception cannot pass post-apply readback. Keep boot and
configuration race checks intact. Do not mount STATE or print private config
to work around an unavailable direct file read.

Independently read back only the public profile:

```sh
/path/to/talosctl-1.11.3 --talosconfig ~/.talos/config \
  --endpoints 10.1.0.199 --nodes 10.1.0.202 \
  read /var/lib/kubelet/seccomp/profiles/media-postgres-unix-only.json |
  python3 -I -c '
import json, sys
with open("clusters/homelab/talos/patches/media-postgres-seccomp.yaml") as source:
    expected = json.load(source)["machine"]["seccompProfiles"][0]["value"]
assert json.load(sys.stdin) == expected, "profile readback differs"
print("reviewed media PostgreSQL profile verified")
'
```

Require an isolated kernel check on the selected worker showing Unix sockets
work and IPv4/IPv6 socket creation is denied before running PostgreSQL there. Then
verify committed-row WAL recovery, integrity and exclusive writer handoff on
the isolated NFSv4.1 copy. Installing a profile, process restart and node-loss
recovery are separate acceptance steps.

For removal, first revert workload selection through reviewed GitOps and wait
for all referencing Pods and media Job/CronJob templates to clear. The existing
rollback guard is global: even a completed Job or the scheduled worker 1
CronJob reference blocks removal from worker 0. Leave an unused profile
installed until that separate rollback is safe; do not weaken this guard.
Once references are clear, preview with `--rollback`, then use:

The helper requires exact file `NotFound` readback after removal; transport or
authentication errors do not prove absence. Verify the same boot identity,
Ready/pressure conditions, unrelated profiles and the retained data afterward.

### Acer recovery containment preparation

Eligibility for `acer` (`10.1.0.199`) stages the **same** Unix-only profile for
future same-host, read-only Grafana SQLite backup containment. It installs no
profile, starts no recovery Pod, reads no database and changes no Grafana,
PostgreSQL or monitoring workload. The scheduled media restore stays on
`zimaboard-1`. Profile installation and backup/restore acceptance are separate.

Acer is the single control plane. Before any later operator preview/apply:

1. Save and independently verify a fresh
   [off-node etcd snapshot](talos-etcd-backup.md#save-a-backup), retain prior
   copies and confirm the existing private recovery material remains available.
   Keep snapshots outside Git and the cluster. Profile removal is not an etcd
   restore operation; an etcd restore requires its separate recovery procedure.
2. Verify direct authenticated LAN Kubernetes/Talos access, healthy etcd, Ready
   control plane, no node pressure and adequate memory/disk headroom. Preserve
   the current boot identity and the readiness of Grafana, Prometheus and
   Alertmanager. Stop if any baseline is degraded or changes during delivery.
   The profile helper enforces node/boot/pressure checks but does **not** create
   the required snapshot or verify application/etcd service health for you.
3. Use a clean checkout of the reviewed current `main`, Talos client 1.11.3 and
   the supported private client configuration. Keep all other maintenance,
   drains, reboots and control-plane configuration changes out of this step.

Read-only operator health checks, to be run separately from this source change:

```sh
kubectl get --raw='/readyz?verbose'
kubectl get node acer
kubectl -n monitoring get deployment grafana
kubectl -n monitoring get statefulsets
/path/to/talosctl-1.11.3 --talosconfig ~/.talos/config \
  --endpoints 10.1.0.199 --nodes 10.1.0.199 etcd status
```

Require API readiness success, a healthy etcd leader/member, unchanged boot and
available monitoring replicas; readiness alone does not prove alert delivery.
Follow the [control-plane runbook](talos-control-plane-maintenance.md#operator-talos-access)
for authenticated health inspection and recovery access. Record only sanitized
health evidence, never client credentials, raw machine config or snapshot data.

Preview the exact Acer candidate, then apply only after protected delivery and
completion of those operator gates:

Only the existing reviewed profile may be added. Strict metal validation,
current-main checks, active/persistent agreement, profile hash, unchanged boot
and bounded exact materialized readback remain mandatory. The helper uses
`apply-config --mode no-reboot`; do not substitute another mode, drain Acer or
restart etcd/Grafana to make delivery succeed. Re-run the health baseline and
the independent profile readback command above with `--nodes 10.1.0.199`.
Stop further work on any failed check; retain private evidence.

Before any future backup, separately prove AF_UNIX works and IPv4/IPv6 TCP and
UDP socket creation is denied in its exact contained process on Acer. A
matching profile file alone is insufficient. Keep source PVC access read-only,
exclude production credentials and inherited socket descriptors, bound the
probe's CPU/memory/storage and keep private outputs out of logs/termination
messages. The profile blocks process-created IP sockets; kernel NFS traffic
and filesystem access need their own verified boundaries. It does not make
SQLite-on-NFS safe, prove a consistent capture or authorize a database query.
Grafana and alert evaluation remain running until an independently verified
capture, isolated restore and monitoring-continuity handoff are accepted.

Rollback keeps the same snapshot, health and no-reboot gates. First stop and
remove profile selection from any separately authorized recovery workloads;
retain all production claims, source data and backups. The existing guard
blocks removal while **any** Pod or media Job/CronJob template references the
profile, including worker 1's scheduled restore. Do not weaken that guard or
remove unrelated workloads to bypass it. If future Grafana batch templates
are introduced outside `media`, clear their references as well before removal.
It is safe to leave an unused profile installed while those conditions hold.
Once all references are clear, preview the same Acer command with `--rollback`,
then add `--execute --expected-sha "$(git rev-parse HEAD)"` from current `main`.
Require exact `NotFound` readback, unchanged boot, healthy etcd/API/monitoring
and unchanged unrelated configuration afterward. A transport failure is not
proof of removal; do not retry with a reboot.

## Validation

Before applying the app registrations, render the desired state:

```sh
kubectl kustomize clusters/homelab/argocd/self-management
```

Render the storage desired state:

```sh
kubectl kustomize clusters/homelab/platform/storage
```

After syncing `platform-storage`, verify the child app and StorageClass:

```sh
kubectl -n argocd get application platform-storage nfs-subdir-external-provisioner
kubectl -n storage get deploy,pod
kubectl get storageclass nfs-default
```

Create a temporary PVC and pod that writes a file, delete the pod, recreate it
on another node if possible, and confirm the file is still present before
depending on stateful workloads.

Example PVC:

```yaml
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: example-nfs-default
  namespace: default
spec:
  accessModes:
    - ReadWriteMany
  storageClassName: nfs-default
  resources:
    requests:
      storage: 10Gi
```

For volumes pinned to a Talos node, review the free bytes, inodes and
runway in [EPHEMERAL filesystem monitoring](talos-ephemeral-monitoring.md)
before moving or expanding data.

## Daily recovery checks

The [Prometheus rules](../../clusters/homelab/apps/prometheus/job-prometheusrules.yaml)
track active daily CronJobs ending in `-backup` or `-restore-verification`.
`DailyRecoveryJobOverdue` warns after 30 hours since the last successful run,
or since creation if none succeeded. Seerr keeps its 27-hour warning.
Grafana owns the 30-hour checks for Deluge, Radarr and Sonarr configuration
backups and media PostgreSQL dumps. Review these thresholds before adding
a less frequent schedule. Prometheus skips suspended schedules and cannot
detect a deleted CronJob from these metrics alone.

Before upgrading, compare the expected schedule with the live CronJob,
its last successful time and the newest verified archive. Check Pending
Jobs for placement failures and confirm the intended volume is mounted.
Verify a restore in isolation before relying on that archive. A manual
Job can validate a backup without advancing the CronJob success timestamp.

Test missed runs and recovery locally without changing an alert route.
Run from the repository root with Go yq and promtool.

```sh
rules=clusters/homelab/apps/prometheus
work=$(mktemp -d)
yq '.spec' "$rules/job-prometheusrules.yaml" > "$work/recovery.yaml"
cp "$rules/tests/recovery-test.yaml" "$work/"
promtool test rules "$work/recovery-test.yaml"
```

## Backup Coverage

Backup and restore coverage is a hard readiness gate for persistent apps,
including those using automated sync. The table describes the expected
coverage and identifies retained recovery data for retired workloads.

<!-- markdownlint-disable MD013 -->

| App | Data classes | StorageClass | Backup expectation | Restore expectation | Rollback data behavior |
| --- | --- | --- | --- | --- | --- |
| Prometheus | TSDB blocks, WAL and head data | Retained local XFS on `acer` with the original NFS claim offline. [Upstream excludes NFS for TSDB storage](https://prometheus.io/docs/prometheus/latest/storage/#operational-aspects) | Independently stored native snapshot with head data or a complete fenced copy | During approved downtime, use the [offline recovery procedure](application-recovery.md#prometheus-tsdb-chunks). Verify isolated replay, historical and recent samples, then scrapes and rules after restart | Preserve all existing metrics, the original PVC, and the verified checkpoint through migration and rollback |
| grafana | SQLite, dashboards, config | `grafana-local` on `acer` after SQLite lock failures on NFS | Daily verified SQLite archives in seven weekday slots on QNAP `grafana-backups` | Follow [Grafana recovery](../workloads/inventory.md#grafana-sqlite-storage) | Preserve all three claims. The original `grafana` NFS copy predates local writes. |
| affine | PostgreSQL/pgvector database, uploaded blobs, instance config; ephemeral Redis cache/jobs | `nfs-default` for durable state; node-local `emptyDir` for Redis; former Redis AOF claim retained but unmounted | Coordinated NFS backup plus `pg_dump` before upgrades; Redis is excluded | Restore PostgreSQL and blob/config claims from one recovery point; Redis rebuilds empty and queued work may be lost | Preserve durable claims and the ECDSA signing key; preserve the inactive former Redis AOF claim during the tuning rollback window |
| deluge | authoritative config on `deluge-config-local`, retained NFS config/archive claim, shared downloads on `media-downloads` backed by `/media` | static local config PV plus retained `nfs-default` and static `/media` PV | Daily backup and isolated restore verification mount only `daily/` on `deluge-config`. Rotation applies to `daily/local-backups/`. Preserve the original `local-backups/` outside that mount. | Stop Deluge, restore one validated config archive into the local claim through a reviewed Job, then verify `/media/downloads` before app sync | Preserve the local PV, retained NFS claim, and `/media/downloads` |
| media-postgres | Sonarr, Radarr, and Prowlarr PostgreSQL databases | static `media-postgres-dhi18` on `acer`; retained `nfs-default` backup claim | Nightly role globals without password hashes, six custom-format dumps, and checksums on retained NFS; 14-day retention; nominal 24-hour RPO, but actual RPO is the newest verified set; Grafana warns after 30 hours without a verified success | Fence the writer with the repository recovery overlay, restore globals plus all six matching dumps, then restart the media apps | Preserve both claims; the NFS physical copy is stale after local writes begin |
| immich | Immich Valkey job queue | Retained 1Gi RWO claim `immich-valkey-data-nfs41` on `qnap-nfs41-retain`; currently unmounted | Manual private versioned S3 RDB capture and exact-version restore; a daily retained-NFS RDB smoke-backup component is staged but disconnected and suspended. No automatic offsite producer or measured recurring RPO | Verify isolated restore, seed the retained claim, then separately prove NFS-backed Valkey recovery before mounting it in the workload | Keep the original in-memory queue, S3 version, backup claim and unused data claim until the separate cutover succeeds |
| Octelium (retired) | Former PostgreSQL, Redis AOF and Enterprise package state | Retained QNAP backing data | PostgreSQL capture has ended | Follow the [retained archive procedure](application-recovery.md#retained-octelium-archives) for an approved historical recovery | Preserve retained data and S3 archive versions |
| prowlarr | configuration and PostgreSQL app/log databases | [Retained QNAP NFSv4.1 configuration](../../clusters/homelab/apps/prowlarr/config-storage.yaml) and separate media PostgreSQL | Application ZIP on the same NAS plus PostgreSQL logical dump | Stop the single writer before restoring. Verify the archive, configuration and both databases before starting. Test the indexer integrations. | Keep the original `prowlarr` claim offline. Reconcile newer writes before any rollback. |
| bazarr | local SQLite/config, generated subtitles on `media-tv` and `media-movies` | retained local config PV on `zimaboard-0`, separate retained NFS backup claim, shared static `/media` claims | Verified config/database backup to NFS; caption sidecars need NAS media backup coverage | Stop Bazarr through GitOps, restore a verified config/database archive to its local claim, restore caption files from media backups if needed, then verify both libraries | Preserve config/backup/media claims; reverting the app image does not reverse a database migration |
| radarr | `radarr-config-qnap` `active/`, PostgreSQL app/log databases, movies and downloads | `nfs-default` config and archive claims, local `media-postgres`, and static `/media` PVs | Nightly verified config archive on `radarr-config` with 14-day retention and PostgreSQL logical dump. `/media` needs separate backup coverage | Restore to `radarr-config-qnap` using the [config recovery procedure](#radarr-and-sonarr-configuration-recovery) | Preserve the current config and retained `radarr-config-local` for recovery |
| sonarr | `sonarr-config-qnap` `active/`, PostgreSQL app/log databases, TV and downloads | `nfs-default` config and archive claims, local `media-postgres`, and static `/media` PVs | Nightly verified config archive on `sonarr-config` with 14-day retention and PostgreSQL logical dump. `/media` needs separate backup coverage | Restore to `sonarr-config-qnap` using the [config recovery procedure](#radarr-and-sonarr-configuration-recovery) | Preserve the current config and retained `sonarr-config-local` for recovery |
| litellm | Native PostgreSQL caller-key and encrypted provider state, Git-managed routing, and SSM-backed bootstrap credentials | Dedicated `litellm-postgres` StatefulSet claim on `qnap-nfs41-retain` | Cover PostgreSQL and keep the current master and database credentials in their private store | Restore the full database under the [credential recovery contract](secrets-aws-ssm.md#litellm-native-key-and-provider-recovery) and verify caller authorization before reopening the gateway | Preserve the data claim and credentials |
| [OpenClaw](../operations/openclaw-personal-assistant.md) | NAS configuration and workspace plus local runtime, shared state and per-agent SQLite/Codex state | Four retained static claims, including Matrix device state, share the same `zimaboard-1` host storage. Retained NAS claims hold workspace, snapshots and archive staging | Runtime capture runs daily and excludes the Matrix device. Retain the verified versioned off-NAS retirement archive | Verify and restore the exact archive into isolated scratch with original writers fenced. The [compatible offline boot](../evidence/openclaw-enterprise-acceptance.md) is still unproven | Preserve all original claims, archive versions and private credentials |
| n8n-postgres | n8n workflows, users, credentials metadata, and execution history | `qnap-nfs41-retain` | NFS backup plus PostgreSQL logical dump before upgrades | Restore PostgreSQL PVC or logical dump before n8n app sync | Preserve PVC unless intentionally rebuilding from exports |
| n8n | instance config, encryption-key settings, and file-backed runtime data | `nfs-default` | NFS backup plus workflow export when available | Restore n8n PVC and n8n-postgres before app sync | Snapshot first, preserve PVC |

<!-- markdownlint-enable MD013 -->

### Prometheus local storage exception

The [Prometheus values](../../clusters/homelab/apps/prometheus/values.yaml)
select one writer on the retained 50 GiB XFS claim on `acer`. Scale to zero
during the claim switch. Preserve the original NFS claim, 15-day retention
and off-node backup. [Prometheus excludes NFS](https://prometheus.io/docs/prometheus/latest/storage/#operational-aspects),
including NFSv4.1, for its TSDB. This exception pins only the TSDB writer.
Alertmanager keeps its separate claim.

Before first use, check the health, free bytes and inodes of `/var` on `acer`,
including compaction, other local workloads and recovery scratch. A static
PV advertises capacity without enforcing a disk quota. Verify the exact
path `/var/lib/kubelet/prometheus-tsdb` is unused. Prepare it manually on that node
and confirm an empty directory, no symlinks and write access for UID 1000
and GID 2000. Kubernetes cannot create this native local volume's directory.
Stop if the path is missing, points elsewhere or contains unexpected data.
On subsequent starts, verify the existing data directory and binding.
Never repeat initial directory preparation on an occupied volume.

The first reserved PV at `/var/lib/prometheus-tsdb` is unusable. Talos
reported XFS under `/var`, but the kubelet mounted its container overlay
into the probe Pod. Keep the empty `tsdb-local` claim bound and unused.
The PV source is immutable. Never mount the kubelet parent into a Pod.

For the replacement, check `/proc/1/mountinfo` and the kubelet process
mount table using authenticated Talos access. The selected leaf must
resolve to the same writable XFS device in both namespaces. Verify the
Pod mount in `/proc/self/mountinfo` as well. Test directory and file
sync, atomic rename, exclusive locking and memory-mapped writes with
synthetic files under the Prometheus UID and GID. Compare a fresh read
after remount with the original bytes before accepting the target.

The replacement claim is
`tsdb-acer-prometheus-prometheus-kube-prometheus-prometheus-0`.
Verify its binding and node affinity with the original NFS claim still
bound. During approved downtime, stop the writer cleanly, verify the
fence, take a complete offline backup and test isolated replay before
changing the claim template. After replay, stop the isolated process,
release the mount and rename the validated directory to `prometheus-db`
on the same filesystem. Require the destination to be absent and sync
both parent directories. Keep the archive outside that data directory.

For large restores, bound dirty pages. Flush destination files in 8 MiB
batches and sync directories before promotion. On memory exhaustion,
retain the incomplete directory separately, verify the archive again and
extract into a fresh directory. Compare the entire restored capture to the
source before starting an isolated replay.

Resume one replica only after the backup is complete, isolated replay has
passed integrity checks, the target directory is the validated replay on
acer's XFS filesystem, both source and target PVCs still have their expected
bindings, and the operator has reconciled `tsdb-acer` with
`prometheus-tsdb-local`. Confirm there are no unexpected owners, mounts or
writers before setting replicas to one. After restart, verify the Pod mounts
the target PVC, historical and recent queries succeed, fresh targets scrape,
and rules evaluate. If any check fails, stop the writer and
preserve both claims and the archive.

If the target fails before accepting new writes, stop it and restore the
preserved source as the sole writer after confirming the target is fenced.
Once the target has accepted writes, keep it authoritative. Stop the
target, take and verify a complete offline backup of its data, then
reconcile the divergent histories before restoring service. Never run both
writers against the same data.
See [the rollout](https://github.com/Stuhlmuller/homelab/issues/2467) and
[the storage move](https://github.com/Stuhlmuller/homelab/issues/867).

## Validation Notes

- Read-only `showmount -e 10.1.0.2` verified `/homelab` is exported only to
  `10.1.0.199`, `10.1.0.200`, `10.1.0.201`, and `10.1.0.202`.
- Read-only `showmount -e 10.1.0.2` on 2026-05-26 verified `/media` and
  `/homelab` are exported to `10.1.0.199`, `10.1.0.200`, `10.1.0.201`, and
  `10.1.0.202`.
- Read-only `kubectl get storageclass` reported no resources before this
  storage integration was added.
- Persistent app Terragrunt units were checked on 2026-05-24. Prometheus,
  Grafana, Deluge, Prowlarr, Radarr, Sonarr, LiteLLM, OpenClaw,
  and n8n now name `platform-storage` as a stack dependency. Its Application
  is configured in `IaC/homelab/us-west-2/apps/platform-storage/stack.hcl`.
- The live `nfs-subdir-external-provisioner` Application was verified healthy
  on 2026-05-24.
- A temporary PVC smoke test on 2026-05-24 dynamically provisioned storage,
  mounted it into a pod, wrote `smoke.txt`, read it back, and then removed the
  temporary PVC, pod, and smoke-test StorageClass.
- Read-only QNAP checks on 2026-05-25 confirmed `/homelab` remains exported
  only to `10.1.0.199`, `10.1.0.200`, `10.1.0.201`, and `10.1.0.202`. The same
  audit found NFSv2 still advertised through RPC, while the Kubernetes
  StorageClass mounts with NFSv3. Retirement remains subject to the declared
  management prerequisite under [NAS Configuration](#nas-configuration).
- Read-only inspection on 2026-07-29 measured 311 `media-postgres` NFS writes
  over 20 seconds with roughly 26.9 seconds queued, 8.1 seconds RPC round-trip,
  and 35.0 seconds total execution per write. Concurrent failures affected
  NFS-backed workloads on every active node while all nodes remained Ready and
  physical NIC errors stayed at zero. This evidence drove the local
  `media-postgres` cutover; QNAP remains the backup rather than active database
  path.

## Harbor OCI registry

Harbor retains `harbor-postgres-qnap` and `harbor-postgres-dhi` across the
PostgreSQL cutover. Confirm the live Pod mounts the claim selected by the
StatefulSet before allowing writes. Registry blobs use
`harbor-registry`, and the daily 03:35 Pacific backup writes checksummed globals
and a logical database dump to `harbor-postgres-backup`. All four claims use
retained NFS storage on the same QNAP. The `harbor-postgres-local`
volume on `acer` is the retained former database claim. Before serving from
that claim, recover or reconcile writes accepted since cutover and verify the
resulting recovery point.

Fence pushes and garbage collection before capturing or restoring a matched
database dump and registry blob snapshot. Use the reviewed maintenance values
and Kustomize component together when fencing the application. Keep independent
copies of the paired database and blobs outside the NAS. Preserve separate
protected backups of the encryption key and signing Secret, and retain the
public verification key. Retain GHCR migration sources until the coordinated
restore is proven in isolation. See the
[maintenance values](../../clusters/homelab/apps/harbor/maintenance-fence.values.yaml),
[maintenance component](../../clusters/homelab/apps/harbor/maintenance-fence/kustomization.yaml)
and [archived restore sequence](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/harbor/README.md#restore-and-rollback).

## Independent application publication candidate

See [application recovery](application-recovery.md) for HOME-2 inventory,
version-specific publication code, staged destination/permissions/scheduling,
paired DB/blob contracts and synthetic restore evidence. This does not change
the current QNAP-backed jobs or activate independent backups. Actual remote
retrieval, enforced restore containment and application acceptance remain gates.

## AdGuard work cache

AdGuard declares a retained 1Gi `nfs-default` work claim and one Recreate writer.
The work directory retains downloaded filters across replacement; initialized
configuration is rebuilt in memory from Git and the protected SSM administrator
credential. UI edits are not durable configuration. Loss of the claim requires a
fresh filter download before filtering readiness can pass. This claim is not a
configuration backup. See the [isolated recovery procedure](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/adguard/README.md#isolated-recovery-verification)
for replacement and fresh-cache checks and their limits; independently preserve
AWS administrator access and encrypted state recovery material.

## Multica retirement

Multica is retired. Its failed restore no longer gates migrations. Preserve
the independent backup archives and NAS snapshots. Do not restore the
Application or sync the old chart during removal.

Stop the frontend, runtime, backend and database in order. Confirm no
consumers remain and compare each claim UID with its bound Retain volume.
Only the dedicated uploads, PostgreSQL and workspace subdirectories on
QNAP and the runtime directory on the local volume belong to this app.
Never clean the export root, the shared provisioner, or any archive.
Check for nested mounts, backup material and other owners before removing
live files. Verify each directory independently before releasing its claim.
An uncertain path stays untouched.

Check the private HTTPS root and WebSocket route, both DNS replicas,
the absence of Multica workloads and removal of the historical monitor.
Reverting source cannot recover erased files. Any recovery would require
separate authorization and an isolated restore from retained backups.
