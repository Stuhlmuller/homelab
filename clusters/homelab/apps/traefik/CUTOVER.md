# Staged Tailscale cutover

The staged Traefik migration below records how private ingress and operator
utilities were established. Keep Octelium routes, Cloudflare Tunnel, callback
URLs, native catalog, and macOS carrier until their separate replacement gates
pass. Fleet has no Funnel route; its application hostname uses private mesh DNS.

## Octelium native ingress retirement

After the protected Terragrunt transport cutover, withdraw the Octelium and
Cordium private control hostnames and the dedicated Istio API gateway.
Keep the incumbent Cloudflare connector serving the shared routes while the
replacement stays at zero replicas. Keep the OpenClaw Enterprise Agent
wildcard, Mastodon federation, Fleet, webhook routes, and Harbor registry on
their existing backends. The former OpenClaw Enterprise console alias used Octelium and
retires with that backend.

Confirm exact Argo CD revisions for Traefik, Istio, CoreDNS, the tailnet resolver
and the legacy connector. Verify that the retired hostnames no longer return
the private ingress Service address and that direct routing to the old private
or public listeners fails. For surviving routes verify the canonical hostname,
authentication boundary, and backend response. The historical public DNS
deletion inventory stays fixed. The apex A record that points to private
Traefik and the four native CNAMEs (`octelium-transport.stinkyboi.com`,
`kubernetes-api-ci.stinkyboi.com`, `octelium-api.octelium.stinkyboi.com`, and
`portal.octelium.stinkyboi.com`) need their own DNS cleanup after cutover.
Preserve the apex MX and TXT records.

The existing DNS reconciliation tool has a separate fixed native scope.
Preview the exact records and write the private baseline outside the checkout.

```sh
scripts/tailscale-private-dns.sh --retire-native --dry-run \
  --baseline-out /tmp/native-dns-baseline.json
```

Set `terragrunt_apply_run_id` in the baseline to a successful protected
Terragrunt Apply dispatch from main. An ancestor receipt is valid when the
protected job checked its then-current main and the Tailnet transport sources
match reviewed current main. The script verifies protected Kubernetes access
and apply, the absence of the legacy backup caller and native routes, and the
Ready incumbent with the reviewed shared routes. Both connector configurations must agree on surviving routes
and the replacement stays dormant. The existing legacy SSM tunnel UUID
identifies the four expected CNAME targets. Keep its SSM contract through DNS
readback. The reconciliation rejects changed addresses, DNS dependants, and
a stale apply receipt.

```sh
nix develop --command scripts/tailscale-private-dns.sh --retire-native --execute \
  --expected-sha "<current-main-sha>" --evidence /tmp/native-dns-baseline.json
```

Check the readback for all five address owners and the preserved apex MX and
TXT records. Wait for the recorded old maximum TTL, then repeat the native
dry run and confirm no address records remain before activating the replacement.

## Initial tailnet DNS cutover

The separate [tailnet resolver](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/platform/tailnet-dns/README.md) serves all
30 current approved names, including `stinkyboi.com`; Traefik retains HTTPS and host
routing. Confirm its proxy, observed Service IP, and direct UDP/TCP
answers:

```sh
dig @"<DNS_TAILNET_IP>" stinkyboi.com A +notcp +ignore +time=3 +tries=1 +noall +comments +answer
dig @"<DNS_TAILNET_IP>" stinkyboi.com A +tcp +time=3 +tries=1 +noall +comments +answer
```

