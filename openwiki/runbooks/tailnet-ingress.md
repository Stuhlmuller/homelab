---
type: runbook
title: "Tailnet And App Ingress"
description: "Private ingress with per-app Tailscale machines and Kubernetes Gateway API, existing Traefik routes, and reviewed Funnel callbacks."
tags: [runbook, networking, ingress]
sources:
  - id: openwiki-source-43413ec2068dd0ec052c1fea
    resource: repo://clusters/homelab/apps/argocd-image-updater/proxy-readers-externalsecrets.yaml
  - id: openwiki-source-ab862fd0442e2a715e79720f
    resource: repo://clusters/homelab/apps/maintainerr/httproute.yaml
  - id: openwiki-source-7644a3926ea60bd8d6fb8efb
    resource: repo://clusters/homelab/apps/maintainerr/kustomization.yaml
  - id: openwiki-source-a953c7d60cd7a8fdea7b14bd
    resource: repo://clusters/homelab/apps/mastodon/networkpolicy.yaml
  - id: openwiki-source-5eb041b69ecfffa36cf7ffbb
    resource: repo://clusters/homelab/apps/n8n/values.yaml
  - id: openwiki-source-d190dbce4c50934f34b78ce1
    resource: repo://clusters/homelab/apps/nofx/networkpolicy.yaml
  - id: openwiki-source-5d0a4d0100c5ee816f7e2425
    resource: repo://clusters/homelab/apps/openclaw/httproute.yaml
  - id: openwiki-source-cdd2c3f7d907288bec4257d4
    resource: repo://clusters/homelab/apps/openclaw/kustomization.yaml
  - id: openwiki-source-f6c097fc7c1bcd916f1799e6
    resource: repo://clusters/homelab/apps/public-tunnel/configmap.yaml
  - id: openwiki-source-c728e68797517895d00bd9f9
    resource: repo://clusters/homelab/apps/renovate/cronjob.yaml
  - id: openwiki-source-b705f2a3a43747a6c1922803
    resource: repo://clusters/homelab/apps/seerr/httproute.yaml
  - id: openwiki-source-694e02de5212071ec30b5e9f
    resource: repo://clusters/homelab/apps/seerr/networkpolicy.yaml
  - id: openwiki-source-1ab63006818d653aed251f6d
    resource: repo://clusters/homelab/apps/traefik/authorizationpolicy.yaml
  - id: openwiki-source-965a3fb025453f8408c5feb1
    resource: repo://clusters/homelab/apps/traefik/proxy-ingress.yaml
  - id: openwiki-source-525dc48d8fcc6d9dc8800af0
    resource: repo://clusters/homelab/apps/traefik/route-config/routes.yaml
  - id: openwiki-source-cc574ebd8a3bf817cd4a4c4b
    resource: repo://clusters/homelab/apps/traefik/values.yaml
  - id: openwiki-source-30962d32568a24f5b4cfbc51
    resource: repo://clusters/homelab/apps/uptime-kuma/authorizationpolicy.yaml
  - id: openwiki-source-61e798cf947b9a3a35e82b26
    resource: repo://clusters/homelab/apps/uptime-kuma/networkpolicy.yaml
  - id: openwiki-source-e2b73f9496baa9378d8f8ac3
    resource: repo://clusters/homelab/components/portable-gateway/kustomization.yaml
  - id: openwiki-source-30703fd1ee18fa73b9d07dc5
    resource: repo://clusters/homelab/components/publish-gateway/kustomization.yaml
  - id: openwiki-source-c071f0a75793c76e7f880496
    resource: repo://clusters/homelab/platform/dns/coredns-configmap.yaml
  - id: openwiki-source-849d359e3ab38b880496cf00
    resource: repo://clusters/homelab/platform/image-policy/images.json
  - id: openwiki-source-3da7bf28133d942adad8247a
    resource: repo://clusters/homelab/platform/tailnet-dns/harbor-reader.yaml
  - id: openwiki-source-bc5501a888006ce5c7f50d55
    resource: repo://clusters/homelab/platform/tailnet-dns/secondary.yaml
  - id: openwiki-source-11b0c1d09769ac6f8cf5b7b0
    resource: repo://clusters/homelab/platform/tailnet-dns/values.yaml
  - id: openwiki-source-39361a18d9768ea863a2c472
    resource: repo://clusters/homelab/talos/patches/harbor-registry-host.yaml
  - id: openwiki-source-421df7c5b165f405b1e593c4
    resource: repo://IaC/homelab/us-west-2/apps/adguard/stack.hcl
  - id: openwiki-source-5468c1818da014a646ad7cc8
    resource: repo://IaC/homelab/us-west-2/apps/platform-storage/stack.hcl
  - id: openwiki-source-7caf2808e7e765d8ee6ecc56
    resource: repo://IaC/homelab/us-west-2/apps/tailnet-dns/stack.hcl
  - id: openwiki-source-c0298bf2a9abe434d64356e2
    resource: repo://IaC/terragrunt-catalog/modules/argocd-application-kubernetes/main.tf
  - id: openwiki-source-4a772b7ab857e16b8d15a723
    resource: repo://IaC/terragrunt-catalog/modules/argocd-application-kubernetes/variables.tf
  - id: openwiki-source-10c0c61cbb86e3690d1b2247
    resource: repo://specs/005-retire-public-app-dns/spec.md
