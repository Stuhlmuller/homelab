---
type: runbook
title: "Independent application recovery (HOME-2)"
description: "Independent application recovery (HOME-2) for the homelab."
tags: [homelab, guides]
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T17:10:04.754Z
sources:
  - id: openwiki-source-3b8bd275982544d15aed355b
    resource: repo://clusters/homelab/apps/devlake/backups.yaml
  - id: openwiki-source-7b4170769f9774faa393cc13
    resource: repo://clusters/homelab/apps/devlake/operator/archive.yaml
  - id: openwiki-source-0f4ce4b89941fe6815c85c87
    resource: repo://clusters/homelab/apps/dispatcharr/postgres-statefulset.yaml
  - id: openwiki-source-41738fe6f6e5509f8b21ebde
    resource: repo://clusters/homelab/platform/storage/kagent-postgres-nfs41/kustomization.yaml
generated: { by: "codex", at: "2026-12-26T18:25:43.485Z" }
---

# Independent application recovery (HOME-2)

## Image automation pause and recovery controls

Image updates are journaled with `auto_merge: false` and `auto_inactive: false`.
An unresolved deployment blocks routine updates. A rollback may use only the
same application's retained known-good deployment after a fresh `safe`
current-data result; `unsafe` and `unknown` results pause and alert without
restoring data. `pause-reject` is control-only and records the failed digest.
The journal persists one recovery attempt before any ref movement, so restart
cannot create a second revert. Resume requires reviewed resolution and a new
healthy baseline.

The fixture uses synthetic deployment records. It checks that the gate blocks
updates for a paused application, that recovery accepts one safe attempt, and
that a second attempt or unknown data safety is rejected. A successful run exits
with status 0 and leaves the repository journal untouched.

This is a **staged implementation, not operational recovery proof**. Source was
revalidated at `32dc911c8f86638ae2e2012afbe7f80c4d3f17b3` on 2026-09-29.
That source review inspected no live cluster, S3 bucket, operator-managed
backup or recovery secret. Later workload-specific evidence is recorded below
and in the linked runbooks. Other independent backup coverage remains **unknown**;
confirm its destination, credential custody, last retrieved version and restore
record before creating another destination. No spending or permission change is
approved by this document.

## Inventory and recovery contracts

Targets below are proposals, not achieved service levels or accepted data loss.
RPO is measured from the recovered source capture time, never the upload time.
RTO begins at disaster declaration and includes infrastructure, secrets and app
startup, not merely `pg_restore`. Owner approval of each loss budget is pending.
For all rows, AWS SSM, etcd and identity recovery must be available when the
cluster or NAS is down. Etcd snapshots contain Kubernetes state. PVC contents
require their own copies.

<!-- markdownlint-disable MD013 -->

