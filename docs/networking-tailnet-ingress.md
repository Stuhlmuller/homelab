# Tailscale And Traefik Ingress

Application URLs keep their `*.stinkyboi.com` hostnames and move to private
Traefik ingress on Tailscale. Fleet devices must join the mesh. Only n8n
webhooks and Policy Bot's GitHub callback use Funnel. Cordium retains its
Octelium control plane behind private Traefik routes.

The [ordered cutover](../clusters/homelab/apps/traefik/CUTOVER.md) separates
prerequisites before DNS from CI/native transport afterward. Foundation proxies,
TLS, and the provider-owned tailnet policy must pass live acceptance first.
Phase 2a switches internal CoreDNS, additive access policies, and n8n's advertised
Funnel URL, then removes the old public DNS writer and restoration workflow.
Phase 2b switches CI and shared native operator transport only after canonical
DNS/API acceptance. Old native catalog resources, credentials, callback names,
and the Tunnel Deployment remain until the final retirement gate.

## Mastodon declaration

Mastodon browser and native clients use `mastodon.stinkyboi.com` through
split DNS and private Traefik on the tailnet. Traefik forwards to the existing
Istio HTTPS gateway for the web/streaming split, with no Octelium hop.
The retained public Cloudflare Tunnel exposes only the federation/media
allowlist; login, APIs and all other paths return 404 outside the tailnet.
Keep its public CNAME for remote-server discovery. Mastodon is excluded from
the fixed public-DNS retirement inventory.
See the [Mastodon runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/mastodon/README.md).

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
dig @"<DNS_TAILNET_IP>" stinkyboi.com A +notcp +ignore +time=3 +tries=1 +noall +comments +answer
dig @"<DNS_TAILNET_IP>" stinkyboi.com A +tcp +time=3 +tries=1 +noall +comments +answer
```

The owner then adds `<DNS_TAILNET_IP>` as one **restricted nameserver for
`stinkyboi.com`** in Tailscale DNS. Enable **Use with exit node** for clients
using an exit node. Do not set a global nameserver. The resolver keeps private
answers for all 30 current approved names, including the apex. The separate
[public app subdomain cutover](../specs/005-retire-public-app-dns/quickstart.md)
retires A/AAAA/CNAME records for only the 26 approved non-apex names after
ordinary client DNS, HTTPS, native paths, Fleet, Harbor pulls, and callbacks
pass. Current public-retirement procedures are limited to read-only preparation
and verification because the execution path cannot complete required private-DNS
validation; no alternative record-write procedure is provided. Intentionally stopped apps need matching zero-replica source and live
checks in place of a serving HTTP response. Public apex A/MX/TXT and any CAA,
the Cloudflare zone and DNS-01
validation, four legacy public endpoints (`octelium-transport`,
`kubernetes-api-ci`, `n8n-webhook`, and `policy-bot-hook`), and unrelated names
remain. A resolver outage after retirement gives those 26 names no public app fallback;
recover the declared resolver or proxy without republishing addresses.

Inside Kubernetes, `platform-dns` rewrites `octelium-api.stinkyboi.com` and
`harbor.stinkyboi.com` to `traefik-private.traefik.svc.cluster.local`. Clients
retain their original TLS hostname and SNI. Talos node image pulls use the
separate host-only `10.96.0.50` registry Service; verify pulls on every node
before changing Harbor's global DNS.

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
read-only mesh route check. If Dispatcharr returns HTTP 503 during its reviewed
pause, the check reports its verified TLS route and intentionally paused
backend. That result requires matching zero replicas in source and live
state, the declared route and Service, and empty EndpointSlices owned by that
Service. The report indicates routing only. Use the public-retirement
procedure's own checks for DNS record decisions.

## Route Inventory

| Surface | HTTPS host | Backbone |
| --- | --- | --- |
| Application UIs, including Fleet | Existing `*.stinkyboi.com` application names | Tailscale private Traefik listener to Kubernetes Services |
| Octelium control plane for Cordium | Apex, `octelium`, `portal`, `console`, and `octelium-api` names | Private Traefik routes; native API uses HTTP/2 gRPC |
| Cordium workspaces | `*.cordium.stinkyboi.com` | Private Traefik to retained Cordium/Octelium Services |
| OpenClaw Enterprise console and old URL | `console.oce.stinkyboi.com`, `openclaw.stinkyboi.com` | Private Traefik to authenticated Octelium Services; old URL switches at final cutover |
| OpenClaw Enterprise native Agent | `agent-<32-hex>.agents.oce.stinkyboi.com` | Private Traefik to Enterprise API; OCE checks the exact Agent permission |
| Kubernetes for Cordium | Private `kubernetes-api.homelab` Service | Existing restricted Octelium client session |
| CI Kubernetes after phase 2b | `homelab-tailscale-operator.tail67beb.ts.net` | Authenticated operator API proxy with scoped CI tags and Kubernetes RBAC |
| n8n webhooks | `n8n-webhook.tail67beb.ts.net` | Funnel to Traefik's separate callback listener |
| Policy Bot webhook | `policy-bot-hook.tail67beb.ts.net` | Funnel to Traefik's separate callback listener |

[`routes.yaml`](../clusters/homelab/apps/traefik/route-config/routes.yaml) is the
explicit host/backend source. Both Traefik overlays generate route ConfigMaps
from `route-config/`. The top-level `routes.yaml` and `tls.yaml` paths link to
those files for existing checkout-based tools. The file provider does not
discover arbitrary Services.
Traefik's certificate covers the apex, `*.stinkyboi.com`, the Cordium
workspace wildcard, `console.oce.stinkyboi.com`, and `*.agents.oce.stinkyboi.com`. Application authentication remains at each backend;
Tailscale limits network access. AFFiNE native login and Harbor OCI credentials
continue to reach the application unchanged. Prometheus has no ingress.

The shared Istio gateway and old app VirtualServices remain during cutover.
Traefik uses application Services directly, except for Mastodon's existing web/streaming gateway and the retained console
redirect compatibility route. See the [Traefik route boundaries](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/traefik/README.md).
Homepage uses the established dashboard hostname. Its catalog config lists
apps routed through Istio and the Traefik file provider. Homepage also
discovers Kubernetes Ingresses that opt in with its annotations.

## Tailnet Exit Node And LAN Route

### Codex service destinations

The `tag:homelab-ci-apply` devices can reach the homelab ingress, operator,
Funnel hosts, and exit-node connector, plus the named NAS and cluster hosts in
`scripts/config/tailscale-policy.json`. The NAS remains user-owned and untagged;
`homelab-nas` names its Tailscale IP, while `homelab-nas-lan` names its LAN IP.
The cluster host aliases cover the control plane and three workers. These are
explicit destinations so Codex does not receive access to all tailnet members
or the full `10.1.0.0/24` route. Service authentication and Kubernetes RBAC
still apply after network access is allowed.

The grant permits all ports on those named homelab destinations. Review a new
destination's owner and address before adding it, and update the two Tailscale
signing/approval guards and the policy tests with the same change. Check the NAS
alias when replacing the NAS. The `tag:homelab-ci-plan` and
`tag:homelab-ci-cordium` identities keep their existing narrow grants.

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

The public Funnel route permits `/webhook`, `/webhook-test`, `/webhook-waiting`,
and their slash-separated descendants on `n8n-webhook.tail67beb.ts.net`,
except the temporarily contained Emergency Bot path
`/webhook/7d4342d3-103b-437a-a941-811a75dacb2f`. That hook returns edge
404; other webhook IDs remain routed.
Authentication or signing remains workflow-specific. The editor, REST API,
assets, and root stay at private `n8n.stinkyboi.com`.

Phase 2a sets `WEBHOOK_URL` to `https://n8n-webhook.tail67beb.ts.net/` only after
Funnel readiness; n8n can re-register hooks during startup. Keep the Emergency
repository hook configuration on Funnel, but do not claim delivery while its
path is contained. Defer the Emergency delivery and unused Codex Review Helper
retirement gates until a reviewed replacement or rollback restores the path.
Then retire the helper through `scripts/n8n-github-webhooks.py` and require the
retired ID and path to be absent plus fresh Emergency and Policy Bot deliveries;
retain the old callback routes until acceptance.

