---
type: reference
title: "Tailscale And Traefik Ingress"
description: "Private applications keep their `*.stinkyboi.com` hostnames through"
tags: ['runbook', 'operations']
verified:
  - by: openwiki/0.7.0
    at: "2026-12-18T00:00:00.000Z"
---


# Tailscale And Traefik Ingress

Private applications keep their `*.stinkyboi.com` hostnames through
Traefik on Tailscale. Four path-limited callbacks use Funnel. The
[shared Cloudflare connector](../clusters/homelab/apps/public-tunnel/README.md)
continues to serve its separately configured public routes.

The [ordered cutover](../clusters/homelab/apps/traefik/CUTOVER.md) records the
DNS, CI and native transport transitions. The old Octelium and Cordium
control routes were withdrawn. The
[retirement record](https://github.com/Stuhlmuller/homelab/issues/2307) tracks
remaining cleanup and retained recovery data.

## Tailscale proxy image migration

The [proxy chart](../clusters/homelab/apps/tailscale/proxyclasses/templates/proxyclasses.yaml)
provides an opt-in `harbor-proxy` class for standard Tailscale proxies.
It reuses the operator proxy digest for both the main and init containers.
The kubelet uses the existing scoped Docker Hub proxy reader. An exact
cached image remains usable during registry recovery.

Before assigning the class to a parent, require a Ready ProxyClass and
ExternalSecret and verify the exact digest through Harbor on eligible nodes.
Move one parent at a time. Preserve placement, routes, Tailscale device
identity and the existing access boundary. Verify the new Pod image IDs,
its Cilium endpoint and application traffic before continuing. Restore the
previous parent selection on regression. Leave DNS, signer and CI proxies
on their dedicated classes.

The Bulldozer and Policy Bot callbacks use this class. Keep an inactive
backend at zero replicas. Its callback has no serving endpoints, so a
gateway error is expected until activation. Compare the Funnel device and
route before and after reconciliation. Use read-only HTTP requests to
check that only the callback path reaches the application. Avoid webhook
redelivery because it can trigger a merge.

The private Traefik Service selects the class with the
[Tailscale Service annotation](https://tailscale.com/docs/kubernetes-operator/concepts/proxyclass).
Keep its device, hostname, approved tags, DNS names, ports and load balancer
class unchanged. Use direct LAN access for recovery. After replacement,
verify both DNS routes, the private UI and an authenticated Harbor pull.
The node registry path uses its dedicated listener during maintenance.

The subnet router and exit node share one Connector. Its `spec.proxyClass`
selects the Harbor images without changing the advertised routes. Before
restarting it, verify authenticated Kubernetes and Talos access directly
over the LAN. Keep that recovery path open. After restart, compare the
device identity, approved routes and both container digests. Verify the
protected route check before starting node maintenance. If the device or
routes differ, stop and restore the prior Connector through reviewed Git.
Preserve the operator state and route approvals.

## Mastodon declaration

Mastodon browser and native clients use `mastodon.stinkyboi.com` through
split DNS and private Traefik on the tailnet. Traefik forwards to the existing
Istio HTTPS gateway for the web/streaming split, with no Octelium hop.
The retained public Cloudflare Tunnel exposes only the federation/media
allowlist; login, APIs and all other paths return 404 outside the tailnet.
Keep its public CNAME for remote-server discovery. Mastodon is excluded from
the fixed public-DNS retirement inventory.
See the [current Mastodon operator guidance](../openwiki/workloads/inventory.md#mastodon)
for release prerequisites and database recovery.

## DNS proxy placement

The [proxy classes](../clusters/homelab/apps/tailscale/proxyclasses/templates/proxyclasses.yaml)
for `tailnet-dns` and `adguard-dns` use the operator's shared Tailscale image
digest through Harbor for both the init and proxy containers. Each class
reserves 20m CPU and 80 MiB on the larger nodes. Required hostname
anti-affinity separates each resolver's primary and secondary proxies using
the operator's Service ownership labels. A class alone creates no proxy and
changes no resolver. The two resolvers have different duties. Keep global
AdGuard DNS separate from the restricted private zone.

For each resolver, first check that its class is Ready. Create the secondary
Service with the same backend and TCP/UDP ports, a distinct tailnet name and
the matching `tailscale.com/proxy-class` label. Check the exact Service UID,
proxy placement, image IDs, peer identity and both DNS transports before
adding its address to the corresponding nameserver list. Verify from a
connected client, including private answers, filtering and public lookups.
Only after proving independent resolution may the original proxy move.
Change one endpoint at a time. If validation fails, keep the original
nameserver in service and remove the unverified address before withdrawing
its proxy. Never remove a class still referenced by a Service.

The primary gateway uses a [Service annotation](../clusters/homelab/platform/tailnet-dns/values.yaml)
for its proxy class. The pinned chart applies custom labels to other objects
too. Preserve the Service, device and published address when moving the
proxy. Compare the original identity, EndpointSlices and direct answers
afterward. On failure keep the verified secondary serving clients and revert
the annotation through GitOps. Never delete the primary Service to move it.

## DNS Model

The separate [tailnet resolver](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/platform/tailnet-dns/README.md)
watches only the approved `traefik-private` Service. Its
`coredns.io/hostname` annotation is paired with explicit HTTPS routes in one
reviewed change. A/AAAA queries for those hosts use the Service's published
Tailscale IPv4; unrelated names and non-address types, including apex mail
records, forward to public DNS. Traefik still owns TLS and route restrictions.
The current ingress is IPv4-only. Keep approved AAAA empty until a reviewed
network change supports it. The resolver has a distinct Tailscale IP and a
`homelab-dns` proxy; never use the ingress IP as the nameserver.

After the DNS image is present in Harbor and the resolver is deployed, inspect
its Service IP and use the [direct resolver verification](#direct-resolver-verification)
procedure below. These representative queries do not cover the full inventory:

```sh
dig @"<DNS_TAILNET_IP>" harbor.stinkyboi.com A +notcp +ignore +time=3 +tries=1 +noall +comments +answer
dig @"<DNS_TAILNET_IP>" harbor.stinkyboi.com A +tcp +time=3 +tries=1 +noall +comments +answer
```

The owner then adds `<DNS_TAILNET_IP>` as one **restricted nameserver for
`stinkyboi.com`** in Tailscale DNS. Enable **Use with exit node** for clients
using an exit node. Keep this a restricted nameserver. Current desired state
lists the approved hostnames and the Enterprise agent wildcard on
[`traefik-private`](../clusters/homelab/apps/traefik/values.yaml). The origin
annotation controls current private answers. The apex uses public DNS.
The [public app DNS cutover](../specs/005-retire-public-app-dns/quickstart.md)
records the earlier fixed retirement inventory and read-only verification.
Current public-record retirement is limited to read-only preparation and
verification until the execution path can complete required private DNS
validation. For an intentionally stopped app, verify matching zero-replica
source and live state in place of a serving HTTP response.
Preserve public apex, mail and DNS-01 records and the active shared connector
names. Recover a failed private resolver or proxy through GitOps.

Inside Kubernetes, [platform DNS](../clusters/homelab/platform/dns/coredns-configmap.yaml)
rewrites `harbor.stinkyboi.com` to
`traefik-private.traefik.svc.cluster.local`. Clients keep the canonical TLS
hostname. Talos image pulls use the separate host-only `10.96.0.50` registry
Service.

## Secondary private resolver

The [secondary Service](../clusters/homelab/platform/tailnet-dns/secondary.yaml)
uses a separate tailnet device, `homelab-dns-secondary`, for the same
k8s-gateway Pods as `homelab-dns`. Only TCP and UDP 53 are exposed. It does
not publish any DNS records or change which nameservers clients use.
Verify that the `tailnet-dns` ProxyClass is Ready before installing it.

Compare ready EndpointSlice target UIDs and ports for both Services.
Confirm separate operator proxy UIDs and nodes, ownership, authorized
device tags and addresses. Run the checks below against each resolver's
own tailnet IP. Record both results before listing a second restricted
nameserver. Leave global AdGuard and existing DNS settings intact if
any check fails. To roll back an unused secondary, revert only its Service
through GitOps and verify the original still resolves over both transports.

## Changing DNS proxy membership

The [operator module](../IaC/terragrunt-catalog/modules/tailscale-access/main.tf)
owns the complete DNS setting. Both global servers must filter through
AdGuard. Both restricted servers must answer the private zone. Clients may
use any configured server. A second proxy protects the network path only.
The two global proxies still depend on a single AdGuard backend.

From a clean, reviewed main checkout, check the Service addresses, proxy
identities, placement and backends as described below. Use the private DNS
checks for both restricted servers. With a private mode-0600 administrator
file outside Git, verify both global servers together.

```sh
nix develop --command python3 -I scripts/adguard-check.py \
  --server '<observed-primary-ip>' --secondary-server '<observed-secondary-ip>' \
  --password-file '<private-admin-file>' --receipt '<new-private-direct-receipt>'
```

Run the operator unit's tests and plan locally. Inspect a fresh encrypted
plan for `tailscale_dns_configuration.homelab`. Compare the prior main
policy with live settings and the exact new policy with the plan. Require
only the intended DNS update, no other drift, unchanged MagicDNS, override,
search paths and exit-node flags. Stop for any unexpected route, grant or
device change. Apply only that reviewed plan. Read back the native settings
and repeat the plan to check for drift.

Repeat direct checks and run the [macOS client check](../specs/20261115-185603-adguard-tailnet-dns/quickstart.md#dns-cutover-and-user-acceptance)
with both server arguments, `--mode client` and a new receipt. Record actual
exit-node coverage. Check private HTTPS from a connected client while each
proxy moves. Keep the other proxy serving and stop after any failed check.

For rollback, verify the surviving endpoints first. Revert the affected
nameserver change through a reviewed PR, plan and apply the inverse change
alone. Confirm client resolution before reverting any Service. Keep all
devices referenced by DNS online during rollback.

## Direct resolver verification

Use a connected, authorized tailnet client with read-only Kubernetes access.
Keep raw device status and private operator evidence outside the repository.
Inspect the `tailnet-dns/tailnet-dns` Service and its ready operator-owned proxy.
Check its `homelab-dns` hostname, `tag:homelab-ingress`, Service/Pod ownership and
published address against the proxy's actual device status and the connected
client's network-map peer. Match stable device ID, numeric NodeID, public key,
name, tag and addresses; require online, unexpired identity. Read-only
`tailscale status --json` on the client and proxy supplies device observations.
Recheck the Service and peer after queries; changed or missing identity invalidates
these results. Do not substitute an ingress address for the DNS Service address.

Read the approved names and expected private A address from the live
`traefik/traefik-private` Service, and compare its annotation/routes with reviewed
source. The resolver IP is the separate DNS Service's observed tailnet IPv4.
Replace the placeholder below with that observed address:

```sh
dns_server="<OBSERVED_DNS_TAILNET_IP>"
approved_names="$(kubectl -n traefik get service traefik-private -o jsonpath='{.metadata.annotations.coredns\.io/hostname}')" || exit 1
test -n "$approved_names" || exit 1
printf '%s\n' "$approved_names" | tr ',' '\n' |
while IFS= read -r name; do
  case "$name" in
    \*.*) name="dns-preflight.${name#*.}" ;;
  esac
  for record_type in A AAAA; do
    dig @"$dns_server" "$name" "$record_type" +notcp +ignore +time=3 +tries=1 +noall +comments +question +answer
    dig @"$dns_server" "$name" "$record_type" +tcp +time=3 +tries=1 +noall +comments +question +answer
  done
done
```

Each query has one attempt and a three-second timeout. Inspect every response:
require `NOERROR`, authoritative `aa`, no recursive `ra` or truncation flag, and
exactly the observed private Traefik IPv4 for A. Current private AAAA responses
must be authoritative NODATA. Wildcard entries use a concrete child. Empty names,
query failure, public fallthrough or an unexpected answer fails verification;
printing output or a successful shell exit alone is not acceptance.

Compare apex MX/TXT and an unrelated public name against an independent public
resolver using the same timeout/retry bounds and both transports. Require matching
status and record sets; public forwarding must retain `ra`. Then verify ordinary
client OS resolution and canonical HTTPS separately. Direct queries do not prove
client DNS adoption, application authentication or service availability.

### Routine route verification

Run `python3 -I scripts/tailscale-private-dns-check.py --check` for an ordinary
read-only mesh route check. During a reviewed capacity pause,
Traefik can return 502 or 503 for Bazarr, Cleanuparr, Dispatcharr,
Maintainerr, Immich, Radarr or Sonarr. The checker reports a paused backend only
when source and observed Deployment agree on zero replicas, no matching Pods
remain, the route and Service match the app, and the Service owns only empty
EndpointSlices. It checks TLS even during a pause. A paused result
does not certify application health. Public DNS retirement checks still
require the normal backend response.

## AdGuard proxy continuity

The [secondary Service](../clusters/homelab/apps/adguard/secondary.yaml)
routes TCP and UDP port 53 to the same single AdGuard writer. It protects
against loss of a proxy host only. The admin port stays cluster-only.
Check both paths before changing the global resolver list.

```bash
kubectl -n automation get svc adguard-dns adguard-dns-secondary
kubectl -n automation get endpointslice -l 'kubernetes.io/service-name in (adguard-dns,adguard-dns-secondary)'
kubectl -n tailscale get pods -l 'tailscale.com/parent-resource in (adguard-dns,adguard-dns-secondary)' -o wide
```

Require identical ready backend UIDs, separate proxy nodes and distinct
tailnet addresses. Query each address over UDP and TCP from a connected
client. Verify public resolution, a filtered domain and private answers.
If either path fails, retain the working primary and keep the secondary
out of client settings until it passes.

## Route Inventory

| Surface | HTTPS host | Backbone |
| --- | --- | --- |
| Application UIs | Approved `*.stinkyboi.com` application names | Private Traefik and application authentication |
| OpenClaw Enterprise native Agent | `agent-<32-hex>.agents.oce.stinkyboi.com` | Private Traefik to the Enterprise API, with Agent permissions checked by the application |
| Legacy OpenClaw | `openclaw.stinkyboi.com` | Retained private route to the suspended legacy Service |
| CI Kubernetes | `homelab-ci-api.tail67beb.ts.net` | Dedicated authenticated ProxyGroup with scoped CI tags and Kubernetes RBAC |
| n8n webhooks | `n8n-webhook.tail67beb.ts.net` | Path-limited Funnel callbacks |
| Policy Bot webhook | `policy-bot-hook.tail67beb.ts.net` | Funnel GitHub App callback |
| Bulldozer webhook | `bulldozer-hook.tail67beb.ts.net` | Funnel GitHub App callback |
| Codex Signer webhook | `codex-signer.tail67beb.ts.net` | Funnel POST to `/webhooks/tailscale` |
| Shared public connector | Configured hostnames in the [Cloudflare ingress map](../clusters/homelab/apps/public-tunnel/configmap.yaml) | Scoped Mastodon federation, Fleet, retained Cloudflare callbacks, and other separately declared origins |

[`routes.yaml`](../clusters/homelab/apps/traefik/route-config/routes.yaml) owns
the explicit Traefik entrypoints, hosts and backends. Both overlays generate
route ConfigMaps from `route-config/`. Checkout-based tools can use the
top-level symlinks for `routes.yaml` and `tls.yaml`.

The [private certificate](../clusters/homelab/apps/traefik/certificate.yaml)
covers the apex, `*.stinkyboi.com` and `*.agents.oce.stinkyboi.com`.
Certificate coverage and routing are separate declarations. AFFiNE, Langfuse,
and NOFX keep their own application authentication. Bazarr uses the
private route as its network boundary, as does the [kagent UI](kagent.md). Prometheus has no ingress.

The shared Istio gateway and legacy application VirtualServices remain for
their declared paths. Private Traefik routes directly to application Services
and uses the existing Istio HTTPS gateway for Mastodon's web and streaming
traffic.

## Tailnet Exit Node And LAN Route

### Codex service destinations

The [operator policy](../scripts/config/tailscale-policy.json) grants apply
TCP 50000 to four named Talos hosts. Plan and apply reach
`svc:homelab-ci-api` over TCP 443. The original operator proxy remains
authorized during rollback verification. Jobs never select it automatically. Apply keeps ingress HTTPS and TCP/UDP DNS.
Cordium keeps ingress HTTPS. Preserve approved member destinations and existing subnet,
exit-node and service approvals.

The [inactive policy fragments](../scripts/config/tailscale-policy-staged.json)
preserve the broader named-host proposal from #1878 and the hosted Renovate
relay from #2127, including their separate tests. Neither was present in the
operator's live policy at review. Terragrunt reads only the operator policy.
Do not concatenate the fragments into it. Enabling either requires a separate
review of destinations, tests and effective access. The ingress canary signer
and host approval checks must continue to reject the production policy.

### Prepared CI API Service policy

The [source policy](../scripts/config/tailscale-policy.json) prepares
`svc:homelab-ci-api` for a separate authenticated Kubernetes API ProxyGroup.
The only new grant gives the plan/apply tags `tcp:443` to that Service. The
operator owns `tag:homelab-ci-api`. Only devices with that tag automatically
receive host approval for `svc:homelab-ci-api`. This approves no other Service,
subnet route or exit node. No CI grant targets the raw proxy-device tag.
An all-destination member grant also reaches new Services and their raw
devices. The explicit member list preserves member-owned devices, the current
non-proxy tags, the approved LAN and exit-node internet access. It excludes
the dedicated proxy tag and Service. New destinations need separate review.
Use authenticated proxy mode and retain Kubernetes RBAC.

Before applying a change to this list, compare all authorized device tags,
approved routes and Services with the intended coverage. Run the native
policy evaluator with private test cases for each device owner. Include every
current device address, the DNS and private ingress tags, the operator, LAN
hosts and both IP families through the exit node. Require denials for the
dedicated Service and device TCP 443. Never publish the test identities or
device list. Stop on any unexpected change to existing access. For rollback
keep the new proxy offline and restore the prior effective policy through
the operator unit.
The policy removes `tag:ci`, `tag:k8s` and `tag:k8s-operator` as sources of the
all-destination grant. Native policy evaluation showed that those machines
would otherwise inherit access to both the Service and raw proxy devices.
Routing approvals do not require general access initiated by the router.

Before enforcement, inventory current owners of all three tags and verify
that no required connections originate from them on the tailnet. Add exact
destinations through review if any do. Confirm direct authenticated LAN
access, the old API endpoint, subnet route, DNS, private HTTPS and the
operator reconciliation baseline. Repeat those checks after applying and
before enrolling a proxy. Keep an independently verified copy of the prior
policy private for rollback. If critical service checks regress, restore that
exact policy through the operator unit and verify recovery. Reverting to the
previous Git file alone could activate unrelated grants.

[Pinned operator v1.102.3](https://github.com/tailscale/tailscale/blob/53a0d659afa51835dd7a9283873cca44261454f8/cmd/k8s-operator/api-server-proxy-pg.go)
uses `spec.kubeAPIServer.hostname: homelab-ci-api` to select that Service name.
Set `spec.tags: [tag:homelab-ci-api]` explicitly before device enrollment.
These tags replace the general `tag:k8s` default on both devices and Service.
Enrolled device tags cannot be changed through the ProxyGroup. Exact
[Service-host approval and Service grants](https://tailscale.com/docs/features/tailscale-services#configure-service-access)
are native policy features. Granting the tag would also expose raw
devices carrying that tag.

Before creating the ProxyGroup, deliver this policy through the existing
operator unit. Inspect the full plan for drift. Require a reviewed, encrypted
execution plan containing only the ACL resource and the verified policy diff.
Never include unrelated DNS, identity, key or settings changes.
The operator creates and owns the Service. Native policy tests cover TCP 443, denied UDP
443/other ports, raw proxy-device access, unrelated CI identities and the new
proxy identity's lack of LAN/DNS/ingress authority. Run the offline tests from the repository root.

```sh
nix develop --command python3 -I scripts/ci/tailscale-access-check-test.py
```

Offline assertions do not validate the live policy evaluator or prove Service
availability. Protected policy validation must accept the staged rules before
activation. Keep the old authenticated endpoint serving throughout Service
enrollment, signing and authenticated plan/apply plus plan write-denial tests.
Endpoint cutover and operator relocation require separate delivery and
continuity evidence. To abandon preparation, revert the new tag, exact
auto-approver, grant and associated policy tests through the same protected
path. After activation, first restore/verify the old endpoint and remove all
new-Service consumers before reverting. Retain enrolled devices and state
until their rollback requirements are resolved.

### Subnet router

The `tailscale` Argo CD Application owns the operator and
`homelab-exit-node` Connector. It advertises `10.1.0.0/24` and exit-node routing
with `tag:k8s`. Keep it for remote Talos/LAN access. The provider-owned complete
policy in `scripts/config/tailscale-policy.json` owns approvals and tag grants;
use the [Tailscale operator unit](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/IaC/terragrunt-catalog/modules/tailscale-access/README.md) for
reviewed policy changes instead of editing the admin console.

```sh
kubectl get connector homelab-exit-node
kubectl wait connector homelab-exit-node --for=condition=ConnectorReady=true --timeout=5m
kubectl -n tailscale get deployment,statefulset,pod
```

The Connector must be ready and advertise the declared subnet. Verify LAN
reachability and HTTPS egress from a connected client. The Istio gateway remains
ClusterIP; Traefik owns the private application Tailscale LoadBalancer.

## Policy Bot Webhook Callback

The public Funnel route permits exactly `/api/github/hook` on
`policy-bot-hook.tail67beb.ts.net`. Policy Bot verifies GitHub's webhook HMAC
using its existing secret contract. Its UI, OAuth callback, details, and assets
stay at the private `policy-bot.stinkyboi.com` application host. Callback root
and admin requests must fail from outside the mesh.

After independent Funnel acceptance, use `scripts/policy-bot-webhook.py` to
preview and migrate the existing GitHub App webhook. Preserve its secret and
save the cutover receipt; require a fresh naturally occurring successful signed
delivery. Keep the old callback route until that check passes. The helper's
non-executing GET preflight expects the POST-only hook's `404` with a valid
backend request ID, and the root's `404` without one. It verifies routing rather
than HMAC; see [Policy Bot's pinned behavior](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/policy-bot/README.md#validation).

## n8n Webhook Callback

The `n8n-webhook` Ingress selects the [Harbor proxy class](#tailscale-proxy-image-migration).
Confirm the device identity and hostname survive proxy replacement. Check
root and editor denial and use a read-only routing check for the webhook
listener. Changing proxy image delivery requires no n8n restart or webhook
registration.

The public Funnel route permits `/webhook`, `/webhook-test`, `/webhook-waiting`,
and their slash-separated descendants on `n8n-webhook.tail67beb.ts.net`,
except the temporarily contained Emergency Bot path
`/webhook/7d4342d3-103b-437a-a941-811a75dacb2f`. That hook returns edge
404; other webhook IDs remain routed.
Authentication or signing remains workflow-specific. The editor, REST API,
assets, and root stay at private `n8n.stinkyboi.com`.

Set `N8N_WEBHOOK_URL` to `https://n8n-webhook.tail67beb.ts.net/` after Funnel
is ready. This sets the production and test callback base, and n8n can
re-register hooks during startup.

Keep the Emergency repository hook configured on Funnel and its unsigned
callback path blocked. Follow the
[reviewed signed replacement prerequisites](../openwiki/runbooks/tailnet-ingress.md#pending-n8n-signed-emergency-callback)
and verify fresh signed delivery and workflow execution before retiring the
old Emergency hook. Retain the old callback routes until the affected
callbacks pass their acceptance checks.

The [October 25 cutover record](../specs/005-retire-public-app-dns/tasks.md)
records retirement of the Codex Review Helper hook. Keep its ID and callback
path absent from the GitHub registration inventory and its workflow unpublished.

## Fleet And Future Public Routes

Fleet's private Traefik route denies first-admin setup. The internal
bootstrap Job owns the first account. The shared public connector retains
its separate Fleet route for device check-in. Fleet authenticates its users
and devices on each supported path. Verify check-in after routing changes.

Future public routes require a reviewed callback purpose, exact paths,
authentication/signature contract, exposed-data assessment, and rollback path.
They must use the isolated Funnel listener; application Host headers cannot
select private routers there. No Fleet route binds to Funnel.

## Harbor OCI clients

Private `harbor.stinkyboi.com` routes directly through Traefik to Harbor.
Authorization headers pass unchanged; Harbor enforces registry credentials and
keeps self-registration disabled. Internal Pod DNS reaches `traefik-private`;
Talos pulls use the restricted registry listener. Private image and chart
publishers verify the apply identity, reach Kubernetes through the Tailscale
dedicated API proxy, and open a reviewed TLS loopback port-forward to
`traefik-private`. Public mirror jobs use direct Harbor HTTPS over the tailnet.
See the [publishing runbook](harbor-image-mirroring.md).

## AdGuard proxy maintenance

The [primary Service](../clusters/homelab/apps/adguard/service.yaml)
uses the same `adguard-dns` class as its secondary. Preserve both devices
and keep the secondary online during maintenance. Recheck published
addresses, filtering and public answers after any operator rollout. If the
primary fails, keep the verified secondary online and revert the class
label through GitOps. A DNS proxy move requires no change to the backend
Deployment, administrator route or persistent data.

## Acceptance And Rollback

Verify the affected private hosts, Fleet check-in, per-node Harbor pulls,
CI identity and admission checks, and delivery on changed callbacks. Keep
the scope of each live check tied to the corresponding route. Restore
repository-owned desired state through a reviewed change. See the
[application rollback guide](rollback-argocd-apps.md#persistent-data)
before changing n8n or Policy Bot callback exposure. Retain
Octelium and Cordium recovery data under the separate retirement
contract.