| State and source | Current source-declared coverage | Proposed RPO / RTO | Remaining recovery requirement |
| --- | --- | --- | --- |
| Media PostgreSQL (`apps/media-postgres`) | Six nightly DB dumps + globals to QNAP; active data on Acer | 24h / 8h | All six are required by publisher; separate `pg_dump` snapshots do not establish cross-database atomicity. Fence all media writers for coordinated app/config recovery |
| Immich server (`apps/immich`) | QNAP library and daily PostgreSQL dumps on the same claim | Not established | Keep server updates paused until an [independent library and matching database restore](../runbooks/immich.md) verifies original assets in isolation. The daily dump alone cannot recover from NAS loss. |
| Immich Valkey (`apps/immich`) | Volatile in-memory queue; new fenced RDB recovery set can use the existing versioned application-backup bucket | No loss accepted for the planned move / not established | Valkey restart loses queued work. Keep Immich paused; capture with remote `valkey-cli --rdb`, publish and retrieve the exact private RDB, check it with the pinned Valkey tools, restore in quota-bound isolation, and compare every key/type/value/TTL. A reviewed target transfer path and service cutover must pass before any Valkey roll. |
| Kagent (retired) | [Retained QNAP claims](../runbooks/kagent-postgres-storage.md) | Offline | Preserve both claims and archived backups. |
| AFFiNE (`apps/affine`) | NFS PostgreSQL 16/pgvector, blobs and config; dormant [protected paired checkpoint](affine-checkpoint.md) | 24h / 8h | Paired publication adapter accepts `globals.sql`, `affine.dump`, `blobs.tar`, `config.tar`, `capture.json`; fence all writers and verify the fence live, then capture one window; preserve ECDSA signing key and extensions. Ephemeral Redis/queued work loss needs approval |
| n8n (`apps/n8n`, `apps/n8n-postgres`) | NFS DB, config and file-backed state; no independent scheduled set | 24h / 8h | Quiesce workflows/webhook writers, pair dump and files, retain the exact credential encryption key; disable outbound workflows during drill |
| Harbor (`apps/harbor`) | Active DB (`harbor-postgres-qnap`), logical backups and registry blobs use separate claims on the same QNAP; Acer claim is retained from the prior layout | 24h / 8h | Fence pushes/GC and pair a verified DB dump with matching blobs. Keep independent copies outside QNAP, restore the encryption key and signing Secret separately, and retain the public verification key. DB dump excludes the private signing key. See [Harbor storage and recovery](storage-nfs.md#harbor-oci-registry) |
| Langfuse (`apps/langfuse`) | NFS PostgreSQL/ClickHouse/Valkey; S3 raw events expire after 30d; protected one-shot PostgreSQL checkpoint and isolated restore [passed on October 25, 2026](https://github.com/Stuhlmuller/homelab/actions/runs/40178714316) | 24h / 8h | Before a move or retirement, coordinate fresh stopped-writer PostgreSQL, ClickHouse, Valkey and raw-object-version captures; independently restore them with the application encryption/salt secrets and verify startup/ingestion. Decide queue losses. The PostgreSQL-only receipt and lifecycle-managed raw-event bucket do not establish whole-service recovery |
| Dispatcharr (`apps/dispatcharr`) | NFS PostgreSQL and runtime files, paired publication dormant | 24h / 8h | Capture `globals.sql`, `dispatcharr.dump`, `data.tar` and a reviewed writer-fence attestation from one stopped state. A local encrypted checkpoint passed isolated PostgreSQL 17 and archive restoration. Restore logically into a fresh PostgreSQL 17 cluster at `postgres-17-debian13/pgdata` on the claim, using the matching ExternalSecret. The chart starts the hardened server directly against the restored cluster. Keep the Bookworm `pgdata` separate because the collation library changed. Offsite publication and full application recovery remain unverified |
| OpenClaw (legacy, stopped; `apps/openclaw`) | Three retained local mounts on one node, NAS workspace/config and an independently verified versioned off-NAS retirement archive | Original proposal 24h / 8h; current retained-recovery target unconfirmed | Keep original writers fenced and claims read-only. Recover exact archive versions into isolated scratch and verify all roots and both SQLite databases. See the [legacy acceptance record](../evidence/openclaw-enterprise-acceptance.md) |
| NOFX (`apps/nofx`) | Runtime/config PVC, SQLite and simulation state, and sensitive API keys | 24h / 8h | Stop writers or use SQLite online backup API and preserve DB/WAL consistency. Disable trading and callbacks during a drill |
| Home Assistant (`apps/home-assistant`) | Retained local `home-assistant-config` and manual [encrypted QNAP checkpoints](../runbooks/home-assistant.md#encrypted-qnap-checkpoint) | Not established | Keep the native backup and emergency kit. Prove an isolated restore and SQLite integrity before storage work. |

<!-- markdownlint-enable MD013 -->
| Sonarr and Radarr config, downloads and media | Nightly config archives on separate claims on the same QNAP; media on QNAP `/media` | Config 24h / 8h; bulk-media loss undecided | Restore to each QNAP claim's `active/` directory using the [config recovery procedure](storage-nfs.md#radarr-and-sonarr-configuration-recovery) and pair with the media DB recovery point |
| Prowlarr and Deluge config and shared media | Deluge config archives on QNAP; media on QNAP `/media` | Config 24h / 8h; bulk-media loss undecided | Follow [storage coverage](storage-nfs.md#backup-coverage). Identify which media and downloads need independent retention |
| Grafana and other app-owned DB/config | NFS or chart-configured state; Git captures only declarative config | 24h / 8h | Verify actual PVC inventory and SQLite/DB engines; capture non-Git dashboards/config and private keys consistently |
| LiteLLM (`apps/litellm`) | Dedicated NFS PostgreSQL for native caller keys and encrypted provider credentials; Git-managed routing and SSM-backed bootstrap credentials | 24h / 8h | Restore the complete database with its [credential and import-marker contract](secrets-aws-ssm.md#litellm-native-key-and-provider-recovery). Check caller authorization and revocation before reopening traffic |
| Prometheus / Alertmanager (`apps/prometheus`) | Acer-local TSDB and [Alertmanager on QNAP NFS](#alertmanager-on-the-same-claim) | History-loss budget undecided / alerting 1h proposed | Fence the TSDB, publish four parts and replay the exact downloaded versions. Back up and restore Alertmanager separately before moving it. Preserve both claims |
| Talos etcd, IaC state, SSM and bootstrap identities | Existing etcd S3 tooling, encrypted IaC state, SSM declarations | Confirm existing targets | Maintain private recovery material and independent AWS/operator access; test credentials without exposing them; do not assume repository declarations contain secret values |

Paths abbreviated `apps/…` above mean `clusters/homelab/apps/…`. See
[storage coverage](storage-nfs.md), the workload READMEs and
[knowledge-base inventory](../workloads/inventory.md) for source
ownership. Media PostgreSQL has scheduled capture.
Langfuse's hosted PostgreSQL checkpoint pulls the deployment's exact pgvector
image digest from Docker Hub before taking the dump. Its separate exact S3
object restore uses the same digest. Both start PostgreSQL in networkless
containers with further image pulls disabled.
The [AFFiNE checkpoint](affine-checkpoint.md) provides a staged writer fence,
capture and isolated restore. Other paired adapters accept completed captures
from a reviewed capture procedure. See [retained Octelium archives](#retained-octelium-archives)
for data from the retired workloads.

## Langfuse Valkey restart on the same claim

The Helm chart’s [single Valkey writer](../../clusters/homelab/apps/langfuse/identity-chart/templates/datastores.yaml)
prefers a large worker and can fall back to Acer. The small worker lacked
the 512 MiB limit in addition to batch and portable Pod headroom. Keep
Valkey out of Descheduler. Allow two minutes for shutdown because the
QNAP append-only log has recorded delayed fsyncs.

1. Confirm the original node is reachable, the QNAP claim and retained
   volume match, and the target can pull the same Harbor digest. Hold
   Langfuse sync. Stop web and worker, then confirm both Pods are gone.
2. Capture the RDB, multipart AOF manifest and all its listed segments
   through the existing Pod. Sign and encrypt each stream immediately.
   Verify the signatures, byte counts, hashes and unchanged manifest.
   A running rehearsal can use a fixed-length log prefix, but require
   complete files after stopping clients. Preserve earlier copies.
3. On a separate worker, use the same digest with a tokenless, network
   isolated Pod and memory-backed scratch only. Verify file hashes,
   run `valkey-check-rdb` and `valkey-check-aof` on the manifest without
   repair, then load each copy separately with TCP disabled, a private
   Unix socket and `--aof-load-truncated no`. Check PING, key counts and
   expiration statistics. Shut down with `SHUTDOWN NOSAVE`. The periodic
   RDB can be older than the AOF. Never substitute it for the live log.
4. Require clean shutdown and no old writer before starting the new Pod
   on the same claim. Check AOF replay, readiness and the sole Service
   endpoint. Restore clients and verify queue access and private health
   before restoring sync. If the writer fails, fence it before reverting
   placement. Never repair or replace the live log during a restart.

After a web or worker image change, verify both clients still start as
UID 1001 with no capabilities or privilege escalation. Check the worker's
local `/api/health?failIfQueueConsumptionStuck=true` on port 3030 for
registered consumers and recent activity. A plain HTTP 200 can coexist
with recurring queue socket timeouts. Compare worker errors with Valkey
connection and delayed fsync counters before attributing them to storage.

This verifies queue recovery only. Keep the coordinated capture requirement
above for storage migration and whole-service recovery.

## Publication and retention design

For paired captures, keep application writers fenced across **both** DB dump and
blob/config copy, including workers, webhooks, cron tasks and registry GC. Write
`capture.json` while fenced, include it in `SHA256SUMS`, then atomically rename
the completed directory. Its exact shape is:

```json
{
  "captured_at": "20260929T030000Z",
  "writers_fenced": true,
  "approved_fence_reference": "reviewed capture change and private execution record"
}
```

This is an operator attestation, not proof that a workload is actually stopped.
A successful upload cannot convert inconsistent input into a consistent backup.
Blobs are opaque objects here; real extraction requires the containment gate.

### Alertmanager on the same claim

Keep one writer. Before changing placement, record the bound claim and
volume UIDs, routing results and active silence count. Sign and encrypt
`/alertmanager/nflog` and `/alertmanager/silences` separately off the NAS.
Require unchanged hashes across capture. These periodic snapshots can lag
live state. Leave the original claim mounted for graceful shutdown.

On a different host, verify the signatures and restore both files to
memory-backed scratch in a tokenless Pod with no egress or live mounts.
Use the production digest, a receiver with no integrations, loopback HTTP
and `--cluster.listen-address=`. Verify hashes before startup, readiness,
silences and a maintenance cycle without errors. After clean shutdown,
compare the length-delimited notification records independent of order.
Alertmanager can reorder entries when rewriting the log.

After the StatefulSet replaces its Pod, confirm one writer, the same
claim and volume, successful configuration reload, unchanged `amtool
config routes test` results and Prometheus discovery and scrapes. Revert
placement if necessary. Never start a second writer or overwrite the live
files with rehearsal data.

### Prometheus TSDB chunks

For an approved monitoring outage, record recent and historical samples,
block ranges and rule health while Prometheus is online. Stop the single
writer cleanly and verify its exit, the retained binding, and the absence of
replacement writers. Keep the source offline during capture. Archive the
entire stopped data directory, including the WAL and head data. Record the
UTC capture time and the source PVC UID. Keep the original claim and archive.

Use a mode-0700 workspace outside Git. For the file path below, keep a
regular mode-0600 archive and allow room for the original, split copy,
prepared copy, independent retrieval and interrupted transfers.
The allowlist accepts the historical chart-generated claim
`prometheus-prometheus-kube-prometheus-prometheus-db-prometheus-prometheus-kube-prometheus-prometheus-0` and the Acer migration
claim `tsdb-acer-prometheus-prometheus-kube-prometheus-prometheus-0`, both in
`monitoring`. Existing receipts remain bound to their recorded claim. New file
and stream captures require an explicit `--source-pvc` selected from this
allowlist. Check the mounted claim and its live UID together. The capture
records operator input and cannot verify what the reader mounted. Each of
the four ordered parts must be nonempty, at most 4 GiB, and within one byte
of the other parts. The 16 GiB total includes archive headers.

For limited operator disk space, the stream path combines capture and
preparation. Keep the writer stopped and mount the original claim read-only
in a disposable reader. Use a deterministic archive of the entire data
directory. Fix path order and exclude changing access times from headers.
Measure the byte count and SHA-256 of a complete first pass. Check the
producer exit status. Record both values privately alongside the source
binding and fence. Recheck the binding and fence before the second pass.

Pipe the identical second pass to the following command with shell
`pipefail` enabled and no TTY. Supply the first pass measurements.
Keep standard error separate. Require both commands to succeed before
publishing. A failed or interrupted pipeline requires inspection and a
fresh capture. Preserve the original claim and all complete archives.

The four ordered parts are the original stream archive. Retain them and
their capture and preparation records. Publication releases each temporary
part readback after verifying the exact remote version and checksum.
Budget for two full copies plus overhead, existing partial transfers and
free space for the operating system. Verify capacity again before retrieval.
Use separate space for replay. To roll back to the file procedure, retain
these sets and use a fresh workspace with enough room for the file copies.

For either path, use the printed preparation ID with `publish --create-only`
and then `retrieve` as described below.
Preparation and retrieval verify the claim attestation,
part checksums and SHA-256 of the ordered archive. The operator must
independently verify the fence. Reassemble only the four numbered parts in
order from one verified retrieval. Inspect the archive before extracting
into an isolated target. Start the same build without scrapes, rules or
external notifications. Verify replay, block and index health, historical
queries and the final samples. Require fresh scrapes and successful rule
evaluations after restart. Keep Alertmanager on its own recovery path.

### Publication and retrieval

A content-derived ID prevents retries from creating new object names. The code
uses the existing etcd AWS adapter: fixed regional endpoints, expected owner,
versioning check, file-backed profile, bounded CLI timeouts and sanitized AWS
selector environment. Each object is conditionally created with SHA-256 and
SSE-KMS, then downloaded by exact version and hashed. Only after **all** members
pass does `complete.json` become the remote completion marker. It records each
immutable data version. Retrieval needs only app + ID, not a surviving local
receipt. Failed publication retains private scratch and cannot advance freshness;
a lost upload response is recovered by checking existing object metadata.
A failed final marker download may leave a valid remote completion marker; a
subsequent check must still retrieve and verify it.

Prometheus publication checks the part checksums and ordered archive checksum
together before the first upload and again before writing the completion marker.
Between those checks it verifies each local object as it is uploaded and still
downloads and checks every exact remote version.

For Kagent, a prefix-scoped publisher can opt into `publish --create-only`.
Stopped Home Assistant, NOFX and Prometheus captures require this flag. In create-only
mode every object, including `complete.json`, starts with
`PutObject If-None-Match: *`; no missing-key HEAD is required. If a response is
lost, the failed attempt retains private scratch. Retry the **same** prepared ID
and workspace while its original capture remains fresh. Only the service's
confirmed `PreconditionFailed` permits discovery of an existing object. Recovery
checks its checksum, length, KMS/bucket-key metadata and non-null version, pins
and rechecks that version, then downloads and hashes its bytes before accepting
it. A successful receipt still requires verification of every payload and the
completion marker. Existing objects and versions are never replaced or deleted.

An access/credential error, timeout, unknown service response, concurrent-delete
conflict, mismatched object or failed exact-version read is terminal for that
attempt. Do not reinterpret `403` as absence, retry without the conditional
header, edit capture timestamps or weaken verification. A later retry remains
conditional. An expired recovery point requires a fresh capture. Retain all
previous copies. Octelium resource-store publication keeps its existing
collision handling.
Create-only retry needs the existing operator profile to authorize its target
application prefix, including versioned reads after a confirmed collision. It
does not require a missing-key HEAD or bucket listing. `check` separately
requires prefix-scoped listing. This change installs no role, credential,
scheduled publisher or restore grant. Stop if authorization is insufficient.

AWS conditional-create semantics are documented in
[conditional writes](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html).
PostgreSQL explains per-database snapshot consistency in
[pg_dump](https://www.postgresql.org/docs/14/app-pgdump.html).
Versioning and conditional writes are not Object Lock or protection against an
AWS administrator. S3 is independent of QNAP hardware, but this proposal shares
the existing AWS account; a second account/region is a separate owner decision.

**Actual retention is indefinite.** The reused bucket module never expires
completed objects, has versioning/public-access blocking/TLS enforcement,
`prevent_destroy`, and `force_destroy=false`; its only lifecycle cleanup aborts
incomplete multipart uploads. The manual publisher has no deletion operation.
`retention-plan` lists candidates older than 30 days while protecting the newest
seven sets. It does not prune. Manage disposable local verification copies
separately from retained S3 versions.

### Cold archives and recovery costs

Only the application bucket opts into the [lifecycle rules](../../IaC/terragrunt-catalog/modules/aws-backup-bucket/main.tf).
Current objects over 100 MiB under `openclaw-enterprise/legacy/` and
`applications/prometheus-tsdb/` move to Glacier Instant Retrieval after
30 days. Keep manifests, etcd and recent captures in Standard. Versioned GET
remains synchronous with the same encryption, checksums and restore commands.
Avoid delayed restore classes because recovery scripts read immediately.
Use this tier for indefinite retention and infrequent reads. At
[AWS us-east-1 prices](https://aws.amazon.com/s3/pricing/), allow $0.03/GiB
per retrieval and a 90-day minimum charge after transition. More than one
full read every two months can erase the storage savings.

After deployment inspect the lifecycle configuration, then check the recorded
versions with `head-object --version-id` for `GLACIER_IR` after eligibility.
Use the normal isolated restore drill to verify content. Disabling the input
stops future transitions. Existing versions remain readable in their new tier.
Never prune same-hash sets without approval, even when their archives match.
Each receipt can depend on a specific object version.

### Stopped configuration captures

Use these operator-only captures as additional off-node copies. Keep native
backups, original claims and all S3 versions.

| App and namespace | Source PVC | Whole-claim archive |
| --- | --- | --- |
| `home-assistant` | `home-assistant-config` | `config.tar` |
| `nofx` | `nofx-data` | `data.tar` |

Stop the writers cleanly and verify the maintenance fence excludes replacement
writers. Confirm the claim UID and mount the entire claim read-only. Include
SQLite sidecars and hidden files. Use a private mode-0700 directory outside
Git named for the UTC capture time. Keep sensitive paths out of public logs.

Record the observed identity, time and reviewed fence in `capture.json`.
The operator attests to the fence. The publisher validates the record and
checksums but cannot observe live writers. Replace the example values with
the actual capture details. Include exactly the archive and `capture.json`
in `SHA256SUMS`. Use the ID returned by `prepare` in both later commands.

```json
{
  "format": 1,
  "app": "nofx",
  "namespace": "nofx",
  "pvc": "nofx-data",
  "pvc_uid": "00000000-0000-4000-8000-000000000001",
  "captured_at": "20261215T030000Z",
  "writers_fenced": true,
  "approved_fence_reference": "reviewed maintenance record"
}
```

Use a mode-0700 workspace outside Git and run the existing publisher explicitly:

For Home Assistant, change the app, namespace, claim and archive together.
Keep private scratch and any versions created after an error. Assign each
fresh capture a new UTC ID.

After versioned retrieval, verify the receipt against the observed source UID.
Inspect archive membership before extracting into separate quota-bound scratch
in an isolated namespace. Keep production claims unmounted there. Compare the
extracted tree, then verify representative state and contained app startup.

- Home Assistant uses SQLite WAL. Preserve committed transactions in `-wal`
  and retain `-shm` with the database. Run `PRAGMA integrity_check` on the
  restored copy and independently compare recorder history.
- NOFX stores SQLite at `/app/data/data.db`. Check journal mode on scratch,
  preserve all sidecars and never discard a hot rollback journal. Keep traders,
  simulations, callbacks and exchange egress disabled. Verify SQLite integrity,
  allocations, intents, orders and fills separately.

On failure, stop the scratch instance and preserve the evidence. Before any
storage cutover, prove rollback with the original claim fenced. Reconcile
any writes accepted by a replacement before reopening the original.

## Manual publication and retrieval

The shared S3 destination is defined in the
[operator stack configuration](../../IaC/homelab/us-west-2/operator/application-backup-storage.hcl).
Use a scoped file-backed AWS profile and read-only access to completed dumps.

For media PostgreSQL, mount a newly completed backup set read-only from its
retained NFS backup claim. Pre-create the workspace in mode 0700 outside Git
and create the metrics directory. Replace `YYYYMMDDTHHMMSSZ` with the
selected backup directory and `CAPTURE-CONTENT-ID` with the ID from `prepare`.

Publication requires a fresh set. The publisher writes `complete.json` after
verifying all objects. A successful `check` reports the source capture time.
Keep IDs and version metadata in a private recovery index outside the NAS.
The `retention-plan` command produces an advisory list.

## Retained Octelium archives

The Octelium PostgreSQL backup CronJob, resource-store capture workflow and
inspector were retired. The dedicated resource-store publisher grant was
revoked. Any retained S3 objects or QNAP backing data are historical recovery
sources. Confirm a specific archive and its private recovery metadata before
relying on it. [Runtime removal](https://github.com/Stuhlmuller/homelab/pull/2365) ·
[Workflow retirement](https://github.com/Stuhlmuller/homelab/pull/2348) ·
[Publisher grant](https://github.com/Stuhlmuller/homelab/pull/2362)

For approved access to a previously published set, select its recorded capture
ID. Use an authorized read-only file-backed profile and an existing private
workspace in mode 0700. Use `--app octelium` for a PostgreSQL set or
`--app octelium-rscstore` for a resource-store archive.

The retriever pins the completion marker version returned by S3 and downloads
each member by the version listed in that marker. Compare the retrieved
`retrieval.json` marker version and the `complete.json` member versions with
the private recovery record before using the data. Stop on a version mismatch.
Use `retrieve` for historical sets. The `check` command tests freshness for
active backups.

## Isolated restore and acceptance record

Run only authored synthetic fixtures first:

The restore fixture creates socket-only disposable PostgreSQL clusters, dumps
synthetic records and key bytes, traverses the real preparation/publication/
retrieval logic with mocked S3, then restores records and checks a paired upload
against its database hash. It takes no production input, mounts or credentials.
The synthetic test also covers representative Kagent session, event, task,
checkpoint, sharing and migration state, including database ownership, through
the `kagent` logical-backup contract. The synthetic test is not a containment
launcher for real archives. It validates the data path, not an Octelium server,
Multica or Kagent application startup, or a complete live Kagent schema.

Kagent had an
[operator capture and contained restore procedure](kagent.md#operator-capture-and-exact-version-retrieval)
using the existing PostgreSQL container's Unix socket, approved operator SSO and
a separately verified Unix-only seccomp boundary. Its #2467 database restore
passed; restored Kagent application startup and production cutover remain
untested.

The [Harbor database rehearsal](#harbor-database-rehearsal) below can use
the same Unix-only boundary after independent proof in its exact restore
container. For all other real archives outside these two procedures use
a disposable VM or proven network namespace. Restore SQL
can execute programs. Give the isolated restore private scratch and bounded
CPU, memory, and disk. Exclude external network access, production PVCs, AWS
and Kubernetes credentials, host or shared PID namespaces, public log
descriptors, and writable termination logs. Run the downloader outside that
boundary and transfer only the verified selected set.

After HOME-3 containment proof and explicit real-data approval, retrieve a
**specific** independently stored ID on the downloader, verify all versions and
checksums, transfer it into the isolated boundary, and invoke the reviewed
application-specific restore entry point. For an approved historical Octelium
PostgreSQL drill, use PostgreSQL 14 and the required extensions. The
[archived drill](https://github.com/Stuhlmuller/homelab/tree/830a6d7716d8e2bc0d48c44c028949ef52dcf649/clusters/homelab/apps/octelium-storage/restore-drill-candidate)
records the original SQL invariants. Review any adaptation to accept only the
verified set in private scratch. Match AFFiNE's application and pgvector
versions to its recovery set.

[Multica is retired](storage-nfs.md#multica-retirement). Its paired-backup
adapter remains available for archive verification. Do not include it in
routine restore or upgrade gates. A separate, authorized recovery would
require an isolated target, the matching historic chart and pgvector
versions, paired uploads and independently preserved credentials.

A private acceptance record must include capture UTC, object IDs/versions,
retrieval UTC, hashes, containment proof, database version, record/key/blob
invariants, application startup and representative behavior, no production PVC
access, restore start/end, and measured RPO/RTO. For Octelium include encrypted
resource decryption, auth/identity dependencies, Redis and packages or explicit
owner-approved losses. Keep records/secrets private; public evidence is only
pass/fail and timing. A remote checksum success is not application recovery.

Private secret procedure: enumerate each app's ExternalSecret/SSM references,
non-SSM signing/encryption keys and bootstrap credentials from the matching
README. Record versions and custody in the existing private recovery vault;
verify authorized recovery access without copying values to git, CI output or
issue comments. Preserve encryption keys rather than rotating them during a
restore. Role globals intentionally omit password hashes; provision database
roles from recovered private material before enabling clients. Test AWS/SSM,
Talos, DNS and identity access with the cluster/NAS unavailable. The publisher
checks its committed S3 destination and uses KMS encryption for production
archives; private credential material stays out of public logs.

## DevLake encrypted checkpoint

Use the [DevLake recovery contract](../workloads/inventory.md#devlake-delivery-metrics)
and the existing operator encryption and signing key. Confirm access to
the private key independently of the cluster and NAS. Keep the full
fingerprint and recovery receipt private. No key belongs in the archive Pod.
The [retained backup claim](../../clusters/homelab/apps/devlake/backups.yaml)
is separate from the live local database and the abandoned NFS database
target. Check it is Bound to a Retain volume with hard NFSv4.1 mounts.

1. Use a private operator directory outside Git and enable pipeline failure
   handling. Require a single Ready DevLake Pod, stable UID, image digest,
   restart count and Secret resource version throughout capture. Avoid DDL
   and upgrades. Record sync and cohort counts and latest dates before and
   after the dump. Use an agreed write fence for final handoff.
2. From the MySQL container use the local socket and mounted root file.
   Export the lock stub definition with `mysqldump --no-data --skip-lock-tables
   --no-tablespaces --set-gtid-purged=OFF lake _devlake_locking_stub`.
   For the second stream use `mysqldump --single-transaction --quick
   --skip-lock-tables --no-tablespaces --set-gtid-purged=OFF --routines
   --events --triggers --ignore-table=lake._devlake_locking_stub
   --databases lake reporting`. Require both dump completion trailers.
   Check the trailers after decryption. A signer can seal a truncated
   stream if the Kubernetes connection resets. Reject that capture and
   restart both dumps in a fresh private directory after checking the
   writer. On kubectl v1.34.1 the retry with
   `KUBECTL_REMOTE_COMMAND_WEBSOCKETS=false` completed successfully.
   Scope this setting to the retry and check client support on upgrades.
3. Pipe each stream directly to `gpg --batch --local-user "$fingerprint"
   --recipient "$fingerprint" --sign --encrypt`. Do the same for the
   `monitoring/devlake` Secret's data map. Never print the data or store
   plaintext. Verify all three signatures against the approved fingerprint
   and compare the recovered map privately to the unchanged source.
   Bundle only `stub.sql.gpg`, `main.sql.gpg` and `credentials.json.gpg`
   in that order in a tar file. Sign and encrypt
   that file as a unit so members from different snapshots cannot be mixed.
4. Create the [operator Pod](../../clusters/homelab/apps/devlake/operator/archive.yaml)
   with `kubectl create -f` on a worker with the verified Unix-only profile.
   It is outside the application render. Check its UID, actual NFS mount
   and network isolation. Allow for a cold image pull. Set `pod` to the
   generated name. In the private directory use the following commands
   with fail-fast and pipeline error handling. Only ciphertext crosses
   into the Pod. A redirected exec transfer stopped at 64 KiB during
   rehearsal. Require an exact hash before creating the final name.

   ```sh
   digest=$(shasum -a 256 snapshot.tar.gpg | cut -d' ' -f1)
   stage=$(kubectl -n monitoring exec "$pod" -- mktemp -d /archive/.stage-XXXXXXXX)
   temp="$stage/snapshot.tar.gpg"
   final="/archive/$digest.tar.gpg"
   kubectl -n monitoring cp --no-preserve snapshot.tar.gpg "$pod:$temp"
   kubectl -n monitoring exec "$pod" -- sync "$temp"
   test "$(kubectl -n monitoring exec "$pod" -- sha256sum "$temp" | cut -d' ' -f1)" = "$digest"
   kubectl -n monitoring exec "$pod" -- ln -T "$temp" "$final"
   kubectl -n monitoring exec "$pod" -- test "$temp" -ef "$final"
   kubectl -n monitoring exec "$pod" -- unlink "$temp"
   kubectl -n monitoring exec "$pod" -- rmdir "$stage"
   ```

   If the final name already exists, verify its contents separately.
   Never overwrite it. Keep incomplete staging files out of recovery.

5. Remove the matching Pod and mount the same claim read-only on another
   worker with the same template. Set `readOnly: true` on both the claim
   reference and the volume mount. Verify `ro` in `/proc/mounts`.
   Compare the full hash, verify the outer
   signature before extraction and check the exact three member names.
   Verify each inner signature before restoring. In isolated scratch,
   create `lake`, import the stub definition into it and load the main
   dump. Check the reporting view and snapshot totals. Require MySQL
   `CHECK TABLE` to return OK for every restored table and view. Compare
   schema, object name and type from `information_schema.TABLES` on both
   sides. Check each qualified name and compare the complete set of OK
   results to the inventory. The bulk `mysqlcheck` run returned success
   with incomplete coverage during rehearsal. Keep the Secret
   out of a database-only test. Remove the operator and scratch Pods by
   verified identity. Keep the claim and the independent recovery receipt.

If any step fails, retain prior archives and the original writer. Stop
the upgrade. A NAS copy alone cannot recover a lost NAS.

The December 26 database-only rehearsal passed read-only retrieval on
a second node, signature checks, isolated MySQL 8.4.13 restore, reporting
comparisons and individual checks of every table and view. Application
login and an upgrade to a different version still require separate tests.

The hardened MySQL sidecar runs `mysqld` directly as UID 65534.
The initializer requires a writable `store/db/mysql.ibd`. If it is missing,
stop and check the claim before restoring. The hardened image's default
entrypoint skips the account SQL and creates a remote root account on
empty storage.

For a new recovery volume, use the [original initialization settings](https://github.com/Stuhlmuller/homelab/blob/dfd01a87d5db3e1fa28116ba20d2d792ffdf35a1/clusters/homelab/apps/devlake/deployment.yaml)
with the official MySQL 8.4 image matching the backup version in isolation.
Initialize the accounts with the matching Secret and its `init.sql`, keep
root local, then restore and verify both schemas before switching the
writer. Never start the old server on an upgraded data directory.

## Harbor database rehearsal

Before changing the source of the existing PostgreSQL image, check a
<!-- openwiki: broken internal link [../../clusters/homelab/apps/harbor/backup.sh] file "../../clusters/homelab/apps/harbor/backup.sh" does not exist. Fix the href or restore the target, then delete this comment. -->
complete [logical backup](../../clusters/homelab/apps/harbor/backup.sh)
in isolation. Keep the live major version, image digest, data directory
and retained claim unchanged. A database-only test cannot recover the
registry. For disaster recovery and storage moves use the
[matched database and blob procedure](storage-nfs.md#harbor-oci-registry).

1. Follow the [contained PostgreSQL procedure](kagent.md#contained-postgresql-18-restore)
   on a qualified worker. Use a fresh namespace with its own quota,
   default-deny and no other tenants. Require one tokenless non-root Pod,
   a private PID and network namespace, no production mounts or injected
   credentials, a read-only root and bounded scratch. Preload the exact
   backup image through Harbor. Start it offline with `Never`. Keep the
   admission result, Pod UID and runtime digest in the private receipt.
2. Apply the existing Unix-only profile. Check its contents on the node.
   In the restore container prove Unix sockets work and IPv4 and IPv6
   stream and datagram creation fail with permission denied. Reject
   inherited network descriptors and writable public output or termination
   logs. Repeat after any replacement. Before transferring real data, run
   a synthetic PostgreSQL dump, restore and restart in that boundary.
   Stop if any guard fails. Never rely on a policy without enforcement.
3. Use a separate read-only reader for the retained backup claim. Check
   the exact binding and completed UTC directory. Require regular files,
   no links, both entries in `SHA256SUMS`, matching hashes and a readable
   custom archive. Transfer only that manifest, password-free globals
   and `registry.dump` through private operator scratch. Verify the
   hashes again inside the restore Pod. Keep the reader and production
   volumes out of the restore namespace.
4. Use the socket-only commands from the contained procedure. Restore
   globals under an unrelated bootstrap role and restore `registry.dump`
   with ownership and database creation enabled. Compare owners, schema,
   tables and sequences with the dump snapshot. Repeat after a scratch
   crash and recovery. Run `pg_amcheck` and stop the scratch server cleanly.
   Retain the original backup, binding and private evidence. Remove only
   the verified temporary fixtures.
5. For the same-digest restart, wait for idle workers and pause publication.
   Check the production cluster identifier, schema and retained mount.
   Require clean shutdown and exclusive handoff. Verify the same database,
   successful queries, Harbor health, authenticated pulls and a new backup.
   On failure keep writers fenced and preserve the original claim. Revert
   the image reference through review once the previous writer is absent.
   Never copy the rehearsal database into production.

## AdGuard configuration reconstruction

AdGuard's recovery authority is its Git configuration and the protected AWS SSM
`/homelab/adguard/admin-password` value, with independent administrator access to
AWS/encrypted IaC state. Its retained NFS work claim holds rebuildable filter
cache; neither a PVC nor a backup declaration proves a successful restore.
The [AdGuard recovery command](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/adguard/README.md#isolated-recovery-verification)
reconstructs those sources in disposable local containers and records exact source
and credential versions privately. It defaults to the deployed Harbor digest
verified against Argo CD's image override. Supply an approved immutable
`--image` for a candidate or rollback exercise. It tests replacement and
fresh-cache restore without production mounts. Live private routing and client DNS require separate
acceptance. The same runbook's rollback command can restore the previous tailnet
DNS policy without requiring the failed AdGuard instance to answer.
