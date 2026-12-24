---
type: architecture
title: "Storage And State"
description: "Etcd recovery, QNAP NFS and local volumes, workload backup ownership, and unresolved storage and restore gates."
tags: ["architecture", "storage", "stateful"]
sources:
  - id: openwiki-source-3cae87753a0e502a1e05c1f3
    resource: repo://clusters/homelab/apps/openclaw-enterprise-foundation/backup.sh
  - id: openwiki-source-489371bb6baef577dc131a87
    resource: repo://clusters/homelab/apps/openclaw-enterprise-foundation/postgres-tls.yaml
  - id: openwiki-source-4aa900d84e01409d13d834a6
    resource: repo://clusters/homelab/apps/openclaw-enterprise-foundation/postgres.yaml
  - id: openwiki-source-4b551d11e16fb851a8676ce2
    resource: repo://clusters/homelab/apps/openclaw-enterprise-operator/journal.yaml
  - id: openwiki-source-20275bab1ec480742e28a50f
    resource: repo://clusters/homelab/apps/openclaw-enterprise/preflight.mjs
  - id: openwiki-source-8918085c21c3a103803f7fbe
    resource: repo://clusters/homelab/apps/openclaw-enterprise/profile-input.json
  - id: openwiki-source-c0340a70f42e716d4daed12a
    resource: repo://clusters/homelab/apps/renovate/cache-init.cjs
  - id: openwiki-source-52536621afbfff1f8abeed59
    resource: repo://clusters/homelab/apps/renovate/config.js
  - id: openwiki-source-c728e68797517895d00bd9f9
    resource: repo://clusters/homelab/apps/renovate/cronjob.yaml
  - id: openwiki-source-69fb134c80ee4cb4ba2ed124
    resource: repo://clusters/homelab/apps/renovate/local-cache-pvc.yaml
  - id: openwiki-source-caf6d77fd092a28e8583a6a2
    resource: repo://clusters/homelab/apps/renovate/pvc.yaml
  - id: openwiki-source-aa130e9d46ea963100bed0b3
    resource: repo://clusters/homelab/platform/storage/renovate-cache-local.yaml
  - id: openwiki-source-df5b234ace5ca38a67ae3b6b
    resource: repo://openwiki/evidence/openclaw-enterprise-acceptance.md
  - id: openwiki-source-8f8dab72ff0b7636d31aef4b
    resource: repo://openwiki/guides/openclaw-enterprise-rollout.md
  - id: openwiki-source-249f8996a9ec8263ee227cf0
    resource: repo://IaC/homelab/us-west-2/apps/openclaw-enterprise-foundation/stack.hcl
  - id: openwiki-source-d0de55404aabd71445d94e5a
    resource: repo://scripts/ci/openclaw-enterprise-download.py
  - id: openwiki-source-b3bdcadf54edf75020440bdd
    resource: repo://scripts/ci/openclaw-enterprise-operations.sh
  - id: openwiki-source-91161c3887f6aa107b3c0d6b
    resource: repo://scripts/ci/openclaw-enterprise-recovery-test.py
  - id: openwiki-source-38f54948f5bf90d0cb9bddb7
    resource: repo://scripts/ci/openclaw-enterprise-stage.sh
  - id: openwiki-source-b7865f8f7c461f149710edda
    resource: repo://scripts/ci/renovate-cache-recovery-test.mjs
  - id: openwiki-source-039f74d4187431e0344dd883
    resource: repo://scripts/ci/renovate-cache-stats-log-test.mjs
  - id: openwiki-source-9100b7266ad774f6eeda0265
    resource: repo://scripts/ci/renovate-config-test.js
  - id: openwiki-source-d2206c7f78c1ec59c3551c13
    resource: repo://scripts/config/openclaw-enterprise.json
  - id: openwiki-source-aa83e90c74e65ee6187dbbb5
    resource: repo://specs/003-replace-openclaw-enterprise/research.md
  - id: openwiki-source-4f1f492ff2ee386585deee86
    resource: repo://specs/003-replace-openclaw-enterprise/tasks.md
  - id: openwiki-source-2031a4cf1c03de6b7fcceacb
    resource: repo://openwiki/exec-plans/active/renovate-in-cluster.md
