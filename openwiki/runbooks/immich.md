---
type: runbook
title: "Immich"
description: "Immich in the homelab."
tags: [homelab, operations]
sources:
  - id: openwiki-source-2026d031a64128443af396d2
    resource: repo://clusters/homelab/apps/immich/backup.yaml
  - id: openwiki-source-91ce531375cec1a4a88187e7
    resource: repo://clusters/homelab/apps/immich/server.yaml
generated: { by: "codex", at: "2026-12-28T19:19:07.044Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-12-28T19:23:07.357Z
---

# Immich

Immich v4.0.1 stores photos and videos on the retained QNAP-backed
`immich-library` claim. Its dedicated PostgreSQL 18 with VectorChord runs on
`acer` with retained local storage. Valkey holds the job queue in memory.
After a Valkey restart, requeue interrupted jobs from the Immich admin UI.
Machine learning and its dependent search and face features are disabled
to fit the available memory. Photo uploads, browsing, and sharing within
the private network use the normal Immich server.

## Browser access and recovery

See [Pocket ID linking](pocket-id.md#immich) before assigning another user.
The ordinary login starts Pocket ID. The [recovery login](https://immich.stinkyboi.com/auth/login?autoLaunch=0)
keeps the local form available. Keep the mobile callback and verify
background uploads after changing the client.

Changing immich.json replaces the server Pod. Check node reservations
and pending batch jobs first. During the automatic login rollout a
Renovate job claimed the free GiB before the replacement could schedule.
Use `kubectl -n immich describe pod -l app.kubernetes.io/name=immich`
to distinguish insufficient memory from an identity failure. Watch
the active job and the Deployment as reservations are released. The
server working set peaked above 800 MiB in the preceding day.

## Valkey placement and queue preservation

Valkey has no persistent volume. It disables snapshots and AOF, so replacing
its Pod loses the queue. Pause the Immich server and keep Valkey running during queue maintenance.
Verify the source UID, zero server replicas, no active writers, the client
authorization policy, key count, expirations and available memory before
capture. Record the private fence reference. Stop on new clients or writes.

Use [Valkey CLI](https://valkey.io/topics/cli/) in the pinned Pod. Confirm
diskless synchronization, checksums and enough free tmpfs and cgroup memory
for a fork and the RDB. Write to a regular file. With diskless synchronization,
streaming this build directly to stdout left a 40-byte EOF marker in the copy.
Check the regular file before transferring it. Keep all data and checksums
private on an encrypted operator volume outside Git.

```sh
set -eu
umask 077
capture=$(date -u +%Y%m%dT%H%M%SZ)
mkdir -m 700 "$capture"
kubectl -n immich exec "$verified_pod" -- sh -ec '
  umask 077
  test "$(stat -f -c %T /dev/shm)" = tmpfs
  tmp=$(mktemp -d /dev/shm/immich.XXXXXXXX)
  trap '\''rm -f "$tmp/dump.rdb" && rmdir "$tmp"'\'' EXIT
  valkey-cli --rdb "$tmp/dump.rdb" >/dev/null
  valkey-check-rdb "$tmp/dump.rdb" >/dev/null
  sha256sum "$tmp/dump.rdb" >&2
  cat "$tmp/dump.rdb"
' >"$capture/dump.rdb" 2>"$capture.check"
(cd "$capture" && shasum -a 256 dump.rdb)
```

Compare the transferred SHA-256 with the private check log. Repeat the
source checks. Restore the copy using the same admitted image in a separate
namespace with a single-Pod quota, no service, no credentials, RAM scratch,
the verified Unix-only seccomp profile and Valkey TCP port zero. Verify that
IP sockets fail before loading any data. Run `valkey-check-rdb` and compare
all key names, types, values and expirations through a private Unix socket.
Stop the restore cleanly and remove only the verified scratch namespace.
Keep the source and all backups.

Record `capture.json` with `captured_at` matching the UTC directory name,
`writers_fenced` true, a nonempty `approved_fence_reference`, the independently
verified `checked_rdb_sha256` and `isolated_restore_matches` true. These are
operator attestations. The publisher verifies their presence and digest
binding. Generate `SHA256SUMS` over `dump.rdb` and `capture.json` and follow
[manual publication](../guides/application-recovery.md#manual-publication-and-retrieval)
with `--app immich-valkey`. Retrieve the exact versioned set in a fresh private
workspace. Repeat the isolated restore from that copy before any transfer.

The current mesh policy admits only the Immich server to the queue.
Restore through a private Unix socket on a distinct target and verify
routing before switching. Do not grant general peer access or restart the
original. Keep the server paused until its separate resume window.

### Inactive NFS Valkey writer guard

The [writer guard](../../clusters/homelab/apps/immich/qnap-writer/writer.pl) is not referenced by the active
Immich Kustomization or Valkey Deployment. It is a reviewed startup boundary
for the retained `immich-valkey-data-nfs41` claim. Adding this file does not
mount the claim or change the running memory-only queue.

The guard requires UID/GID `65534`, one hard writable NFSv4.1 mount exactly at
`/data` with `local_lock=none`, and a private `/data/immich-valkey` subtree owned
by that identity. The subtree contains only `dump.rdb`, `writer.lock`, and
`appendonlydir/`; unrelated synthetic drill directories elsewhere on the PVC
are untouched. All private files are single-link regular files with mode
`0600`, and private directories use `0700`. The mount root's provisioned mode
is preserved.

Before starting Valkey, the guard checks `dump.rdb` with `valkey-check-rdb` and
the complete AOF manifest with `valkey-check-aof`, without repair flags. It
requires one RESP `.base.aof` and rejects a `.base.rdb` preamble. An
[empty database rewrite](https://github.com/valkey-io/valkey/blob/9.1.2/src/aof.c#L2452-L2473)
can leave a zero-byte base or increment. Both still require the full native
check. An empty file alone cannot prove expected key counts. Compare records
with the verified source during recovery before reopening access.
Valkey is fixed to
`appendonly yes`, `appendfsync always`, `aof-use-rdb-preamble no`, and
`aof-load-truncated no`. The guard takes a nonblocking writer lock and creates
an atomic durable `writer.active` marker before data/integrity checks. It keeps
the lock through the server child. A failed data/integrity check or unclean exit
leaves the marker in place and blocks restart. There is no automatic stale
takeover or repair. Mount and path validation fail before writing. After a clean
shutdown, it syncs the NFS data, rechecks both native formats, then removes its
own marker and releases the lock.

The preseeded `dump.rdb` is not a rollback copy after Valkey accepts writes.
Retain the complete AOF and off-volume backup and use isolated restore for
recovery. The guard adds no bind override or auth setting. Preserve the existing
Istio/NetworkPolicy boundary when a separately reviewed workload integration
is prepared. Any mount stall can block the hard-mount process.

An independent retained NFSv4.1 backup claim and daily RDB capture component
are staged under [`valkey-backup/`](immich-valkey-backup.md). The active
Kustomization omits this component and its CronJob is suspended. Each capture runs
the native checker and starts the exact RDB in an isolated TCP-disabled Valkey
process. This is only a local copy on the same NAS, with no pruning or offsite
publication. Keep the manual versioned S3 capture and exact isolated comparison
as the independent migration gate. Do not enable the schedule until QNAP space,
restore compatibility and an independent retained copy are verified.

Run the offline regression checks with the same Perl modules as the image.

These tests use synthetic local files and fake checker executables. They do not
prove the admitted image's modules or native checker behavior on QNAP. Keep the
guard inactive until exact-image, NFS, restore and protected rollout checks pass.

## Capacity pause

Scaling the server to zero frees 768 MiB of requested memory. During a pause,
uploads, browsing and background processing are unavailable.
Keep Valkey running to preserve the queue. PostgreSQL and its scheduled
backup continue independently. Keep all claims bound, including the two
unused QNAP database claims and the NFSv4.1 queue claim. Check the last backup
and both running services.

```sh
kubectl -n immich get deployment,statefulset,pvc,cronjob
kubectl -n immich get jobs --sort-by=.metadata.creationTimestamp
```

Before resuming, verify available capacity, the library mount, the latest
successful database dump and the existing image. Restore one server replica
in `server.yaml` and its workload in the [Kuma catalog](../../clusters/homelab/apps/uptime-kuma/monitors.json)
in one reviewed PR. Follow the delivery checks below and verify queued
work and upload completion before closing the maintenance window.

## Access and first setup

Use [Immich](https://immich.stinkyboi.com) on the homelab tailnet. The
same URL works in the mobile app. Traefik's private route excludes
first-admin registration and the pre-admin restore endpoint. A cluster operator creates the first admin
from a workstation with the homelab Kubernetes context.

```sh
kubectl -n immich port-forward svc/immich 2283:2283
```

Open [the local Immich setup](http://127.0.0.1:2283) and choose the owner
email and password. Close the port-forward, sign in over the tailnet,
and upload and download a disposable image to verify the storage path.

## Storage and recovery

- The library claim requests 250 GiB. The QNAP provisioner uses a shared
  export, so the capacity request is advisory. Check actual NAS free space
  before importing a large library.
- The 20 GiB PostgreSQL claim is node-local and advisory. A Talos wipe or
  disk failure on `acer` requires a database restore. Argo CD preserves both
  claims and their namespaces or storage resources on removal.
- `immich-valkey-data-nfs41` is a retained 1 GiB `ReadWriteOnce` claim on
  `qnap-nfs41-retain`. It remains unmounted. Valkey runs
  memory-only until a separately reviewed cutover verifies NFS-backed
  persistence and recovery. The requested size is advisory and does not quota
  the QNAP export.
- External Secrets projects separate generated PostgreSQL credentials.
  Only PostgreSQL and the backup job mount the administrator password.
  Immich uses a non-superuser database owner. PostgreSQL initializes
  VectorChord and earthdistance before Immich starts. Review extension
  upgrades and database password rotation as database migrations.
- The backup CronJob writes daily PostgreSQL custom-format archives to
  `/library/postgres-dumps` in the backup Pod (`/data/postgres-dumps` in
  the server) and keeps approximately two weeks. It uses
  [exclusive batch placement](../architecture/cluster-topology.md#workload-scheduling)
  on nodes with the `6gi-plus` label. Check `kubectl -n immich get jobs,pods -o wide`
  for a completed backup on one of those nodes. Each backup Pod
  makes up to five authenticated database checks before starting the dump.
  Before publishing,
  it requires table definitions and data entries for the Immich user, asset,
  album and migration tables. An initialized library can have zero photos.
  A database that only contains the PostgreSQL extensions fails this check.
  Before publication, [pg_restore](https://www.postgresql.org/docs/18/app-pgrestore.html)
  also reads the archive into `/dev/null` to catch truncated data after
  a readable table of contents. This check does not execute SQL.
  A failed backup preserves earlier archives. The database
  archive contains private metadata and must be protected like the photos.
  Keep an independent copy of the library and a matching database archive
  to recover from NAS loss. Before relying on this recovery path, restore
  both into an isolated test instance and verify representative assets.

For recovery, start a separate empty PostgreSQL instance with the same
major version and extensions. Create the application role as the init SQL
does, restore a selected archive as the database administrator with
`pg_restore --exit-on-error --single-transaction --dbname=immich`, and
mount the matching copy of the media volume. Start Immich only after the
restore completes. Check the restored account, albums, and original files
before switching traffic. Do not overwrite the only retained copy.

### Independent recovery on Acer

The [retained recovery volume](../../clusters/homelab/apps/immich/recovery.yaml)
is prebound to `immich-recovery-local` outside the database path. It
protects against NAS loss. Acer failure also loses this copy and the live
database, so keep the daily dumps on QNAP. The 12 GiB request is advisory.
Check real disk space before each manual checkpoint. Leave enough for the
live database and the previous verified copy. There is no automatic refresh.

1. Test operator GPG signing and decryption. Record the application and
   database image digests. Check that no production Pod mounts the archive.
   Use short-lived, tokenless Pods labeled
   `app.kubernetes.io/name=immich-recovery` outside all Service selectors.
   Verify the namespace default deny in both directions before transfer.
2. Follow [Immich's online ordering](https://docs.immich.app/administration/backup-and-restore/#backup-ordering).
   Stream a fresh PostgreSQL custom-format dump first, then a tar of the
   read-only library including hidden markers. Exclude the redundant
   `postgres-dumps` directory. Sign and encrypt both streams on the operator
   host. Only ciphertext may enter the dedicated archive writer. Use a
   private new staging directory and refuse overwrites.
3. Flush, remount read-only, compare both SHA-256 hashes and verify both
   signatures and decryption before accepting the pair. Keep keys outside
   Kubernetes. Restore into bounded isolated scratch with no production
   mounts or credentials. Compare user, album and asset counts and verify
   every original against its restored database checksum. Discard an
   inconsistent capture and retry. Concurrent uploads may leave extra files.
4. Verify the restored application locally, remove temporary Pods and keep
   only the encrypted pair and private receipts. Pause updates if recovery
   fails. Check compatibility before rolling back a migrated database.

For the v4 upgrade checkpoint, verify the operator signature on
`SHA256SUMS` and check all listed files before restoring. Decrypt and
verify `complete.gpg` as a PostgreSQL custom dump. Check the dump with
`pg_restore --file=/dev/null` before use. A broken stream can leave a
valid signature on a truncated dump. For `library.tar.gpg`, decrypt and
verify `media-key.gpg` on the operator host and pass its contents directly
to GnuPG through a private file descriptor. Never put the one-time
passphrase in arguments, logs or a Kubernetes Secret. The archive writer
received encrypted media from a separate read-only library container.

### Stage and qualify the NFSv4.1 PostgreSQL target

The retained `immich-postgres-data-nfs41` claim reserves a separate QNAP
subdirectory. It stays unmounted while PostgreSQL writes to
`immich-postgres-local`. Keep the unused NFSv3 `immich-postgres-qnap` claim
and the library claim. The new 20 GiB request is advisory.

Before switching the writer, verify the target binding, physical capacity and
effective hard NFSv4.1 mount with `local_lock=none`. Restore an independently
retained current backup into a separate recovery namespace on distinct
storage using the deployed PostgreSQL 18 and VectorChord image. Use the QNAP
guest mapping for the rehearsal and verify the exact directory ownership and
mode with the intended database process identity. The current UID/GID 999 and
root ownership initializer are for the local volume. Verify catalog counts,
extension versions and representative assets against the recovered database.

Prove remote writer exclusion, WAL recovery after an interrupted write, and
handoff after independently confirming the prior writer stopped. Fence Immich
and its database before seeding the final target, preserve the original, and
verify rollback. After accepting writes on QNAP, preserve those writes before
returning to the old claim.

## Delivery and verification

The [Terragrunt unit](../../IaC/homelab/us-west-2/apps/immich/stack.hcl)
registers the Argo CD Application. Harbor publishes the three exact image pins
before registration. The targeted apply requires the AppProject destination,
External Secrets store namespace access, ingress, DNS, and storage to be ready.

After apply, verify Argo CD using the observed exact main commit and check
claim bindings, the PostgreSQL rollout, and HTTPS from the tailnet.

A healthy HTTP response confirms connectivity. First sign-in and a
round-trip of a disposable image confirm the user path. Revert the reviewed
application or route to stop serving it, preserving the data claims. A Git
revert cannot undo PostgreSQL migrations or restore deleted media.

## Runtime image pulls

Workload Pods use the namespace’s `harbor-proxy-dockerhub-pull` or
`harbor-proxy-ghcr-pull` reader for each pinned image. Verify the matching
ExternalSecret is Ready before rolling out a replacement Pod.