## Fleet And Future Public Routes

Fleet is private, including device enrollment and MDM. Devices need Tailscale
connectivity. Fleet still authenticates users and devices; Traefik denies the
first-admin setup endpoints, and the existing internal bootstrap Job owns the
first account. Validate device check-in after DNS convergence.

Future public routes require a reviewed callback purpose, exact paths,
authentication/signature contract, exposed-data assessment, and rollback path.
They must use the isolated Funnel listener; application Host headers cannot
select private routers there. No Fleet route binds to Funnel.

## Harbor OCI clients

Private `harbor.stinkyboi.com` routes directly through Traefik to Harbor.
Authorization headers pass unchanged; Harbor enforces registry credentials and
keeps self-registration disabled. Internal Pod DNS reaches `traefik-private`;
Talos pulls use the restricted registry listener. Hosted image publication uses
a reviewed TLS port-forward to `traefik-private`. CI still establishes that
loopback forward through the Octelium Kubernetes API; moving the control plane
is separate. Publish and verify required images before routing changes.

## Acceptance And Rollback

Require all private app checks, Fleet check-in, per-node Harbor pulls, native
Cordium execution/reconnection, CI admission-denial checks, and fresh callback
deliveries before final retirement. Retain Octelium/Cordium persistent state,
legacy catalog credentials, the Tunnel Deployment, and owned local carrier
backups until then. Roll back only through reviewed repository desired state
and the retained carrier installer. Do not restore stale desktop credentials.
