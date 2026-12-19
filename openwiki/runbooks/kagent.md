---
type: reference
title: "kagent"
description: "Argo CD renders the pinned kagent CRD and runtime Helm charts into the"
tags: ['runbook', 'operations']
verified:
  - by: openwiki/0.7.0
    at: "2026-12-18T00:00:00.000Z"
---


# kagent

Argo CD renders the pinned kagent CRD and runtime Helm charts into the
`kagent` namespace. The controller watches that namespace. The
`homelab-assistant` uses Go ADK and LiteLLM's `openrouter/free` route. Bundled
agents, cluster tools, and MCP servers are disabled.

The controller prefers nodes labeled `homelab.stuhlmuller.dev/batch-memory=6gi-plus`
with a scheduling weight of 100. It can fall back to the smallest worker. Its
128 MiB request and 512 MiB limit stay unchanged. The controller pulls the
same digest through Harbor. The UI and generated agents retain their existing
image configuration.

After rollout, verify the controller is Ready on a larger node, PostgreSQL
kept the same Pod UID and restart count, and the UI can open a session.
If placement fails, stop the next move. Revert the controller affinity through
a protected PR and verify the reconciled deployment. For pull failures, verify
the digest and blobs in Harbor before retrying. Leave PostgreSQL running to
preserve its session history.