Use the full [direct resolver verification](../../../../docs/networking-tailnet-ingress.md#direct-resolver-verification) procedure for approved-name, identity and answer checks.

Confirm the owner enabled that IP as the restricted `stinkyboi.com` nameserver
in tailnet DNS, with **Use with exit node** when needed. An ordinary client's OS
DNS path must answer all 30 names privately. The
[current public cutover](../../../../specs/005-retire-public-app-dns/quickstart.md)
defines the public absence boundary for A/AAAA/CNAME records for the 26 approved non-apex app
subdomains. It preserves the public apex, mail and DNS-01 records, Cloudflare
zone, four legacy public endpoints, and unrelated names. Confirm existing
HTTPS, Fleet, Harbor node pulls, native clients, and Funnel restrictions first.
For an intentionally stopped app, confirm zero replicas in both reviewed source
and the live Deployment; its backend HTTP error is then expected while its DNS
name remains private. Serving routes must still pass.
Run `python3 -I scripts/tailscale-private-dns-check.py --retire-private --check`
for the original 27 migration routes. Bare `--check` also probes the two staged
Enterprise routes; their backend readiness is separate from this public
record retirement.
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
Confirm Traefik and both Funnel proxies are synced and healthy, certificates are
Ready, and the private ingress Service publishes the unique online
`homelab-ingress.tail67beb.ts.net` peer. Before DNS changes, reconnect the Mac's
existing authorized Tailscale profile without changing Desktop or its carrier:

```sh
python3 -I scripts/multica-desktop-connect.py --resume-only
```

This verifies the saved tailnet and owner before reconnecting, then requires the
ingress peer online. Complete the Desktop/carrier migration only at step 5.

The DNS utility uses the existing `octelium-nofx-reconcile.py` reviewed-main
guard only. Its old native transport remains unchanged during preparation;
changing that shared transport before DNS and Mac migration would strand its
existing callers.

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
   Traefik registry policies allow the four exact LAN, four `cni0` bridge and
   four `flannel.1` overlay addresses on port 9443. Host-to-ClusterIP SNAT can
   select a bridge source locally or an overlay source across nodes. Wait for
   Argo convergence, then use the reviewed Talos host-only helper, workers first,
   and prove uncached image pulls from every node. Do not advance the remaining
   nodes while the first pull fails. Converge internal CoreDNS, additive
   application access, and n8n `WEBHOOK_URL` changes through this reviewed
   phase 2a GitOps change. Confirm n8n uses
   `https://n8n-webhook.tail67beb.ts.net/` after its rollout.
2. Phase 2a removes the legacy `octelium-public-tunnel.yml` DNS-restoration
   workflow and `octelium-public-dns.sh`. Wait for any in-flight run to finish
   before writing private DNS. Keep the tunnel Deployment running for remaining
   legacy callers and rollback; neither deleted writer may restore public CNAMEs.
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

   This can resume only the verified saved Tailscale profile. It validates
   authenticated canonical Multica access and native API TLS/gRPC before
   retiring owned local transports. It preserves current token/profile data,
   backs up owned files, and restores the current carrier state if canonical
   API validation fails after removing the hosts override. Restart Multica,
   verify both runtimes, then check authenticated Octelium status and an actual
   Cordium action/reconnection. Keep `octelium-macos-api-carrier.py install`
   available for reviewed rollback until acceptance.
6. For the current resolver rollout, verify direct UDP/TCP answers before the
   owner setting, then normal OS DNS, canonical TLS, and native gRPC/gRPC-Web
   afterward. Public record deletion follows those checks and the old maximum
   TTL wait described above.
7. Once Funnel is reachable from outside the mesh and its root/admin paths fail,
   preview the surviving GitHub callbacks and the unused helper retirement:

   ```sh
   python3 -I scripts/policy-bot-webhook.py
   python3 -I scripts/n8n-github-webhooks.py
   python3 -I scripts/n8n-github-webhooks.py --retire-helper
   python3 -I scripts/policy-bot-webhook.py --execute --expected-sha '<merged-main-sha>'
   python3 -I scripts/n8n-github-webhooks.py --execute --expected-sha '<merged-main-sha>'
   python3 -I scripts/n8n-github-webhooks.py --retire-helper --execute --expected-sha '<merged-main-sha>'
   ```

   Policy Bot uses its existing GitHub App identity. n8n keeps repository hook
   `636944763` (Github Emergency Bot) and retires exact hook `589400612`
   (inactive Codex Review Helper) without publishing its workflow. URL changes
   preserve secrets and settings; retirement requires a fresh Emergency delivery,
   deletes only the reviewed helper ID, then checks its absence and preserves
   Emergency settings. The helpers preflight without triggering workflows and
   save non-secret URL cutover receipts under `~/.local/state/homelab`. Do not
   delete these receipts before acceptance.
   Policy Bot's safe GET preflight requires the POST-only hook's `404` plus one
   valid backend `X-Request-ID`; the unrouted root must return `404` without that
   header. This proves routing only, not HMAC acceptance. See the
   [pinned application behavior](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/policy-bot/README.md#validation).
   After naturally occurring deliveries, require fresh success:

   ```sh
   python3 -I scripts/policy-bot-webhook.py --require-delivery
   python3 -I scripts/n8n-github-webhooks.py --require-delivery
   ```

   These checks never trigger an event or redelivery. Both surviving callbacks
   need delivery IDs and timestamps newer than their saved cutovers; the n8n
   check also rejects a remaining helper ID or reused callback path. Old
   successes do not count.
8. Move each CI consumer only after its Tailscale trust, connectivity, RBAC, and
   real admission-denial checks pass. Cordium CI additionally needs the canonical
   native API path from the runner. Change the shared native operator transport
   only after the operator's normal DNS/API path passes step 6.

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
[IP-family contract and primary sources](../../../../docs/networking-tailnet-ingress.md#dns-model).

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

The [AuthorizationPolicy](authorizationpolicy.yaml) and
[NetworkPolicy](networkpolicy.yaml) now declare all four observed node overlay
addresses as exact `/32` sources on registry port 9443. The
[boundary test](../../../../scripts/ci/traefik-routes-test.py) verifies that
inventory and rejects ordinary Pod and neighboring LAN addresses. These source
changes are prepared; this incident is not successful pull acceptance. After
GitOps convergence, repeat the worker-first
[Talos helper](../../../../scripts/talos-harbor-mirrors.py) and correlate its
successful pull with registry manifest/blob requests from the matching node's
LAN, bridge or overlay address. A policy rejection requires the declared
host-only rollback; do not change DNS or advance to the next node.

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

Require all private app checks, an off-LAN Fleet device check-in (use the
[one-shot iPhone verifier](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/fleet/README.md#rollout-and-validation)), Harbor
pulls, migrated CI,
fresh signed callback deliveries, and Cordium execution/reconnection before a
separate retirement change. That change removes old application/native catalog
routes, obsolete credentials, the Cloudflare Tunnel, and finally legacy DNS.
This preparation DNS helper has no legacy-route retirement action.

### Legacy application bypass

The old Istio gateway and Octelium ingress dataplane are ClusterIP Services.
An unrelated in-cluster Pod can call their app hosts directly, bypassing the
tailnet listener. Flannel does not enforce the declared NetworkPolicies, so a
new policy alone would not close this path. The 18-app retirement set is the
17 Istio-backed public Octelium WEB Services plus direct Bazarr; Mastodon,
Fleet, Cordium, OpenClaw Enterprise, native API, and callbacks have separate
caller gates and remain outside this set.

Before removing a route, run the read-only source inventory:

```sh
nix develop --command python3 -I scripts/ci/legacy-ingress-retirement-check.py
```

It checks that each candidate has a direct private Traefik route and private
DNS declaration, and reports remaining catalog, Cloudflared, VirtualService,
and gateway wildcard sources. A passing inventory is not live acceptance.
From a real mesh client, open every app URL and exercise its authenticated
workflow; verify Harbor login and image pulls separately. Record the client,
time, response, and merged revision. Keep Fleet's off-LAN check-in, Cordium
execution/reconnection, signed callbacks, native API, and Mastodon federation
as independent gates.

Only after the 18 app callers are accepted, submit a reviewed GitOps/catalog
change that removes those public WEB entries, their Cloudflared app hosts, and
their 17 Istio application VirtualService files and Kustomization entries.
Replace the Istio gateway's broad `*.stinkyboi.com` host with the exact hosts
still served by its retained control, Fleet, Mastodon, Cordium, and callback
routes. The catalog reconciler does not prune Services: use the reviewed-main
`scripts/octelium-service-retire.py` for each removed Service, then read back
the live catalog. Keep the old control and callback routes until their own
acceptance gates pass. Mastodon needs a private Traefik route and split public
federation path enforcement before its old route can retire.

After Argo sync and native Service retirement, run the source closure gate:

```sh
nix develop --command python3 -I scripts/ci/legacy-ingress-retirement-check.py --retired
```

Then test from an unrelated existing Pod, for example `media/radarr`. The
Istio request keeps the target Host and SNI while connecting to the gateway:

```sh
gateway=istio-ingressgateway.istio-system.svc.cluster.local
kubectl -n media exec deploy/radarr -- curl -ksS --max-time 8 \
  --connect-to "grafana.stinkyboi.com:443:${gateway}:443" \
  -D - https://grafana.stinkyboi.com/
kubectl -n media exec deploy/radarr -- curl -sS --max-time 8 \
  -H 'Host: grafana.stinkyboi.com' -D - \
  http://octelium-ingress-dataplane.octelium.svc.cluster.local:8080/
```

Repeat for representative protected hosts and Bazarr through Octelium. The
response must not expose the target app or offer its old Octelium login route;
inspect headers, redirect, and body rather than trusting a status code alone.
Verify the same app still works through private Traefik from the authorized
client. A source-only pass cannot establish live denial, and the Mastodon and
control paths must keep working.

Until then, preserve Enterprise PVCs, Cordium state, existing credentials, and
owned Mac backups. Roll back through reviewed desired-state changes or the
retained carrier installer; never restore an old desktop token/profile backup
without checking it against the current working credentials. See the
[Traefik acceptance guide](README.md#validation-and-cutover) for route boundaries.
