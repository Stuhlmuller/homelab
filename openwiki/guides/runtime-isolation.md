---
type: runbook
title: "Runtime Isolation"
description: "Runtime Isolation for the homelab."
tags: [homelab, guides]
---

# Runtime Isolation

<!-- markdownlint-disable MD060 -->

This repo treats runtime isolation as desired state, not as an ad hoc live
cluster repair. Add or change isolation controls in git first, validate the
rendered manifests, then let Argo CD converge them.

## Current Boundary

The live audit on 2026-05-24 found kube-flannel as the only CNI DaemonSet.
Flannel provides pod networking, but it does not enforce Kubernetes
`NetworkPolicy`. The firewall-only kube-router source is staged with automatic
sync disabled and no admitted node; until it passes the canary gates below,
`NetworkPolicy` objects are documentation placeholders rather than a reliable
isolation control.

Current entry points and controls are:

- Private app access through Tailscale and Traefik. Reviewed public routes use
  path-limited Funnel or the shared Cloudflare connector. The
  [ingress guide](networking-tailnet-ingress.md) lists their route owners.
- workload-scoped Istio policy only where the namespace is explicitly
  mesh-enrolled and the gateway path is proven to keep working;
- namespace Pod Security labels that are explicit in repo-owned namespace
  manifests.

Most existing non-privileged runtime namespaces use the `baseline` Pod Security
profile so new workloads cannot silently add privileged containers, host
networking, hostPath mounts, or other host-level access. The staged Enterprise
foundation declares `restricted` enforcement for `openclaw-system` and
`openclaw-agents`; neither namespace is active until its Application is synced.
Move a namespace to `privileged` only with the documented justification and
owner below. Baseline namespaces warn and audit against the stricter
`restricted` profile so future chart changes surface before becoming runtime
assumptions.

## Istiod placement and rollback