Connect to Tailscale and open [the kagent UI](https://kagent.stinkyboi.com).
The UI has no separate login. Tailnet members and tagged clients granted access
to the shared HTTPS ingress can administer agents and view sessions. Traefik
routes only to `kagent-ui:8080`. The UI proxies API requests to the controller
inside the namespace on TCP 8083. The UI requires ambient mTLS. Istio allows
only the Traefik service account on TCP 8080. Explicit deny rules take
precedence over other matching Istio allows.

The [UI NetworkPolicy](../clusters/homelab/apps/kagent/network-policy.yaml)
declares Traefik ingress and controller egress over HBONE TCP 15008, kubelet
probes from `169.254.7.127/32` on TCP 8080, and CoreDNS egress on TCP and UDP
53. Verify those Cilium verdicts and Istio's workload identity and port
restrictions when the UI resumes through review.

For local troubleshooting, run `kubectl -n kagent port-forward svc/kagent-ui 8080:8080`
and open `http://localhost:8080`.

External Secrets creates the dedicated inference key and PostgreSQL
credentials from generated SSM parameters. The database uses an
`emptyDir`. Session history is disposable and is lost when the database pod
is replaced. Agent and model definitions live in Git. PostgreSQL syncs
before the controller. After PostgreSQL pod replacement, increment the
controller’s database migration revision in Git so that the controller
initializes the new database on startup.
Reinitialization does not recover history. For preservation or durability work,
keep the current database Pod alive until its final capture is verified.

PostgreSQL requires ambient mTLS from the `kagent-controller` service account
on TCP 5432. The native NetworkPolicy declares controller-only ingress on
HBONE TCP 15008 and denies PostgreSQL-initiated egress when an enforcing CNI
manages the pod. The database probes run on loopback. Keep the database pod in
place during policy rollout because its session store is disposable.

After a policy sync, confirm the database pod UID and restart count are
unchanged. Start a new session in the UI to exercise the controller's database
path, and verify that a fresh TCP connection from a different ambient
workload identity in the same namespace cannot reach the database on 5432.

After Argo CD syncs, verify both ExternalSecrets and the controller, UI,
database, and generated agent deployments are Ready. After a UI policy change,
check that its pod UID and restart count are unchanged and that ztunnel
rejects a direct request to `kagent-ui:8080` from a different ambient workload
in the `kagent` namespace. Open the tailnet URL, select `homelab-assistant`,
and ask it to explain a Kubernetes readiness probe.
Confirm the reply and the corresponding LiteLLM generation attributed to
`kagent`. LiteLLM imports the dedicated caller key on gateway startup. The
LiteLLM app-identity rollout revision causes a fresh startup when that import
changes. Roll back the workload through a reviewed Git revert. Keep shared
CRDs until their custom resources have been removed through GitOps.

## Paused network policy staging

Keep the controller, UI, both generated agents, alert adapter and publisher
at zero replicas. Keep the prior PostgreSQL Deployment held and the optional
capture and QNAP writer out of the active base. The [registration](../IaC/homelab/us-west-2/apps/kagent/stack.hcl)
disables automatic sync, pruning, self-heal and retries. Verify that hold
before reconciling source or policy changes. If the comparison still
shows direct GHCR chart sources, reconcile the reviewed Harbor registrations
and verify both immutable versions and a successful render before any
workload sync. Chart-source repair and workload restart have separate gates.

The [native Cilium rules](../clusters/homelab/apps/kagent/cilium-network-policy.yaml)
allow the controller to reach the Kubernetes API on TCP 6443, CoreDNS, the
two generated agent endpoints and the original PostgreSQL peer over HBONE.
The generated assistant and resolver connect to the controller for session
state and to LiteLLM for inference. Each Agent selects its own pre-created
ServiceAccount with API token automount disabled. The distinct names keep the
pinned controller from creating or owning either account. The controller
still projects the short-lived `kagent`-audience token used for agent session
calls. Verify that the generated Pods have that projection and lack the
default Kubernetes API token volume before a reviewed restart.
The shared fallback account has no grants on these paths. Cilium and Istio
check each agent's identity at the controller and LiteLLM. The original
PostgreSQL Deployment uses its own non-automounting ServiceAccount. The UI
and alert routes keep their existing peer rules.

The publisher alone uses the GitHub API and Git HTTPS. Its Cilium rule
learns `api.github.com` and `github.com` through CoreDNS and opens TCP 443 to
those learned addresses. Its only application peer is the controller over
HBONE. Reconcile the old same-named policies with empty broad allow rules so
selective sync without pruning closes the old paths.

During a separately approved restart, confirm the selected database writer
and its policy before starting the controller. This policy covers the
original PostgreSQL identity. Qualify a switch to the QNAP writer with its
separate storage and policy handoff. Verify controller API and datastore
traffic, reciprocal agent session calls, LiteLLM, UI and alert paths. Confirm
the protected publisher can read its expected repository using its existing
identity before enabling any repair. Verify unrelated HTTPS, direct
controller TCP 8083, unrelated mesh identities and direct registry access
are denied. A verification failure keeps the affected workload paused.


## Offline backup and restore support

The shared [application backup tooling](application-recovery.md) accepts a
`kagent` recovery set containing exactly `globals.sql` and `kagent.dump`, with
`SHA256SUMS`, in a completed UTC-named directory. Use PostgreSQL 18 native
`pg_dump --format=custom` for the entire database and `pg_dumpall` with
`--globals-only --no-role-passwords` for roles/grants. The normal `prepare`,
`publish` and `retrieve` commands accept `--app kagent`; no producer, schedule,
credential projection, storage claim or policy grant is installed by this support.

Preserve every schema/table, including migration state, conversations/events,
sessions, tasks, sharing, push configuration and any checkpoint/memory state.
Do not infer emptiness from disabled agents. Dumps can contain confidential
messages and access tokens: keep captures, comparisons and restore logs private.
Restore the existing credential dependency separately; globals omit passwords.

The synthetic restore fixture uses only authored data and mocked S3. It checks
representative session/event/task relationships, checkpoint payloads, share-token
preservation, database ownership and migration state through the real publication
and retrieval path. It does not establish a production backup, compatibility with
the complete installed Kagent schema, application startup or a live restore.

### Inactive scheduled logical capture

The [backup component](../clusters/homelab/apps/kagent/backup/kustomization.yaml)
is outside the active Kagent Kustomization. The [database chart](../clusters/homelab/apps/kagent/database-chart/Chart.yaml)
omits the CronJob by default and renders it suspended when enabled. It creates no running backup, claim, credential or policy change
until a later reviewed GitOps activation. Keep the existing database Pod intact.

The [native producer](../clusters/homelab/apps/kagent/backup/README.md) stages a
03:15 America/Los_Angeles daily capture with `concurrencyPolicy: Forbid`, a
15-minute deadline, no retry and the same required host anti-affinity as other
exclusive batch Jobs. The chart accepts one runtime `image.ref` for PostgreSQL.
Supply a Harbor reference matching the verified writer image when enabling
`backup.enabled`. Require a digest and client/server major compatibility.
Keep the reference in Argo CD. Never put the resolved value in Git or Terraform.
The separate component generates a stable ConfigMap name for the chart.
The tokenless `kagent-postgres-backup` identity uses the existing password file contract.
Projection mode 0440 is group-readable through fsGroup 65534. The private
passfile stays in bounded memory-backed scratch; service links are disabled.
No AWS identity, credential, environment configuration or workflow is added.
The inactive policy patches add only that identity to both database Istio
ALLOW and DENY exemptions on TCP 5432, with corresponding HBONE transport
rules. STRICT mTLS remains required. Backup ingress is denied; its only
declared Pod egress is database HBONE and CoreDNS. The default Flannel CNI does
not enforce NetworkPolicy; verify the complete policy boundary under Cilium.

The separate retained `kagent/kagent-postgres-backup-nfs41` claim requests 5Gi
from `qnap-nfs41-retain`. It is neither writer PGDATA nor recovery scratch.
QNAP all-squash uses UID/GID 65534. The producer fails on an unsafe effective
NFS mount, captures full globals/database, validates the archive TOC and
checksums, then publishes a private completed UTC directory. It preserves
partial and completed sets and never prunes: automatic capture cannot know
which set has an independent retained offsite copy. The provisioner does not
enforce physical capacity; monitor NAS space and review retention separately.

Before activation, qualify the fresh backup volume identity, actual capacity,
owner/permissions, effective NFSv4.1 hard mount and remote locking. Render the
current app with the component and the separate chart with a synthetic digest.
Check for only the intended policy additions
and an unchanged production database Pod template. Run both checks.

```sh
nix develop --command python3 -I scripts/ci/kagent-postgres-backup-test.py
nix develop --command bash scripts/ci/conftest-policies.sh
```

A later protected activation must first install the component **still
suspended**, verify its storage and mTLS controls, and test the exact CronJob
Pod template with a bounded operator-created Job. Require full capture,
checksum verification, existing S3 exact-version retrieval and isolated
PostgreSQL 18 restore before separately enabling its schedule. Confirm ordinary
controller database access still works and an unrelated identity remains denied.
The pre-cutover writer fence and final capture remain separate.

Offsite publication remains the approved operator SSO-only procedure below.
There is no reviewed in-cluster role for `applications/kagent/*`; this profile
must not reuse an unrelated workload identity or introduce static AWS keys.
A capture on QNAP shares the target's failure domain. Before production cutover,
establish the required offsite publication cadence, stale/missing-capture and
restore-verification alerts, independent recovery and post-write rollback.
Existing Job-failure alerts cover failed Jobs, not a missing schedule or stale
S3 recovery point. `application-backup.py check --metrics` needs an actual scrape
path; nodeExporter is disabled, so a textfile alone is not monitoring.

Rollback before activation needs only removal of the unused component. After
activation, suspend the CronJob through GitOps; preserve the database Pod,
backup claim/PV, completed captures and S3 versions. Revert only the dedicated
backup policy additions after its Pods are stopped. Do not remove the namespace
or weaken the existing controller identity restrictions.

### Operator capture and exact-version retrieval

For an authorized maintenance task, capture through `kubectl exec` into the
**existing** PostgreSQL container over its local Unix socket. This uses operator
RBAC without adding a backup Job, projecting credentials or changing Istio
policy. A future scheduled backup still needs its own reviewed identity,
file-backed credentials and matching scoped policies. Never impersonate the
controller or weaken mTLS for a remote backup client.

Verify the target Pod UID, node, image digest, readiness and restart count first.
Keep that Pod running. Use PostgreSQL 18 tools from its container; an older
operator-host client is unsuitable. Confirm the existing operator SSO profile
is authorized for `applications/kagent/*` in the committed application-backup
bucket and its KMS key. The reserved OpenClaw publisher grant does not grant
this access. Keep AWS credentials outside the Pod and repository.

Run these commands in a private operator shell with fail-on-error enabled.
Replace the scratch path, Pod name, absolute AWS CLI path and approved profile
names. Use an existing private mode-0700 directory outside Git, resolve its
physical path first (including macOS `/tmp` aliases), and reject symlinked
sources. Do not print captures or private command errors to shared logs.

```sh
set -eu
umask 077
private_root="$(cd /absolute/private/kagent-recovery && pwd -P)"
pod=EXISTING-VERIFIED-POSTGRES-POD
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
pending="$private_root/.partial-$stamp"
source="$private_root/$stamp"
test ! -e "$source"
mkdir "$pending"
kubectl -n kagent exec "$pod" -c postgres -- \
  pg_dumpall -h /var/run/postgresql -U kagent -w \
  --no-role-passwords --globals-only \
  >"$pending/globals.sql" 2>"$private_root/globals-$stamp.log"
kubectl -n kagent exec "$pod" -c postgres -- \
  pg_dump -h /var/run/postgresql -U kagent -w --format=custom \
  --lock-wait-timeout=5s --dbname=kagent \
  >"$pending/kagent.dump" 2>"$private_root/dump-$stamp.log"
test ! -s "$private_root/globals-$stamp.log"
test ! -s "$private_root/dump-$stamp.log"
test -s "$pending/globals.sql"
test -s "$pending/kagent.dump"
(cd "$pending" && shasum -a 256 globals.sql kagent.dump >SHA256SUMS)
mv "$pending" "$source"
mkdir -m 0700 "$private_root/publication-$stamp" "$private_root/retrieval-$stamp"
python3 -I scripts/application-backup.py prepare --app kagent \
  --source "$source" --workspace "$private_root/publication-$stamp"
```

Stop on any capture error; retain the partial directory privately. Do not use
`-t` or `-it`, which can corrupt a binary dump. The online `pg_dump` is a
transaction-consistent database snapshot, but subsequent production writes
are outside that recovery point. Do not treat it as the final fenced handoff.
Use the content ID returned by `prepare` for both commands below:

```sh
python3 -I scripts/application-backup.py publish --app kagent --create-only \
  --workspace "$private_root/publication-$stamp" --id CAPTURE-CONTENT-ID \
  --aws-cli /absolute/path/aws --profile APPROVED-PUBLISHER-PROFILE
python3 -I scripts/application-backup.py retrieve --app kagent \
  --workspace "$private_root/retrieval-$stamp" --id CAPTURE-CONTENT-ID \
  --aws-cli /absolute/path/aws --profile APPROVED-READER-PROFILE
```

`--create-only` uses conditional creation for payloads and the completion marker.
After a lost response, retry the same prepared ID and private workspace. A
confirmed existing-key conflict is accepted only after exact metadata/version
checks and a full download/hash match. Other errors stop the attempt; never
switch to an unconditional write or change the capture time. See the
[shared publication contract](application-recovery.md#publication-and-retention-design).
This installs no in-cluster AWS identity or automatic offsite schedule.

Verify `publication.json`, `complete.json` and `retrieval.json` in private
scratch: exact completion-marker/member versions, byte counts, SHA-256 hashes
and retrieved bytes must agree. Retain source, publication and retrieved sets.
Globals omit role password hashes; preserve the existing ExternalSecret/SSM
credential dependency separately without exposing its value.

### Contained PostgreSQL 18 restore

Use the real-archive containment requirements in
[application recovery](application-recovery.md#isolated-restore-and-acceptance-record).
Run the restore manually. Before transferring data, prepare a unique temporary
namespace with
its own ResourceQuota, default-deny policy and one short-lived Pod. Give it
explicit CPU, memory, ephemeral-storage and deadline limits sized for the set;
use only bounded `emptyDir` scratch. No production PVCs, Secret mounts, AWS or
Kubernetes credentials, host mounts, shared/host PID namespaces or production
Service are permitted. Disable service-account token automount and restart
(`restartPolicy: Never`).

Run as UID/GID 65534, non-root, with all capabilities dropped,
`allowPrivilegeEscalation: false` and a read-only root filesystem. Suppress
container stdout/stderr through `/dev/null` before handling data; keep detailed
restore output only in private scratch. Set `terminationMessagePolicy: File`
and `terminationMessagePath: /root/restore-termination-log`, inaccessible to the
non-root process. Check the rendered and running Pod, including its UID,
security context, volumes, imageID and limits. Tie every transfer and exec to
that verified Pod; stop if it is replaced.

Use the approved PostgreSQL 18 Harbor mirror digest matching the source
image, and the existing
[Unix-only Talos seccomp profile](storage-nfs.md#media-postgresql-restore-isolation)
`profiles/media-postgres-unix-only.json` on `zimaboard-1`. Verify its materialized
content and prove **in the restore container**, before transferring the archive,
that AF_INET and AF_INET6 socket creation fail and AF_UNIX works. Default-deny
NetworkPolicy alone is insufficient under Flannel. Do not install or alter the
profile implicitly; stop if the existing containment cannot be verified.

Transfer only the exact retrieved, checksum-verified recovery set into scratch.
With a private scratch/socket directory and no TCP listener, initialize and
start PostgreSQL using an unrelated bootstrap role. These example commands run
inside the already verified container with output kept private:

```sh
mkdir -m 0700 /scratch/socket
initdb -D /scratch/pgdata -U recovery_owner --locale=en_US.utf8 \
  --encoding=UTF8 --auth-local=trust --auth-host=reject
pg_ctl -D /scratch/pgdata -l /scratch/postgres.log \
  -o "-k /scratch/socket -c listen_addresses=''" -w start
psql -X -h /scratch/socket -U recovery_owner -d postgres \
  -v ON_ERROR_STOP=1 -f /scratch/retrieved/globals.sql
pg_restore -h /scratch/socket -U recovery_owner -d postgres \
  --create --exit-on-error /scratch/retrieved/kagent.dump
```

Do not use `--no-owner`. Compare database ownership, complete schema fingerprint
and every table/sequence with private source/dump baselines. Compare complete
COPY records as sorted multisets, preserving duplicate counts; physical row
order is not an invariant. Compare sequence `setval` statements as well. For an
online capture, use the dump's snapshot baseline when later source writes make
a current-source comparison inappropriate. Keep record contents, tokens and
fingerprint inputs private.

Exercise crash recovery **only in scratch**, then repeat the fingerprint checks
and check the restored heaps/indexes. Keep all output private:

```sh
pg_ctl -D /scratch/pgdata -m immediate -w stop
pg_ctl -D /scratch/pgdata -l /scratch/postgres.log \
  -o "-k /scratch/socket -c listen_addresses=''" -w start
# Repeat complete schema, table, sequence and owner comparisons here.
pg_amcheck -h /scratch/socket -U recovery_owner -d kagent \
  --install-missing --heapallindexed
pg_ctl -D /scratch/pgdata -m fast -w stop
```

Record only sanitized pass/fail and timing publicly. Remove the exact temporary
namespace after confirming the private receipt is retained. Preserve original
production data and all completed S3 versions.

The #2467 operator rehearsal retrieved the exact published bytes and restored
PostgreSQL 18.6 in this isolated boundary. All 15 tables, two sequences, schema
fingerprint and database owner matched; sorting complete COPY records accounted
for eight records whose output order differed. Scratch crash recovery preserved
the fingerprints and `pg_amcheck` passed. PostgreSQL stopped cleanly and the
temporary namespace was removed. Opening or running restored Kagent software
was not tested.

The [QNAP rehearsal](https://github.com/Stuhlmuller/homelab/issues/2467#issuecomment-7725167963)
used the [dedicated recovery namespace and retained scratch claim](../openwiki/runbooks/kagent-postgres-storage.md).
Keep this namespace and both retained claims. Remove only the exact temporary
Pods after checking their identities, database shutdown and writer lock release.
Keep archives, sockets and private comparison files in bounded Pod scratch.
Use a fresh private directory on the recovery claim for each restored data directory.

The two-worker synthetic test verified remote locks in both directions, WAL
recovery after an immediate stop and rollback of an interrupted transaction.
The subsequent single-worker restore matched the real recovery point before
and after an immediate restart and passed `pg_amcheck`. This covers process
failure. A lost host still needs independent fencing before writer recovery.
Application startup and the final fenced handoff remain open.

### Offline source handoff

After the preliminary backup and isolated restore succeed, stop new UI,
alert-adapter and PR-publisher requests, fence controller/agent writes through
reviewed GitOps, and keep PostgreSQL running while capturing a **new final set**.
Deleting its Pod first destroys its `emptyDir`. Repeat publication, exact-version
retrieval and isolated restore while writers stay fenced. Keep the source alive
until this succeeds. Compare full contents, including ownership and sequence
state, before and after a crash in isolated scratch. Repeat the client and
session checks immediately before the source hold.

The source hold changes just the original PostgreSQL Deployment to zero.
Its Pod owns an `emptyDir`, so termination removes its working directory.
Merge only after verifying the fenced recovery point. Observe clean shutdown,
no surviving database process or Pod, no Service endpoint and release of the
old network lease. Preserve the final capture, offsite versions, retrieved
copy and both retained NAS claims. Keep all clients and the controller stopped.

To recover after termination, restore the verified final version into an
isolated target with the [writer safeguards](../openwiki/runbooks/kagent-qnap-writer.md).
Verify data and credentials before connecting the controller. Simply
reverting the replica count would initialize an empty database. Restore
clients individually after controller and database checks pass.

A retained NFSv4.1 target, storage locking/recovery and
capacity checks, safe single-writer startup, cutover, application acceptance and
post-write rollback remain separate protected work. No staged application is
activated by this backup or drill.

## Automatic PR conflict repair

The `pr-conflict-resolver` agent uses the existing model configuration.
Its Deployment inherits the runtime version from the chart and selects the
same Harbor mirror as the homelab assistant. Confirm the Agent is Accepted
and Ready and compare the generated runtime image with the assistant.
Check the next scheduled publisher run without submitting a repair.
Its Go runtime includes a built-in question tool. The publisher requests an
unattended answer and defers the repair if the agent asks for human input.
Only the publisher holds GitHub credentials. It runs in `automation`, polls GitHub every
15 minutes and sends individual public conflict hunks to the agent. The shared
UI can query the agent. Publication is initiated by the publisher's own scan
of open homelab PRs. See the [resolver contract and supported
conflicts](../projects/kagent-pr-resolver/README.md).

Before enabling the publisher, apply the reviewed shared SSM parameters using
the [private saved-plan procedure](ci-cd.md). From a clean checkout at the
reviewed `main` revision, run the operator helper with an existing SSO profile:

```sh
revision="$(git rev-parse HEAD)"
python3 -I scripts/github-app-bootstrap.py --app kagent-pr-resolver \
  --profile default --expected-sha "$revision" create
```

Open the loopback registration page. Install the private App on **only
Stuhlmuller/homelab**. It needs Contents write and Pull requests read.
Repeat the command with `verify` in place of `create`. The helper writes
the private key directly to SSM. External Secrets mounts it only in the
publisher. A partial first transfer can use `resume --app-id <public-id>`.

The publisher becomes ready after it authenticates and lists open PRs.
Individual repairs can continue after the Kubernetes rollout is healthy.

Check `kubectl -n kagent get agent pr-conflict-resolver` and
`kubectl -n automation logs deploy/kagent-pr-publisher`. A successful
repair logs the PR number and verified commit when Git accepts the push.
GitHub can take a few seconds to show the new head on the PR. Check the PR head,
its signature, mergeability and the checks on that head. Use `delivery/hold`
to pause an individual PR. Set publisher replicas to zero through GitOps to
pause all publication. Revoke the App installation to withdraw write access.

## Argo CD health alert triage

The private alert adapter requires strict ambient mTLS and accepts only the
`monitoring/prometheus-kube-prometheus-alertmanager` ServiceAccount on TCP
8080. The workload DENY rules take precedence over other matching allows.
Its NetworkPolicy allows Alertmanager HBONE ingress on TCP 15008 and ambient
kubelet probes on TCP 8080. Egress permits HBONE to the Kagent controller and
TCP/UDP 53 to CoreDNS. NetworkPolicy enforcement requires a supporting CNI.
See [Istio's ambient NetworkPolicy guidance](https://istio.io/latest/docs/ambient/usage/networkpolicy/).

The adapter has no Kubernetes API credentials or tools. It calls `message/send` on
`/api/a2a/kagent/homelab-assistant` through the pinned controller.
Only fixed health and lifecycle enums and a synthetic marker reach the
inference route. The adapter drops alert names and other labels from the
model input, along with annotations, URLs, timestamps, and any supplied logs.
Its delivery logs contain the lifecycle state and synthetic marker only.

Successful deliveries suppress repeat notifications for the same incident and
state for 24 hours within one adapter process. A restart clears that memory.
A downstream failure returns a retryable HTTP status to Alertmanager.
Kagent stores results under the `argocd-health-triage` session identity. Kagent cannot triage its own outage
while it is unavailable. Roll back the staged adapter and synthetic route
through a reviewed Git revert.

Verify the Kagent release with `scripts/verify-gitops.py`, supplying
`--oci-digest OCI_URL=SHA256` for each pinned Kagent chart. Resolve and
check the OCI manifest digest independently for both chart references.
The verifier checks the comparison and successful sync operation against
the expected digests.

The first stage enables only `KagentArgoCDHealthSynthetic`. After Argo CD
reports the Kagent and Prometheus applications healthy and synced to the
staging revision, use the existing Kubernetes RBAC path to port-forward the
Alertmanager Service to loopback. Submit a synthetic alert to
`/api/v2/alerts` with labels `alertname=KagentArgoCDHealthSynthetic`,
`name=synthetic-app`, `health_status=Degraded`, and an explicit start time.
Use an end time about two minutes in the future. Confirm the adapter logs successful synthetic
firing and resolved deliveries and the synthetic inference shows only
sanitized fields. Confirm the adapter remains Ready with both health probes
passing. Check that a different ambient identity in the `kagent` namespace
and a plaintext caller outside the mesh both fail to reach TCP 8080. Verify
the loaded ztunnel DENY policy also rejects other destination ports.

Production routing requires a follow-up after that proof. Route
`ArgoCDApplicationUnhealthy` and `ArgoCDApplicationProgressingStuck` solely
to this receiver and retire their two provisioned Grafana duplicates. Leave
the metrics-missing and out-of-sync alerts on their current routes.
