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
| Application UIs | Approved `*.stinkyboi.com` application names | Private Traefik and application authentication |
| OpenClaw Enterprise native Agent | `agent-<32-hex>.agents.oce.stinkyboi.com` | Private Traefik to the Enterprise API, with Agent permissions checked by the application |
| Legacy OpenClaw | `openclaw.stinkyboi.com` | Retained private route to the suspended legacy Service |
| CI Kubernetes | `homelab-tailscale-operator.tail67beb.ts.net` | Authenticated operator API proxy with scoped CI tags and Kubernetes RBAC |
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
Multica and NOFX keep their own application authentication. Bazarr uses the
private route as its network boundary, as does the [kagent UI](kagent.md). Prometheus has no ingress.
The [AgentBox browser](agentbox-pilot.md#private-opencode-browser) additionally
requires OpenCode authentication. Only the private HTTPS route reaches it.

The shared Istio gateway and legacy application VirtualServices remain for
their declared paths. Private Traefik routes directly to application Services
and uses the existing Istio HTTPS gateway for Mastodon's web and streaming
traffic.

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
operator proxy, and open a reviewed TLS loopback port-forward to
`traefik-private`. Public mirror jobs use direct Harbor HTTPS over the tailnet.
See the [publishing runbook](harbor-image-mirroring.md).

## Acceptance And Rollback

Verify the affected private hosts, Fleet check-in, per-node Harbor pulls,
CI identity and admission checks, and delivery on changed callbacks. Keep
the scope of each live check tied to the corresponding route. Restore
repository-owned desired state through a reviewed change. See the
[application rollback guide](rollback-argocd-apps.md#persistent-data)
before changing n8n or Policy Bot callback exposure. Retain
Octelium and Cordium recovery data under the separate retirement
contract.