The shared [Istio values](../../clusters/homelab/apps/istio/values.yaml) use only
`pilot.affinity` to prefer `acer` with weight 100. Istiod 1.27.3 natively
[merges the `pilot` scope](https://github.com/istio/istio/blob/1.27.3/manifests/charts/istio-control/istio-discovery/templates/zzy_descope_legacy.yaml)
before rendering its Deployment. Other Istio charts keep their placement.
Other eligible nodes remain fallbacks. Count the released capacity only
after the old Pod exits and the new Pod is Ready on Acer.

Requests remain 500m CPU / 512Mi memory. The existing HPA remains 1–5 replicas,
the PDB keeps `minAvailable: 1`, and readiness remains `/ready` on port 8080.
The native 100% surge / 25% unavailable strategy permits one surge and zero
unavailable Pods at one replica. The [chart strategy](https://github.com/istio/istio/blob/1.27.3/manifests/charts/istio-control/istio-discovery/templates/deployment.yaml)
and [graceful server shutdown](https://github.com/istio/istio/blob/1.27.3/pilot/pkg/bootstrap/server.go#L647-L703)
remain unchanged. Verify live traffic during the rollout.

Before merging, require a healthy current istiod endpoint, usable Acer labels
and taints, actual HPA demand, and Acer surge headroom for the full request
plus the Cilium and recurring-work reserves. Keep the old Pod while a
replacement is Pending or unready. Do not delete it or drain its node to
force placement. Watch these resources during and after Argo reconciliation.

```sh
kubectl -n istio-system rollout status deployment/istiod --timeout=180s
kubectl -n istio-system get pods -l app=istiod -o wide
kubectl -n istio-system get deployment/istiod hpa/istiod pdb/istiod
kubectl -n istio-system get endpointslices -l kubernetes.io/service-name=istiod
```

Require the new Acer Pod and endpoint to remain Ready, no availability gap,
unchanged private routes, and the existing [pilot DNS, traffic and strict mTLS
acceptance](../../clusters/homelab/platform/cilium/README.md#rollout-checkpoints).
Stop further migration on any regression. Argo owns this same-version values
change. The disabled [platform version ladder](../../scripts/config/platform-maintenance.json)
and [Istio upgrade activation](../../clusters/homelab/apps/istio/upgrade-1.28.10.json)
remain separate and disabled. This change does not authorize an upgrade.

Rollback through a reviewed revert of only `pilot.affinity`, after confirming
fallback nodes can accommodate the request and all reserves. Verify the same
readiness, endpoint and traffic checks again. Removing a preference does not
force the replacement back to its earlier node. Keep HPA, PDB, resources,
images and mTLS policy intact throughout recovery.

Image ownership stays in the Istio [stack's `pilot.image` Helm parameter](../../IaC/homelab/us-west-2/apps/istio/stack.hcl).
That parameter takes precedence over the values file. A later explicit Harbor
reference therefore requires a separate Terragrunt-owned Application change,
using the existing catalog's exact tag/digest and reviewed publication/pull
evidence. Preserve the cold-start recovery path because Harbor's registry listener
uses this ambient dataplane. Existing Talos registry mirrors can route an
upstream image reference through Harbor without changing its declared identity.

## Istio Ambient Service Access

Istio ambient is enabled in the app namespaces where the current traffic graph
is known well enough to enforce with Layer 4 identity policy:

- `ai` has a namespace default-deny `AuthorizationPolicy`; only the explicit
  workload allow rules below should accept inbound mesh traffic.
- `affine` has a namespace default-deny policy, allows the private Traefik
  principal and retains an Istio gateway grant to the server. Only the `affine`
  service account can reach its PostgreSQL and Redis pods.
- `automation` and `monitoring` are ambient-enrolled, but enforcement starts
  with selected workload policies instead of a namespace default-deny. Policy
  Bot callback traffic, monitoring operator webhooks, and other controller
  paths need live source-identity validation before those namespaces move to
  full default-deny.

Selected repository-declared authorization grants are below. A retained
compatibility grant describes what a policy permits. The [route inventory](networking-tailnet-ingress.md#route-inventory)
owns which entry points serve traffic.

| Destination workload | Namespace | Allowed source principal | Reason |
|----------------------|-----------|--------------------------|--------|
| `affine` | `affine` | `cluster.local/ns/traefik/sa/traefik` | Private Traefik access with AFFiNE-owned authentication. |
| `affine` | `affine` | `cluster.local/ns/istio-system/sa/istio-ingressgateway` | Retained gateway grant. |
| `affine-postgres`, `affine-redis` | `affine` | `cluster.local/ns/affine/sa/affine` | AFFiNE server and migration access to dedicated state services. |
| `litellm` | `ai` | `cluster.local/ns/traefik/sa/traefik` | Private ingress to the model gateway. |
| `litellm` | `ai` | `cluster.local/ns/istio-system/sa/istio-ingressgateway` | Retained gateway grant. |
| `litellm` | `ai` | `cluster.local/ns/ai/sa/openclaw` | Retained grant for the paused legacy OpenClaw workload. |
| `n8n` | `automation` | `cluster.local/ns/traefik/sa/traefik` | Private editor access and the declared Funnel callback paths. |
| `n8n` | `automation` | `cluster.local/ns/istio-system/sa/istio-ingressgateway` | Gateway hop for reviewed shared-connector callbacks. |
| `n8n` | `automation` | `cluster.local/ns/automation/sa/n8n` | Authenticated n8n workflows calling the same instance through its in-cluster Service. |
| `grafana` | `monitoring` | `cluster.local/ns/ai/sa/openclaw` | Retained grant for the paused legacy OpenClaw workload. |
| `grafana` | `monitoring` | `cluster.local/ns/istio-system/sa/istio-ingressgateway` | Retained gateway grant. |
| `grafana` | `monitoring` | `cluster.local/ns/traefik/sa/traefik` | Private Traefik access. |
| `grafana` | `monitoring` | `cluster.local/ns/monitoring/sa/prometheus-kube-prometheus-prometheus` | Prometheus scrapes Grafana metrics. |
| Homepage (`compass` Service) | `monitoring` | `cluster.local/ns/istio-system/sa/istio-ingressgateway` | Gateway path, constrained to application TCP 3000 by AuthorizationPolicy. |
| Homepage (`compass` Service) | `monitoring` | `cluster.local/ns/traefik/sa/traefik` | Tailnet browser path, constrained to application TCP 3000 by AuthorizationPolicy. |
| `prometheus` | `monitoring` | `cluster.local/ns/monitoring/sa/grafana` | Grafana Prometheus datasource queries. |
| `prometheus` | `monitoring` | `cluster.local/ns/monitoring/sa/prometheus-kube-prometheus-prometheus` | Prometheus self-scrape and in-stack access. |
| `alertmanager` | `monitoring` | `cluster.local/ns/monitoring/sa/grafana` | Grafana Alertmanager datasource and contact point. |
| `alertmanager` | `monitoring` | `cluster.local/ns/monitoring/sa/prometheus-kube-prometheus-prometheus` | Prometheus alert delivery. |
| `alertmanager` | `monitoring` | `cluster.local/ns/monitoring/sa/prometheus-kube-prometheus-alertmanager` | Alertmanager peer traffic if replicas increase. |
| `kube-state-metrics` | `monitoring` | `cluster.local/ns/monitoring/sa/prometheus-kube-prometheus-prometheus` | Prometheus metrics scrape. |

Istio checks the authenticated caller and inner application port. Cilium
controls network ingress and egress. The Homepage chart closes both
directions and grants [specific paths](../../clusters/homelab/apps/homepage/cilium-networkpolicy.yaml).
Traefik and the Istio ingress gateway must match workload labels and service
accounts on HBONE TCP 15008. Ambient probes use `169.254.7.127/32` on
TCP 3000. Egress allows CoreDNS and the translated Kubernetes API on TCP
6443. Verify the actual endpoint identities, DNS, API discovery, probes and
authorized routes after sync. Document each new path and its rollback
before enabling it.

The n8n database runs under a dedicated tokenless ServiceAccount without
application RBAC grants. Both Pods use ambient mode. Cilium evaluates the
[HBONE connection](https://istio.io/latest/docs/ambient/usage/networkpolicy/)
on TCP 15008. A NetworkPolicy closes both directions. The Cilium policy
permits only the n8n client in the same namespace and matches both workload
labels and ServiceAccounts. The database initiates no outbound connections.
Istio requires strict mTLS and checks the n8n principal on TCP 5432.
Readiness and backup commands run inside the database Pod.

Before changing the database identity, verify both Pods have ambient
redirection and verify a fresh PostgreSQL backup. Keep the paired checkpoint
requirement for upgrades. Check the claim binding, both ExternalSecrets, database
readiness and a new n8n database connection after sync. Check that a separate
test identity cannot complete the same connection. During Cilium audit,
verify the transport verdict separately from Istio authorization. For rollback,
revert the policy and identity change together through GitOps. Preserve the
claim and wait for the single database writer to become Ready again.

Langfuse uses ambient redirection and namespace-wide strict mTLS. Cilium
permits HBONE from LiteLLM, Uptime Kuma and both ingress gateways to web.
Only web and worker may reach the three data stores. Istio checks the
authenticated principal and each destination port. The stores have no
outbound clients. Health probes retain their component-specific ports.

Check the five endpoint identities, database connections, web health and
fresh ingestion before and after a policy change. Verify each allowed
transport and an unrelated identity denial separately. Revert the policy
change in Git if an expected client fails. Keep the writer Pods and claims
in place. Web and worker still share an account and the stores currently
use the default account. Update the Cilium selectors alongside any future
identity change, one backed-up writer at a time.

Ambient is intentionally not enabled for:

- `media`, because Deluge Gluetun/WireGuard and the current media app traffic
  model still need a repo-owned waypoint or equivalent policy design before
  re-enrollment;
- `argocd`, `cert-manager`, `external-secrets`, and `storage`, because their
  API server, webhook, NFS, and controller paths need separate validation;
- `istio-system`, `octelium`, `octelium-client`, and `tailscale`, because they
  are privileged networking infrastructure rather than ordinary application
  namespaces.

### Prometheus and Bulldozer strict mTLS

The [Prometheus server policy](../../clusters/homelab/apps/prometheus/authorizationpolicy.yaml)
requires STRICT for Grafana, Uptime Kuma and its own scrape and reloader
traffic. The operator keeps its separate native TLS exception on TCP 10250
for the control plane. The [Bulldozer overlay](../../clusters/homelab/apps/bulldozer-staged/kustomization.yaml)
permits only the Traefik mesh principal on TCP 8080. Its Deployment stays at
zero replicas.

Hold automatic sync for Prometheus before merge. Verify that the only
difference is the server PeerAuthentication. Sync that object alone without
pruning. Verify readiness, fresh Grafana and Kuma checks, self and reloader
scrapes, and rejection of plaintext and an unrelated mesh principal.
Confirm that the operator webhook continues to work. Release the hold after
verification. If a required client fails, restore the prior policy set
under the hold and revert the change in Git.

The Bulldozer overlay stays outside its Argo CD source. It stages a
tokenless service account, ambient enrollment and Cilium default deny in
both directions. Cilium admits Traefik's HBONE traffic and local health
probes. Egress is limited to CoreDNS and HTTPS to the configured GitHub hosts.
CoreDNS admits those lookups from the `automation/bulldozer` service account.
Keep Bulldozer at zero replicas and the Traefik origin held until separately
approved activation. Verify secret registration, the node's health probes,
Traefik's scoped egress, and a signed GitHub delivery through Funnel.

### Qualify ambient CNI enrollment

On December 5, Fleet and Immich backup Pods on Acer logged database
connection failures 440–813 ms before Istio logged their ambient `pod-add`.
The node had both a Multus-only `00-multus.conf` and a chained
`00-multus.conflist`. Istio logged that the standalone file took precedence.
Earlier worker failures exhibited the same sequence. [Workload recovery evidence](https://github.com/Stuhlmuller/homelab/issues/2194)

The pinned Istio CNI can render a preferred owned chain that copies
`00-multus.conf`. Its readiness check then requires a `plugins` array in the
source. Multus v4.3.0 generates a standalone source without that array, so
the installer can write the preferred chain and still fail readiness. The
staged Istio 1.28.10 installer has the same source requirement. Treat this
configuration as rejected for rollout. [Istio installer validation](https://github.com/istio/istio/blob/1.27.3/cni/pkg/install/install.go#L369-L383)
[Multus config generator](https://github.com/k8snetworkplumbingwg/multus-cni/blob/v4.3.0/pkg/server/config/generator.go#L41-L65)

Istio 1.30.9 supports standalone input in the owned-chain path. A reviewed
upgrade to a supported release with that behavior can reopen the design.
The installer removes its owned file on graceful shutdown, so qualify the
runtime's fallback selection and scheduling during restart. [Istio 1.30 backport](https://github.com/istio/istio/pull/62943)
[Installer cleanup](https://github.com/istio/istio/blob/1.30.9/cni/pkg/install/install.go)
[Supported Istio releases](https://istio.io/latest/docs/releases/supported-releases/)

An alternative to qualify is explicit Istio chaining into the
`10-flannel.conflist` delegate selected by Multus. A Flannel restart can
rewrite the delegate before Istio restores the plugin. The production CNI
DaemonSet consumes one ConfigMap. A revised shared ConfigMap can reach newly
created pods on any node even with an `OnDelete` update strategy. An isolated
worker handoff needs separate config ownership and a scheduling fence. A
second Helm release alone renders the same resource names.
[Istio chart resource name](https://github.com/istio/istio/blob/1.27.3/manifests/charts/istio-cni/templates/_helpers.tpl#L1-L3)
[Istio CNI ConfigMap input](https://github.com/istio/istio/blob/1.27.3/manifests/charts/istio-cni/templates/daemonset.yaml#L150-L153)
[Istio CNI node-agent upgrade](https://istio.io/latest/docs/ambient/upgrade/helm/#cni-node-agent)

Before any production change, use an isolated Flannel and Multus cluster to
verify the loaded containerd chain in both startup orders and across each
agent restart. Require default networking, a secondary attachment, DNS, and
first-connection identity checks from fresh short-lived Pods. Use the Fleet
and Immich backup authorization policies as the acceptance contract. The
existing Cilium coexistence fixture covers Flannel and Multus without Istio.

The platform owner must choose a worker with measured capacity, establish
one installer owner per node, and fence new workload scheduling throughout
the tested handoff. Require evidence of a working rollback to the prior
CNI configuration before expanding beyond that worker. Reopen scheduling
after verifying the exact loaded chain, ambient identity, service connectivity
and registry authentication. Verify checked Fleet and Immich archives on
their next scheduled runs before calling the incident resolved.

## Privileged Workloads

Privileged Pod Security admission must stay narrow and justified near the
workload that needs it.

| Namespace | Reason | Desired-state owner |
|-----------|--------|---------------------|
| `media` | Deluge Gluetun needs `NET_ADMIN` and `/dev/net/tun` for WireGuard. | `clusters/homelab/apps/deluge/namespace.yaml` |
| `istio-system` | Istio gateway and dataplane components need elevated networking permissions. | `clusters/homelab/apps/istio/namespace.yaml` |
| `octelium` | Octelium data-plane gateway pods need host networking, hostPath CNI access, and `NET_ADMIN`/`NET_RAW`. | `scripts/octelium-cluster-bootstrap.sh` |
| `octelium-client` | Octelium connector pods need `NET_ADMIN` and `MKNOD` to create `/dev/net/tun` and serve app Services over a real TUN interface. | `clusters/homelab/apps/octelium/namespace.yaml` |
| `cordium` | Cordium-generated Workspace Pods run as privileged root containers with an unconfined AppArmor profile. | `clusters/homelab/apps/cordium/namespace.yaml` |
| `tailscale` | The Tailscale exit-node Connector proxy needs privileged networking. | `clusters/homelab/apps/tailscale/namespace.yaml` |

## Baseline Workloads

These namespaces are explicitly kept at the Pod Security `baseline` profile:

| Namespace | Desired-state owner |
|-----------|---------------------|
| `affine` | `clusters/homelab/apps/affine/namespace.yaml` |
| `cert-manager` | `clusters/homelab/apps/cert-manager/namespace.yaml` |
| `external-secrets` | `clusters/homelab/apps/external-secrets/namespace.yaml` |
| `ai` | `clusters/homelab/apps/litellm/namespace.yaml` |
| `argocd` | `clusters/homelab/argocd/self-management/namespace.yaml` |
| `automation` | `clusters/homelab/apps/n8n/namespace.yaml` |
| `langfuse` | `clusters/homelab/apps/langfuse/namespace.yaml` |
| `monitoring` | `clusters/homelab/apps/prometheus/namespace.yaml` |
| `storage` | `clusters/homelab/platform/storage/namespace.yaml` |

Do not broaden privileged admission for convenience. If another workload needs
privileged mode, add the reason, owner, rollback note, and safer alternatives in
the same PR as the manifest change.

Security audit note from 2026-05-25: `media` is broader than ideal because
Sonarr, Radarr, Prowlarr, and media PostgreSQL share the namespace with the
Deluge VPN Pod that needs `/dev/net/tun`. Do not add more privileged workloads
to `media`. The long-term hardening path is to move Deluge and its shared
downloads contract into a dedicated privileged namespace or replace the VPN
pattern with one that does not require privileged namespace admission.

## Staged NetworkPolicy enforcement

[`clusters/homelab/platform/network-policy/`](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/platform/network-policy/README.md)
owns the pinned kube-router firewall DaemonSet, isolated canary fixtures and
ownership-limited cleanup. It leaves Flannel as the CNI and kube-proxy as the
service proxy. The Argo registrations are dormant; no node is selected or
tainted. The [policy review](../evidence/openclaw-enterprise-policy-review.json)
still has unqualified source-bound generated policies and broad egress findings. The
[acceptance ledger](../evidence/openclaw-enterprise-acceptance.md) records why no
existing node safely admits the isolated canary.

### Private ingress on an existing worker (candidate, 2026-11-01)

On November 1, Traefik and its separate operator-managed `traefik-private`
Tailscale proxy Pod were Ready on `zimaboard-1`. The read-only recheck found
6,612 MiB requested against 7,282 MiB allocatable on that worker. A sampled
24-hour Pod peak plus current host overhead leaves only
about 580 MiB, below the canary's 768 MiB memory limit; the live controller
also allows one surge Pod. Stage the separate canary on `acer` instead. It has
13,390 MiB requested against 15,261 MiB allocatable; the same sampled estimate
leaves about 3,164 MiB before the canary limit and 2,396 MiB after it. Both
nodes were Ready, untainted, and pressure-free; `acer` has about 408 GB of
node filesystem space but must pull both canary images. `acer` is a control-plane
node, so preserve its reserve and check concurrent control-plane demand. These
samples are not an activation receipt: remeasure limits, image pulls, peak use,
and concurrent surges immediately before registration.

The smaller private-listener design is a [userspace Tailscale sidecar](https://tailscale.com/docs/solutions/connect-kubernetes-pods-to-tailnet-using-sidecar)
in the same Traefik Pod. Bind only the private `web` and `websecure` entrypoints
to `127.0.0.1:8000` and `127.0.0.1:8443`; configure [raw TCP Serve](https://tailscale.com/docs/reference/tailscale-cli/serve#use-a-tcp-forwarder)
for tailnet port 443 to the HTTPS loopback listener. Port 80 needs separate
caller review. Traefik must still terminate HTTPS with its existing certificate.
Keep the separate Funnel and registry listeners and their exact routes. A
Pod-IP or ClusterIP caller cannot reach another Pod's loopback listener, so
this boundary could survive a
kube-router crash or cold start without relocating Traefik or draining
`zimaboard-0`. It is a proposed architecture, not an enforced boundary yet.

The dormant [canary source](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/traefik/canary/README.md)
implements only TCP 443 Serve for the first test. The current broad tailnet
grant reaches every device regardless of tag, so narrow it and prove
production clients cannot reach the canary before activation. Its route ConfigMap,
ServiceAccount, and headless health Service are outside the live Argo source.
Activation requires a dedicated auth key, exact device identity, backend
Istio rules, capacity proof, and direct-path negative probes.

Stage it in reviewed source before cutting over:

1. Stage a second one-replica Traefik controller on `acer` with distinct
   labels, route ConfigMap, and Tailscale sidecar. Prove no existing private,
   Funnel, or registry Service selector matches the new Pod; keep the current
   controller and operator LoadBalancer intact. Use a distinct tailnet hostname
   and canary-only tag, pinned images, bounded resources, durable per-Pod
   Tailscale state, narrow Secret RBAC, and a repository-owned authentication
   contract. Gate deployment on measured two-controller capacity. Verify exact
   Pod/device identity and raw TCP Serve to the loopback TLS listener. Apply a
   reviewed narrow policy and scoped test-client grant. Prove original TLS,
   HTTPS, native gRPC, access policy and both containers' readiness. A daemon
   health response alone does not prove the intended Serve configuration.
2. Prove denied direct private routes from ordinary Pods on the same and a
   different node, from a host, and through Pod IP on ports 80, 8000, 443,
   and 8443, ClusterIP on ports 80 and 443, and the sidecar's `100.64.0.0/10`
   address. Repeat while Tailscale is absent, restarting, or unable
   to pull its image.
   Repeat after Traefik replacement, Pod-IP reuse, and node reboot. Prove
   allowed tailnet clients and the independent registry/Funnel paths. Set a
   no-surge rollout or prove measured two-Pod capacity before the live switch.
3. Replace the current DNS and internal-client contracts in source. The
   [`tailnet-dns` resolver](networking-tailnet-ingress.md#dns-model)
   now publishes the `traefik-private` LoadBalancer status IP; its endpoint contract assumes an operator proxy.
   A candidate is a [Tailscale Service](https://tailscale.com/docs/features/tailscale-services)
   named `svc:homelab-private-ingress` with only `tcp:443`, declared through the
   pinned [Terraform provider](https://registry.terraform.io/providers/tailscale/tailscale/0.29.2/docs/resources/service).
   Its IPv4 TailVIP belongs to the Service rather than the canary device. After
   device-only preflight, configure the pinned sidecar with raw TCP Serve for
   that Service and advertise it. Do not add a matching auto-approver or tag
   this Service `tag:ci`, which the current policy auto-approves. A repo-owned
   approval path must match the Pod and persistent device identity, exact
   node key, tag, Service name, and Serve endpoint before approving that
   one host. A tag or `tailscale status` response alone does not prove this.

   Publish the provider-owned IPv4 TailVIP through a selectorless headless Service
   with [`k8s-gateway.dns/resolve-endpoints: "true"`](https://github.com/k8s-gateway/k8s_gateway#endpoint-resolution)
   and a reviewed IPv4 EndpointSlice. Never publish the device IP in a static slice:
   reassignment could send cached DNS clients to a different peer. A ready
   TailVIP slice says the Service address exists, not that a host is online;
   DNS may keep answering during a host outage. Prove an approved host serves
   TLS and that the same cached A record fails closed after drain, offline,
   unauthorized-host and wrong-host tests. The approved-name A/AAAA resolver view
   must have no public `fallthrough` or `forward`; prove the pinned resolver
   returns no address for absent or unready endpoints after its 30-second
   cache bound. Keep its allowlist, Traefik routes, and Service annotation in
   sync. Include a concrete `*.agents.oce.stinkyboi.com` child in the positive DNS
   tests. Run the negative tailnet probe immediately after test-peer withdrawal,
   before the old A record expires. Longer client caches make the TailVIP
   traffic test necessary even if DNS is withdrawn. The
   [CoreDNS rewrite](../../clusters/homelab/platform/dns/coredns-configmap.yaml)
   sends `harbor.stinkyboi.com` to the private Traefik Service for Kubernetes
   clients. Preserve that path until a reviewed replacement passes authenticated
   registry pulls. Talos nodes use their separate node-only registry Service.
4. Before the Service or DNS change, resolve the credential, client, and access
   gates. Narrow the current broad tailnet grant so the canary device and
   Service are denied by default. Add a reviewed `svc:homelab-private-ingress`
   destination grant for only the intended test identity on TCP 443, with
   positive and negative policy tests. Add the reviewed production identities
   before DNS cutover; otherwise the TailVIP has no authorized clients.
   On November 1, the current Terragrunt OAuth client could list Services but
   could not request Services write (403); the SSM-backed operator credential
   returned 401 at the token endpoint. Verify a repo-owned credential path
   without printing tokens. A connected NAS client reported Tailscale v1.40;
   confirm it does not consume this ingress or upgrade it before TailVIP use.
   Tailscale documents v1.86 as the Service host minimum and v1.94 as the
   client version that needs no `accept-routes` setting.
5. Validate the new peer and DNS from a trusted tailnet client, then change
   the declared private DNS path while the old controller still serves. Create
   a separate internal Service for the accepted in-cluster Harbor callers, then
   retire the old operator LoadBalancer through GitOps after acceptance.
   [Kubernetes does not permit changing a set `loadBalancerClass`](https://kubernetes.io/docs/concepts/services-networking/service/#specifying-class-of-load-balancer-implementation),
   so do not try to convert that Service in place. Keep a reviewed rollback to
   its previous Service and DNS declarations until the new path survives
   restart and client acceptance.
   Retire residual legacy app routes and the broad app gateway only after
   their supported callers pass on the reviewed path. Preserve separately
   reviewed public callbacks. Require
   `scripts/ci/legacy-ingress-retirement-check.py --retired` and negative
   in-cluster bypass probes. Use the checker’s default mode to inventory current
   legacy source entries.

This route addresses the private Traefik listener only. It does not enforce
general `NetworkPolicy`, narrow the generated broad egress rules, or prove
existing app backends inaccessible through other Services. Do not claim the
private-ingress finding closed until the sidecar, DNS, old-route retirement,
and live negative probes all pass. The isolated worker route below remains
the separate candidate for general `NetworkPolicy` qualification.

### NetworkPolicy canary on an existing node (2026-11-01)

No spare worker is available. A 2026-11-01 15:05 UTC read-only sample found
`zimaboard-2` using 1,365 MiB of its 1,792 MiB physical memory before the
staged 576 MiB enforcer/client limit budget and 128 MiB reserve. Ten foreign
Pods used about 826 MiB; moving only app Pods leaves CoreDNS and metrics-server,
which still fail exact-Pod isolation. Moving every foreign Pod leaves no
proved peak or restart headroom. It cannot pass admission.
Closed [#1584](https://github.com/Stuhlmuller/homelab/pull/1584) proposed moving
only `zimaboard-2` workloads to `acer`/`zimaboard-1`; closed
[#1583](https://github.com/Stuhlmuller/homelab/pull/1583) proposed restarting
Langfuse PostgreSQL on `acer`. Neither changed live state. Do not incur that
database outage solely to clear `zimaboard-2`. Any later database move still
requires a fresh verified off-NAS checkpoint.

`zimaboard-0` is a conditional candidate, not an admitted canary. The 15:03
UTC sample found 7,766 MiB physical, 7,282 MiB allocatable, 5,838 MiB used,
and 8.1 GiB node filesystem free. One enforcer, client, Traefik Pod, and
128 MiB reserve consume 1,216 MiB at their limits, leaving about 712 MiB
of sampled physical headroom. Traefik's current one-Pod surge raises that
budget to 1,728 MiB, leaving about 200 MiB. These are not peak or restart
measurements.

A 15:20 UTC raw PodList recheck found 64 active app Pods (54 Octelium), an
`octelium` gateway-agent DaemonSet, 19 completed backup Pods, and the
`kube-system/image-rewrite` Deployment Pod.
[Canary admission](../../scripts/network-policy-canary-node.py) rejects all 85
foreign assigned Pods, including the Octelium DaemonSet, completed Jobs, and
ordinary Pods in `kube-system`. Deluge, Radarr, Sonarr, and Bazarr have config
volumes pinned to local `hostPath` PVs;
Prometheus uses an NFS claim. The active app Pods have about 3,920 MiB of
scheduler-effective memory requests, including Deluge's restartable Gluetun
init container. `acer` and `zimaboard-1` together have about 2,605 MiB
unrequested.
A separate Pod-slot gate rules out the initial acer-only native Octelium move:
`acer` already has 70 nonterminal Pods of 110 allocatable slots, while 54
Octelium app Pods, its gateway DaemonSet, and `octelium-client` select the
dataplane label on `zimaboard-0`. Moving all 56 would require 126 slots before
Prowlarr or rollout surge. Even removing 16 stale proxies leaves 110 of 110.
A taint leaves existing Pods in place. Source-owned relocation or an explicitly
planned service outage, storage recovery proof, and fresh capacity/Pod
inventories are prerequisites to isolating this worker.

A candidate existing-node maintenance route requires these source-owned stages
and fresh capacity and recovery checks. The November 1 read-only check found
no required reviewer on `homelab-plan`; restore it before any credentialed
Terragrunt plan or apply in this route. The protected PR plan currently omits
`shared/kubernetes-node-labels`; add its saved plan and policy check before
reviewing node-label or annotation changes. The current taint handoff is not
implemented, so these stages are a design, not authority to evacuate a node.

1. Verify current media config archives and the media PostgreSQL recovery path.
   Through GitOps, pause Prometheus and Deluge, Radarr, Sonarr, and Bazarr;
   preserve their PVCs and local PVs. Suspend the four media backup CronJobs
   and disable Bazarr's z0-pinned PostSync backup/reconcile Jobs for the outage.
   This pauses monitoring and four media apps, without moving their local
   data. Their scheduler-effective requests total about 2,640 MiB, enough to
   close the 1,315 MiB destination request deficit at this snapshot.
2. Set `successfulJobsHistoryLimit: 0` in the Bazarr, Deluge, Radarr, Sonarr,
   Harbor, Octelium storage, and Fleet `backup-cronjob.yaml` sources. Verify
   the controllers remove all 19 retained successful Jobs and Pods. Keep
   Fleet, Harbor, and Octelium backups running only if their dependencies
   remain healthy through the planned outage; otherwise verify a recent
   backup, suspend the schedule, and resume it after recovery. If
   reconciliation does not remove the completed Pods, add a reviewed,
   identity-bounded cleanup script; never delete them by hand.
3. Move Prowlarr's committed node selector to a measured destination. Keep
   `acer`'s 25 existing emergency Octelium fallback Pods and prove their direct
   paths, native Service coverage, protected CI Kubernetes API access, owner
   access, and rollback before any native dataplane interruption. Remove
   `zimaboard-0` native dataplane eligibility through its reviewed Terragrunt
   owner only for a bounded maintenance window. Do not add the native dataplane
   label to `acer`: its current Pod-slot count does not fit. The 56 selected
   native Pods may remain Pending. A 15:34 UTC read-only selector join found
   25 Services with Ready fallback endpoints and 29 native-only Services,
   including the operator API, Talos API, Harbor, Langfuse, and Enterprise
   paths. The [read-only Service inventory](https://github.com/Stuhlmuller/homelab/blob/830a6d7716d8e2bc0d48c44c028949ef52dcf649/scripts/network-policy-octelium-service-inventory.py)
   now joins complete Octelium namespace Service, Pod, and EndpointSlice lists
   to the 25 source-declared emergency Deployments. It checks current Service
   UID ownership, selectors, and Ready Pod targets without recording endpoint
   addresses or ports. Its report remains `admission: unproven` and
   `baselineQualified: false`: the dated 25/29 counts do not provide an exact
   54-Service identity baseline. Capture a fresh private report and review its
   complete identity set before making that baseline or accepting the outage.
   Ready EndpointSlices do not prove direct paths or protected CI access.
   Accept that specific outage before evacuation. Preserve a trusted
   LAN recovery path independent of the native operator and Talos APIs. Update
   the hardcoded bootstrap assertions for this temporary state. Recheck real
   memory peaks, etcd headroom, Pod slots, and all running destination workloads.

   To capture this observation with the authenticated homelab Kubernetes
   context, write its sanitized JSON to a private file outside the repository:

   ```sh
   umask 077
   nix develop --command python3 -I \
     scripts/network-policy-octelium-service-inventory.py \
     --native-node zimaboard-0 \
     > /private/tmp/octelium-service-inventory.json
   ```

   A November 1 17:03 UTC read-only observation found 64 namespace Services:
   25 with Ready fallbacks, 29 native-only, 9 independent of z0, and 1
   unresolved. The unresolved Enterprise store Service has one selected
   unready Pod and no Ready endpoint. The complete Service identity digest was
   `ccfdfcd58d54ab71c4d5363e621ce6b2e306d086ba356e06b90ffbb90c9b17a7`.
   This is an unqualified snapshot; the full private report remains outside
   git.

4. Implement a protected, source-owned evacuation and taint handoff. After
   backup and destination gates, add an exact-identity temporary `NoExecute`
   taint to `zimaboard-0`. Expect an Octelium/private-app interruption as its
   gateway, client, and 54 app Pods leave. Confirm `image-rewrite` moves off
   the node and its webhook stays healthy. Require all displaced workloads
   that are expected to remain online Ready and their fallback paths working.
   Verify every Pod except the reviewed system DaemonSet Pods has left,
   including completed Jobs. With a fresh exact-UID placement receipt, the
   protected admission operation must replace `NoExecute` with its dedicated
   `NoSchedule` taint in one resource-version-guarded Node patch, recheck
   isolation, then add the canary label. The current Terraform taint resource
   cannot safely perform that handoff: [provider deletion](https://github.com/hashicorp/terraform-provider-kubernetes/blob/v3.2.1/kubernetes/resource_kubernetes_node_taint.go#L90-L93)
   applies an empty [atomic Node taint list](https://github.com/kubernetes/kubernetes/blob/v1.34.11/staging/src/k8s.io/api/core/v1/types.go#L6036-L6039),
   which can conflict with or remove the canary taint. Keep `node_taints = {}`
   and do not start evacuation until the protected handoff and tests exist.

   This handoff alone cannot establish strict isolation. Kubernetes v1.34.11
   serves both [`pods/binding` and `bindings`](https://github.com/kubernetes/kubernetes/blob/v1.34.11/pkg/registry/core/rest/storage_core.go#L216-L235).
   A direct Binding or `spec.nodeName` placement can bypass scheduler taints.
   Admission denial probes cover new requests, while a request admitted before
   the handoff can still complete later: an API server
   [timeout](https://github.com/kubernetes/kubernetes/blob/v1.34.11/staging/src/k8s.io/apiserver/pkg/server/config.go#L973-L981)
   can return to the caller without stopping its inner handler. A timed wait
   and an empty foreign-Pod list therefore do not prove the old Binding
   handlers have drained. Keep canary activation blocked until a reviewed
   placement fence proves this race closed; do not infer that the taint patch,
   admission probes, or PodList alone provide that guarantee.

   A candidate fence uses this cluster's **single** `acer` API server and etcd
   member. Verify no second API server, etcd member, or direct etcd writer
   exists. With the fail-closed policy covering
   Pod `CREATE`/`UPDATE`, both Binding endpoints, and direct `spec.nodeName`
   placement, keep `NoExecute` in place and the canary label absent. Verify
   negative probes for all four request forms and record the policy and
   binding UIDs and specs. After a verified off-node etcd snapshot, reboot
   `acer` through a reviewed repository-owned operation. Verify a new boot
   ID, new API server and etcd processes, the same etcd member ID and retained
   data directory without restore or wipe, and a revision at least as high as
   the pre-reboot receipt. Re-read the exact Node UID and `NoExecute` taint,
   and the unchanged guard UIDs/specs; repeat all four negative probes. The
   Kubernetes v1.34.11
   [admission plugin](https://github.com/kubernetes/kubernetes/blob/v1.34.11/staging/src/k8s.io/apiserver/pkg/admission/plugin/policy/generic/plugin.go#L194-L213)
   denies requests until its [policy and binding caches](https://github.com/kubernetes/kubernetes/blob/v1.34.11/staging/src/k8s.io/apiserver/pkg/admission/plugin/policy/generic/policy_source.go#L146-L221)
   sync. The reboot interrupts the sole Kubernetes API and may restart
   dependent workloads; qualify that outage before using this route.

   A reboot and PodList alone are insufficient: the single-member
   [Raft read fast path](https://github.com/etcd-io/raft/blob/v3.6.0/raft.go#L1346-L1362)
   does not itself prove older persisted proposals are applied. After reboot,
   a reviewed
   script must make a real resource-version-guarded Node annotation write with
   a unique maintenance run ID while `NoExecute` remains. Require the write's
   successful response and changed resource version, then a complete
   [most-recent PodList](https://v1-34.docs.kubernetes.io/docs/reference/using-api/api-concepts/#semantics-for-get-and-list)
   with resource version unset and a node runtime inventory. A successful
   [later API write](https://etcd.io/docs/v3.6/learning/api_guarantees/)
   applies any old proposal retained earlier in the same Raft log first;
   discarded proposals cannot later appear. Abort if any
   foreign Pod or container remains, the guard is missing, the write fails,
   or topology differs. Only then may the protected atomic taint handoff run,
   followed by another complete PodList, runtime check, and guard readback
   before the label. Keep the guard unchanged through canary release.
   This fence is **not implemented or live-validated**; keep activation blocked
   until its source, tests, backup, outage, and recovery gates are reviewed.

   A temporary distinct Node name is also not an admitted fallback. The
   kubelet's [`system:node:<name>` identity](https://kubernetes.io/docs/reference/access-authn-authz/node/)
   must match the new name, and no validated Talos v1.11.3 no-wipe credential,
   rejoin, and old-Node retirement path is documented. Deluge, Radarr, Sonarr,
   and Bazarr still have [local `hostPath` PVs](storage-nfs.md) with affinity
   to the current hostname on Talos EPHEMERAL storage. Resolve those identity
   and data recovery gates in a separate reviewed design before proposing a
   rename.

No stage above authorizes the firewall or Traefik. A shared-node Traefik move
needs a guard that installs default-drop on its Pod interface before the
container starts, survives kube-router loss, and ties openings to exact Pod
identity so IP reuse cannot inherit access. A CNI attachment hook with an
independent policy controller is a candidate, not implemented here. Talos
[host ingress rules](https://docs.siderolabs.com/talos/v1.14/networking/ingress-firewall)
do not supply this Pod boundary, and kube-router starts its full policy sync
asynchronously. Prove cold boot, image-cache miss, enforcer crash/restart,
policy deletion, Pod replacement/IP reuse, and same-node, cross-node, and
host-origin bypass negatives before placement. If any gate fails, leave
Traefik on its current node and restore paused workloads through reviewed
GitOps/Terragrunt changes, then verify local PV startup and backup schedules.

Only after an existing worker is empty of unrelated Pods, retarget and validate
the canary source, then run the protected baseline, admission, fixture-first
pull, enforcement, and traffic gates. Before placing Traefik there, prove a
persistent fail-closed boundary through cold boot, image-cache miss, and
enforcer stop/restart: [kube-router v2.11.1](https://github.com/cloudnativelabs/kube-router/blob/v2.11.1/pkg/controllers/netpol/npc_iptables.go)
can report healthy before async policy sync and clear its tail chain during
restart. Use `surge: 0` and
`unavailable: 1` for any single-node Traefik move, with a documented ingress
outage. The legacy Istio/Octelium ClusterIP bypass must be retired after
caller acceptance and negative probes. Keep enforcement disabled if any
capacity, identity, policy, lifecycle, or bypass gate fails.

After fixture qualification, use the protected firewall cleanup and canary
release paths to remove only owned rules, label, and `NoSchedule` taint. Restore
`zimaboard-0` dataplane eligibility through a reviewed Terragrunt plan, then
verify native Octelium endpoints, the 29 affected Services, media local PV
startup, monitoring, and backup schedules before ending the outage. Fixture
success alone does not authorize broad enforcement or a Traefik move.

The three Cordium Genesis policies have a [read-only expected-spec fixture](https://github.com/Stuhlmuller/homelab/blob/830a6d7716d8e2bc0d48c44c028949ef52dcf649/clusters/homelab/apps/cordium-bootstrap/generated-networkpolicies.json)
for `cordium/ws-main`, `octelium/cordium-nocturne`, and
`octelium/cordium-rscserver`. Their complete specs match the live read-only
recheck and the constructors in pinned [Cordium v0.12.7](https://github.com/octelium/cordium/tree/e12b0b16d5fe94716e414fca7cfdc10b21014f2c/cluster/genesis/genesis).
Pass this fixture as an additional `--render` input when auditing Cordium and
Octelium; it is not applied by Kustomize. `ws-main` still allows every port to
public IPv4/IPv6 ranges after private-range exclusions, so its strict broad
egress finding and canary traffic review remain open.

Four Octelium Genesis policies have a separate [v0.35.0 expected-spec fixture](https://github.com/Stuhlmuller/homelab/blob/830a6d7716d8e2bc0d48c44c028949ef52dcf649/clusters/homelab/apps/octelium/generated-networkpolicies.json)
based on the pinned [constructors](https://github.com/octelium/octelium/tree/5e4eb3e36911ba4f66f5f43df2cc4b264211c4ce/cluster/genesis/genesis/components).
Their complete specs matched a fresh read-only live check on October 20.
Pass that fixture as another `--render` input; it is not a deployed owner.
`octelium/svc-upstream` still allows all ports to public IPv4/IPv6 ranges,
so source binding does not qualify its traffic.

The pinned [Cordium constructor](https://github.com/octelium/cordium/blob/e12b0b16d5fe94716e414fca7cfdc10b21014f2c/cluster/genesis/genesis/ws_init.go#L254-L345)
and [non-dev Genesis write](https://github.com/octelium/cordium/blob/e12b0b16d5fe94716e414fca7cfdc10b21014f2c/cluster/genesis/genesis/ws_init.go#L64-L71),
plus [Octelium's constructor and unconditional install](https://github.com/octelium/octelium/blob/5e4eb3e36911ba4f66f5f43df2cc4b264211c4ce/cluster/genesis/genesis/components/common.go#L237-L325),
expose no public-egress setting: each constructs the all-port public rule in
code. An additive NetworkPolicy cannot revoke an existing allow. A reviewed
upstream change or fork must rebuild and pin both generators, refresh the
expected-spec fixtures from their actual renders, and qualify required
destinations and private-range denial on the isolated canary before strict
enforcement.

The ten Octelium Enterprise Genesis policies have a separate [v0.22.0
expected-spec fixture](https://github.com/Stuhlmuller/homelab/blob/830a6d7716d8e2bc0d48c44c028949ef52dcf649/clusters/homelab/apps/octelium-enterprise/generated-networkpolicies.json)
derived from the pinned [constructors](https://github.com/octelium/octelium-ee/tree/0e9368283420e17847879a58dc7f354b656ef3c3/cluster/genesis/genesis/components).
Their complete specs matched current live policies on October 20. Pass this
fixture as another `--render` input; it does not deploy or qualify their
ingress traffic. All 17 generated policies now have source-reviewed fixtures,
but Flannel still provides no NetworkPolicy enforcement and canary qualification
remains open.

The source policies now limit cloudflared's private egress to the two routed
Istio gateways and Octelium ingress dataplane, Harbor metrics ingress to the
Prometheus Pod, and Harbor/Mastodon gateway ingress to the Istio gateway Pod.
Mastodon's ambient namespace also allows gateway-origin HBONE on TCP/15008;
Istio [requires that destination port](https://github.com/istio/istio.io/blob/release-1.27/content/en/docs/ambient/usage/networkpolicy/index.md)
before traffic can reach its application ports.
Before enforcement, recheck live Service selectors, EndpointSlices and Pod labels,
then prove these paths on the isolated canary, including ambient HBONE and Service
translation and kubelet health probes. Mastodon's web and streaming Pods were
absent at source review, so their allowed path also needs a live canary proof.

Before making policies effective, finish owner/render review, publish every
fixture and controller image, admit a tainted node with measured memory and
local storage, and prove allowed and denied traffic plus restart, API-loss,
IP-reuse and reboot behavior on that node. Preserve DNS, API, mesh HBONE,
webhook, NFS and recovery access. A candidate fixture's narrow deny result
does not make the stock Enterprise agent's broad public TCP/443 egress a
domain allowlist. Follow the [canary and cleanup runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/platform/network-policy/README.md)
before expanding enforcement; deleting the DaemonSet alone may leave firewall
rules behind.

Nine [source-owned DNS policies](../evidence/openclaw-enterprise-policy-review.json)
require CoreDNS Pods labeled `k8s-app=kube-dns` in `kube-system`; six were
narrowed in this review. Changing the `kube-dns` Service selector or CoreDNS
Pod labels requires updating all nine policies together, then proving TCP and
UDP 53 through the Service on the
isolated canary before firewall enforcement.

### Application egress policy overlays

For a namespace admitted to the workload egress rollout, set its actual
`namespace` in the application Kustomization and compose
`../../components/workload-egress`. The component instates namespace-wide
egress isolation. An application that needs cluster DNS sets
`homelab.stuhlmuller.dev/egress-dns: "true"` on its Pod template. The shared
grant selects the CoreDNS Pods in `kube-system` on both UDP and TCP port 53.

Keep the remaining grants in the application overlay. Use the application's
Pod labels as the source selector and the exact destination Pod and namespace
labels, protocol, and port. For example, a client can use this policy in its
own namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: client-egress-to-api
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: client
  policyTypes: [Egress]
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: dependency
          podSelector:
            matchLabels:
              app.kubernetes.io/name: api
      ports:
        - protocol: TCP
          port: 8080
```

Audit all existing policies selecting those Pods. Kubernetes combines grants
additively, so a broad rule can undo the intended restriction. Account for
mesh, Kubernetes API, and other dependencies before enrolling the namespace.
Current overlays gain this policy only when they explicitly include the
component. Use the existing protected NetworkPolicy qualification path to
verify the dataplane first. For each first application namespace, validate
DNS, the declared dependency, and a healthy but undeclared destination from
the intended workload before extending the rollout. Revert the enrollment
through GitOps if an application dependency fails. Inventory host-network
Pods and secondary Multus attachments through their respective dataplanes.
Node-originated Harbor image pulls have a separate Talos runtime control.