generated: { by: "unknown", at: "2026-12-28T10:35:06.948Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-12-28T19:23:07.357Z
---

# Tailnet And App Ingress

> Fleet has been retired. Its historical routes and device-check-in procedures
> below are not current paths; Fleet's namespace and PVCs are retained for
> possible data recovery.

## Gateway API migration

**Traefik is deprecated for new routes.** Give each user-facing HTTP app
its own Tailscale machine so tailnet grants can target that app directly.
Expose its HTTPS listener through a Tailscale `LoadBalancer` Service. Use
Kubernetes Gateway API with the [Envoy Gateway class](../../clusters/homelab/platform/envoy-gateway/gatewayclass.yaml)
for the `Gateway` listener and an `HTTPRoute` to the app Service.

For existing routes, preserve the HTTPS URL and reviewed Funnel callbacks.
Verify the machine identity, trusted HTTPS and access controls before moving
the app's split DNS record. Keep the Traefik route available for rollback.

### Seerr pilot

The [original pilot](https://github.com/Stuhlmuller/homelab/issues/2883)
closed before cutover. The current [Seerr HTTPRoute](../../clusters/homelab/apps/seerr/httproute.yaml)
binds the dedicated Gateway's HTTPS listener to the Service on TCP 5055.
Verify [proxy identity and mTLS](seerr.md#private-network-policy-and-rollout)
before diagnosing DNS. Check the shared CRDs, controller, Tailscale proxy
and both Cilium directions separately.

For each rollout, confirm the Gateway is Programmed, the HTTPRoute
is Accepted with resolved references, the certificate is Ready, and the
`seerr-tailnet` Service has its own Tailscale machine. From a connected
client, resolve the new machine address and test the existing hostname
against it before changing private DNS:

```sh
curl --fail --show-error --silent --output /dev/null \
  --resolve "seerr.stinkyboi.com:443:${SEERR_TAILNET_IP}" \
  https://seerr.stinkyboi.com/
```

Confirm app behavior from an authorized client and confirm denial from a
client outside the ingress grant. Before rollback, verify that the previous
backend and its access grants still exist. Reverting DNS alone cannot
restore a removed route.

### Recheck stale Envoy availability

If a Gateway still reports `Programmed=False` with `NoResources` after a
proxy recovers, verify its owning Gateway labels, current Deployment
generation, available replicas, Ready endpoints and original HTTPS route.
Stop if traffic fails or a rollout is active. Check the controller logs
for closely spaced status updates during the readiness transition.

On the matching Envoy Deployment, add a temporary annotation with
`kubectl annotate --resource-version` using its current resource version
and an unused key. Leave the Pod template untouched. Check the Deployment
UID and annotation value before removing just that annotation. Verify the
original spec, annotations and Pod UIDs, then require `Programmed=True`,
healthy Argo CD status and a fresh HTTPS response. If the discrepancy
persists, investigate the controller without editing Gateway status.

## Existing ingress paths

The [native ingress retirement](traefik-cutover.md#octelium-native-ingress-retirement)
records the withdrawal of private Octelium and Cordium control names and the
dedicated Istio API gateway. Private application HTTPS uses Traefik on
Tailscale. Fleet's public device check-in path is retired with the Fleet
runtime; enrolled devices can no longer check in.

The [shared public connector](public-tunnel.md)
serves the retained routes with two replicas following the native DNS cutover.
It keeps the existing tunnel identity, Istio origins and route restrictions for
Mastodon federation and the n8n and Policy Bot public webhooks. The
shared Bazel cache runs in `public-tunnel`. The connector map retains the
OpenWiki origin. DNS publication is a separate declaration.
The [connector and cache policies](../../clusters/homelab/apps/public-tunnel/cilium-policy.yaml)
select each origin by workload identity. Public egress covers the global
Cloudflare IPv4 tunnel endpoints on TCP and UDP 7844. Review address
changes and [verify each workload separately](public-tunnel.md#connector-and-cache-policy).

Canonical desired state and validation:
[Traefik README](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/traefik/README.md),
[route inventory](../../clusters/homelab/apps/traefik/route-config/routes.yaml), and
[Tailscale provider foundation](../architecture/secrets-and-identity.md#tailscale-provider-foundation).
The [ingress runbook](../guides/networking-tailnet-ingress.md) covers
application ingress and DNS. For direct Kubernetes and Talos access, see
[operator access](../guides/homelab-onboarding.md#operator-kubernetes-access).

```mermaid
flowchart LR
    Client --> DNS[Separate tailnet DNS proxy]
    DNS -->|Approved A/AAAA| Private
    DNS -->|Other queries| PublicDNS[Public DNS]
    Client[Mesh client] --> Private[Tailscale private proxy]
    Private --> TLS[Traefik private TLS listener]
    TLS --> Apps[Application Services]
    Public[Public callback] --> Funnel[Tailscale Funnel]
    Funnel --> HTTP[Traefik callback listener]
    HTTP --> Hooks[n8n, Policy Bot, Bulldozer, and Codex Signer]
    Nodes[Talos nodes] --> Registry[Traefik registry listener]
    Renovate[Renovate Pod] --> Registry
    Registry --> Harbor[Harbor OCI and token endpoints]
```

Separate listeners prevent public callbacks from selecting private routers.

## Route boundaries

`traefik-private` receives mesh traffic for the existing private custom hostnames;
cert-manager supplies their public-trust TLS certificate. `homelab-ingress` is
the Tailscale device name. Explicit file-provider routes select fixed Services;
Traefik does not discover arbitrary workloads. Fleet's routes have been removed.

During the 2026-10-27 ztunnel bootstrap outage on `zimaboard-0`,
[#1703](https://github.com/Stuhlmuller/homelab/pull/1703) moved the only Traefik
replica to `zimaboard-1`. The Harbor image pull for ztunnel depended on the
registry listener that ztunnel helped serve.
[#1698](https://github.com/Stuhlmuller/homelab/pull/1698) points the Istio
registration at the same ztunnel digest on Docker Hub to break that dependency.
The [Traefik Cilium egress policy](../../clusters/homelab/apps/traefik/cilium-egress.yaml)
selects the running Traefik service account for outbound audit. Its named peers
cover the active route backends and CoreDNS. Ambient backends use TCP
15008, while direct backends use their translated Pod ports. The file provider
loads routes from a mounted ConfigMap and runs with a tokenless Pod, so its
egress policy needs no Kubernetes API grant.

The [Traefik values](../../clusters/homelab/apps/traefik/values.yaml) prefer
nodes labeled `homelab.stuhlmuller.dev/batch-memory=6gi-plus`, leaving the
smallest worker available for Cilium. Two replicas use required hostname
anti-affinity across revisions, with one surge Pod and zero unavailable
Pods. Both read the same projected routes and TLS Secret. Neither runs
ACME or owns a local data store. They share the same Service addresses.
Existing connections can still close during a rollout.

The container's native Kubernetes `preStop.sleep` hook waits ten seconds before
Traefik receives its termination signal. This leaves the process serving while
EndpointSlice and proxy updates remove the terminating backend from rotation.
The Pod's 40-second termination grace includes that wait and preserves the
previous Kubernetes default 30-second shutdown budget afterward. Traefik's
entrypoint shutdown settings remain unchanged. Kubernetes 1.34 makes the sleep
action stable and enabled; no shell or additional image dependency is needed.
See [hook ordering and grace accounting](https://v1-34.docs.kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/)
and [Traefik entrypoint lifecycle](https://doc.traefik.io/traefik/v3.7/reference/install-configuration/entrypoints/).

For acceptance, sample private HTTPS, callbacks and registry traffic throughout
each old Pod's termination, including the ten-second wait and process exit.
Correlate errors with EndpointSlice readiness and termination timestamps;
successful readiness checks before and after deletion do not establish route
continuity. Keep one verified backend serving, count terminating Pods until
they exit, and stop on route errors or failed hooks. If the drain regresses
service, revert the hook and grace period together through a protected PR,
then repeat the route checks. This bounded drain does not preserve every
long-lived connection or qualify node-loss recovery.

Require at least three eligible hosts during updates, with enough room on
distinct hosts for both new replicas during the initial expansion.
Before a placement rollout, confirm ztunnel readiness and room for each `128Mi`,
`50m` Pod plus measured peak usage and the destination's Cilium and batch
reservations. Verify the exact image digest exists in Harbor. A fresh
target-node pull must succeed through the still-Ready old registry backend.
Do not stop or evict that backend first. A failed pull must leave it serving.
Count recovered capacity only after both replicas are Ready off `zimaboard-2`
and the old Pod has terminated. Preference alone does not guarantee placement.

Keep the private, Funnel and registry Service selectors and IPs unchanged.
Require `internalTrafficPolicy: Cluster` on all three and
`externalTrafficPolicy: Cluster` on the private Service; a local-only policy
could strand the Tailscale proxy when its backend moves. DNS watches the private
Service, not individual Pod addresses, so the placement change requires no DNS
or Tailscale device change. During and after overlap, verify Ready
EndpointSlices, canonical TLS, private application sign-in, DNS, callbacks
and a full authenticated Harbor pull through the registry listener.
The readiness probe requires four consecutive successes. Kubelet can
accelerate checks during startup, so this does not provide a fixed delay.
A passing `/ping` verifies only the process. Test each new Pod directly
through a local port-forward using the canonical hostname for TLS and
verify that each Service has both Ready endpoints on distinct nodes.
Keep credentials and pull receipts private. Revert placement through
GitOps on a health regression and keep one backend serving during recovery.

The dedicated OpenClaw Gateway publishes `openclaw.stinkyboi.com` in private
DNS. Keep that hostname off Traefik's Service even while its fallback route
exists. Publishing both returns two addresses and can split traffic.
Maintainerr's hostname also belongs only on its dedicated Gateway Service.
The former Traefik route cannot reach the mesh-protected backend.
The certificate covers the apex and `*.stinkyboi.com`.
The OpenClaw and Maintainerr Envoy containers each request 50m CPU through
the portable gateway component. Both prefer nodes without the Renovate
capacity label to leave space for batch jobs on acer.
After a move, check the Gateway Programmed condition and HTTPS on the
original hostname. Revert the placement change if forwarding fails.

The current single-stack IPv4 Service publishes only `100.99.16.74`; its peer's
IPv6 address has no matching application forwarding rule. The separate resolver
uses the Traefik Service's published IPv4 for approved A answers and returns
authoritative NODATA for approved AAAA; it does not use the peer's other
addresses. See the
[IP-family contract and pinned upstream sources](../guides/networking-tailnet-ingress.md#dns-model).

The four declared Funnel hosts are `n8n-webhook.tail67beb.ts.net`,
`policy-bot-hook.tail67beb.ts.net`, `bulldozer-hook.tail67beb.ts.net`, and
`codex-signer.tail67beb.ts.net`. Codex Signer accepts only POST
`/webhooks/tailscale`. The Tailscale Application owns a small
[`ProxyClass` chart](../../clusters/homelab/apps/tailscale/proxyclasses/Chart.yaml)
that renders the signer and DNS classes alongside the shared proxy class.
Services and Ingresses without an explicit class inherit `harbor-proxy`.
All six classes use the operator's pinned Harbor proxy image for both
containers and supply `harbor-proxy-dockerhub-pull`. Rendering rejects
an upstream repository, invalid digest or missing default class. Keep the
Connector and CI ProxyGroup classes explicit. Verify `PROXY_IMAGE` and
`PROXY_DEFAULT_CLASS` on the operator and compare proxy pod UIDs and tailnet
identities across an operator restart. If Harbor is unavailable, use direct
LAN management access to restore it. Keep automatic upstream fallback disabled.

Signer and DNS pods select the larger
`batch-memory=6gi-plus` pool without pinning a hostname.

Only the [signer Ingress](../../clusters/homelab/apps/traefik/funnel.yaml)
selects `tailscale.com/proxy-class: codex-signer`. Keep the class and its
Application source in place before applying the label. Check
`kubectl get proxyclass codex-signer -o yaml` for `ProxyClassReady=True`
at the current generation and verify its image and selector. The Traefik
tests reject invalid shared digests and check that other callbacks remain on
the shared defaults. Conftest renders the class with those shared values.

Before moving the proxy, confirm the signer Application and backend Service
are absent. If signer authentication becomes active, preserve the working
callback until a separate handoff is verified. Check headroom and a full
pull of the exact Harbor image on each eligible node. Applying the label
restarts the single signer proxy and briefly interrupts its
dormant callback transport. Keep the Ingress, generated StatefulSet and state
Secret intact. Verify its replacement is Ready on a larger node, uses the
class's exact Harbor image, and retains the Ingress hostname and tailnet
identity. Reverting only the label restores the shared proxy defaults through
another restart; do not delete generated resources. The operator, other
proxies, routes and callback access rules remain unchanged.

The [Policy Bot](../../clusters/homelab/apps/policy-bot/networkpolicy.yaml),
[n8n](../../clusters/homelab/apps/n8n/server-networkpolicy.yaml) and
[LiteLLM](../../clusters/homelab/apps/litellm/server-networkpolicy.yaml)
listeners use Cilium to select the source namespace and service account
on the encrypted tunnel. Istio requires mTLS and authorizes the same
principals on ports 8080, 5678 and 4000 respectively. The only separate
ingress grant is the rewritten kubelet probe on each application port.
Policy Bot resolves through CoreDNS and uses HTTPS to GitHub and its API.
LiteLLM uses CoreDNS, its own PostgreSQL service, Langfuse web and HTTPS
to [OpenRouter](../../clusters/homelab/apps/litellm/values.yaml) and the
[AWS Bedrock runtime in Oregon](https://docs.aws.amazon.com/general/latest/gr/bedrock.html).
Route OpenRouter through the
[egress waypoint](../../clusters/homelab/platform/istio-egress/waypoint.yaml).
LiteLLM uses DNS capture and HBONE on TCP 15008 to the
`istio-egress/waypoint` identity. Only the waypoint has direct OpenRouter
HTTPS access. Keep automatic reconciliation enabled with pruning off.

For bootstrap, hold automatic sync and apply the matching CoreDNS and
Istiod grants first. Sync only the namespace,
[Cilium policy](../../clusters/homelab/platform/istio-egress/networkpolicy.yaml)
and Gateway. Match the Harbor proxy digest to ingress during Istio upgrades.
Require a ready proxy, connected xDS and an accepted Gateway before syncing
the authorization policy and then the ServiceEntry. Confirm LiteLLM DNS
capture, successful OpenRouter calls via the waypoint and denial for other
identities. Verify the actual inference connection in Envoy. A running
client may retain an earlier address even after a fresh DNS probe succeeds.
Cycle the gateway Pod if needed and check inference again. Restore sync
after verification. For rollback restore the reviewed direct hostname
grant first, hold sync, withdraw the ServiceEntry and verify direct calls
before stopping the proxy.
If Envoy reports no healthy upstream, compare waypoint DNS proxy denials
and Cilium's FQDN cache with the Pod search list. Allow only the expected
search queries to CoreDNS. Keep the HTTPS grant on the absolute name.
Validate model calls and trace delivery before enforcement. The n8n
workflow destinations still need separate egress qualification.

Hold automatic sync for all affected registrations before merging. Restore
one at a time and check the private application, the controller generation,
the mesh identity and Cilium traffic counters before moving on. Check the
Policy Bot result on the next protected PR. On failure stop and deliver a
reviewed revert for the affected app, retaining the other holds.

n8n accepts the three declared webhook path families. Its `N8N_WEBHOOK_URL`
points both production and temporary test callbacks at Funnel;
`N8N_EDITOR_BASE_URL` keeps the editor
private. Legacy `WEBHOOK_URL` alone leaves test callbacks on the private editor
host in n8n 2.43.7. Refresh the editor and restart the test listener after changing
the callback base. Each GitHub App callback accepts exactly
`/api/github/hook`. Application webhook authentication remains
required. Root/admin paths and spoofed private Host headers fail at the callback
listener. Encoded reserved path characters are rejected on these sensitive routes.

Talos uses a dedicated `10.96.0.50:443` registry Service and host-only DNS patch;
see [Harbor](../operations/harbor-oci.md). It exposes OCI/token paths only, not
Harbor management or unrelated application hosts. Registry port 9443 accepts the four LAN node addresses and their
four exact Cilium host addresses. Check them against the CiliumNode objects
before maintenance. Retired Flannel sources have no grant. Renovate,
the Harbor image signer and the Harbor chart mirror use HBONE to this
listener. [Cilium](../../clusters/homelab/apps/traefik/proxy-ingress.yaml)
checks namespace, service account and Pod labels on TCP 15008.
[Istio](../../clusters/homelab/apps/traefik/authorizationpolicy.yaml)
checks the principal and inner port. Verify that these registry grants
do not expose the private or health listeners.

Hold Traefik and Home Assistant automatic sync before merging the policy
batch. Reconcile one Application at a time without pruning. Install the
[proxy grants](../../clusters/homelab/apps/traefik/proxy-ingress.yaml)
before removing the old transport grants. Match the five live proxy
identities against their parent resources. Only the private Service proxy
can use TCP 8000 and 8443. The four named webhook proxies use TCP 8080.
Verify the private editor, callback root rejection, registry challenge,
both ready endpoints and a real scheduled Renovate lookup. Check a denied
unrelated caller and the next signer run. Restore the previous grants
first if a required route fails, then revert through Git before releasing
the hold. See the [dated failed-pull and node-readiness findings](../operations/harbor-oci.md#private-node-registry-foundation).

## Retained Cloudflare and Istio paths

The shared [Cloudflare connector map](../../clusters/homelab/apps/public-tunnel/configmap.yaml)
selects Istio HTTPS for the retained Mastodon and callback origins, and
direct Services for the configured OpenWiki and Bazel cache origins.
[Harbor nginx](../../clusters/homelab/apps/harbor/nginx-access.yaml)
authorizes the dedicated Envoy and Traefik identities on TCP 8080.
The [Mastodon gateway policy](../../clusters/homelab/apps/mastodon/networkpolicy.yaml)
selects web and streaming Pods but grants no ingress itself. Check all
matching policies, endpoints and application listeners before testing.

### Monitoring listeners

[Grafana](../../clusters/homelab/apps/grafana/authorizationpolicy.yaml)
accepts its Envoy gateway, Traefik, the Istio gateway, Prometheus and
OpenClaw on TCP 3000. [Uptime Kuma](../../clusters/homelab/apps/uptime-kuma/networkpolicy.yaml)
accepts only its Envoy gateway over HBONE. Its
[Istio policy](../../clusters/homelab/apps/uptime-kuma/authorizationpolicy.yaml)
limits that identity to TCP 3001. Kuma probes run inside the container.

Hold both Argo applications before merging. Restore one at a time. Check
the private Grafana health endpoint, database status and Prometheus scrape
before releasing Kuma. Check its dashboard and monitor reconciliation.
Compare the Pod and volume identities and verify the mesh source identity
on each destination. If a check fails, stop and revert the affected policy
through a reviewed PR before releasing the next application.

### Legacy app ingress bypass

## Device authentication

The operator enrolls proxies with their declared hostnames and tags. Verify the
controller-owned resource, online device identity and observed address before
traffic acceptance. A Ready Pod alone does not prove tailnet reachability.
Protected Terragrunt plan and apply jobs enroll using separate GitHub OIDC
identities and verify their Kubernetes access through the Tailscale operator
API proxy. The [CI enrollment runbook](../guides/ci-cd.md#kubernetes-ci-access)
identifies the environment-scoped selectors and their verification. The
[Tailscale provider foundation](../architecture/secrets-and-identity.md#tailscale-provider-foundation)
owns the policy and retains the declared auth keys. No current hosted workflow
consumes the static production key; [Harbor Mirror](../guides/harbor-tailscale-production.md)
uses the production GitHub OIDC identity and shared apply tag.

## Security and rollout gates

Traefik joins ambient and app authorization policies trust its dedicated service
account. Tailscale ACLs govern external mesh access. Flannel does not enforce the
NetworkPolicy manifests: they express intended peers, not current isolation.
Check each workload's current policies before assuming HBONE is available.
For example, the [NOFX maintenance policies](../../clusters/homelab/apps/nofx/networkpolicy.yaml)
supply no ingress or egress grants. A mesh authorization rule alone cannot
establish connectivity.

During the earlier staged CoreDNS switch, Traefik allowed the legacy
Octelium bridge principal on private TLS port 8443. That temporary allowance
was removed with the bridge. Shared application and callback route tests use
the current Traefik identity.

Publish Traefik's reviewed image, adopt policy through the operator Terraform
unit, then register and verify the GitOps resources. Require Ready certificates,
healthy proxies and actual application access from a mesh client before changing
DNS. Preserve current application state and enrollment URLs.
Verify uncached registry pulls separately from each node.

Verify public reachability, negative-path checks and fresh authenticated
delivery after a callback change. Verify the active
[CI proxy and identity contract](../guides/ci-cd.md#kubernetes-ci-access)
when changing API routing or admission. Use reviewed reverts and the owned
DNS/node helpers for rollback.

On October 10, strict-TLS GET checks through external Funnel relay addresses
passed all 20 tested root/admin/private-Host negative cases. This proves those
rejection paths only; authenticated callback delivery and complete traffic
cutover remain separate gates.

### Staged Cilium grants for Tailscale

The [Tailscale Cilium policies](../../clusters/homelab/apps/tailscale/cilium-networkpolicy.yaml)
allow the operator and authenticated CI ProxyGroup to reach CoreDNS and the
Kubernetes API. The private Traefik Service proxy, the four Funnel Ingress
proxies, and the paired AdGuard and tailnet DNS Service proxies can also reach
their own backends on translated Pod ports. Each grant binds the Tailscale
namespace and service account to the workload or the operator's parent labels.

The [Tailscale Service proxy policy](../../clusters/homelab/apps/tailscale/service-proxy-relay-egress.yaml)
grants operator-managed Service proxies access to the
[shared IPv4 relay allowlist](../../clusters/homelab/components/tailscale-relay-egress/kustomization.yaml)
by default. It selects the managed Service proxy identity in the `tailscale`
namespace and allows DERP on TCP 443 and STUN on UDP 3478. Each app still
defines its own backend access and default-deny behavior. Existing
per-proxy relay grants remain in place so those policies can reconcile
independently.

Each parent has one independently reconciled policy. Verify Cilium audit
mode on every agent before applying these two-direction policies. Hold
Tailscale automatic sync during a batch. Reconcile one resource, verify its
endpoint selector and translated traffic, then proceed. Revert the affected
policy through GitOps if its route fails. Preserve the approved Connector
routes and their separate transit policy boundary.

The operator and proxy policies select ingress explicitly with
`fromEntities: [none]`. The default-deny flag alone leaves these endpoints
in egress-only audit. Check for `audit-both` on each selected endpoint before
moving to the next proxy. This rule adds no inbound peers. The
[Cilium policy modes](https://docs.cilium.io/en/stable/security/policy/intro/)
describe how each direction is selected.

```sh
curl -fsS https://controlplane.tailscale.com/derpmap/default |
  jq -r '.Regions[].Nodes[].IPv4' | LC_ALL=C sort -u | shasum -a 256
```

Hold auto-sync before merging. Sync one rendered policy per operation with
pruning disabled. Check the parent identity, route and DNS before advancing.
Roll back only affected policies from a reviewed revert in reverse order.
Check the in-process operator API from an authorized client on a relayed
connection and confirm its Kubernetes RBAC. Exercise the current protected
CI API route separately. Direct roaming peers, relay rotation and exit transit
still need verification. Check registry denial before enforcement.

The [certificate egress patch](../../clusters/homelab/apps/tailscale/certificate-egress.patch.yaml)
allows new TCP 443 connections to addresses learned for the exact Let's
Encrypt production name `acme-v02.api.letsencrypt.org` from the in-process
API proxy, the auth-mode API ProxyGroup, and the four TLS Funnel Ingress
parents. The native Service proxies for private Traefik, AdGuard and split DNS
forward at L4. The exit Connector routes traffic. These paths do not request
Tailscale certificates in the pinned release.

For the six TLS identities, Cilium observes UDP and TCP 53 at the existing
CoreDNS peer without restricting its lookup names. This preserves coordination,
relay and DNS challenge lookups. The only added HTTPS destination is the
exact ACME name. This is DNS-to-IP policy and does not inspect SNI or paths.
[Cilium DNS policy](https://docs.cilium.io/en/stable/security/dns/)

Keep the sync hold and apply one parent policy at a time. For each active
TLS parent confirm CoreDNS returns the ACME name, Cilium learns the answers,
and an ordinary TLS handshake succeeds. Check the served name and expiry
and observe successful renewal at the next due window. A cached certificate
and a valid handshake alone do not prove renewal. Confirm backend and
protected CI traffic as applicable, plus a denied unrelated HTTPS probe.
Preserve the separately managed CI proxy and its activation setting.
If connectivity regresses, revert only the affected parent policy and
recheck its route.

The [exit-node Connector](../../clusters/homelab/apps/tailscale/exit-node-connector.yaml)
has its own selector. Only that parent gets the Talos management port
on local and remote cluster nodes, including the API host. Check the
four-node inventory against the approved route before deployment and whenever
membership changes. Tailscale grants still govern who can use that route.

The management policy does not authorize general LAN or internet transit.
Keep it in audit until both transit paths and dynamic peer connectivity work
with the intended restrictions. A broad HTTPS grant for every proxy would
also permit upstream registries. Verify the Connector separately from
ingress and DNS proxies and preserve the existing advertised routes.

Confirm direct LAN Talos and Kubernetes access before changing enforcement.
Exercise the protected CI API proxy, split DNS and both AdGuard devices,
private TLS ingress, and the declared Funnel callbacks. Confirm the
authorized subnet and exit-node paths separately. Record matching allow and
drop evidence per workload before changing the next one.

The private web and node registry listeners have separate grants. For
kubelet pulls check [registry node identities](traefik-cutover.md#node-pulls-during-cilium-migration).
Successful private web traffic alone cannot prove the node pull path.

## Cutover utilities

Follow the [staged cutover](traefik-cutover.md).
The `tailnet-dns` Application runs a separate CoreDNS/k8s_gateway resolver
over UDP/TCP 53. It watches Services carrying the private DNS approval label.
Each Service's hostname annotation must match the resolver allowlist and the
corresponding HTTPS route. Unmatched address queries and non-address records
go to public resolvers. The selected Gateway or Traefik route owns HTTPS.

The `tailnet-dns` Application uses the `k8s-gateway:4.0.0` chart through
Harbor’s Codeberg proxy. The resolver values select the digest-pinned
`k8s_gateway:1.12.1` Linux amd64 manifest through the same proxy project.
Image Updater polls this tag with the scoped Codeberg reader. During a source
change, keep polling paused until tag discovery and manifest reads each
complete within the promotion service’s 20-second timeout. Verify private DNS with
the resolver labels required by the host firewall. For an isolated test,
use an unmet readiness gate and confirm both Services exclude the test Pod
from ready endpoints before querying it directly. Talos reaches
Harbor through its [private registry host mapping](../guides/harbor-image-mirroring.md#private-talos-registry-route),
independently of the resolver.

Before switching, verify the `harbor-proxy-codeberg-pull` ExternalSecret is
Ready in both `argocd` and `tailnet-dns`, both existing resolver Pods are
Ready, and the live updater ignores all tags. The
[paused source handoff](../guides/argocd-image-updater.md#change-selectors-pause-and-edit-sources)
removes the updater registration only after reconciliation of the pause.
Require the saved plan to retain the existing Application and chart. The
workload uses the reader in its own namespace.

During rollout, keep two Ready resolver replicas and verify the new Pods
use the approved digest on separate nodes. Verify both Service proxies give
the expected private and forwarded answers before reenrolling the updater.
Reenrollment keeps polling paused and uses the Codeberg reader in the updater namespace.
Check the live reader reference and the pinned selector before enabling polling.
Retain the [pinned mirror copy](../../clusters/homelab/platform/image-policy/images.json)
for rollback. If needed, restore the previous repository and its corresponding digest through
the paused handoff and repeat the readiness and DNS checks.

For a chart-only source change, require
a clean comparison with no prune candidates and an encrypted plan that
changes only the first chart source. Apply only this registration. Stop if
the fresh comparison differs from the expected inventory. Once Synced,
record a non-pruning sync with `ApplyOutOfSyncOnly=true`. Expect zero
resource changes. Confirm the chart version, Git revision, original Pod and
Service UIDs and both private and forwarded DNS answers. To roll back,
revert the source through review and repeat the same checks.

Check each proxy's **observed** tailnet IP from an authorized tailnet client:

```sh
dig @"<DNS_TAILNET_IP>" harbor.stinkyboi.com A +notcp +ignore +time=3 +tries=1
dig @"<DNS_TAILNET_IP>" harbor.stinkyboi.com A +tcp +time=3 +tries=1
```

Follow the complete [direct resolver verification](../guides/networking-tailnet-ingress.md#direct-resolver-verification)
for approved names, peer/Service identity and expected private/public answers.

The owner sets that IP as a restricted `stinkyboi.com` nameserver in
Tailscale DNS. Use the current Service annotation for routine checks. The
annotation declares the approved exact hosts.
The apex, unmatched addresses and all non-address records use public DNS.

The [historical public DNS cutover](feature-validation/retire-public-app-dns-cutover.md)
used the fixed 26-name non-apex set, including the former Cordium wildcard.
Follow the [current read-only retirement gate](../guides/networking-tailnet-ingress.md#dns-model)
when investigating any later retirement.
Current recovery restores the resolver and routes through reviewed desired
state. Preserve active public routes, public apex and mail records, and DNS-01
validation. The shared CoreDNS rewrite for Harbor remains.

Clients using a Tailscale exit node need the `stinkyboi.com` split resolver's
`use_with_exit_node` setting in the
[tailnet DNS configuration](../../IaC/terragrunt-catalog/modules/tailscale-access/main.tf).
Without it, the exit node's DNS resolver cannot resolve private app names.
Check on an exit-node client that `sonarr.stinkyboi.com` resolves and HTTPS
loads; repeat with the exit node disabled to isolate this setting.

The [October 25 cutover record](../../specs/005-retire-public-app-dns/tasks.md)
records the move to Funnel for the Emergency Bot repository hook `636944763`
and the completed retirement of the Codex Review Helper hook `589400612`.
The exact-ID retirement preserved the Emergency hook's settings. Keep the
retired helper ID and callback path absent from the registration inventory and
its workflow unpublished.

The current Emergency Bot registration stays on Funnel. Traefik returns edge
404 for the contained unsigned path
`/webhook/7d4342d3-103b-437a-a941-811a75dacb2f`; other n8n webhook paths remain
routed. Preserve the existing settings and keep the unsigned path contained
through the replacement's approved activation and old-hook retirement. Use the
[callback rollback guide](../guides/rollback-argocd-apps.md#persistent-data)
for separately reviewed transport changes.

Policy Bot keeps its existing GitHub App webhook on the approved Funnel URL.
The POST-only hook's safe GET returns HTTP 404 with exactly one valid backend
`X-Request-ID` at `/api/github/hook`. Its unrouted root returns HTTP 404 without
that header. The [delivery check](../guides/networking-tailnet-ingress.md#policy-bot-webhook-callback)
requires the latest matching naturally occurring delivery to succeed with both
a newer ID and timestamp than the private receipt. Policy Bot verifies HMAC in
the application. Keep the existing signing secret and delivery settings.

The [CI access runbook](../guides/ci-cd.md#kubernetes-ci-access) covers
current OIDC enrollment and Kubernetes verification. The public Harbor
mirror retains its separate signed production enrollment key.

The [CI API proxy chart](tailscale-ci-api-proxy.md) runs in the separate
`tailscale-ci-api-proxy` Application. Plan and apply use the authenticated
`homelab-ci-api` ProxyGroup. Verify its current generation and runner access
independently of the operator. Keep its runtime Harbor digest and scoped reader.

Only the operator joins ambient here. It has no inbound Service. Strict mTLS
and an empty Istio allowlist reject inbound mesh traffic alongside Cilium.
Its outbound Kubernetes and Tailscale connections still use native TLS.
Leave forwarding pods outside ambient pending separate tests of tunnel
routing, DNS and the CI identity path. After an operator restart verify
ambient redirection, loaded tailnet state, current ProxyClass conditions,
both DNS pairs and unchanged proxy identities. If reconciliation fails,
revert operator enrollment through review using direct LAN access. Preserve
the dedicated CI proxy and the Harbor defaults.

### Pending n8n signed Emergency callback

The excluded one-time GitHub Trigger conversion overlay has been removed.
The unsigned callback remains contained by Traefik's old-path exclusion.
Before separately approved activation, refresh the workflow inventory, verify
paired off-NAS PostgreSQL/PVC recovery, and confirm repository `Webhooks: write`
on both the GitHub App registration and its installation. After activation,
use the [read-only signed delivery gate](../operations/validation-gates.md#kubernetes-source-checks)
and verify the corresponding workflow execution before retiring the unsigned
hook. Removing the overlay changed no live workflow or callback acceptance.

The [October 10 preflight record](traefik-cutover.md#october-10-ingress-preflight-evidence)
records all 28 canonical private routes passing strict TLS over published IPv4,
including AFFiNE 502 under its then-declared suspension and an OpenClaw 200
response. Those are dated results, not current application readiness. The record
also includes 20 public negative cases, two safe n8n OPTIONS responses and the
corrected PolicyBot GET check.
Traefik AP/NP specs matched reviewed main. Forced ingress IPv6 failed before TLS,
consistent with the single-family Service; this is not IPv6 application acceptance.
Normal-DNS cutover, authenticated user flows and signed callback delivery remain
separate gates.

### Public DNS retirement preflight (2026-10-18)

### Public app DNS retirement (2026-10-25)

The resolver still answered all 29 approved names, and normal macOS DNS
and the original 27 HTTPS migration routes passed. Fleet's enrolled iPhone
checked in after a guarded APNs ping; a Harbor node pulled its reviewed image
without reboot, and native Octelium and Cordium calls passed. Fresh Emergency
Bot and Policy Bot deliveries returned HTTP 200. Emergency deliveries also
intermittently returned HTTP 500 at GitHub's client deadline before and after
retirement. On another timeout, correlate its GitHub delivery timestamp and
status with `ts-n8n-webhook` proxy context-canceled logs and n8n
request-body-aborted logs, then fix latency through reviewed source. The
[cutover tasks](../../specs/005-retire-public-app-dns/tasks.md) record the
receipts and callback follow-up.

See [Validation Gates](../operations/validation-gates.md),
[Secrets And Identity](../architecture/secrets-and-identity.md), and
[Workload Inventory](../workloads/inventory.md).

## AdGuard DNS and private administration

The [AdGuard Deployment](../../clusters/homelab/apps/adguard/deployment.yaml)
pulls the init and DNS images through the Docker Hub proxy. The Python init
image has its own Git pin. Follow [AdGuard image updates and rollback](#adguard-image-updates)
for the DNS container.

[AdGuard](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/adguard/README.md) uses a distinct
operator-owned DNS-only Service, `automation/adguard-dns`, with hostname
`homelab-adguard` and `tag:homelab-ingress`. UDP/TCP 53 is exposed;
administration remains behind private Traefik at `adguard.stinkyboi.com`.
No public administration endpoint is added.

The [AdGuard rules](../../clusters/homelab/apps/adguard/networkpolicy.yaml)
and [private resolver rules](../../clusters/homelab/platform/tailnet-dns/networkpolicy.yaml)
pair each primary and secondary proxy with its parent Service and
ServiceAccount. The shared proxy account alone cannot identify a Service.
Both DNS transports use port 53 on the Service. Private resolver Pods
receive traffic on 1053. AdGuard uses a tokenless account, forwards
private names to that listener and uses the two configured external
resolvers for other queries. The initializer uses CoreDNS, while the
[AdGuard HTTP client](https://github.com/AdguardTeam/AdGuardHome/blob/v0.107.80/internal/home/httpclient.go)
uses the [internal proxy](https://github.com/AdguardTeam/AdGuardHome/blob/v0.107.80/internal/dnsforward/dnsforward.go)
and its configured upstreams to resolve filter downloads. Observe both
DNS paths with Cilium. Allow arbitrary DNS questions on these paths so
forwarding works. Only the configured filter name grants TCP 443.
Cilium learns addresses from DNS and cannot distinguish sites sharing
those addresses at L3/L4.
Keep the DNS backends outside ambient for the non-mesh proxy clients.

The gateway also needs the local Talos resolver. Tailscale publishes the
hostname and IP in separate Service status entries. [k8s_gateway 1.9.0](https://codeberg.org/k8s-gateway/k8s_gateway/src/commit/be4c9948353d8b20816d7391dbafddb7b4ceda46/kubernetes.go#L904-L940)
prefers the IP **per entry** and still looks up a hostname-only entry.
With `dnsPolicy: Default`, this reaches [Talos host DNS](https://github.com/siderolabs/talos/blob/d21101a9970b41f3beeffe5a7f6957351192f233/pkg/machinery/constants/constants.go#L1441).
Only the selected gateway gets local host UDP and TCP 53 for this lookup.
The public forwarders stay separate. Cilium identifies the local host as
a whole, so the rule covers DNS listeners on that node.

During enforcement, check each gateway replica separately. Require an
allowed host DNS verdict during fresh private queries, correct private A
and empty AAAA answers over both transports through all four DNS proxies,
and successful public forwarding. A blocked host query can stall a private
answer even when the gateway health probe passes. Restore audit mode on
the affected endpoint before rolling back the single policy. Keep direct
LAN access and verify all four paths again.

Hold all affected DNS Applications before merging. Apply AdGuard's account and
Cilium rule first, then replace its singleton using Recreate and the
same retained claim. Narrow its Kubernetes policy after the new identity
is ready. Check both proxy addresses over UDP and TCP, filtering, private
answers and the admin route before selecting the private resolver.
Before the first filter refresh, check for a cold Cilium DNS cache for
the filter name. Do not seed it with a separate lookup or clear a node's
shared cache. Require a DNS answer from a configured upstream, a matching
Cilium FQDN entry, an allowed HTTPS connection and an updated filter.
Verify API watches, both forwarders and policy counters. Audit forwarding
alone cannot prove a grant. Restore the affected previous policy before
reverting an identity, and keep independent LAN access during recovery.

Verify the observed Service address, online proxy, both DNS transports, filtering
and authenticated HTTPS administration. Direct checks do not establish ordinary
client DNS behavior. Client acceptance must identify DNS settings, caches and
actual exit-node selection. The administrator-owned DNS policy preserves
MagicDNS, split DNS and search paths. Recovery requires independent control-plane
access. Follow [client setup and blocking limits](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/adguard/README.md#client-setup-and-blocking-limits)
for browser DNS bypasses and domain-filtering limits.

### DNS proxy rollouts

Both DNS pairs use the Docker Hub proxy cache and its namespace pull Secret.
Each secondary DNS Service uses its own `-secondary` ProxyClass. Roll out
the secondary classes first and verify both resolvers before updating the
primary classes. Each pair retains required anti-affinity. Both AdGuard
endpoints share a single backend, so a backend restart can interrupt both.

### AdGuard image updates

The [AdGuard stack](../../IaC/homelab/us-west-2/apps/adguard/stack.hcl) gives
Image Updater ownership of the DNS container. Harbor's Docker Hub proxy
follows [AdGuard's stable `latest` channel](https://github.com/AdguardTeam/AdGuardHome/wiki/Docker),
including major releases. Image Updater writes an immutable digest to
`spec.sources[0].kustomize.images` on the Application. The
[admission policy](../../clusters/homelab/platform/image-policy/adguard.yaml)
requires a digest from the exact Harbor repository before Kubernetes accepts
the Deployment. Git keeps the Python initializer's recovery pin. Its separate
Image Updater registration follows the Docker Hub proxy's `python:alpine`
channel, including major releases. The storage canary shares this channel,
so check the existing observation time before enrollment. Verify the exact
candidate with synthetic configuration, then check public and private DNS
over UDP and TCP on both Service addresses after rollout.

The stack inherits automatic reconciliation. Admission rejects an unresolved
channel, so install the policy and its binding before restoring the writer.
For a fresh enrollment or controlled recovery, follow these steps.

1. Hold AdGuard auto-sync before registration. Confirm direct LAN
   recovery access and an independent DNS path for the window. Both
   Tailscale DNS Services share this one writer. Save the working image
   digest and current DNS policy in private rollback evidence.
3. After platform reconciliation, verify that admission rejects the bare
   channel and accepts the intended immutable image with server dry runs.
   Confirm the existing Pod still appears in the Application's image
   summary. Wait for Image Updater to write the approved digest, then
   confirm the normal Argo render preserves the Python init image, config,
   services and claim. Keep sync held while applying only the Deployment.
   Confirm the old writer has stopped before the replacement mounts the claim.
4. Verify that the Ready DNS container uses the approved digest or its
   verified platform manifest. Run the [AdGuard DNS acceptance procedure](feature-validation/adguard-tailnet-dns-validation.md)
   for both Service addresses and confirm that refresh and registration
   retain the override. Restore automatic sync through the reviewed registration
   once DNS acceptance passes. For a major that requires review or migration,
   hold the workload before releasing the candidate to live service.

If the workload is absent and the Application has no override after a fresh
install or recovery, the updater may skip an image absent from the live summary.
With sync held, seed the approved immutable image as the single Kustomize
override on the current Application using the [guarded write-back recovery](../guides/argocd-image-updater.md#change-selectors-pause-and-edit-sources)
procedure. For rollback, hold sync, pause the updater and restore the previous
verified digest through that same guarded override. Retain the NFS claim and
the current DNS policy until filtering, private lookup and administration pass.
When the writer is unavailable, use the [independent DNS rollback](feature-validation/adguard-tailnet-dns-validation.md#recovery)
to restore the saved tailnet resolver policy.

#### Isolated AdGuard Kubernetes rehearsal

Confirm the rehearsal names, labels and account are unused and no Service
selects the fixture. Create the boundary from `boundary.json` with create-only
semantics. Confirm the default deny matches only the rehearsal label and
Cilium denies both directions for its dedicated account. Verify the existing
production DNS workload remains healthy. Server-dry-run `job.json`, then
create it and wait for `Job/adguard-rehearsal` to complete. Match its image
ID to the verified index or platform digest. Keep logs private.

Require the fixture logs to pass initial startup, same-cache replacement
with the synthetic filter server unavailable, and fresh-cache reconstruction
with the filter server available. Each phase checks the exact stable version,
authenticated administration and IPv4/IPv6 filtering and forwarding over
UDP and TCP. The Job logs must show all three clean shutdowns. The runner
restores a synthetic config copy after deliberately disabling its filter.
It runs a byte-verified copy of the candidate binary without its file
capability. AdGuard binds only pod loopback on DNS port 10053 and HTTP port
3000. The Job exposes no Service and mounts only synthetic configuration
and temporary storage.

This exercise verifies the candidate and synthetic reconstruction. Verify
production SSM-backed initialization, the retained QNAP work claim, private
routing, and the operator's DNS fallback through their own acceptance
procedures. After recording the outcome, remove only the rehearsal Job,
its Pods, ConfigMap, policies and account by recorded UID. Preserve the
namespace, the shared pull reader and all production resources. Treat any missing phase,
timeout, pull error or image mismatch as failed acceptance.
