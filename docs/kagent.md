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
precedence over the namespace-wide Istio allow for Kagent peers.

The [UI NetworkPolicy](../clusters/homelab/apps/kagent/network-policy.yaml)
declares Traefik ingress and controller egress over HBONE TCP 15008, kubelet
probes from `169.254.7.127/32` on TCP 8080, and CoreDNS egress on TCP and UDP
53. The current Flannel CNI does not enforce NetworkPolicy. Istio enforces the
UI's workload identity and port restrictions.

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

Before activation, review the capture and offsite-access path. The current
PostgreSQL allow/deny policies permit only the controller identity; a future
backup Job needs its own reviewed identity, file-backed credential projection
and matching scoped policies. Do not impersonate the controller or relax mTLS.
The backup adapter alone does not prove access to the Kagent S3 prefix.

For a final handoff, stop new UI, alert-adapter and PR-publisher requests, fence
controller/agent writes and keep PostgreSQL running while capturing. Deleting
that Pod first destroys its `emptyDir`. Verify checksums and retrieve the exact
published versions, then restore into isolated PostgreSQL 18 scratch with no
production Service, credentials, controller or resolver. Compare the complete
schema, migration versions, ownership and private record/relationship baselines.
Keep the source alive until this succeeds. A retained NFSv4.1 target, safe
single-writer startup, capacity, fencing, cutover and post-write rollback remain
separate protected work. No staged application is activated here.

## Automatic PR conflict repair

The `pr-conflict-resolver` agent uses the existing model configuration.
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
8080. The workload DENY rules take precedence over the namespace-wide ALLOW.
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
