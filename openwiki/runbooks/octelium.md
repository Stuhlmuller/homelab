---
type: runbook
title: "Octelium"
description: "Octelium access ownership, browser gRPC-Web versus native TLS transport, macOS API carrier, and reconnect failure evidence."
tags: ["runbook", "octelium", "access"]
sources:
  - id: openwiki-source-1ab63006818d653aed251f6d
    resource: repo://clusters/homelab/apps/traefik/authorizationpolicy.yaml
  - id: openwiki-source-8f628fd33437cf63e7f9b8c2
    resource: repo://clusters/homelab/apps/traefik/CUTOVER.md
  - id: openwiki-source-ac4e5166b14da067a9c57d03
    resource: repo://clusters/homelab/apps/traefik/networkpolicy.yaml
  - id: openwiki-source-e26a7307e86732ce7e6a34b6
    resource: repo://clusters/homelab/apps/traefik/route-config/routes.yaml
  - id: openwiki-source-b3b14c71f8a81de8a3b71c02
    resource: repo://docs/examples/octelium/homelab-services.yaml
  - id: openwiki-source-785c903805cb6f5a9ea9ae91
    resource: repo://docs/octelium.md
  - id: openwiki-source-8f8dab72ff0b7636d31aef4b
    resource: repo://docs/openclaw-enterprise-rollout.md
  - id: openwiki-source-94b1fdad9ed1c1d7d6286c4a
    resource: repo://scripts/ci/octelium-plan-policy-test.py
  - id: openwiki-source-e293d5daa2ad090397b8923e
    resource: repo://scripts/openclaw-enterprise-access.py
  - id: openwiki-source-111e7fc5206f50a28e4daf9c
    resource: repo://specs/005-retire-public-app-dns/contracts/cutover.md
