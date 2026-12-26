---
type: runbook
title: "Cleanuparr"
description: "Queue observation, dry-run verification and recovery while the application is paused."
tags: [homelab, operations]
sources:
  - id: openwiki-source-7f9ff350ea064ae90ac1c51a
    resource: repo://clusters/homelab/apps/cleanuparr/kustomization.yaml
  - id: openwiki-source-7e81703dd3cb7425c19d4118
    resource: repo://clusters/homelab/apps/cleanuparr/reconcile_and_backup.py
  - id: openwiki-source-bca872e006a1f08e6b6788b5
    resource: repo://clusters/homelab/apps/cleanuparr/values.yaml
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T05:58:02.198Z
---

# Cleanuparr

Cleanuparr monitors the Sonarr, Radarr and Deluge queues. Its
[deployment](../../clusters/homelab/apps/cleanuparr/values.yaml) requests
zero replicas. The [Kustomization](../../clusters/homelab/apps/cleanuparr/kustomization.yaml)
retains backups but omits the HTTP reconciliation job while the app is paused.

The [bootstrap](../../clusters/homelab/apps/cleanuparr/reconcile_and_backup.py) verifies
dry-run mode before enabling scheduled observation. The hourly stall rule
requires 168 consecutive observations without progress and excludes private
torrents. Progress resets the counter. Manual runs can advance it faster,
so 168 strikes do not prove a full week has elapsed. Download Cleaner,
orphan removal, failed-import cleanup, metadata cleanup, Malware Blocker,
Blacklist Synchronizer and Seeker remain disabled under this policy.

## Access and configuration

The private Traefik/Tailscale route is <https://cleanuparr.stinkyboi.com>.
First-account setup endpoints are excluded from that route. The following
steps describe the PostSync job when enabled. It
creates a generated `homelab-admin` account and stores its credentials privately
at `/config/bootstrap-admin.json` on the retained config claim. An authorized
operator can read that file through the Kubernetes API; never paste it into Git,
issues or logs. Change the managed account password only with its stored file
updated through a reviewed operator path, or subsequent reconciliation will fail.

The first PostSync init container runs as QNAP guest UID 65534 and reads only
`active/config.xml` from each current Sonarr and Radarr claim. It stages the
two API keys and the private PostgreSQL query files on a memory-backed volume.
Sonarr masks download-client credentials in its HTTP API. The second init
container uses the query files to read exactly one enabled Deluge password in
a read-only PostgreSQL session. The reconciler runs with its local config
identity, UID/GID 1000, and mounts only the three derived credentials read-only.
The Cleanuparr Deployment mounts its own config and has no Arr file or media
access. The QNAP config and derived credentials stay private.

Bootstrap tests each integration, sets and verifies dry-run before enabling any
job, and reconciles named managed entries without duplicates. Only syncs
that run the hook reassert these settings. Actual cleanup requires a reviewed
configuration change, verification of successful imports and seeding policy.
Do not use missing hardlinks to classify orphans until the shared media mount
layout has been corrected. This deployment does not repair existing duplicate
copies or change Sonarr/Radarr paths.

## Storage and recovery

SQLite state uses a retained 1 GiB local claim on `zimaboard-0` at
`/var/lib/cleanuparr`; this capacity is descriptive, not a quota. The initial
PostSync backup and daily backup at 05:22 America/Los_Angeles use SQLite's online
backup API, verify integrity and archive credentials, data-protection keys and
settings to a retained NFS claim. Both join the shared exclusive-batch group;
required hostname anti-affinity prevents them from sharing a node with another
participating batch job. The daily slot starts seven minutes after Bazarr's
04:45 backup window, preserving its 30-minute deadline and a seven-minute buffer.
Archives are private and retained for 14 days. The local disk and QNAP remain
separate failure domains, but the backup is not an off-site copy.

Keep the source claim read-only during pauses. After a clean shutdown,
[SQLite WAL mode](https://sqlite.org/wal.html#read_only_databases) may need to
create missing sidecar files just to open a database. For a WAL database with
no WAL, shared-memory or journal file, the backup opens a private copy in the
job's bounded scratch directory. It checks the copy against the source and
rejects file changes or sidecars appearing during the snapshot. With sidecars
present it uses SQLite directly so committed WAL records stay visible. Never
discard a journal or force an immutable open to work around a failed backup.

After a pause, confirm the old Pod has exited and a new PostSync archive was
published. Mount both claims read-only in isolation. Restore the three databases
into private scratch and check integrity and logical contents against the
stopped source. Confirm the account file is present without printing it. If
verification fails, keep the source and earlier archives, leave the writer
stopped and investigate before the next maintenance step.

The empty `cleanuparr-config-qnap` claim stages storage for configuration and
data-protection keys. The Deployment and jobs still use the local claim.
Cleanuparr 2.11.3's
[PostgreSQL migrator](https://github.com/Cleanuparr/Cleanuparr/blob/v2.11.3/docs/docs/installation/database.mdx)
converted all three SQLite databases from the Dec 1 QNAP backup in isolation.
Per-table counts matched across 44 tables and 13,854 rows. PostgreSQL heap and
index checks passed, and a second import refused the populated target. Use a
private writable scratch copy of the backup for migration. The SQLite driver
needs to create WAL sidecars even with a stopped source.

For recovery, stop the writer through GitOps, retain the damaged claim, validate
an archive's three SQLite databases with `PRAGMA integrity_check`, and restore
all archived files together into the local config directory with UID/GID 1000
and private permissions. Restore the bootstrap account file and data-protection
keys together with the databases. Resume through GitOps and verify connections
and dry-run before enabling schedules. A new installation can instead reconstruct
managed settings, but loses history and requires new login credentials.

## Delivery and verification

Register through `IaC/homelab/us-west-2/apps/cleanuparr` only after the reviewed
Harbor `cleanuparr` publication scope succeeds. The registration depends on
platform-storage, Sonarr, Radarr and Deluge; runtime also needs media-postgres,
Traefik and private DNS. The Application uses the existing `homelab` project
because it owns a static local PV and StorageClass.

To resume, review the replica count, reconciliation hook and both Kuma
monitors together. Verify the next scheduled backup after recovery.

Before merging an auto-synced hook change, verify Sonarr, Radarr, Deluge and
media PostgreSQL readiness. Check that `sonarr-config-qnap` and
`radarr-config-qnap` are Bound and each app mounts its `active/` directory.
Confirm the private `config.xml` files are readable by guest UID 65534 using
ownership and mode metadata. After rollout, verify the exact PostSync revision
and the hook's successful integration receipt without reading credential data.
