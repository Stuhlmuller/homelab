---
type: runbook
title: "Staged Tailscale cutover"
description: "Staged Tailscale cutover in the homelab."
tags: [homelab, operations]
---

# Staged Tailscale cutover

The staged Traefik migration below records how private ingress and operator
utilities were established. Keep retained callback compatibility routes until
their separately reviewed replacements pass acceptance. Fleet uses private
mesh DNS for application access and the shared public connector for check-in.

## Octelium native ingress retirement

The [protected Terragrunt reconciliation](https://github.com/Stuhlmuller/homelab/actions/runs/47082061715)
removed the dedicated Istio API gateway after its consumers moved to the
Tailnet. Traefik and the private resolvers withdrew the Octelium and Cordium
control names. The OpenClaw Enterprise Agent wildcard and Harbor registry kept
their existing backends.

The DNS reconciliation in [#2350](https://github.com/Stuhlmuller/homelab/pull/2350)
removed the apex A record for private Traefik and four legacy CNAMEs. These
were `octelium-transport.stinkyboi.com`, `kubernetes-api-ci.stinkyboi.com`,
`octelium-api.octelium.stinkyboi.com`, and `portal.octelium.stinkyboi.com`.
Both authoritative nameservers and two public recursive resolvers confirmed
the five address records were gone after the 300-second TTL. Apex MX and TXT
and the shared public records were preserved.

The [shared public connector](public-tunnel.md) serves the retained
routes. The legacy `octelium-public` Application keeps only its namespace
while its registration dependencies are removed. The fixed native-record
write mode is retired. The 26-name public record scope remains available for
read-only preparation and verification.

## Initial tailnet DNS cutover

The [tailnet resolver](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/platform/tailnet-dns/README.md) serves the current approved names from the Traefik Service annotation.
The apex uses public DNS. Confirm the resolver proxy and Service IP, then
verify direct UDP and TCP answers for a private name:

```sh
dig @"<DNS_TAILNET_IP>" harbor.stinkyboi.com A +notcp +ignore +time=3 +tries=1 +noall +comments +answer
dig @"<DNS_TAILNET_IP>" harbor.stinkyboi.com A +tcp +time=3 +tries=1 +noall +comments +answer
```

Use the full [direct resolver verification](../guides/networking-tailnet-ingress.md#direct-resolver-verification) procedure for approved-name, identity and answer checks.

Confirm the owner enabled that IP as the restricted `stinkyboi.com` nameserver
in tailnet DNS, with **Use with exit node** when needed. Verify ordinary client
DNS for the current approved names. The
[public cutover contract](feature-validation/retire-public-app-dns-cutover.md)
preserves public apex, mail and DNS-01 records, the shared connector and
unrelated names. Verify affected HTTPS, Fleet check-in, Harbor node pulls, and
Funnel restrictions. For an intentionally stopped app, confirm zero replicas in
reviewed source and live before accepting its expected backend response.
`--retire-private --check` probes the active routes from the migration inventory.
Bare `--check` also covers current private-only names. Verify direct UDP and
TCP answers separately from those HTTPS checks.
For every one of the 26 names, record whether off-tailnet callers were
`migrated` or `accepted_loss`. A missing decision blocks deletion.

Use a clean reviewed `main` checkout. Keep the evidence file outside this
public repository and complete its confirmation fields using actual client and
off-tailnet checks:

```sh
mkdir -p -m 700 ~/.local/state/homelab
scripts/tailscale-private-dns.sh --retire-private --dry-run \
  --baseline-out ~/.local/state/homelab/app-subdomain-retirement.json
```

Review the preview's exact 26-name record IDs, largest previous TTL, public-zone
delegation and wildcard/CNAME conflicts. Keep all private evidence outside git.
The current retirement execution path cannot complete its required private-DNS
validation, so this guide provides read-only preparation only. A successful
preview or direct query is not permission to bypass that executable validation.

For names already retired, verify public A/AAAA/CNAME absence after the recorded
TTL, while public apex, mail, unrelated names, delegation, DNS-01 and Certificates
remain healthy. Restore a failed private resolver through reviewed Argo/Terragrunt
state; do not republish retired app addresses.

## Before execution

Merge the reviewed source and use a clean checkout of the exact current `main`.
Confirm Traefik is synced and healthy, verify the affected Funnel proxies, and
require Ready certificates. The private ingress Service must publish the unique online
`homelab-ingress.tail67beb.ts.net` peer. Before DNS changes, reconnect the Mac's
existing authorized Tailscale profile without changing Desktop or its carrier:

```sh
python3 -I scripts/multica-desktop-connect.py --resume-only
```

This verifies the saved tailnet and owner before reconnecting, then requires the
ingress peer online. Complete the Desktop/carrier migration only at step 5.

The staged cutover retained native transport until replacement acceptance.
The current DNS helper has its own reviewed-main guard. Follow the read-only
public DNS boundary above and verify any separately affected operator
connectivity through its current path.

Run local checks before executing any utility:

```sh
nix develop --command python3 -I scripts/ci/tailscale-private-dns-test.py
nix develop --command python3 -I scripts/ci/octelium-macos-api-carrier-test.py
nix develop --command python3 -I scripts/ci/multica-desktop-connect-test.py
nix develop --command python3 -I scripts/ci/policy-bot-webhook-test.py
nix develop --command python3 -I scripts/ci/n8n-github-webhooks-test.py
```

## Cutover order

1. Keep working operator access. Before changing Harbor DNS, verify the merged
   Traefik registry policies allow the four exact LAN, four `cni0` bridge,
   four `flannel.1` and four `cilium_host` addresses on port 9443. Host-to-ClusterIP SNAT can
   select a bridge source locally or an overlay source across nodes. Wait for
   Argo convergence, then use the reviewed Talos host-only helper, workers first,
   and prove uncached image pulls from every node. Do not advance the remaining
   nodes while the first pull fails. Converge internal CoreDNS, additive
   application access, and n8n `N8N_WEBHOOK_URL` changes through this reviewed
   phase 2a GitOps change. Confirm n8n uses
   `https://n8n-webhook.tail67beb.ts.net/` after its rollout.
2. Phase 2a removed the legacy `octelium-public-tunnel.yml` DNS-restoration
   workflow and `octelium-public-dns.sh`. Keep the shared Cloudflare connector
   serving its remaining approved origins. Follow the current public DNS
   preparation and verification boundary above.
3. Verify private TLS and upstream readiness at each published mesh address.
   The old public DNS publication preview is superseded by the current tailnet
   DNS cutover above.

   AFFiNE may return 500, 502, or 503, and legacy OpenClaw may return 500 or 502,
   while suspended behind their static ClusterIP backends. The check accepts
   these statuses only when the repository and live Deployment both explicitly
   declare zero replicas and no live replicas remain; OpenClaw also requires
   no EndpointSlice endpoints. Other application 5xx responses still fail
   readiness.

4. The previous public application A/AAAA publication step is retired. Do not
   run it as part of the new resolver rollout.
5. On the existing Mac, migrate as the signed-in user:

   ```sh
   python3 -I scripts/multica-desktop-connect.py --resume-tailscale
   ```

   This can resume only the verified saved Tailscale profile. It matches the
   saved Multica user through the canonical HTTPS endpoint before updating
   Desktop and retiring the owned user transport. It preserves the saved
   token and profile settings and backs up owned files. If the system carrier
   plist or managed hosts entry is present, the existing native TLS/gRPC and
   guarded privileged migration checks also apply. The carrier helper restores its
   prior state if validation fails after removing the hosts override. Restart
   Multica and verify its runtimes after a successful migration. The former
   Octelium status and Cordium reconnection checks belong to the historical
   cutover. See the [current Mac procedure](tailnet-ingress.md#cutover-utilities).
6. For resolver changes, verify direct UDP/TCP answers before the owner
   setting, then normal OS DNS and canonical TLS afterward. For public names
   already retired, verify absence after the previous maximum TTL. Current
   public record retirement is limited to read-only preparation and verification.
7. Verify public Funnel routing from outside the mesh with non-executing
   requests and require root and admin denial. For Policy Bot, follow the
   [current callback checks](../guides/networking-tailnet-ingress.md#policy-bot-webhook-callback)
   with its existing GitHub App. The POST-only hook's safe GET returns HTTP 404
   with one valid backend `X-Request-ID`; the unrouted root returns HTTP 404
   without it. The delivery check requires the latest matching delivery for
   the reviewed URL to succeed and be newer than the saved receipt. Policy Bot
   verifies the HMAC in the application. Keep the cutover receipt under
   `~/.local/state/homelab` through acceptance.

   The October cutover migrated Emergency Bot hook `636944763` to Funnel
   and retired the unused Codex Review Helper hook `589400612` without
   publishing its workflow. See the [dated cutover
   record](../../specs/005-retire-public-app-dns/tasks.md). The legacy
   migration and helper deletion steps belong to that cutover. Keep the
   unsigned Emergency callback contained at Funnel. After separately approved
   activation, use the [read-only signed replacement
   checks](tailnet-ingress.md#pending-n8n-signed-emergency-callback)
   and verify the workflow ran before retiring the old Emergency hook.
   Use naturally occurring deliveries for acceptance and retain the affected
   compatibility routes until their replacement is accepted.
8. Verify each affected hosted workflow that uses Kubernetes through the
   [current CI access contract](../guides/ci-cd.md#kubernetes-ci-access).
   Require scoped Tailscale OIDC enrollment, DNS and Kubernetes API reachability,
   and expected RBAC. For the plan identity, require a successful server-side
   dry run and the specific real no-op admission denial. For the apply identity, verify its
   protected administration binding. The Cordium CI runner was [retired
   separately](../guides/cordium-ci.md). Verify normal operator DNS and
   API access separately before changing operator connectivity.

## October 10 ingress preflight evidence

At 23:17–23:19 UTC, all 28 private canonical names passed strict TLS and route
checks through the verified `100.99.16.74` ingress peer. AFFiNE returned 502
with declared/live zero replicas; OpenClaw returned 200 and its `ai` Deployment
was ready. Harbor retained its canonical HTTPS authentication realm, and both
native API protocols passed. Traefik authorization/network policy specs matched
reviewed main `e0da1da6`; Argo and the certificate were healthy.

The same peer's IPv6 address refused connections. This is the supported boundary
of the current single-stack IPv4 Service/kernel proxy, not an IPv6 acceptance.
The operator API proxy's IPv6 remained reachable from the same Mac.
Publish only Service-derived A records, with AAAA empty; see the
[IP-family contract and primary sources](../guides/networking-tailnet-ingress.md#dns-model).

Twenty public Funnel root/admin/Host-spoof negatives returned 404; both n8n
POST-only callback paths answered safe OPTIONS without execution. Policy Bot's
GET-only backend/root distinction passed after correcting the helper's expected
status to match its pinned POST-only router. These checks prove transport and
routing, not authenticated user flows, callback delivery, DNS cutover or CI.

## Observed cross-node registry rejection

On October 11, 2026 UTC, the reviewed host-only helper mapped
`harbor.stinkyboi.com` to `10.96.0.50` on `zimaboard-2` without rebooting.
Its pull timed out during 00:15:07–00:18:17. The ready Service endpoint was
`10.244.3.219:9443` on `zimaboard-1`. Destination ztunnel logged six policy
rejections from `10.244.4.0` during 00:15:11–00:17:21; Traefik received none.
Authenticated Talos reads confirmed the remote Pod CIDR route used `flannel.1`,
whose address was `10.244.4.0/32`, rather than `cni0` at `10.244.4.1`.

The [AuthorizationPolicy](../../clusters/homelab/apps/traefik/authorizationpolicy.yaml) and
[NetworkPolicy](../../clusters/homelab/apps/traefik/networkpolicy.yaml) now declare all four observed node overlay
addresses as exact `/32` sources on registry port 9443. The
[boundary test](../../scripts/ci/traefik-routes-test.py) verifies that
inventory and rejects ordinary Pod and neighboring LAN addresses. These source
changes are prepared; this incident is not successful pull acceptance. After
GitOps convergence, repeat the worker-first
[Talos helper](../../scripts/talos-harbor-mirrors.py) and correlate its
successful pull with registry manifest/blob requests from the matching node's
LAN, bridge or overlay address. A policy rejection requires the declared
host-only rollback; do not change DNS or advance to the next node.

## Node pulls during Cilium migration

A remote kubelet can reach the registry listener with a Cilium node
identity even when its source matches an existing /32. Cilium
[CIDR policy](https://docs.cilium.io/en/stable/security/policy/layer3/)
does not select these identities. The [node rule](../../clusters/homelab/apps/traefik/registry-node-ingress.yaml)
allows local and remote hosts only to the Traefik registry listener on
TCP 9443. This includes host-network processes. Keep Istio's exact source
addresses and Harbor authentication in place. No Pod subnet is required.

For a same-node backend, Istio can rewrite host traffic to
`169.254.7.127`. Cilium then evaluates a CIDR identity instead of the
host identity. Allow this single address on TCP 9443. The address identifies
the local host path, so Harbor must still authenticate the pull.

Hold Traefik sync and compare the rendered change. Sync only
`traefik-registry-node` without pruning. Check both destination agents for
ingress verdicts during cold and repeat pulls through the registry Service.
Check both a remote node identity and the local rewritten address. A retry
can select another replica and mask a broken path. Reject a test with
registry timeouts even if the Pod eventually starts. Require a matching image digest on each node and no
new ztunnel rejections. Check the ordinary Pod denial separately. If the
policy admits unintended peers, keep sync held, revert the affected rule
and verify the previous policy before replacing any Pods. Use manual
recovery if a node cannot pull.

When Traefik runs on Cilium, the host registry connection can arrive from
`cilium_host` even for a remote endpoint. A healthy private web listener does
not prove this path. Compare the four addresses below with both registry
rules before moving Traefik, after node replacement or IPAM changes, and
before scheduling new pulls.

```sh
kubectl get ciliumnodes -o json | jq -r '
  .items[] | .metadata.name as $node | .spec.addresses[]
  | select(.type == "CiliumInternalIP") | [$node, .ip] | @tsv'
talosctl -n <node-ip> get addresses | grep cilium_host
```

Require one matching IPv4 address per node and no overlap with Pod IPs.
If an address changes, stop the rollout and replace the stale /32 through
review in both policies and the boundary test before the old IP can be
reused. Retain the Flannel sources only while Flannel remains a recovery
path. Never grant a Pod subnet. After Argo sync, verify actual Harbor pulls
on each node and check the destination ztunnel for rejections on TCP 9443.
If the change regresses pulls, restore the last working Traefik network
path before reverting its matching source rules.

## Observed node readiness interruption

On October 10, 2026, `zimaboard-2` reported a reboot and returned Ready at
21:29:52 UTC after a NotReady event at 21:13:45 UTC. Fresh authenticated Talos
reads at 21:31–21:32 UTC found services healthy and all eight scheduled Pods
Ready. The host-only helper had rejected preflight before mutating that node.
Bounded current-boot logs did not establish the reboot cause; prior-boot evidence
was unavailable. This snapshot does not prove durable recovery. Require fresh
all-node readiness and current leases before retrying the worker-first helper.
If it flaps again, capture prior-boot/hardware power evidence privately; never
bypass readiness or issue an ad hoc reboot.

## Final retirement

Review each remaining legacy route and its affected callers in a separate
change. Verify replacements through the affected private application, Fleet
check-in, Harbor pull, hosted Kubernetes CI, or signed callback gates. Keep
the shared Cloudflare connector serving the approved Fleet, Mastodon,
callback and other retained origins. Mastodon already uses private Traefik
for client traffic and a path-limited public federation route. Preserve
those boundaries. Dedicated Cordium identity retirement and remaining
operator recovery material follow their [separate procedure](../guides/cordium-ci.md).

### Legacy application bypass

The legacy Istio gateway provided a separate in-cluster path to apps during
the migration. Use the [retirement source
audit](../../scripts/ci/legacy-ingress-retirement-check.py) to determine
which legacy catalog, Cloudflared, VirtualService and Gateway entries remain
for the approved private app inventory:

```sh
nix develop --command python3 -I scripts/ci/legacy-ingress-retirement-check.py
```

Verify each affected app from an authorized mesh client before removing its
exact retained legacy declaration. Change the Istio gateway host list only
after verifying the exact hosts its retained routes require. Compatibility
callbacks follow their own accepted migration or shutdown, and public DNS
changes remain under the separate read-only preparation procedure above.

After reviewed source cleanup, run the closure check:

```sh
nix develop --command python3 -I scripts/ci/legacy-ingress-retirement-check.py --retired
```

The source check leaves live enforcement unverified. Use the approved
isolated network canary and authorized client checks to verify that retired
paths deny application access and retained paths still function. Preserve
recovery material and use reviewed desired-state changes for rollback. See
the [current route boundaries](../guides/networking-tailnet-ingress.md#route-inventory).