generated: { by: "codex", at: "2026-10-20T04:22:56.208Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-10-29T05:33:11.026Z
---

# Octelium

Canonical runbook: [`docs/octelium.md`](../../docs/octelium.md)

Octelium application, callback, and CI routes remain during staged Traefik
cutover; its retained role includes Cordium control endpoints and the staged
OpenClaw Enterprise console and authenticated legacy redirect. Preserve
existing operator sessions and `kubernetes-api.homelab` access until replacement
acceptance. Cordium retains its restricted native Kubernetes Service. Cluster
bootstrap, Enterprise adoption, and Entra OIDC stay on their repository-owned
scripts and manifests. The catalog
also owns the core human session ceiling; apply its `ClusterConfig` include
separately before the normal catalog apply.

The catalog stages `homelab-ci-plan`, a separate workload User with a Policy
allowing Kubernetes reads and dry-run writes while denying subresources and
live writes. The policy is attached to `kubernetes-api-ci` in source only;
merging this change does not apply the catalog or issue a plan token. Offline
fixtures check the declared rules, not live enforcement.

Bootstrap and upgrade require the dataplane label on all three ZimaBoards,
the control-plane label on `zimaboard-1`, and no dataplane label on `acer`.
The protected node-label apply checks allocatable requests and live memory
before adding a gateway agent to a worker. For a fresh bootstrap, the check
uses the memory budget from pinned Octelium v0.35.0 Genesis. Once the gateway
exists, it checks the live DaemonSet template. The worker's LAN IPv4 annotation
keeps its gateway on the existing tailnet route. Existing proxies keep their
placements until a subsequent scheduling event.

The first expansion of the existing cluster adds `zimaboard-1`. Its
node-label apply must still pass the gateway memory check. Verify the
DaemonSet has a ready gateway on both labeled nodes and check where the
generated service pods actually run. The third worker remains outside the
dataplane until it can pass the same memory check. The Descheduler Application
keeps its CronJob suspended during this stage. A later activation still
requires all three worker labels and live capacity evidence.

The retained Cloudflare Tunnel provides old browser and native carrier routes
until mesh acceptance. Its DNS-restoration workflow and old DNS writer are
removed in phase 2a. Follow the
[staged cutover](../../clusters/homelab/apps/traefik/CUTOVER.md) for guarded
tailnet resolver handoff, later public-record retirement, Mac migration,
callback delivery, and later CI transport.
The resolver approves 29 current names; the later public retirement selects
only the 26 non-apex names from the fixed original migration set.
Require canonical TLS, native gRPC/gRPC-Web, authenticated console access, and
actual Cordium execution/reconnection before removing the old tunnel or catalog.
The legacy `octelium-tunnel-check.py` is not a mesh acceptance gate.

During the CoreDNS rewrite, Traefik's private listener explicitly admits the
retained `cluster.local/ns/octelium-client/sa/octelium-client` principal only on
8443. Confirm its authenticated API requests after reconciliation. The allowance
and matching intended NetworkPolicy selector retire with the connector, not
before it. New application routes belong in Traefik; the retained Octelium
catalog is not a recipe to restore public app DNS or delete Cordium resources.

## Application retirement

Terragrunt declares foreground cascading deletion for the five Octelium
Applications and the Cordium parent. The protected `retire_argocd_app` dispatch
checks that the live Application has this finalizer before deleting its
registration. Argo CD then deletes its tracked resources. The Octelium runtime
namespace and five cluster-role and binding pairs are tracked by the front-door
Application for retirement. Genesis retains ownership of the live RBAC rules
and binding subjects until teardown.
The Cordium parent removes the bootstrap child first. Its existing finalizer
cascades the child's tracked resources.
Terragrunt no longer registers the Cordium parent. The named retirement
dispatch removes its live registration.
The Cordium workspace namespace is retained during parent retirement so its
existing claims remain bound, including local volumes with Delete reclaim
policy. The parent also tracks the generated workspace ConfigMap without
claiming its data. Its Deployment and Service reference that ConfigMap as
their owner. Before deleting the Application, Terragrunt checks that the
namespace is retained and its claims have no owner references or Cordium
tracking. Enterprise, front-door, and storage deletion checks that the
affected claim volumes have the `Retain` reclaim policy. Verify the namespace
and claims after retirement.

Full apply stops before writing while a retired Cordium or Octelium
registration has an outstanding destroy plan or live Application. Run
`retire_argocd_app` for each unit. A full apply can advance its deployment
baseline once those units have no changes and no live Application. The named
Cordium retirement waits for its bootstrap child. Enterprise retirement waits
for Cordium. Native Octelium retirement waits for Cordium, the client bridge,
and Enterprise. Storage retirement waits for the native and Enterprise
Applications and the Octelium namespace.

Mastodon retains its dependency on the legacy `octelium-public` connector.
The connector remains registered and continues serving shared public origins.
Keep the workload monitors active through foreground deletion.
See the [Terragrunt Apply workflow](../../.github/workflows/terragrunt-apply.yml).

### Default-namespace Genesis cleanup

The Octelium bootstrap left a completed Job and ServiceAccount in
`default`, outside the native Argo CD Application. After foreground
retirement, confirm the native namespace and similarly named cluster grants
are absent. This command should print no names.

```sh
kubectl get namespace/octelium clusterrole/octelium-genesis \
  clusterrolebinding/octelium-genesis --ignore-not-found -o name
```

In the homelab context, record the cluster UID and the two object UIDs while
the objects still exist. Keep the values with the teardown evidence for
retries after partial completion.

```sh
cluster_uid=$(kubectl get namespace kube-system -o jsonpath='{.metadata.uid}')
job_uid=$(kubectl -n default get job octelium-genesis -o jsonpath='{.metadata.uid}')
account_uid=$(kubectl -n default get serviceaccount octelium-genesis -o jsonpath='{.metadata.uid}')
```

From clean, reviewed current `main`, run a dry run with those identities.
The helper reports the number of matched artifacts and checks that the Job
has completed, that no other Jobs or Pods use the ServiceAccount, and that
the ServiceAccount lists no Secrets. [Genesis recovery helper](../../scripts/cordium-genesis-recovery.py)

```sh
revision=$(git rev-parse HEAD)
python3 -I scripts/cordium-genesis-recovery.py retire-octelium-default \
  "$revision" "$cluster_uid" "$job_uid" "$account_uid"
```

Expect two matches on the first pass. After confirming the identities and
the native teardown, add `--execute`. The helper deletes the Job and its
owned Pods in foreground before deleting the ServiceAccount.

```sh
python3 -I scripts/cordium-genesis-recovery.py retire-octelium-default \
  "$revision" "$cluster_uid" "$job_uid" "$account_uid" --execute
kubectl -n default get job/octelium-genesis serviceaccount/octelium-genesis \
  --ignore-not-found -o name
kubectl -n default get pods -o json | \
  jq -e 'all(.items[]; .spec.serviceAccountName != "octelium-genesis")'
```

Expect no Job or ServiceAccount names and `true` from the Pod check.

### Released Octelium NFS volume records

Before retiring Octelium storage, save a private recovery receipt for the six
NFS volumes. Capture their Kubernetes volume and claim UIDs, NFS server and
path, StorageClass, and reclaim policy. Keep this file outside the checkout and
retain it after the Kubernetes records are gone.

```sh
umask 077
receipt=$(mktemp "${TMPDIR:-/tmp}/octelium-volumes.XXXXXX")
kubectl get pv -o json | jq -e '
  [.items[] | select(.spec.claimRef.namespace == "octelium" or
    .spec.claimRef.namespace == "octelium-storage") |
   {pv: .metadata.name, pv_uid: .metadata.uid, claim: .spec.claimRef,
    nfs: .spec.nfs, storage_class: .spec.storageClassName,
    reclaim: .spec.persistentVolumeReclaimPolicy}]
  | if length == 6 then . else error("Expected six Octelium volumes") end
' >"$receipt"
```

After the native and storage Applications and namespaces are absent, run
the existing recovery helper from clean, reviewed current `main`. The dry run
accepts only the six reviewed Retain volumes in the Released phase and checks
for other claims or PV records referencing them.

```sh
revision=$(git rev-parse HEAD)
cluster_uid=$(kubectl get namespace kube-system -o jsonpath='{.metadata.uid}')
python3 -I scripts/cordium-genesis-recovery.py retire-octelium-pvs \
  "$revision" "$cluster_uid" "$receipt"
```

Expect six matches on the first pass. With the same receipt, add `--execute`
to remove just the PV records. The helper rechecks each object and submits its
UID and resource version as delete preconditions. Repeat the dry run and
expect zero matches. Use the receipt to reconstruct PVs if recovery is needed.
The NFS payloads stay on the export, and the Cordium storage is outside this
cleanup scope. [Kubernetes Retain reclaim policy](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#retain)

## OpenClaw Enterprise access staging

The [reviewed catalog](../../docs/examples/octelium/homelab-services.yaml)
adds Namespace `oce`, authenticated Service `console.oce`, and a
post-authentication 303 redirect in `openclaw.default`. The console proxies to
the Enterprise API after Octelium human authorization; the old Traefik
`openclaw.stinkyboi.com` route still points at the suspended legacy Service
until final cutover. The scoped
[`openclaw-enterprise-access.py`](../../scripts/openclaw-enterprise-access.py)
reconciler checks clean exact current `main`, applies only those three catalog
objects, verifies a no-change second apply, and reads back authorization and
redirect state. This is staged source, not a live reconciliation receipt.

OCE creates opaque per-Agent hosts that fixed Octelium Service names cannot
represent. Only `agent-<32 hex>.agents.oce.stinkyboi.com` goes from the
Tailscale-only Traefik listener directly to the OCE API. OCE enforces the
authenticated session and exact Agent permission before reaching private
Envoy. See [private ingress](tailnet-ingress.md) and the
[Enterprise rollout](../../docs/openclaw-enterprise-rollout.md).

The temporary August 2026 recovery manifest runs the control paths, CI API,
and 18 public WEB Service fallbacks on `acer` without Multus. Its generated Service UIDs must be
refreshed after any Service recreation. Keep it until the native fleet passes
the capacity, 24-hour stability, direct Pod, and public end-to-end removal
gates in [Cluster Topology](../architecture/cluster-topology.md).

See [Secrets And Identity](../architecture/secrets-and-identity.md), [Tailnet And App Ingress](tailnet-ingress.md), and
[Workload Inventory](../workloads/inventory.md).

## macOS API carrier

Before the retained ingress preflight, `multica-desktop-connect.py --resume-only` reconnects the
verified saved Tailscale profile without changing Desktop or its carrier. After
the owner tailnet DNS setting passes normal client checks, the full migration preserves Desktop credentials and
removes only owned transports after authenticated canonical API checks.

The retained `scripts/octelium-macos-api-carrier.py install` supports reviewed
rollback to the loopback API carrier. macOS requires administrator permission for
its port 443 listener. The installer checks TLS, native gRPC, and browser
gRPC-Web before adding one marked canonical API hostname entry to `/etc/hosts`;
public DNS remains unchanged. It rejects conflicting local hostname entries or
listeners, preserves unrelated hosts entries, and provides an uninstall path.
The macOS curl status-line trailing-space regression is covered by the offline
check in `scripts/ci/octelium-macos-api-carrier-test.py`.

On 2026-10-01 both protocol probes, privileged installation, authenticated
native status, private Multica HTTP 200, and desktop runtime refresh passed on
the home LAN. `scripts/multica-desktop-connect.py` owns the user LaunchAgent and
backed-up desktop HTTP/WebSocket endpoint configuration. At that time it installed
login startup and client restart behavior; the current helper migrates that owned
state. Off-LAN and new chat-send acceptance remain separate
checks. This carrier grants no Octelium permissions and does not
bypass session expiry. See [the macOS setup procedure](../../docs/octelium.md).


### Gateway retirement finding

The 2026-10-01 authenticated Gateway inventory still included `zimaboard-2`
after its dataplane label was removed; only `zimaboard-0` ran a gateway agent.
Upstream v0.35.0 nocturne removes a Gateway when its Node disappears, but label
removal does not trigger that cleanup. The home-LAN connection succeeded with
this inventory; its effect on reconnect latency is unproven. Add a validated,
repository-owned retirement path before removing the stale Gateway; do not
delete the Kubernetes Node merely to force cleanup.


The follow-up failure on 2026-10-01 was a running native client with no local
listener, while the API carrier and authenticated session remained healthy.
Restarting that client restored HTTP 200. Process-only `KeepAlive` cannot catch
this state. The installed supervisor checks HTTP every five seconds, allows 90
seconds for startup and 30 seconds of sustained failure after readiness, then
reaps the client so launchd can restart it. Session expiration still requires
login; the original client hang trigger remains unknown. The supervisor is
copied into `~/.multica/octelium-client.py`, independent of worktree lifetime.

A live acceptance test froze only the managed client with SIGSTOP. The
supervisor reaped it, launchd restarted the connection, HTTP returned 200, and
the same desktop Autopilot page recovered to show 13 entries without an app
restart. The offline regression exercises a running but unresponsive child.

## Generated proxy alerts

Prometheus monitors the generated `svc-*` and `upstream-svc-*` resources
in the `octelium` namespace. Argo reports on resources in its application
tree, which omits these controller-generated Deployments.

- `OcteliumGeneratedProxyUnavailable` fires after five minutes when a
  generated Service exists and its same-name Deployment has no available
  replica. Inspect the Service, Deployment, and related Pod scheduling
  events in the authenticated operator context. The check matches the native
  Deployment name. Emergency fallback Deployments use separate names.
- `OcteliumGeneratedProxyStaleTerminating` fires when a generated
  ReplicaSet-owned Pod has been terminating for more than 15 minutes and
  the condition persists for another five minutes. Match the Pod UID
  before investigating its deletion, finalizers, and node health.

For an Octelium Deployment with fewer available replicas than requested,
check `KubeDeploymentReplicasMismatch` in Prometheus Alerts. Filter by
namespace and Deployment. This alert can fire while Argo reports Healthy.
Alertmanager routes it to `homelab-notifications`. Use the
[read-only Prometheus verification path](../operations/monitoring-resource-requests.md)
to inspect its firing state.

The Service supplies the expected inventory for each generated proxy.
Detecting simultaneous loss of a Service and its Deployment requires a
separate desired-Service inventory. Detecting an entirely absent control-plane
or dataplane role requires an explicit role inventory. Use separate probes for
endpoint reachability, public gRPC, and authorization.

Run `bash scripts/ci/octelium-proxy-alert-check.sh` in the repository's Nix
devShell to exercise generated-proxy failure and recovery.

The [app Service retirement procedure](../../docs/octelium.md#retire-an-app-service)
identifies the archived ownership evidence for the Kiali legacy Service.
