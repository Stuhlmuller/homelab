---
type: runbook
title: "Cleanuparr"
description: "Cleanuparr in the homelab."
tags: [homelab, operations]
---

# Cleanuparr

Cleanuparr 2.11.3 observes the existing Sonarr, Radarr and Deluge download queue.
The initial deployment is dry-run only: it cannot automatically delete media
through its scheduled jobs. An hourly public-torrent stall rule records strikes;
168 consecutive hourly observations without progress are required. Private
torrents are excluded. Strikes count observations, not elapsed age; manual
runs can accumulate strikes faster than the hourly schedule. Download Cleaner, orphan removal, failed-import cleanup,
metadata cleanup, Malware Blocker, Blacklist Synchronizer and Seeker are disabled.

## Access and configuration

The private Traefik/Tailscale route is <https://cleanuparr.stinkyboi.com>.
First-account setup endpoints are excluded from that route. A PostSync job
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
job, and reconciles named managed entries without duplicates. Every Argo sync
reasserts these settings. Enabling actual cleanup requires a separate reviewed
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

Run:

```sh
python3 -I scripts/ci/cleanuparr-bootstrap-test.py
kubectl kustomize clusters/homelab/apps/cleanuparr
```

After protected merge, dispatch `terragrunt-apply.yml` at exact current main
with `argocd_app=cleanuparr`. Verify Argo's exact revision and Deployment using
`scripts/verify-gitops.py`, the successful `cleanuparr-reconcile` hook, authenticated
integration tests, dry-run settings, `/health/ready`, and the private UI route.
Reverting registration must preserve the retained claims; reverting configuration
does not restore deleted media. No deletion is enabled by this initial deployment.

Before merging an auto-synced hook change, verify Sonarr, Radarr, Deluge and
media PostgreSQL readiness. Check that `sonarr-config-qnap` and
`radarr-config-qnap` are Bound and each app mounts its `active/` directory.
Confirm the private `config.xml` files are readable by guest UID 65534 using
ownership and mode metadata. After rollout, verify the exact PostSync revision
and the hook's successful integration receipt without reading credential data.