generated: { by: "codex", at: "2026-10-30T03:10:21.033Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-10-30T03:10:21.033Z
---

# Storage And State

The AgentBox and Cordium local-path provisioners and QNAP PVC checks pull
through Harbor’s Docker Hub cache. Verify `harbor-proxy-dockerhub-pull` is
Ready in the corresponding storage namespace before rollout. The Wolfi
helper still requires dedicated Chainguard replication. The same reader
is used in Traefik, OpenWiki and Nix Builder. Home Assistant uses GHCR.

The dedicated [Restic media repository](../guides/media-cloud-backup.md) was
retired. Radarr and Sonarr continue to use the QNAP movies and TV claims.
There is no scheduled Restic copy of those libraries in S3.

Immich's Valkey queue is volatile. Preserve its existing Pod until an RDB is
published and retrieved through the versioned application-backup path, an
isolated restore matches every key/value/TTL, and a supported destination
transfer is verified. The current Istio policy admits only Immich clients, so
Valkey peer replication or `MIGRATE` needs a narrowly reviewed temporary
identity allowance. See the [Immich runbook](../runbooks/immich.md#valkey-placement-and-queue-preservation).
An inactive NFS writer guard is staged separately under `immich-valkey`; it
requires an exact hard NFSv4.1 `/data` mount, a private UID/GID 65534 subtree,
native RDB and complete RESP-based AOF validation, and a persistent marker that
blocks unclean restart. It is not wired into active Kustomize. The preseed RDB
is not rollback after AOF writes; see the guard section in the Immich runbook.
A separate suspended backup component stages daily point-in-time RDB copies to
a retained NFSv4.1 claim and smoke-loads each candidate through a TCP-disabled
isolated Valkey process. It is not active Kustomize, has no pruning or offsite
publisher, and does not replace the independently verified S3 capture and
full key/value/TTL comparison required for migration.

[Maintainerr's SQLite backup](../guides/maintainerr.md) uses the online backup
API and verifies snapshot integrity on QNAP. Its shared bootstrap uses Node's
`import.meta.main` so projected ConfigMap symlinks execute the selected command.
The reconciliation Job reads the Arr API keys from the read-only `active`
subdirectories of their QNAP config claims.
Verify actual Arr integrations and a verified SQLite snapshot beyond Job exit
status; a successful Job with empty logs is insufficient.
The nightly 05:56 backup prunes archives older than 14 days. The PostSync backup
preserves existing archives and fails if its destination already exists. Each
backup uses a dedicated tokenless service account with no RBAC bindings.
Both share a deny-all network policy and the exclusive-batch component. They
stay pinned to `zimaboard-0` because the source config claim is
node-local; their Pods wait when another enrolled exclusive job uses that host.

The retained [Maintainerr QNAP config claim](../../clusters/homelab/apps/maintainerr/qnap-storage.yaml)
stages an empty destination while the app and backup jobs keep using the local
writer. The live database uses SQLite's DELETE journal, and the Dec 2 QNAP
snapshot passed integrity and foreign-key checks. The next storage rehearsal
covers cross-worker lock exclusion and rollback recovery on the same export
using disposable data. SQLite depends on the network filesystem for locking
and write ordering. [SQLite network storage notes](https://sqlite.org/useovernet.html)

Langfuse's October 10 Valkey AOF repair retained a SHA-256-verified original
off-NAS and promoted a native-checker-validated prefix repair, discarding
340,520 bytes of the incremental log (event count unknown). The GitOps recovery
pruned the inspection Pod while all writers remained stopped, then restored
Valkey and Langfuse in a separate revision. Valkey loaded the repaired AOF,
and four fresh attributed generations reached Langfuse. Keep the original
archive and all PVCs; an independent restore drill remains unverified. See the
[Langfuse recovery runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/langfuse/README.md#valkey-offline-capture-and-candidate-inspection).

LiteLLM uses `ai/data-litellm-postgres-0`, a 20 GiB NFS claim for its
dedicated PostgreSQL database. Keep the complete database, recorded import
markers, initialized role passwords and original master key together for
[recovery](../guides/secrets-aws-ssm.md#litellm-native-key-and-provider-recovery).
The original caller keys, Kagent key and OpenRouter credential have separate
markers. Restoring them with the database preserves UI revocations, blocks and
rotations across startup. The
[original native-key rollout](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/litellm/README.md#october-10-2026-native-key-rollout)
records live key listing, revocation and attributed generations. A current
independent database restore still requires its own evidence.

During the final October 10 check, `zimaboard-2` became unreachable and its
terminating `n8n-postgres-0` left n8n at 0/1 Ready while both Argo Applications
still reported Synced/Healthy. Kubernetes recreated PostgreSQL on
`zimaboard-0` after the node returned; PostgreSQL and n8n recovered to 1/1
without manual mutation. Check database and dependent workload readiness, not
Argo status alone, during release acceptance.

The operator-owned `IaC/homelab/us-west-2/operator/state-bucket-encryption` unit manages only
the existing S3 state bucket's encryption configuration, enabling S3 Bucket
Keys while preserving both SSE-KMS and OpenTofu client-side encryption. See
[State Encryption](../operations/state-encryption.md) for configuration, recovery, and rollback.

The same bucket holds confidential AWS-managed-encryption recovery archives
for 128 SSM versions and 60 old homelab state versions under
`IaC/homelab/migrations/`. Preserve these recovery copies. Archive
objects contain secret material and must never be copied into this public repo.

## Control-Plane Recovery State

The single control-plane node `acer` owns the Kubernetes etcd database.
The [routine backup command](../guides/talos-etcd-backup.md) saves a new private
off-node snapshot and verifies metadata, the embedded SHA-256 checksum, and a
full-file manifest digest. Operators choose an existing durable mode-0700
directory outside Git; the command retains every completed backup.
The separate [macOS scheduler](../guides/talos-etcd-schedule.md) declares roughly
daily snapshots, hourly retries/load/wake catchup, offline 36-hour freshness
checks and 28-day retention with a seven-valid-copy minimum. It reserves a
private `scheduled` child, preserving all manual siblings; failed backup or
verification prevents pruning. Exact reviewed code is installed to a durable
operator runtime. On 2026-09-07, installed sources and the loaded plist matched
the merged revision, and the first automatic `RunAtLoad` snapshot passed
offline checksum/freshness checks. All four manual backups were preserved and
reverified; no copies were pruned. A 2026-09-12 read-only follow-up found five
scheduled successes dated September 7–11, with the latest snapshot `fresh` and
the LaunchAgent loaded. The longest success interval was 26 hours 54 minutes;
two logged failures recovered on later scheduled attempts. See the schedule
runbook for this scoped recurrence evidence and its remaining wake/availability
limits. Private receipts retain both observations.
The Mac's availability, unattended offsite freshness, remote alert delivery,
an isolated control-plane recovery drill and control-plane redundancy remain
gaps. PVC data and private Talos recovery material need separate backups; an
etcd snapshot alone cannot recover either.

The 2026-09-07 [maintenance](../operations/kubernetes-patch-maintenance-2026-09.md)
used a fresh verified off-node snapshot after the DNS handoff. All five
scheduled media/Octelium backups had completed their latest due run, and their
published artifacts remained present on retained NFS claims. Publisher-time
validation plus current file metadata does not constitute a fresh rehash or
restore drill.

After Kubernetes `1.34.11`, direct kubelet and Prometheus checks covered all 28
expected mounted node/PVC pairs across 30 Pod bindings; all 50 claims were Bound.
Unmounted claims are outside that metric inventory. Grafana's current PVC rule
state remains unverified because its admin API returned HTTP 401, although the
unchanged alert query returned real data below its threshold.

The application and etcd backup destinations live beside the
[operator stack](../../IaC/homelab/us-west-2/operator/terragrunt.stack.hcl).
Langfuse's [blob destination](../../IaC/homelab/us-west-2/apps/langfuse/blob-storage.hcl)
lives beside its workload stack.

The dedicated [etcd offsite storage](../operations/etcd-offsite-storage.md) operator
unit declares a private, versioned S3 bucket with independently owned retention.
Its reviewed saved plan applied on 2026-09-07 with seven additions and no
changes or destruction; bucket metadata checks and provider refresh/no-drift
validation passed. The separate
[manual publisher](../operations/etcd-offsite-publication.md) then copied the first
scheduled snapshot and retrieved its exact S3 versions; independent remote
metadata and local checksum checks passed with the source preserved. One
earlier manual post-upgrade snapshot passed
[offline database restoration](../operations/etcd-offline-restore-validation.md).
These are distinct snapshots and checks; neither proves control-plane or PVC
recovery. The separate [offsite attempt scheduler](../guides/etcd-offsite-schedule.md)
now has a reviewed-code installation path, private resumable attempts and
source-age status, but no installed schedule or real recurring execution has
been verified. It uses existing expiring AWS SSO sessions; remote alerting and
indefinite unattended identity remain unresolved.

## Durable Storage

Kagent still uses a 1Gi PostgreSQL `emptyDir`; replacing its database Pod loses
the only source-configured copy. The #2467 operator rehearsal captured through
the existing PostgreSQL 18 local socket, published to the existing S3 backup
infrastructure with approved operator SSO, retrieved exact immutable bytes and
restored in a separate quota-bound namespace. The Unix-only Talos seccomp
boundary blocked IPv4/IPv6 sockets before archive transfer; the scratch Pod had
no production PVCs or credentials. All 15 tables, two sequences, schema and
database ownership matched; scratch crash recovery and `pg_amcheck` passed.
The temporary namespace was removed and production data/backups retained.
The [retained storage profile](../runbooks/kagent-postgres-storage.md)
now provides two bound claims. On the recovery claim, separate workers proved
mutual lock exclusion and PostgreSQL WAL recovery after an immediate stop.
The [real recovery drill](https://github.com/Stuhlmuller/homelab/issues/2467#issuecomment-7725167963)
matched the immutable S3 set before and after an immediate restart. Keep both
claims and the recovery namespace. The writer target has no consumer.
Node-loss fencing, restored application startup and final cutover remain open.
Keep the current database Pod alive through final fenced capture, verified
retrieval, restore and application acceptance. See
[Kagent operator recovery](../guides/kagent.md#operator-capture-and-exact-version-retrieval).

The shared publisher's Kagent `--create-only` mode supports safe retries after
lost conditional-PUT responses. Only a confirmed existing-key conflict permits
metadata discovery; the selected immutable version and downloaded bytes must
match before success. Access errors, concurrent-delete conflicts and mismatches
fail closed. This source change installs no AWS role, credential or schedule
and changes no other workload's publication behavior. See the
[publication contract](../guides/application-recovery.md#publication-and-retention-design).

Kagent's [staged scheduled capture](../guides/kagent.md#inactive-scheduled-logical-capture)
adds an unused backup component and suspended native CronJob with a separate
retained QNAP claim. It uses the existing password file, dedicated tokenless
identity and scoped database mTLS/HBONE policies. No active Kustomization
references it. Synthetic capture/policy tests are separate from live acceptance;
activation still needs storage qualification, a real capture/restore, monitoring,
operator SSO offsite cadence and post-write rollback. Completed and partial
captures are retained without automatic pruning. It grants no AWS access.

[Fleet 5](https://github.com/fleetdm/fleet/releases/tag/fleet-v5.0.0)
requires a database prepared by Fleet 4.95 or later. The 4.96.1 bridge
completed before activation. Keep a matching pre-upgrade MySQL backup.
The [native registration](../../IaC/homelab/us-west-2/apps/fleet/stack.hcl)
follows Docker Hub `fleetdm/fleet:latest` through Harbor across major versions.
The bootstrap digest matches 5.0.1. Verify that Kustomize overrides both
`prepare-database` and the server, the migration exits successfully,
all three probes pass on `/healthz`, and a device checks in. Fleet 5
removed `/version`. Check the running release with
`kubectl -n fleet exec deploy/fleet -c fleet -- fleet version`.

The [publisher](https://github.com/fleetdm/fleet/blob/fleet-v5.0.1/.github/workflows/goreleaser-fleet.yaml)
compares tags lexically. The channel can lag the newest semantic version.
Compare the Docker Hub digest against the latest stable release when
investigating drift. Pause the registration if they disagree. Roll back
a migration only with the matching database backup and server image.

Use fleetctl 5 with Fleet 5. The [upgrade guide](https://github.com/fleetdm/fleet/blob/fleet-v5.0.1/articles/upgrade-to-fleet-5.md)
covers removed API routes, settings and legacy packs. Existing Apple MDM
enrollments remain valid. Use guided over-the-air enrollment with one-time
challenges. Keep static SCEP disabled. The [Free server](https://github.com/fleetdm/fleet/blob/fleet-v5.0.1/server/service/apple_mdm.go)
does not provide the separate manual enrollment profile API.

Fleet keeps dedicated MySQL and Redis state on retained `nfs-default` claims.
The [Fleet](../../clusters/homelab/apps/fleet/cilium-networkpolicy.yaml)
and [AFFiNE](../../clusters/homelab/apps/affine/cilium-networkpolicy.yaml)
stores use separate tokenless identities. Cilium admits the matching app over
HBONE. Strict Istio authentication limits each connection to its database or
cache port. Only the Fleet backup identity also reaches MySQL. Its only other
destination is CoreDNS. Node NFS mounts need no Pod egress rule.

For a grouped release, hold automatic sync on both applications before merge.
Sync accounts and new policies first, then one StatefulSet at a time. Check
the original bound claim, readiness, Cilium identity and application health
after each replacement. Prune obsolete grants and resume automatic sync only
after checking the remaining diff. On failure keep the next workload held and
restore the previous account and grants through a reviewed revert. Preserve
the claims and backups. Keep the Fleet PostSync backup separate from the
scheduled backup. Check both jobs before resuming sync.

The [nightly MySQL job](../../clusters/homelab/apps/fleet/backup-cronjob.yaml)
writes a transaction-consistent dump to a separate retained NFS claim with
14-day retention. It keeps its `6gi-plus` node selector and uses the shared
[batch component](../../clusters/homelab/components/exclusive-batch/kustomization.yaml)
to keep participating backup Pods on separate nodes. The PostSync Job uses
the same Pod template. Jobs can still overlap on different nodes. Each job
retries authenticated database readiness up to
five times. It publishes a timestamped directory with `fleet.sql` and its
verified checksum only after a complete dump, and prunes prior sets after
success. The server and dump client allow 512 MiB packets for MDM package data.

For an isolated rehearsal, select a completed dump, verify its checksum,
and restore it into a separate empty claim with the matching MySQL version.
Keep the rehearsal separate from the production route, enrolled devices and
production access credentials. Verify the restored accounts, device inventory
and MDM configuration. Retain the original MySQL and Redis claims, stable
server key and enrollment identities.

Before a production switch, quiesce Fleet and suspend backups through reviewed
GitOps. Fence the old MySQL writer separately and verify writes have stopped
before switching claims. Use the matching server key and enrollment identities
under the protected recovery procedure. Verify an approved test-device
check-in through the [current Fleet route
boundary](../guides/networking-tailnet-ingress.md#fleet-and-future-public-routes)
before accepting the cutover. Return to an older Fleet version with its
matching backup if a newer release migrated the database. Review queued
device commands before sending them again.

The dumps and active claims share the QNAP failure domain. Off-NAS coverage
and a completed isolated restore drill remain unverified. The
[Fleet credential references](../guides/secrets-aws-ssm.md#secret-reference-matrix)
covers credential ownership.
When the [AirVPN operator](../runbooks/fleet-wireguard-airvpn.md)
is used, Fleet command data and backups can also contain client VPN keys.
Removing a device profile does not erase historical backups or revoke the
AirVPN key; protect those backups as credential-bearing data.

Kubernetes persistent storage is backed by a QNAP NFS export.

### QNAP latency and capacity incident (2026-12-14)

At 03:13:18 UTC, a Talos node recorded 13 NFS writes averaging 4,246 ms RPC RTT
with no new retransmissions. Application probes also timed out across three
nodes. QTS then reported a Pool 1 warning: 88.74 GB unallocated (1.6%), while
the `homelab` share showed 645.95 GB logical free against 516.04 GB
oversubscribed and 556.06 GB snapshot reserve. Sampled IO wait reached 58.4%,
swap was 881.99 MB, and bay 2 peaked at 3,520 ms versus 31–233 ms on other
bays; SMART remained Good. These observations establish a storage capacity and
latency incident, not a proven disk fault.

QTS reported the pool warning from 03:15–19 UTC. Check physical space and
off-pool backups for each move. Preserve existing volumes and snapshots.
Review [QNAP's free-space recovery order](https://www.qnap.com/en-us/how-to/faq/article/correct-order-operations-recover-free-space-read-delete-mode)
with the NAS operator. Use the read-only
[NFS latency triage](../guides/storage-nfs.md#read-only-nfs-latency-triage)
on affected Talos nodes and correlate its host-wide counters with application
latency. It cannot identify an individual PVC or NAS disk.

At 23:16 UTC, the bay 2 member again showed multi-second mean I/O times
during Grafana, Langfuse and Sure Redis probe failures. The 23:17 scheduled
NFSv4.1 pair passed within 118 seconds. The earlier SMART summary and this
canary do not settle the pool warning or explain the stalls. Use the
[paired NAS and client checks](../guides/storage-nfs.md#check-the-nas-during-the-same-interval)
to diagnose specific failures. The December 15 operating decision accepts
existing latency and keeps the [workload safety checks](../guides/storage-nfs.md#decide-whether-a-workload-can-move)
in force. A failed workload can retain its minimum local state while
independent work continues.

### QNAP PVC canary

The [QNAP PVC canary](../../clusters/homelab/platform/storage/qnap-pvc-canary.yaml)
runs hourly in `storage` with the nondefault retained
`qnap-nfs41-qualification` claim. The original `qnap-pvc-canary` claim remains
bound to `nfs-default` and retained for rollback. Both workers require exactly
one `/probe` mount record showing NFSv4.1, `hard`, and `local_lock=none` before
file or SQLite writes. The scheduled writer runs on `zimaboard-0` and the
reader on the already qualified `zimaboard-1`. Returning the reader from
`zimaboard-2` removes its recurring 16Mi request and 32Mi limit from the
smallest worker. Both CronJobs retain the hourly minute-17 schedule, bounds,
claim and complete verification logic. Refresh worker-1 requested and actual
capacity, including Cilium, Envoy, operator and overlapping Jobs, before rollout.

The earlier reader move to `zimaboard-2` established QNAP access on the worker
without established QNAP mounts; it was not a permanent placement requirement.
On 2026-12-13, the isolated qualification passed between `zimaboard-0` and
`zimaboard-2` with the effective mount options; cross-worker lock exclusion,
interrupted-write rollback, integrity, and persistence also passed. A second
pair using `acer` and `zimaboard-1` passed with no Pod restarts. Preserve this
four-node historical qualification. The recurring two-node pair does not replace
fresh checks on another node before its storage-dependent maintenance. This
qualifies the disposable NFSv4.1 test claim only.
The reader uses the existing `qnap-pvc-canary` ServiceAccount and the writer
uses `qnap-pvc-canary-writer`. Argo CD creates the namespace in wave -2,
both accounts in wave -1 and the CronJobs in wave 0. Both Pods disable
token automount, use accounts without RBAC
bindings, and share a namespace-scoped deny-all ingress/egress NetworkPolicy.
The writer creates a disposable directory, sets the NAS guest owner, syncs
and renames it, verifies mode `0700`, then removes it. This checks the
directory operations used to publish private application config.
The writer syncs and atomically publishes the payload while holding an SQLite
write transaction in a disposable DELETE-journal database. The reader verifies
the checksum, NAS guest owner (`65534:65534`) and mode `0600`, then confirms
it cannot obtain a second write lock. The writer exits with its transaction
open. The reader verifies rollback of the interrupted write, commits a new
value, reopens the database to confirm it, then removes the test files.
Each CronJob has one pod so Descheduler can reserve both memory budgets.

Use `kubectl -n storage get pvc qnap-pvc-canary-nfs41` and inspect its bound
PV's NFS server, path, reclaim policy, and mount options. Find the latest
`qnap-pvc-canary-reader` Job with
`kubectl -n storage get jobs` and read its Pod log for both worker names.
A pass records cross-worker visibility, file permissions, SQLite lock
exclusion, and recovery after a writer process exits on this claim. NAS power
loss, application recovery, and other journaling modes need separate evidence.
Suspend both CronJobs through GitOps to stop new probes while investigating a
failure.

| Setting        | Value                       |
| -------------- | --------------------------- |
| NAS address    | `10.1.0.2`                  |
| Export         | `/homelab`                  |
| StorageClass   | `qnap-nfs41-qualification`  |
| Provisioner    | `k8s-sigs.io/qnap-nfs`      |
| Reclaim policy | `Retain`                    |
| Mount options  | `nfsvers=4.1`, `hard`       |

`platform-storage` owns the parent Argo CD Application, and the child
`nfs-subdir-external-provisioner` Application owns the StorageClass.
The [storage access policies](../../clusters/homelab/platform/storage/access.yaml)
default both storage namespaces to no network access. Both use ambient
enrollment, strict mTLS and an inbound deny because neither serves clients.
The controller grants below remain identity-specific. The QNAP probes and
local-path helpers have no network grants. Their file operations use node
mounts.

For a live rollout, hold automatic sync on `platform-storage` before merging.
Check that only the intended controller is running in the target namespace.
Wait for active probes or helpers to finish. Sync only that namespace's
three policies, then its Namespace label. Confirm the same running controller
is enrolled, its API connection works and its Cilium policy is enforced
before repeating in the other namespace. Verify the next scheduled QNAP
reader and writer both complete. Restore automatic sync only after reviewing
all remaining differences. To roll back, revert the affected enrollment
label through a protected change, verify controller health, then revert its
mesh policies. Keep the controller allowlists and retained claims in place.

The [provisioner policies](../../clusters/homelab/platform/storage/provisioner-networkpolicy.yaml)
close ingress and egress. Only the controller account with both chart labels
gets a grant to the translated Kubernetes API on TCP 6443. The node mounts
NFS. The controller needs no direct connection to the NAS. Verify that
the leader annotation on `storage/k8s-sigs.io-qnap-nfs` Endpoints continues
to renew, Cilium shows API traffic and the next scheduled PVC canary passes.
If renewal fails after the change, revert the policies together through a PR.
Leave the StorageClasses, existing mounts and claims intact.

The provisioner pulls through Harbor and prefers larger nodes. During a
replacement, new claim provisioning pauses until the one controller is Ready.
Existing NAS mounts stay in place. The [manual recovery procedure](../guides/repo-rules.md#qnap-provisioner-bootstrap-and-disaster-recovery)
covers a Harbor bootstrap cycle. This placement change leaves existing
volumes, export versions, default class and retention unchanged.
The existing Deployment runs as root and its server dry run warns on the
restricted Pod Security profile. Before tightening it, prove create and
archive access with the NAS identity on an isolated claim. Check dropped
capabilities, disabled privilege escalation and runtime-default seccomp
without changing ownership on the live export.

The [Cordium policy](../../clusters/homelab/platform/storage/provisioner-networkpolicy.yaml)
closes both directions for the shared controller and helper labels. Only
the controller account may reach the Kubernetes API on TCP 6443.
The [chart](https://github.com/rancher/local-path-provisioner/blob/5d4bfc84b32cd9c5f56ed3aba921b1a3924ea2f0/deploy/chart/local-path-provisioner/templates/deployment.yaml)
appends `extraArgs` after its default helper account flag. The final
`--service-account-name` sets the [helper Pod account](https://github.com/rancher/local-path-provisioner/blob/5d4bfc84b32cd9c5f56ed3aba921b1a3924ea2f0/provisioner.go#L718).
Helpers perform only local filesystem operations. The separate helper account
has no role bindings and disables token mounting. On upgrade verify the
rendered controller account, argument order, effective helper identity and
API connectivity. Preserve all retained claims on rollback.

The inactive Cordium workspaces retain their local volumes.
The [Cordium](../../clusters/homelab/platform/storage/cordium-local-path-provisioner-application.yaml)
and [AgentBox](../../clusters/homelab/apps/agentbox-foundation/local-path-application.yaml)
provisioners share the same Harbor controller and helper images. Verify the
helper without a token or mounted volumes. Sync the AgentBox provisioner
manually after verifying Cordium. Keep the workspaces stopped and their
claims intact. The
`cordium-local` StorageClass dynamically provisions disposable `hostPath`
volumes under `/var/lib/cordium-workspaces` on `zimaboard-1`. Rootless Podman
requires private ownership and mode bits for its runtime directory, which the
QNAP NFSv3 export does not preserve. Both existing local volumes and the
two AgentBox pilot volumes have an individual
[retention hold](../guides/repo-rules.md#protect-existing-local-workspace-volumes).
Both classes still default to `Delete` for new claims. Local retention alone
cannot recover a lost node. The provisioner and its `hostPath` helper Pods
run in the dedicated privileged `cordium-storage` namespace so the broader
`storage` namespace can keep baseline Pod Security enforcement.

The [AgentBox foundation](../../clusters/homelab/apps/agentbox-foundation/storage-policy.yaml)
owns the tokenless helper account and denies both directions for every Pod
in `agentbox-storage`. Its manual child uses a [dedicated AppProject](../../clusters/homelab/argocd/self-management/agentbox-storage-policy-appproject.yaml)
limited to CiliumNetworkPolicy, PeerAuthentication and AuthorizationPolicy
in that namespace. Pilot permissions and manual sync settings stay unchanged.

Wait for the project change. Verify the child Application object and its
[API allow rule](../../clusters/homelab/apps/agentbox-storage-cilium/ciliumnetworkpolicy.yaml)
first. Confirm the helper account, both retained claim bindings and no
active helpers. Selectively sync the [strict mTLS and inbound denial](../../clusters/homelab/apps/agentbox-storage-cilium/controller-access.yaml),
the NetworkPolicy, then the storage Namespace label. Never sync the entire
foundation to roll out storage. Keep pilots inactive and pruning off.
Check the [provisioner](../../clusters/homelab/apps/agentbox-foundation/local-path-application.yaml)
keeps its Pod UID, helper flag and API watch on TCP 6443, with both
directions enforced and ambient redirection enabled. Helpers have no API grant.
On rollback, restore the previous namespace label through Git before retiring
the new Istio rules and narrowing the baseline. Keep the Cilium API grant,
claims and retention settings intact.

The Cordium v0.12.7 supervisor places the rootless Podman graphroot
under `/octelium/podman`. Talos confirmed that the older QNAP-backed Workspace
mounts `/octelium` over NFS. Starting in v0.16.0, Cordium can provision separate
persistent Volume PVCs. A candidate layout puts durable workspace data on a
retained QNAP Volume and keeps the container engine on disposable Workspace
storage. Qualify the Cordium and Octelium versions together and verify an
authenticated workspace command and restart on that layout.
See the [v0.12.7 supervisor configuration](https://github.com/octelium/cordium/blob/v0.12.7/cluster/supervisor/supervisor/podman_conf.go)
and the [v0.16.0 Volume controller](https://github.com/octelium/cordium/blob/v0.16.0/cluster/nocturne/nocturne/controllers/workspaces/volume.go).

The helper image pins the cataloged Wolfi base with packaged BusyBox, which
provides an APK inventory for both Linux architectures. Verify the protected
mirror pull and fresh native scan and SBOM receipts before rollout, then
verify the scratch PVC lifecycle. The [package-coverage receipt](../evidence/cordium-helper-package-coverage-2026-11-21.json)
records the scanned digests and separate rollout checks under
[#920](https://github.com/Stuhlmuller/homelab/issues/920).
The Cordium worker patch also sets `user.max_user_namespaces=28633` only on
`zimaboard-1`, because each Workspace starts a rootless Podman container and
Talos otherwise disables the required user namespaces. The Cordium Application
also owns a node-pinned DaemonSet whose root init container can write only that
host sysctl file whenever GitOps or a node reboot recreates the Pod. The init
container is privileged because Talos protects host sysctls even from UID 0;
the steady-state container is unprivileged and exposes readiness from the live
value.

The [media database](../../clusters/homelab/apps/media-postgres/networkpolicy.yaml)
accepts only Prowlarr, Radarr, Sonarr and the scheduled logical backup.
[Dispatcharr PostgreSQL](../../clusters/homelab/apps/dispatcharr/postgres-networkpolicy.yaml)
accepts only Dispatcharr. Dedicated service accounts identify both writers.
Cilium admits the named ambient peers on TCP 15008. Istio requires strict
mTLS and checks the caller principal and inner TCP port 5432. Writers have
no outbound exceptions. The backup can reach CoreDNS and its database.
The isolated restore keeps its existing offline policy.

Enroll the individual clients before the servers so unrelated media Pods
keep their current network path. Hold automated sync for the affected
Applications before merge, record each prior setting and verify no operation
is running. Reconcile one client at a time, keeping zero replicas at zero.
Then sync each server separately outside the backup window. Check the same
PVC UID, one Ready writer, ambient enrollment, Cilium policy and successful
application queries before continuing. Verify the next scheduled backup and
restore. On failure hold remaining syncs, revert the affected server policy
and identity together through a reviewed PR, verify client access, then
revert client enrollment if needed. Never start a second writer.

`media-postgres` is an explicit exception. Its active 20 Gi volume is a
retained static `hostPath` PV at `/var/lib/media-postgres`, pinned to `acer`;
the former NFS data claim remains retained for verified nightly logical backups
at 03:00 `America/Los_Angeles` with 14-day retention. The local volume removes
QNAP latency from the live database but couples recovery to the single
control-plane node and its system disk. GitOps explicitly declares the retained
`data-media-postgres-0` claim with `Prune=false,Delete=false`, so clean bootstrap
creates the backup target independently of the active StatefulSet.

The backup CronJob connects to the `media-postgres` Service over authenticated
TCP. It writes to `data-media-postgres-0` from any eligible node. The separate
`media-postgres-qnap` claim remains a retained NFSv3 restore target. The daily
restore verifier uses the isolated retained `media-postgres-restore-nfs41`
claim on the nondefault `qnap-nfs41-retain` class. This reusable class uses
the verified QNAP provisioner with `nfsvers=4.1`, `hard`, `local_lock=none`, and
`Retain`.

The backup verifies each dump and its checksum in a hidden staging directory
before renaming the set to its final timestamp. A failed check leaves earlier
archive sets intact. A later successful backup prunes dated staging directories
at least two full days old. The restore job verifies the selected archive again
before loading it.

[Mastodon's database backup](../../clusters/homelab/apps/mastodon/backup-cronjob.yaml)
uses the same publication order and removes only its own staging directory when
the script exits. Only the nightly schedule expires completed backups.
Kustomize sets the shell command name for the first Job so a sync can
verify a fresh archive without pruning prior copies. Keep both schedules
enabled and the three clients stopped. Before replacing the completed Jobs,
check backup freshness, free space, NAS health and database readiness.
Run the initial backup before the isolated restore. Verify both completions
before pruning old Job records. Preserve every source volume and backup.

The `media-postgres-restore-verification` CronJob restores today's six
logical dumps from the read-only backup claim into a private directory on
`media-postgres-restore-nfs41` at 04:45 America/Los_Angeles. Before writing,
the verifier requires exactly one `/target` mount record with NFSv4.1, `hard`,
and explicit `local_lock=none`; a missing, ambiguous, or mismatched mount
fails closed. It tests bounded
synchronous commits, verifies the committed rows after a PostgreSQL
process crash and restart, and checks the restored heaps and indexes. The
job publishes a private `.restore-verification` receipt on the rehearsal
claim with the source backup ID, transaction count and timing. The
[transaction report](../../clusters/homelab/apps/media-postgres/transaction-times.awk)
separates the delay before each transaction starts from its execution time.
A successful process restart alone cannot establish safe failover between
nodes or acceptable storage latency. Verify the
Job's `Complete` condition and read the receipt through the mounted QNAP
export with authenticated `talosctl`. The disaster recovery overlay suspends
the verifier alongside the backup CronJob. The verifier runs on
`zimaboard-1` with the Talos Unix-only seccomp profile. Verify the
materialized profile on that worker before reconciling this CronJob.
The rendered CronJob must mount the generated script ConfigMap by its hashed
name in the `media` namespace. If kubelet reports a missing script ConfigMap,
the restore container has not started. Check the rendered volume reference
before diagnosing the backup or QNAP mount.

The [future writer claim](../../clusters/homelab/apps/media-postgres/qnap-writer-nfs41-storage.yaml)
uses a separate retained NFSv4.1 directory. Both the application and recovery
overlays leave it unmounted. The active writer stays on `acer` until a fresh
isolated restore, NAS capacity and durability checks, client and writer fencing,
data verification and rollback tests pass. Preserve the local volume for
rollback after the cutover.

Keep the backup claim mounted read-only during rehearsal. Verify startup and
logical restore as UID/GID 65534 on the isolated NFSv4.1 claim, then measure write and
checkpoint latency under representative traffic before fencing the active
writer for cutover. Confirm the effective hard client mount and server-side
write durability for the `/homelab` export.

The rehearsal's [Talos seccomp profile](../guides/storage-nfs.md#media-postgresql-restore-isolation)
allows Unix sockets and blocks IP socket creation. Its delivery is scoped to
`acer` and all three workers for isolated recovery testing, with unchanged
profile content and explicit Talos 1.11.3, containerd
2.1.4, Linux `6.12.52-talos`, `amd64`, node name/address/role and pressure
gates. Worker 0 and worker 2 eligibility enables separate isolated cross-worker
WAL rehearsals; it does not install the profile or qualify recovery. The
nix-builder profile remains restricted to workers 0 and 1. Verify materialized
readback and kernel socket restrictions before either rehearsal. The scheduled
restore keeps its existing worker 1 destination and time; the active writer
stays on its existing claim. Before mutation, an unchanged STATE-only boot may
expose only active resource version `1`; later versions require the persistent
counterpart. Every mutation requires equivalent active/persistent readback,
with the existing boot/config race checks retained. The helper's global rollback guard still refuses
profile removal while any Pod or media Job/CronJob template references it,
including worker 1's scheduled verifier.

Acer eligibility stages that same profile for a future same-host, read-only
Grafana backup boundary; it creates no recovery Pod or database capture.
[Control-plane delivery gates](../guides/storage-nfs.md#acer-recovery-containment-preparation)
require a fresh verified off-node etcd snapshot, authenticated direct LAN
recovery access, healthy API/etcd/monitoring and spare capacity. Use only the
existing no-reboot helper, retain boot/config/readback checks and prove the
socket boundary on Acer before any later workload use. The builder profile
still excludes Acer. Profile delivery does not qualify SQLite-on-NFS, replace
an isolated restore or authorize stopping Grafana. Rollback retains all data
and backups, clears references first and verifies health without rebooting.

Harbor's staged PostgreSQL move must preserve the database and registry blobs
through the same write fence. Qualify Registry and Jobservice restart images on
eligible Talos nodes before stopping both Deployments. The repository's
[Harbor recovery helper](../guides/harbor-image-mirroring.md#bootstrap-and-recovery)
checks the deployed pins and prepares their CRI caches using Docker Hub.
The [Harbor registration](../../IaC/homelab/us-west-2/apps/harbor/stack.hcl)
selects both maintenance inputs during the transfer. Verify the reconciled
writer fence before the database copy, then restore normal sources together
after validating the database and registry blob pair.

Before placing or expanding retained local state, check per-node `/var` free
bytes, inodes, depletion rate and recent node I/O pressure in the
[EPHEMERAL monitoring runbook](../guides/talos-ephemeral-monitoring.md).
Device latency, error and wear telemetry remains a separate acceptance item.

Media-library paths are separate from app state. Deluge runs one replica. Its local volume
remains authoritative. Radarr and Sonarr write active config to their QNAP
claims and use separate NFS claims for nightly archives. Their media paths
use static PV/PVC pairs against the QNAP `/media` export for downloads,
movies, and TV library data. Read-only
`showmount -e 10.1.0.2` verified `/media` and `/homelab` on 2026-05-26.

Radarr and Sonarr prepare their media directories with wave `-1` Argo CD Sync
hooks after the wave `-2` claims and network policies. Argo CD deletes each
successful directory Job and Pod; the retained PV/PVC pairs preserve media data.

Bazarr follows the media config pattern: retained local config/SQLite state on
`zimaboard-0`, a separate retained NFS backup claim, and existing `media-tv` and
`media-movies` claims mounted at `/tv` and `/movies`. Subtitle files are written
beside the media files and belong to the NAS media backup scope; config/database
archives alone do not protect captions. The configure init container gets the
Arr API keys from the `active` subdirectories of the QNAP config claims.
These mounts are read-only and scoped to that init container. See the
[Bazarr operator guide](../guides/argocd-app-onboarding.md#bazarr-rollout-and-recovery) for backup,
recovery, and live acceptance gates.

The retained [Bazarr QNAP claim](../../clusters/homelab/apps/bazarr/qnap-storage.yaml)
stages the configuration destination for the PostgreSQL cutover. The
current writer and backup Jobs continue to use the local config and SQLite
database. Bazarr enables SQLite WAL, which depends on shared memory and
[does not support network filesystems](https://sqlite.org/wal.html).
The pinned Bazarr image initialized an isolated PostgreSQL 14.23 database.
A verified SQLite backup imported with all 17 table counts, all 2,472 rows,
and the PostgreSQL constraints intact. Heap and index checks passed, and
Bazarr restarted against the imported database. Stop the SQLite writer and
verify a current snapshot at cutover. Load rows into the app-created schema,
keep its migration revision, and reset sequences from the imported maxima.

Cleanuparr follows the retained local configuration pattern on `zimaboard-0`.
Its [bootstrap](../../clusters/homelab/apps/cleanuparr/bootstrap.py) enforces
dry-run before enabling hourly public stalled-download observation. It mounts
no media directories and leaves download/orphan cleanup disabled. Initial and
daily backups use SQLite online snapshots, preserve account and data-protection
files, and retain 14 days of archives on NFS. For closed WAL databases without
sidecars, the backup validates a private scratch copy before opening it with
SQLite. The source stays read-only. Active WAL snapshots still use SQLite on
the source. The initial PostSync and 05:22
Pacific daily jobs join the shared exclusive-batch component; the daily slot
starts seven minutes after Bazarr's 30-minute 04:45 backup window. This is source intent; the
[runbook](../runbooks/cleanuparr.md) defines live acceptance
and recovery. A shared media mount/hardlink migration remains separate work.

The retained [QNAP config claim](../../clusters/homelab/apps/cleanuparr/config-pvc.yaml)
is staged for a separate cutover. A rehearsal with the deployed Cleanuparr and
PostgreSQL image digests matched per-table row counts across all three databases
and verified that reimport refuses a populated target. The app and its backup
jobs still use the local claim. The cutover needs a writable scratch copy of
the final stopped-writer SQLite snapshot, a dedicated PostgreSQL database on
QNAP, and private config-file permissions under QNAP guest mapping.

## Stateful Workload Gate

Use QNAP NFSv4.1 on existing hardware for this migration. The
[earlier block storage study](../operations/qnap-monitoring-block-storage-research-2026-09-12.md)
is historical. Do not deploy iSCSI. Keep monitoring available and preserve
the original time series through any storage change.

On December 1, 2026 Pacific, the cluster had 73 QNAP NFS PVs and 21 node-local
PVs, with 20 of the latter bound. Seven local claims were tied to
`zimaboard-0`. The QNAP iSCSI port refused a connection and authenticated
Talos inventory reported no system extensions on any node. These checks
establish that the candidate block-storage path is unavailable.
Migrate one workload at a time with a verified restore and
retain the source claim until functional acceptance. Remove workload node
selectors after their storage can attach on the intended destination.

Stateful workloads can be registered before they are considered operationally
ready, but they must not be treated as production-ready until:

1. `platform-storage` is synced and healthy.
2. `nfs-default` exists and provisions PVCs correctly.
3. A PVC write, delete, and recreate smoke test has passed or an exception is
   recorded.
4. Backup and restore expectations are documented in `openwiki/guides/storage-nfs.md`.

## Open Audit Findings

- **Status:** open
- **Area:** storage / backup and retained data
- **Evidence:** Read-only inspection on 2026-08-27 found Prometheus and
  Alertmanager on `nfs-default`; Prometheus warns that `NFS_SUPER_MAGIC` is
  unsupported and can cause data corruption or loss. All 37 `nfs-default`
  PVCs, three `media-qnap-static` claims, and the provisioner's NFS claim are
  bound, but the repository proves neither an independent off-NAS backup nor a
  tested restore. Eight `Released` PVs retain old data, and the QNAP still
  advertises NFSv2 even though Kubernetes mounts NFSv3.
- **Risk:** Monitoring data can corrupt, a NAS failure can remove every copy,
  and blind retained-volume cleanup can destroy unrecovered data.
- **Next step:** Choose an independent backup target and prove restores. Move
  Prometheus and Alertmanager through a backed-up, fenced migration to
  supported repo-owned block or local storage. Map each retained PV before
  owner-approved cleanup. Add a declared QNAP management path before disabling
  NFSv2, and first confirm no other client needs it. The [NFS runbook](../guides/storage-nfs.md#nas-configuration)
  tracks these steps under [#868](https://github.com/Stuhlmuller/homelab/issues/868).

## Stateful Apps

Seerr keeps its SQLite database and settings on a retained local claim on
`zimaboard-0`. Its nightly job writes an integrity-checked SQLite snapshot and
the matching settings file to a separate retained NFS claim. Restore both
files together from the same archive using the
[Seerr runbook](../runbooks/seerr.md#state-and-recovery).

AFFiNE declares one app replica and one replica each for PostgreSQL and Redis.
The 0.27.0 [migration init container](../../clusters/homelab/apps/affine/deployment.yaml)
runs upstream predeploy before the server starts. If its data-migration CLI
reports a terminal failure, a [Node preload](../../clusters/homelab/apps/affine/configmap.yaml)
propagates that failure to Kubernetes so the init container can retry. A
healthy migration can run to completion. Reverting the preload and its mount
restores upstream failure handling.
Its [paired checkpoint](../guides/affine-checkpoint.md) stages a GitOps writer
fence and verifies versioned database, blob and config captures before migration.
The reader component stays outside the active application by default.
All four existing PVCs are retained. Dispatcharr is paused at zero application
replicas to free capacity on Acer. Its dedicated PostgreSQL replica stays active,
and both Dispatcharr PVCs are retained for resume. Kuma checks
PostgreSQL during the pause. To resume, restore one app replica and the Deployment
coverage in the Kuma monitor in the same PR. Verify Argo CD readiness and an IPTV
playback request after rollout. See [Monitoring Resource Requests](../operations/monitoring-resource-requests.md)
for capacity and resume checks.

Langfuse runs chart `2.1.1` in its own `langfuse` namespace for traces, token
usage, and prompt logs. The overlay directly runs single-replica PostgreSQL
(`20Gi`), Valkey (`8Gi`), and ClickHouse (`100Gi`) on retained `nfs-default`
PVCs; it does not install a database operator. A dedicated S3 bucket shared by
raw events, uploaded media and batch exports expires all objects after 30 days
(noncurrent versions after 7 days), including media links and export downloads.
Neither that lifecycle policy nor the retained
PVCs is an independent backup: no automatic logical backup is configured, and
restore coverage remains unverified.
The [identity chart](../../clusters/homelab/apps/langfuse/identity-chart/Chart.yaml)
uses the same Harbor chart as a dependency. Its account helper keeps web on
`langfuse` and assigns only the worker to `langfuse-worker`. The outer key
in [values.yaml](../../clusters/homelab/apps/langfuse/values.yaml) selects the
subchart. The inner keys are upstream values. Both clients and the
[three datastore accounts](../../clusters/homelab/apps/langfuse/datastore-accounts.yaml)
disable API token mounts. [Cilium](../../clusters/homelab/apps/langfuse/cilium-networkpolicy.yaml)
checks the client component and account together. Istio requires strict
mTLS and checks each client principal and datastore port. Only web serves
ingestion and UI traffic.

Change the Langfuse worker identity in this order.

1. Save both Argo applications' sync settings and revisions. Hold automatic
   sync and retries for Langfuse and platform DNS before merge. The previous
   direct chart cannot read the new nested values. Check for pending
   operations and verify the namespace default deny. Stop if another
   rollout is active.
2. Compare the protected plan for the Langfuse registration. Require only
   the source change, preserving the hold. Build the dependency from Harbor,
   verify the package hash and compare the seven chart objects. Only the
   worker Pod account may differ. Check the four original PVC bindings.
3. Selectively sync the CoreDNS grant, verify DNS, then the worker account
   and worker egress. Stop the old worker cleanly and verify exit before
   narrowing the old egress rule. Sync datastore ingress and authorization
   policies individually. Keep the namespace deny and web access throughout.
   Start one worker under the new identity. Do not prune or restart stores.
4. Check worker health, queue processing, web readiness, ingestion, DNS,
   S3 access and allowed and denied Cilium verdicts. Verify unchanged web
   and datastore Pod identities and all claims. Restore automatic sync only
   when the reviewed resources match and no operation is pending.

For rollback, hold both applications and stop only the new worker. Restore
the original client grants and the previous registration with matching
values from the same known-good revision before starting the old worker.
Verify both clients, then remove only unused new grants through a reviewed
revert. Never point the direct chart at nested values.

The [one-shot PostgreSQL checkpoint](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/langfuse/README.md#one-shot-postgresql-checkpoint)
has a protected CI capture-and-restore path. When CI cluster access is down,
a clean exact-main operator checkout can capture and verify the S3 object
version, leaving a pending receipt. A separate protected workflow then checks
that exact S3 version and source-identity metadata and restores it in a
networkless Docker container. Both hosted restore paths pull the PostgreSQL
deployment's exact image digest from Docker Hub because Harbor DNS is private.
The capture-and-restore job pulls before dumping the source. Operator-only
capture uses no Docker. The restore job has no Kubernetes access, so it
does not independently recheck live PVC/PV state. Only its matching final
receipt qualifies as a PostgreSQL move safety copy, not whole-service recovery.
The October 5 ClickHouse quarantine disables six corrupt diagnostic log tables
and permanently detaches them without deleting their files. Repeated merge
failures caused shared-NAS metadata pressure; application tables remain attached.
See [QNAP Plex Recovery](../operations/plex-recovery-2026-10-05.md) and the Langfuse README for rollout
acceptance and the separate repair required before reattachment.
The retained 1Gi `langfuse-migration-recovery` claim holds private recovery
artifacts. Keep it independently of application rollout; it is not an automatic
backup or an independently verified restore.
The October 10 Valkey capture stage stopped Langfuse web/worker/Valkey, mounted
the queue PVC read-only, and captured its complete files to private off-NAS
storage. Hash-verified originals remain separate from the repaired AOF. At
that stage no live replacement was enabled; the later approved promotion and
restart are recorded above. General backup and independent restore coverage
remain unverified. See the
[capture runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/langfuse/README.md#valkey-offline-capture-and-candidate-inspection).
The Octelium Enterprise package stores are DuckDB-backed single-writer stores,
so their Deployments must use `Recreate` rather than rolling updates.
The resource-store manifest in `clusters/homelab/apps/octelium-enterprise`
also declares `initContainers: []` and scoped
`Replace=true,ServerSideApply=false`. Live inspection
on 2026-10-06 found an obsolete init container retained under an earlier field
manager despite Argo CD reporting Synced. Server-side dry runs with an empty
list retained that container; a replacement dry run omitted it while preserving
`Recreate` and the existing `octelium-rscstore` claim. The explicit apply-mode
override also creates a desired-state difference when the old live resource
already has `Replace=true`; an empty init list alone was reported Synced and
did not trigger replacement.

The [Multica retirement](../guides/storage-nfs.md#multica-retirement) keeps
archives and snapshots outside the scope of live data removal.

The latest rscstore recovery preserves the unreplayable 2026-08-26 DuckDB WAL
by renaming it on the retained PVC before starting from the last valid
checkpoint. A new completion marker leaves the earlier 2026-08-21 recovery
artifacts untouched and makes retries read-only; quarantined WALs are not
deleted automatically. Recovery fails closed rather than overwrite a dated
quarantine if its completion marker is missing.

On 2026-11-01, read-only inspection found one selected but unready Enterprise
resource-store Pod. The source and live Deployment/PVC match; DuckDB WAL replay
reports a missing schema. Keep the failed WAL and checkpoint. A new
repository-owned one-shot recovery needs an immutable PVC capture and offline
candidate validation first; do not edit the live PVC manually. See the
[Enterprise README](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/octelium-enterprise/README.md)
and the prior [WAL quarantine change](https://github.com/Stuhlmuller/homelab/commit/28b6d7cf8).

The separate operator `octelium-rscstore-backup` unit retires the dedicated
GitHub OIDC publisher after capture work ends. The saved plan revokes its trust
and removes its inline policy. The role and its boundary stay in state for a
separate retirement review. The shared S3 bucket and KMS key remain available
to authorized operators for versioned recovery. Keep the Octelium prefix and
any archived versions through this IAM change.

AFFiNE Redis deliberately disables AOF and RDB persistence and uses node-local
`emptyDir` storage, matching the upstream deployment's ephemeral Redis model.
This prevents per-second AOF `fsync` calls and snapshot/AOF rewrite bursts from
reaching the QNAP. PostgreSQL remains durable on NFS with WAL compression and
checkpoint pacing; synchronous commit remains enabled. The former Redis AOF
claim remains retained for rollback but is no longer mounted by Redis.

`affine-postgres` was fenced at zero replicas during the first phase of the
2026-07-20 stale-lock recovery; live validation confirmed the pod was absent
and its retained PVC stayed bound. The second phase declares that claim as an
early Argo CD resource and used the idempotent
`affine-postgres-stale-lock-recovery-20260720` Sync hook to remove only
`postmaster.pid` before Argo CD restored one replica. The hook wrote a durable
completion marker on the PVC, PostgreSQL completed crash recovery, and live
validation passed with zero pod restarts. The incident-only hook is now removed
from desired state, while the explicit retained claim, 30-minute startup and
liveness windows, and 120-second termination grace remain.

`n8n-postgres` completed its fenced 2026-08-03 stale-lock recovery. The
incident hook removed only `postmaster.pid`, wrote a durable marker, and
restored one replica with zero PostgreSQL restarts. Live checks passed for SQL,
n8n readiness, and the public callback. The hook is now removed; the explicit
retained claim, 30-minute startup and liveness windows, and 120-second
termination grace remain.

### n8n PostgreSQL 18 migration

The [database StatefulSet](../../clusters/homelab/apps/n8n-postgres/statefulset.yaml)
uses PostgreSQL 18 on `data-n8n-postgres-18` to meet n8n's supported database
range. Mount the volume at `/var/lib/postgresql` with PGDATA under `18/docker`.
PostgreSQL 18 keeps statistics in shared memory. Keep the PostgreSQL 14
claim `data-n8n-postgres-0` unmounted and protected from pruning.

The December 21 cutover to 18.6 matched all 157 table counts and 25
sequence states, including 17 workflows and nine credentials.

For a repeat migration, pause automated sync on both Applications. Rehearse a logical
restore on the new claim in an isolated Pod listening only on a Unix socket.
Fence n8n, confirm no clients remain, and repeat the dump and restore into a
fresh database owned by n8n. Compare table counts, workflow and credential
counts and sequence values. Stop the restore Pod before mounting the claim
in production. Scale the old StatefulSet to zero and recreate it because
removing its claim template is immutable. Verify SQL, service endpoints and
n8n readiness before resuming automated sync.

Before new writes, roll back by recreating the previous StatefulSet with
the retained 14 claim. After writes resume, fence again and reconcile new
data before reverting. Never start either major on the other's data directory.

The [n8n scheduling preference](../../clusters/homelab/apps/n8n/values.yaml)
favors `zimaboard-1` after database DNS failures under load on `zimaboard-0`.
Check database DNS and readiness after relocation.

The active n8n stack runs one replica. Adding the [maintenance fence](../../clusters/homelab/apps/n8n/maintenance-fence.values.yaml)
to Helm `valueFiles` scales n8n to zero for a paired checkpoint. After the
targeted Terragrunt Apply, the checkpoint must verify the exact Argo CD revision,
the absence of writer Pods and Jobs, PostgreSQL readiness, and stable PVC/PV
bindings across the database dump and PVC archive. Remove the overlay through
GitOps when ending the maintenance window.

The [December 20 checkpoint](https://github.com/Stuhlmuller/homelab/actions/runs/50632350755)
verified an offline restore of the PostgreSQL dump and PVC archive. The
[workflow was removed](https://github.com/Stuhlmuller/homelab/pull/2984).
A restore from that checkpoint loses subsequent changes. Capture a new
paired backup before migrations when those changes must be preserved.

The [n8n registration](../../IaC/homelab/us-west-2/apps/n8n/stack.hcl)
delegates the n8n application image to [Argo CD Image Updater](../guides/argocd-image-updater.md#enroll-a-workload).
It resolves the [Harbor upstream mirror](../operations/harbor-oci.md) of
`n8n-io/n8n:stable` and writes the digest to the
Helm source in Argo CD. This follows stable releases across major versions
without a separate PR. The PostgreSQL server and wait container remain
independently pinned. Check [v3 breaking changes](https://github.com/n8n-io/n8n-docs/blob/main/docs/changelog/v30-breaking-changes.md)
and the database version before the first upgrade.

Verify the replica matches GHCR and hold sync during the first handoff. Verify a restore-tested paired
checkpoint and the candidate's database migration compatibility before
activation. Check that the updater writes a digest for the n8n application
container before releasing the sync hold. After sync, confirm the running
image matches the approved digest, n8n is ready, and an existing callback
workflow succeeds. For rollback, pause the updater before restoring the prior
image. Restore the paired database and PVC checkpoint if the update migrated
state incompatibly.

`media-postgres` uses 30-minute startup and runtime liveness windows plus a
120-second termination grace period. Its readiness and liveness probes execute
`SELECT 1` instead of treating socket acceptance as usable database service.
The active `media-postgres-local` StatefulSet mounts only local storage. The
`media-postgres-recovery` overlay fences the writer and backup schedule before
a logical restore. The [active recovery procedure](../guides/rollback-argocd-apps.md#media-postgresql-logical-recovery)
uses a stable operation ID for retries and a separate backup ID for provenance.
The Job verifies all seven backup members before restoring and before promoting
its restored data directory. It keeps the previous directory and records the
completed operation on the target claim.

The former `octelium-postgres` CronJob wrote password-free role globals, a
custom-format dump and checksums to retained QNAP storage.
The [archived PostgreSQL restore design](https://github.com/Stuhlmuller/homelab/blob/830a6d7716d8e2bc0d48c44c028949ef52dcf649/openwiki/architecture/storage-and-state.md)
records the probe settings, backup schedule and isolated restore candidate.
The current procedure for approved historical data is
[Retained Octelium archives](../guides/application-recovery.md#retained-octelium-archives).

Deluge runs one replica on its original local config with automatic sync.
The backup and restore schedules remain suspended to preserve existing
archives from retention cleanup. No new scheduled backups run during this
hold. Check VPN health, HTTP and daemon RPC after sync. Recheck any
unverified payloads before trusting them. To stop the writer, set the
[replica count](../../clusters/homelab/apps/deluge/values.yaml) to zero through GitOps.

Deluge's authoritative 5 Gi config volume is a retained static `hostPath` PV at
`/var/lib/deluge`, pinned to `zimaboard-0`. The initial guarded cold copy took
4 minutes 6 seconds for roughly 5.2 MB, demonstrating the QNAP stall on the old
startup path. The previous Pod mounted local config and shared
downloads. The `deluge-config` claim holds archives from the nightly Job
with a 14-day retention policy. This removes catalog, fast-resume, authentication, and
health-command reads from the QNAP path after read-only inspection on
2026-07-30 found the VPN healthy while the previous pod reported failed daemon
RPC health for roughly 17 hours. Its clean replacement loaded all 17 torrents
with no error-state entries and zero container restarts. An ordinary
`deluge-console status` still took 13 seconds on local config, so the existing
bounded health timeout remains necessary even though NFS is no longer in that
path.
The first scheduled NFS archive, `20260731T103003Z.tar.gz`, completed and passed
the CronJob's archive listing validation.

The retained `deluge-config-qnap` claim provides an independent restore target
on `nfs-default` (NFSv3), matching the earlier #2287 proposal. A separate
retained 5 GiB `deluge-config-nfs41` claim reserves the `qnap-nfs41-retain`
class without a workload consumer. A separate retained 1 GiB
`deluge-restore-scratch-nfs41` claim is reserved for an operator-run isolated
restore. The existing restore helper's opt-in `--require-nfs41` checks the
scratch mount contract. The suspended NFSv3 restore omits the flag.
The Deployment and backup templates still reference `deluge-config-local`.
When enabled, the 03:50 Pacific verification Job restores the
current archive into the separate `deluge-restore-scratch` QNAP claim. It starts
the pinned Deluge image with the QNAP launcher and checks the expected torrent
count via authenticated RPC, then checks HTTP readiness and reports elapsed
startup time. The first init container confines IPv4 and IPv6 to loopback
before the backup is opened. The rehearsal uses its own downloads scratch space.
Kubernetes stops the Deluge sidecar when verification finishes. Keep the
original config and archive claims for recovery. The
[offline cutover procedure](../guides/storage-nfs.md#deluge-offline-checkpoint-and-single-writer-cutover)
binds the NFSv4.1 rehearsal to a named, checksummed backup and requires
confirmed fencing before an alternate writer starts.

The Deluge metrics and port sidecars cancel active subprocesses on SIGTERM.
Run their signal tests in the Deluge image before rollout. Its Python 3.6
runtime lacks several standard library APIs present in CI.
The [offline cutover procedure](../guides/storage-nfs.md#deluge-offline-checkpoint-and-single-writer-cutover)
requires observed sidecar termination before using the source checkpoint.

Radarr and Sonarr use `active/` on their ReadWriteMany QNAP config claims.
Their init containers create that private directory for a fresh install and
normalize the PostgreSQL settings there. The 04:00 and 04:15 Pacific CronJobs
read the active claims and write verified archives to separate NFS claims
with 14-day retention. The archive Jobs can run on any eligible Talos node
with QNAP access. The Radarr and Sonarr application writers run as single
replicas on `zimaboard-0` with `Recreate` rollout strategy. The original local
claims remain retained. Bazarr and Maintainerr reference the active QNAP
subdirectories for integration setup.
Use the [config recovery procedure](../guides/storage-nfs.md#radarr-and-sonarr-configuration-recovery)
to fence the affected application writer and backup schedule before restoring.
Coordinate any required app and log database recovery through the separate
media PostgreSQL service.

Deluge keeps 30-minute startup and runtime liveness windows so guarded
libtorrent recovery is not interrupted. The [shutdown hook](../../clusters/homelab/apps/deluge/values.yaml)
checks both S6 exit codes within a five-minute Pod grace period. A failed
hook cannot fence a writer. Follow the [offline checkpoint procedure](../guides/storage-nfs.md#deluge-offline-checkpoint-and-single-writer-cutover)
before moving storage. The metrics sidecar refreshes cached
health every 60 seconds with a 20-second RPC cap; Prometheus scrapes that cache
every 45 seconds with a 30-second deadline. When stale resume data points
complete downloads at the incomplete root, the documented operator script
selects only exact-size target files, adopts them with libtorrent's
`dont_replace` move, and requires a full piece-hash recheck before completion is
trusted. The command resumes hash-valid entries for seeding and pauses hash
failures so stale catalog state cannot trigger a silent redownload.

## Source Files

- `openwiki/guides/storage-nfs.md`
- `clusters/homelab/platform/storage`
- `clusters/homelab/apps/cordium-bootstrap/cluster-config.yaml`
- `clusters/homelab/talos/patches/worker-zimaboard-1.yaml`
- `clusters/homelab/talos/patches/worker-cordium-user-namespaces.yaml`
- `clusters/homelab/talos/patches/worker-cordium-user-namespaces-rollback.yaml`
- `clusters/homelab/apps/deluge/media-storage.yaml`
- `clusters/homelab/apps/deluge/local-storage.yaml`
- `clusters/homelab/apps/radarr/local-storage.yaml`
- `clusters/homelab/apps/sonarr/local-storage.yaml`
- `clusters/homelab/apps/media-postgres`
- `clusters/homelab/apps/media-postgres-recovery`
- `clusters/homelab/apps/radarr/media-storage.yaml`
- `clusters/homelab/apps/sonarr/media-storage.yaml`
- `IaC/homelab/us-west-2/apps/platform-storage/argocd`

## OpenClaw identity coordinator ownership

The stopped legacy OpenClaw used a shared Pod-local coordinator directory owned by UID/GID `1000`,
mode `0700`, because the NFS export reports anonymous ownership. Persistent
state and recovery limits are documented in [OpenClaw Runtime State](../operations/openclaw-runtime-state.md).
Keep the single-replica `Recreate` strategy and same-Pod writer boundary.

The inactive Octelium restore candidate places its kubelet termination message
under the image's root-only `/root` directory and refuses backup reads if that
parent is searchable or the message writable by the restore UID. The root
filesystem is read-only and all capabilities remain dropped. Kubernetes mounts
termination messages writable even with a read-only root filesystem; changing
the message filename alone does not close that output channel. Synthetic Talos
activation proof must verify the inaccessible parent and an empty terminated
message under the exact published image. See the [kubelet mount implementation](https://github.com/kubernetes/kubernetes/blob/v1.34.1/pkg/kubelet/kuberuntime/kuberuntime_container.go#L454-L483).

### Prometheus target on acer

The [staged static volume](../../clusters/homelab/apps/prometheus/local-tsdb-storage.yaml)
reserves a retained, prebound 50 GiB claim on `acer` for the TSDB because
Prometheus excludes NFS. The original `tsdb-local` probe saw the kubelet
overlay. Leave that empty claim unused. The `tsdb-acer` replacement uses
only a dedicated child of the Talos XFS mount at `/var/lib/kubelet`.
Verify the device inside a Pod before writing any data. Before changing
the live claim template, follow the [local storage checks](../guides/storage-nfs.md#prometheus-local-storage-exception)
for node health, directory preparation, offline backup, isolated replay and
rollback. Keep the original claim and Alertmanager storage unchanged.

### Monitoring storage recovery gap

Prometheus and Alertmanager remain on NFS without a completed restore proof.
The [operator backup procedure](../guides/application-recovery.md#prometheus-tsdb-chunks)
supports the stopped Prometheus TSDB on its original claim. It verifies
four ordered parts, up to 16 GiB total, against the recorded archive digest
when preparing and retrieving the exact S3 versions. On a constrained
operator disk, measure a deterministic archive of the fenced read-only
claim and stream a matching second pass into the four original parts.
Reserve another full copy for exact-version retrieval and separate space
for isolated replay. Verify the writer fence and clean shutdown independently.
During approved downtime, prove
isolated replay and compare historical and recent samples before switching
to a qualified target. Keep the original claim and retention period.
Verify scraping and rule evaluation after restart. Alertmanager needs a
separate backup and restore before its storage changes.

### Prometheus maintenance window

The [chart values](../../clusters/homelab/apps/prometheus/values.yaml)
temporarily request zero Prometheus replicas for offline backup and
recovery. Existing samples remain on the retained claim. Queries, scraping
and rule evaluation stop during this window. Use authenticated Kubernetes
and Talos checks over the LAN. Keep the operator, Alertmanager and monitoring
configuration intact. Do not alter dependent checks to mask the outage.

Before copying data, require a successful termination, no remaining writer
or replacement, zero desired replicas on both the custom resource and the
StatefulSet, and unchanged source PVC and PV identities. Abort on a failed
shutdown or uncertain ownership. Keep backup and replay evidence private.
If recovery fails before any target accepts writes, verify the original
binding and revert the zero replica setting through Git. After restart,
verify historical and recent queries, fresh scrapes and rule evaluations.
Record the sampling gap in [the migration issue](https://github.com/Stuhlmuller/homelab/issues/2467).

## Harbor registry state

Keep [Metrics Server](../../IaC/homelab/us-west-2/apps/metrics-server/stack.hcl)
portable. The earlier Acer-only placement and 96 MiB request never reached
the live registration. Retain the running chart defaults of 100 millicores
and 200 MiB, with no hostname selector. Confirm the Metrics API still
reports all four nodes and the Deployment generation stays unchanged when
switching repositories.

The [workloads project](../../clusters/homelab/argocd/self-management/workloads-appproject.yaml)
also needs that source for Dispatcharr, OpenClaw and Prowlarr. Retain the
previous project permission until all live registrations leave the old
source. Each registration selects a single chart repository.

[Harbor's current state contract](../operations/harbor-oci.md#identity-and-state)
places its PostgreSQL writer on `harbor-postgres-qnap`, with the QNAP guest
identity and worker-only placement. The original local claim on Acer is
retained for recovery. Registry blobs and logical backups use separate
retained NFS claims. These claims share the QNAP failure domain.

The recurring logical-backup and scan-backfill CronJobs select nodes labeled
`homelab.stuhlmuller.dev/batch-memory=6gi-plus` and use the shared
[exclusive-batch component](../../clusters/homelab/components/exclusive-batch/kustomization.yaml).
Their Pods cannot share a hostname with another participating batch job, even
across namespaces. This narrows scheduling to eligible nodes and can leave a
job pending during node loss or when all eligible nodes run exclusive work.
Check node eligibility and each CronJob's last successful run after scheduling
or node-maintenance changes; preserve the existing backup deadline and report
missed runs rather than weakening the placement guards. After reconciliation,
check eligible nodes and both rendered templates:

```sh
kubectl get nodes -l homelab.stuhlmuller.dev/batch-memory=6gi-plus -o wide
kubectl get cronjobs -n harbor harbor-postgres-backup harbor-scan-backfill -o yaml
```

After their next schedules, verify completed Jobs and Pod nodes:

```sh
kubectl get jobs,pods -n harbor -l homelab.stuhlmuller.dev/batch=exclusive -o wide
```

A pending or failed job needs investigation before the next run.

Before switching an existing installation, fence registry writers and drain
their jobs. Verify a fresh logical backup, stop the source writer cleanly,
and checksum the physical copy before publishing it to the destination claim.
Verify PostgreSQL identity, Harbor registry authentication and a cold image
pull after the switch. Keep the original claim until a fresh recovery backup
from the destination passes. If the new database has accepted writes, recover
those writes before restoring service on the old claim.

The staged [Harbor maintenance fence](../guides/harbor-image-mirroring.md#bootstrap-and-recovery)
keeps PostgreSQL running while it pauses Registry, Core, Jobservice, the database
exporter, both CronJobs and both PostSync hooks. The Harbor render check
verifies the fenced state. The regular Harbor Application uses its existing
Helm and Kustomize inputs until a maintenance revision selects the profile.

Use the [current Harbor recovery contract](../guides/storage-nfs.md#harbor-oci-registry)
for a coordinated restore. Fence pushes and garbage collection before selecting
a matching database dump and registry blob snapshot. Keep independent copies
outside QNAP and verify the matched state in isolation before accepting
recovery. Preserve the encryption key and separate signing material.

Harbor image signing adds the `harbor-image-signing` Kubernetes Secret to the
etcd recovery set. Its private key is absent from Harbor PostgreSQL dumps and
registry storage. Preserve a fresh encrypted off-node etcd backup after key
creation and restore that Secret before cert-manager can regenerate it. Keep
the public key independently for historical signature verification. See
[Harbor Private OCI Registry](../operations/harbor-oci.md) for the pending signing acceptance gates.

## Renovate cache

The [hourly Renovate Job](../../clusters/homelab/apps/renovate/cronjob.yaml)
uses the retained [renovate-cache-nfs41 claim](../../clusters/homelab/apps/renovate/nfs41-cache-pvc.yaml)
in `automation`. It mounts a separate directory on the QNAP `/homelab`
export with NFSv4.1. The runner uses UID 12021 without a root initializer.
The cache is rebuildable and contains private metadata. Restrict access
to the cache and its logs. Keep credentials outside the cache.

The CronJob forbids overlap and the writer takes an exclusive lock.
The `homelab.stuhlmuller.dev/renovate-capacity=verified` label limits
placement to qualified nodes. Only `acer` qualified in the December 20
check. Repeat the [portable cache procedure](../guides/renovate.md#portable-qnap-cache)
before admitting another node. Include cold and warm runs, cross-node
lock recovery, the full memory reservation and one incoming eviction.

Keep the older NFSv3 `renovate-cache` and local `renovate-cache-local`
claims for rollback. The latter binds to the static PV at
`/var/lib/renovate-cache` on `acer`. Suspend the schedule and drain
existing Jobs before restoring the previous claim, initializer and placement.
Check binding and permissions before resuming. A 20 GiB claim reserves
no capacity on either shared filesystem. Never run a capacity-fill drill
on the shared NAS export or Talos `EPHEMERAL`.

No verified QNAP `/homelab` capacity-restoration operation is declared. The
staged static PV and separate PVC target a dedicated 20 GiB QTS thick volume
exported as `/renovate-cache`; both remain outside active Kustomizations until
the authorized NAS setup and exact volume/export verification pass. An
isolated tmpfs `ENOSPC` drill can test failure visibility and later normal
PVC use, but cannot prove recovery from a full NAS export. T024/T042 and
writer cutover remain blocked on a declared capacity path and direct recovery
evidence. For corruption, suspend the CronJob, clear only cache contents with
a reviewed temporary GitOps Job, then let the next run rebuild them. See [the workload
runbook](../guides/renovate.md).
The [migration plan](../exec-plans/active/renovate-in-cluster.md#recorded-verification)
records the release canary proof, distinct scheduled local-cache runs, and
measured runtime and cleanup changes. Use the [operator runbook](../guides/renovate.md#cache-failure-and-recovery)
for recovery and interpreting new scheduled evidence.

## Staged independent application recovery (HOME-2)

[Application recovery](../guides/application-recovery.md) owns the source inventory,
proposed RPO/RTO, private secret dependencies, version-specific S3 publication,
paired capture contract, synthetic fixtures, and retention.
Media PostgreSQL continues to write logical dumps to QNAP. The shared S3
destination and manual publication commands support independent recovery.
Publication validates the application and hashes the prepared set before
contacting S3. It revalidates the set before each transfer and before writing
the completion marker. The marker references only versions retrieved and
verified by checksum.
The publisher preserves retained data. AFFiNE and Multica adapters require a
reviewed writer fence. See the
[retained archive procedure](../guides/application-recovery.md#retained-octelium-archives)
for authorized historical Octelium retrieval.
Operator-managed independent backups are unverified. Real-data drills require
HOME-3 containment and separate approval.
No operational RPO/RTO or application recovery is proven by synthetic tests.

## Uptime Kuma state

[Kuma storage](../../clusters/homelab/apps/uptime-kuma/local-storage.yaml)
declares retained `uptime-kuma-local`, a 5Gi local SQLite/config PVC on `acer`
at `/var/lib/uptime-kuma`. Recreate and a single reconciler preserve the writer
boundary; the hostPath capacity is not an enforced quota. NFS is only the
5Gi `uptime-kuma-backups` archive destination, never the live SQLite database.

[The backup implementation](../../clusters/homelab/apps/uptime-kuma/backup.py)
uses SQLite's online backup through a read-only source mount, integrity checks,
a bounded local scratch volume and atomic checksummed archive/manifest bundles.
It excludes mounted secrets and rejects unsafe paths/symlinks. The initial Job
waits for catalog coverage and nonempty history; the CronJob runs at 04:42
`America/Los_Angeles`, forbids overlap and retains 14 successful bundles. It
joins the shared exclusive-batch placement rule while retaining the `acer`
selector required by its local source PVC. The 04:42 start follows Renovate's
04:00 Pacific hourly run and its 40-minute hard deadline, with two minutes of
nominal separation; it also leaves 18 minutes before the next hourly run. A
controller outage or scheduling delay can still make a daily snapshot miss its
15-minute Job deadline or contend with a later run. The backup remains a
24-hour nominal RPO plus scheduling delay, not a guaranteed completion time.

Restore verification reads an unchanged archive into emptyDir and records
original identity/history evidence. Before native startup it transactionally
pauses clone monitors, disables notifications/defaults/maintenance and update/
tunnel startup, then independently verifies every postcondition. History hashes
stream in deterministic order. The dedicated restore identity has no API token,
production grants or production PVC. Native login and read-only identity/history
checks run on loopback with a restricted child environment; the created clone
is discarded afterward. Verify the restore endpoint has Cilium ingress and
egress enforcement before treating the clone as isolated.

[Kuma 2.5.11](https://github.com/louislam/uptime-kuma/blob/2.5.11/server/server.js#L1833-L1859)
loads heartbeat lists and statistics before acknowledging login. The shared
[Socket.IO client](https://socket.io/docs/v4/client-api/#socketemitwithackeventname-args)
allows 90 seconds for login and 15 seconds for other acknowledgements.
The restore client has 300 seconds for startup, login and all monitor reads
within the 900-second Job. A timeout fails verification. Compare the archive
digest and both counts privately against the backup receipt. Keep live SQLite
on its original worker during a cross-worker rehearsal.

### Cross-node Kuma restore

The completed bootstrap Job retains its original image. For a new rehearsal,
use the [restore template](../../clusters/homelab/apps/uptime-kuma/restore-verification-job.yaml)
as a disposable Pod on a different worker. Keep the restore service account,
disabled API token and bounded scratch volumes. Set the backup claim and
mount read-only. Never attach the live data claim. Copy the deployed
`app` image including its digest and `imagePullSecrets` from the Pod
template. The Docker Hub proxy requires `harbor-proxy-dockerhub-pull` on
a cold worker. Keep credentials out of the container environment.

For the disposable Pod, request `500m` CPU and set the CPU limit to `1`.
The original `50m` request and `500m` limit produced inconsistent results
on a busy worker. The verifier used about `890m` during a successful
rehearsal. Keep the client timeout and integrity checks unchanged.
The 300-second timeout covers the native client only. Allow time for
archive extraction, fencing and final database checks within the Pod
deadline. Treat any failed attempt as unverified until a fresh clone of
the same archive passes all checks.

Start the verifier container with a bounded sleep. Check the actual image
digest and ConfigMaps against the reviewed version. Require the Cilium
endpoint to enforce both directions with audit disabled and verify the
policy map grants no egress. Run the template's `backup.py verify` command
inside the container. Compare its private JSON result with the successful
backup Job's receipt for that archive. Require equal checksums, monitor
counts and heartbeat counts. Delete only the matching disposable Pod and
confirm the backup claim stays bound and the original writer stays ready.

On December 24 the 2.5.13 clone passed native login, monitor and history
checks on a different worker. Its receipt matched the scheduled QNAP
backup. The live database still had WAL and shared-memory files.
The [execution fence checks](../runbooks/feature-validation/uptime-kuma-validation.md)
and Cilium isolation remain separate requirements.
Recovery requires a reviewed writer-fenced operation with matching schema/image.
Local disk and NAS are separate failure domains, not HA or off-site recovery;
nominal RPO is 24 hours plus scheduling delay. Declared jobs and local proof do
not establish deployed backup success or a completed production restore drill.

## AdGuard state reconstruction

[AdGuard](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/adguard/README.md#isolated-recovery-verification)
keeps one Recreate writer on a retained 1Gi `nfs-default` work claim. The claim
stores filter cache. Git plus the protected SSM administrator credential own
settings; each startup reconstructs the writable configuration in memory and
replaces transient UI edits. A fresh empty-cache instance requires a successful
filter download. The isolated recovery helper tests replacement and fresh restore
in local scratch containers, recording source and credential versions privately.
It never mounts production claims. Preserve independent AWS/encrypted-state
recovery access; a retained PVC alone is not proof of recoverable credentials.
Live private routing and normal-client acceptance are separate checks.

Octelium storage retirement removes the namespace and its claims after the
native cluster shuts down. The existing Retain reclaim policy preserves
backing volumes, including the PostgreSQL backup claim's former volume.
Application retirement has no S3 backup-payload deletion step.

The [Octelium storage policy](https://github.com/Stuhlmuller/homelab/blob/830a6d7716d8e2bc0d48c44c028949ef52dcf649/clusters/homelab/apps/octelium-storage/networkpolicy.yaml)
limits PostgreSQL backup egress to CoreDNS and the PostgreSQL pod.
PostgreSQL and Redis serve inbound clients without initiating egress.

## Home Assistant state

[Home Assistant](../runbooks/home-assistant.md) uses a
retained local claim on `zimaboard-0` for configuration, credentials, and the
SQLite recorder. The documented backup and recovery path uses Home Assistant
archives downloaded and stored off the node.

## Immich

[Immich](../runbooks/immich.md) stores media on the retained
QNAP claim and keeps PostgreSQL on a separate retained local volume on `acer`.
The [retained QNAP claims](../../clusters/homelab/apps/immich/storage.yaml)
include the original NFSv3 rehearsal target and the unused NFSv4.1 writer
target. Before cutover, verify the actual guest-mapped permissions, restore a
verified dump with the deployed PostgreSQL and VectorChord versions, check
the media catalog, and fence the database writer. After the QNAP database
accepts writes, preserve them before rolling back.
[PostgreSQL NFSv4.1 qualification](../runbooks/immich.md#stage-and-qualify-the-nfsv41-postgresql-target).
Immich backups use [exclusive batch placement](cluster-topology.md#workload-scheduling)
on the three nodes with at least 6 GiB allocatable memory. The database
stays on its existing volume. Each backup Pod makes up to five authenticated
database checks before starting the dump. The job checks each dump for definitions and data entries for the
Immich user, asset, album and migration tables before publishing to QNAP.
An empty initialized library can pass. A failed archive check preserves earlier
backups. Recovery from database node loss requires a verified restore.
Recovery after NAS loss requires a separately stored database dump and matching
media copy. Valkey is ephemeral and interrupted queue work may need requeuing.
The retained 1 GiB `immich-valkey-data-nfs41` claim uses
`qnap-nfs41-retain`, but no Valkey Pod mounts it yet. Current Valkey remains
memory-only. Persistence and recovery must pass a separate reviewed cutover
before the claim becomes a runtime data path.

## Sure

[Sure](../runbooks/sure.md) pauses Rails and Sidekiq
during worker maintenance. Keep PostgreSQL, Redis and the nightly Job
running. Follow the linked resume checks before restoring web access.
Sure retains dedicated NFS claims
for PostgreSQL, Redis, uploads, and backups. Its [nightly backup](../../clusters/homelab/apps/sure/backup.yaml)
checks authenticated database readiness and validates both the schema
inventory and upload archive before publication. Verify the scheduled Job
separately from Argo health. Like Immich, Sure runs at 10:20 UTC and uses
[exclusive batch placement](cluster-topology.md#workload-scheduling)
on nodes with the `6gi-plus` label. Preserve the Rails
encryption key with the recovery material and copy backups off the NAS for NAS
failure recovery.

### Immich and Sure restore checks

After the scheduled Jobs finish, test one archive at a time in a tokenless
Pod with no network access. Mount only the backup read-only. For Immich
use the `postgres-dumps` subdirectory of the library claim. Use the deployed
PostgreSQL image and a fresh memory-backed directory sized for the expanded
database and WAL. Restrict PostgreSQL to a private Unix socket and preload
`vchord.so` for Immich. Keep production credentials and data mounts out.

Restore with `pg_restore --exit-on-error --no-owner --no-privileges`.
Run `pg_amcheck --install-missing --heapallindexed --parent-check` on the
scratch database and repeat after restart. Check migrations, expected
extensions and invalid indexes. Check Immich assets for missing owners and
empty paths. Extract Sure uploads beneath a private directory and compare
with `tar --compare`. A restrictive umask changed two modes in the first
trial. Preserve archived modes only inside the isolated directory.

Both December 21 10:20 UTC sets passed these checks in [#2467](https://github.com/Stuhlmuller/homelab/issues/2467).
Stop the scratch server and delete the Pod. Still verify media files,
database grants, application decryption and writer exclusion before cutover.

### n8n checkpoint image sources

The n8n Pod uses the automation GHCR and Docker Hub readers. PostgreSQL
and the read-only BusyBox checkpoint Job use the Docker Hub reader.
Check reader readiness before maintenance. Changes to the reader manifest
or checkpoint script require updating both trusted-source hash lists.

## Pocket ID

[Recovery procedure](../runbooks/pocket-id.md#backup-and-recovery).
Both database and archive claims use the same NAS. Retain the original SSM
encryption key independently and test an isolated restore before migration.
