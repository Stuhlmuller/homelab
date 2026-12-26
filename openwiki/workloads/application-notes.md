---
type: workload
title: "Application Notes"
description: "Shared workload access and ownership rules, app-specific failure context, OpenClaw state, and Zimaboard resource constraints."
tags: ["workloads", "apps", "platform"]
sources:
  - id: openwiki-source-21cdfa7ca4cec4203f744d6a
    resource: repo://clusters/homelab/apps/kagent/cilium-network-policy.yaml
  - id: openwiki-source-1a1a01e3db3c30a111cb3145
    resource: repo://clusters/homelab/apps/openclaw/assistant/config.json
  - id: openwiki-source-b26876230e53fd853d7bcbea
    resource: repo://clusters/homelab/apps/openclaw/values.yaml
  - id: openwiki-source-c958193eeb53c54a55498c5c
    resource: repo://clusters/homelab/apps/radarr/values.yaml
  - id: openwiki-source-8412fea3ae511bb478ea11c7
    resource: repo://clusters/homelab/apps/sonarr/values.yaml
  - id: openwiki-source-19cf4cbf204a5d15b7bcaeca
    resource: repo://clusters/homelab/platform/cilium/workload-policy/control-plane-host-ingress.yaml
generated: { by: "codex", at: "2026-12-26T06:10:50.932Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T06:26:38.181Z
---

# Application Notes

Canonical sources:

- [`clusters/homelab/apps/README.md`](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/README.md)
- Workload manifests under `clusters/homelab/apps/`
- Platform manifests under `clusters/homelab/platform/`
- [Workload Inventory](inventory.md) for ownership, namespaces, dependencies, and state

## Shared Rules

Application desired state lives under `clusters/homelab/apps/<app>`; shared
platform state lives under `clusters/homelab/platform/<service>`. Register both
through `IaC/homelab/us-west-2/apps/<name>` and deliver runtime changes through Argo
CD rather than direct cluster mutation.

Human access to AFFiNE, Bazarr, Harbor, and NOFX uses their existing HTTPS
names through the Tailscale private Traefik listener. AFFiNE, Harbor, and
NOFX handle their own sign-in. Bazarr relies on the private network boundary.
Harbor's separate registry listener forwards OCI authorization to Harbor,
which keeps its `homelab` project private. See the
[declared Traefik routes](../../clusters/homelab/apps/traefik/route-config/routes.yaml).

Policy Bot runs under a dedicated tokenless `policy-bot` ServiceAccount. Its
selector-scoped STRICT ambient mTLS policy and Istio ALLOW rule admit only the
`istio-ingressgateway` and `traefik` service accounts on TCP 8080. The existing
NetworkPolicy still admits the declared ingress peers and HBONE transport; its
other rules and callback routes are unchanged. Roll back through Git by
reverting the identity commit, which restores the prior Deployment and policy
set together. After rollout, verify both callback routes and a fresh signed
delivery using the existing [Policy Bot callback gate](../guides/networking-tailnet-ingress.md#policy-bot-webhook-callback).
[Runtime image ownership](../runbooks/policy-bot.md)
uses Argo CD Image Updater with direct Helm parameter writes. Verify the
private UI, webhook delivery and policy check after each change.

The [n8n client policy](../../clusters/homelab/apps/n8n/server-networkpolicy.yaml)
allows CoreDNS and the ambient tunnel to PostgreSQL, n8n itself and LiteLLM.
Istio checks the n8n identity on ports 5432, 5678 and 4000 respectively.
While Cilium audits traffic, verify active workflow destinations before
enforcement. An incoming webhook does not grant outbound Internet access.

The [Prometheus and Bulldozer rollout notes](../guides/runtime-isolation.md#prometheus-and-bulldozer-strict-mtls)
cover the Prometheus server's strict mTLS check. Bulldozer stays at zero
replicas. Its [staged overlay](../../clusters/homelab/apps/bulldozer-staged/kustomization.yaml)
adds a tokenless identity and default-deny Cilium policy with grants for
Traefik HBONE, local health probes, CoreDNS and GitHub HTTPS. Istio admits
the Traefik principal on TCP 8080. Traefik's origin grant stays held.
The [ExternalSecret](../../clusters/homelab/apps/bulldozer/externalsecret.yaml)
declares the API defaults so Argo can compare the stored object without
repeated syncs. Refresh stays on change. Verify `SecretSynced`, a clean
Argo comparison and zero replicas without rotating credentials.

The Traefik Funnel listener carries the dedicated n8n, Policy Bot, Bulldozer,
and Codex Signer callback names with path restrictions. The shared Cloudflare `public-tunnel`
Application carries the retained Cloudflare callback hostnames and Mastodon
federation routes. Update `homelab.rst.io/cloudflared-config-revision` on the
shared connector Deployment when changing its mounted hostname map so both
replicas load the new configuration. See the
[shared tunnel manifests](../runbooks/public-tunnel.md).

Persistent state, migration, backup, and restore behavior belong in each
workload README and [Storage And State](../architecture/storage-and-state.md). Secret values stay
outside git; repository-owned SSM paths and ExternalSecret contracts are
tracked in [Secrets And Identity](../architecture/secrets-and-identity.md).

## Compass dashboard

The Compass Application deploys [Homepage](../runbooks/homepage.md)
from the `apps/homepage` Helm chart. Compare the live Deployment and Application
image summary with the runtime `image.ref` parameter on the Compass Application.
The [Deployment template](../../clusters/homelab/apps/homepage/templates/deployment.yaml)
requires a resolved digest before starting a Pod.
The [mounted service catalog](../../clusters/homelab/apps/homepage/config/services.yaml)
links Deluge through private Tailscale access. Dispatcharr and OpenClaw are
paused at zero app replicas, so their cards identify the retained recovery
links. The retired Cordium route is removed from the catalog.

## Kiali retirement

The [media backup retirement](../guides/media-cloud-backup.md) covers the former Restic workload and its cloud identity. Maintainerr and the QNAP movies and TV claims have separate owners.

<!-- uptime-kuma-retired: kiali -->

The Kiali server and operator are removed from desired state along with their
routes and access rules. Uptime Kuma retains a paused workload monitor for
history. Prometheus continues scraping Istio through the
[Istio PodMonitors](../../clusters/homelab/apps/prometheus/istio-podmonitors.yaml).

### Historical mesh visibility incidents

The 2026-09-05 read-only probes found cluster-wide namespace and Istio config
listing working, but zero graph connections and no `istio_*` Prometheus series.
Kiali's API reported a startup Prometheus reachability failure retained in
memory, even though its CR enabled Prometheus. Upstream v2.26.0
`cmd/server.go` installs a permanent no-op client in that case.

Grafana's frontend-settings endpoint also returned 401; dashboard integration
is a separate follow-up requiring its existing authentication contract to be
checked.

On 2026-10-27, the Kiali CR reported `Failure` while the operator rejected a
ServiceAccount label derived from `deployment.image_version` containing
`v2.26.0@sha256:`. No server Deployment or endpoints existed, so the private
`kiali.stinkyboi.com` route returned 502 despite working DNS and ingress.
The repository fix puts the bare mirror digest in `image_version` and `sha256`
in `image_digest`, as required by the
[Kiali installation FAQ](https://kiali.io/docs/faq/installation/). The static
gate checks that the digest matches the Harbor catalog. After merge, Argo
reported Synced/Healthy, the server Deployment reached 1/1 Ready,
and the private route returned HTTPS 200. The Kiali graph returned 76 active
edges over ten minutes. The previous checker also queried Prometheus through
the Kubernetes API server proxy; that path reset even for readiness while
Kiali's permitted in-mesh query worked. The checker now requires active graph
edges without that proxy path. The Prometheus mesh policy's identity allowlist
is the leading explanation for the reset; ztunnel logs did not confirm it.

## Dispatcharr

Dispatcharr uses upstream modular mode in the `media` namespace. Its app
Deployment is paused for Acer capacity; PostgreSQL and both PVCs are retained.
Argo CD Image Updater follows Docker Hub's `dispatcharr/dispatcharr:latest`
through Harbor, including major releases. The [release workflow](https://github.com/Dispatcharr/Dispatcharr/blob/main/.github/workflows/release.yml)
publishes that tag with the versioned release. The
[branch workflow](https://github.com/Dispatcharr/Dispatcharr/blob/main/.github/workflows/docker-build.yml)
also publishes GHCR `latest` on main pushes. Keep both web and Celery on
one Helm image default. Redis retains its own explicit pin.

At zero replicas Argo CD may report only PostgreSQL. Before resuming,
check the pinned release against the current stable manifest and refresh
the [paired backup](../guides/application-recovery.md). Verify the first
runtime override, both application image IDs and playback on resumption.
For rollback, pause updates and restore the matching database and files
if migrations prevent a downgrade.

When active, the app uses `https://dispatcharr.stinkyboi.com`. Its
`data` PVC stores uploads and file-backed runtime data; accounts, including the
first administrator, and database configuration live in the dedicated
`dispatcharr-postgres` StatefulSet and PVC. Do not switch it to upstream
all-in-one mode on `nfs-default`: that image recursively changes ownership
below `/data/db`, which conflicts with the
QNAP export's squashed UID behavior. The web container uses upstream
`PUID`/`PGID` `65534` so nginx and Django match the export's anonymous owner.
The 2026-08-27 rollout produced ready web/database workloads while the protected
hostname returned `503`. On September 6, Octelium Entra login reached
Dispatcharr `0.29.0` on pinned image `df768adc…`; its first-run UI refused setup
for the forwarded public client IP. An authenticated Kubernetes port-forward
bound to `127.0.0.1` returned `superuser_exists: false` and `setup_allowed: true`
from the read-only setup endpoint. No POST or account creation was performed
during that inspection.

The user confirmed Dispatcharr was never configured. Read-only PostgreSQL
inspection found no accounts/admins, channels or streams, and only the default
custom M3U seed without a configured provider URL, file,
username or password, consistent with first-run state. Preserve both existing
data and PostgreSQL claims during setup. Transport and Octelium authentication
are verified; first-admin/provider setup and functional acceptance remain open.
Follow the loopback-only human setup procedure in
[archived runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/dispatcharr/README.md); do not broaden
public setup access or create an administrator through a shell command.
Provider credentials, playlist URLs, and guide source secrets stay outside git.

On October 6, 2026 at 05:40 UTC, read-only inspection confirmed the Deployment and
PostgreSQL StatefulSet remain at zero replicas, both PVCs are `Bound`, and
Argo CD reports `Synced/Healthy`; that health does not establish playback.
The unchanged app requests 1664 MiB and can currently fit only on `acer`.
Placing it and its 256 MiB database there would leave about 1552 MiB of requested
memory headroom. Recheck capacity before resuming; stream/transcode peaks remain
untested. October 6 read-only checks located Plex and Jellyfin on QNAP
`10.1.0.2`: Plex responds on port `32400`; Jellyfin was deliberately disabled
and port `8096` is unavailable. The NAS cannot reach cluster Service IPs, and
the protected Dispatcharr hostname returns `401` without browser login.
An unattended private tuner route remains necessary; see
[QNAP Plex recovery](../operations/plex-recovery-2026-10-05.md) for the NAS service state.
The workload README now records M3U/XMLTV for Jellyfin and HDHR/XMLTV for Plex,
including private routing, profile selection and real-client acceptance.
The owner then selected the public IPTV-org USA M3U feed. The manifests now
restore one app/database replica, retain both claims and start PostgreSQL first.
The README records native account setup, daily stream refresh, manual bulk
channel creation and source rollback. Auto Channel Sync stays off for this
regular lineup to preserve control of guide mappings and failover streams.
The source has no embedded XMLTV URL, so guide setup remains
open. Runtime resumption and source/playback acceptance must be verified after
merge; the initial inspection alone changed no live state.

The resume render passed 560 policy checks, the full policy gate passed 25,704,
and the server-side dry-run accepted the existing workload shapes. That dry-run
also reported pre-existing restricted Pod Security warnings for the web, Celery
and Redis containers (root/privilege/capability/seccomp defaults). Source:
`clusters/homelab/apps/dispatcharr/values.yaml`. Review per-container hardening
against the upstream root startup wrapper before changing those defaults; no
namespace policy or runtime security settings were relaxed for resumption.

PR #1200 merged as `626a720f` on October 6, 2026 UTC. At 05:59 UTC, Argo CD
observed that revision and reported `Synced/Healthy` with a successful operation.
PostgreSQL was Ready on `zimaboard-1`; all three app containers were Ready on
`acer` without restarts, and both 20 GiB PVCs remained `Bound`. The running UI
reports Dispatcharr `0.31.0`. The loopback setup GET still returned
`superuser_exists: false` and `setup_allowed: true`; the first-administrator
form was opened for the operator. No account or source was created. IPTV-org
import, channel exports and playback remained pending that setup, followed by
private NAS routing and media-server acceptance.

On October 6, 2026 PDT, the operator created the first administrator privately.
Native UI setup added `IPTV-org USA` using the public USA M3U, Standard type,
24-hour refresh and no provider stream limit. All 74 discovered group cards
were enabled with Auto Channel Sync off. The refresh imported 1,451 streams;
manual sequential channel creation produced 1,451 Channels. `/output/m3u` and
`/hdhr/lineup.json` each returned HTTP 200 and 1,451 entries. CBS Sports Golazo
preview advanced with decoded 1920x1080 video; its exported MPEG-TS endpoint
returned 100 valid consecutive packet sync bytes. The sample establishes
Dispatcharr playback, not availability of every listed feed or media-server
acceptance. No external guide source was supplied. A subsequent native `Sports`
profile includes 65 channels across the five sports-tagged groups. Its HDHR
lineup has 65 entries; native XMLTV provides 1,170 placeholder programmes rather
than event schedules. No credentials were recorded.

The NAS media route is declared in `dispatcharr/values.yaml`: the existing nginx
adds listener `9192`, with a checksum-tracked ConfigMap and no extra container.
NodePort `31991` preserves source IP through `externalTrafficPolicy: Local`;
the app is pinned to its current `acer` node so `10.1.0.199:31991` stays stable.
Nginx permits only QNAP `10.1.0.2`, GET/HEAD and bounded M3U/XMLTV, HDHR,
stream-UUID and logo-cache paths. It rejects arbitrary queries and overwrites
forwarded headers. The endpoint excludes administrative access. This avoids
relying on unenforced NetworkPolicies or exposing the app's full `9191` port.
The endpoint has no failover while `acer` is unavailable. See the workload README
for the test and rollback path.

PR #1218 merged as `a4d5dc78`; Argo automatically reconciled at October 7, 2026
03:57:57 UTC and reached `Synced/Healthy`. The new app Pod was 3/3 Ready on
`acer`; both 20 GiB PVCs remained `Bound`. QNAP probes verified canonical URLs,
65-channel M3U/HDHR, 1,170 XMLTV placeholders and channel 1168 transport playback
(8,955,380 bytes in 20 seconds, valid MPEG-TS alignment). Negative probes blocked
admin paths, POST, direct upstream export, and non-NAS requests with forged
forwarded headers.

Plex native setup saved the Sports tuner and `IPTV-org Sports` guide with all
65 channels mapped. CBS Sports Golazo (1168) played in Plex Web at decoded
1920x1080, with playback advancing beyond 34 seconds; the test player was closed.
The different Golazo Network (889) feed returned upstream HTTP 403 from its
playlist redirector. Use 1168 and review 889 after a source refresh; no fallback
or all-feed reliability is claimed. Live ffmpeg also logged upstream timestamp
corrections while 1168 played; the sample does not prove long-session stability.
Jellyfin remains deliberately disabled (`Enable=FALSE`) until the operator
requests otherwise; its connection and playback remain pending.

Generated or adopted upstream resources must still have one declared owner.
Keep package capture and bootstrap commands in the workload runbook in OpenWiki, and keep
steady-state resources under Argo CD wherever the upstream lifecycle permits.

## OpenClaw

The [legacy deployment](../../clusters/homelab/apps/openclaw/values.yaml)
requests one replica. Its `2026.9.5` configuration pins Discord to the gateway
release and creates a verified `pre-2026.9.5` archive. Keep the earlier
local-storage migration checkpoint. OpenAI/Codex plugins and active subscription
auth references are disabled; historical credentials and state remain private
rollback material. Verify the managed one-hour timeout, Discord, a real turn
through LiteLLM, and scheduler readiness after sync. See the app README for
state-aware rollback.

On September 27, the upgraded gateway entered a 47-restart loop: it bound HTTP
after 87 seconds but remained event-loop-blocked while starting Discord, so the
two-minute startup probe terminated it before startup settled. The startup
budget was then raised to six minutes; current values allow 15 minutes.
Readiness still removes an unresponsive pod quickly,
and the existing six-minute liveness budget still bounds a later hang.
The recovered pod then exceeded its `6Gi` aggregate ephemeral-storage limit and
was evicted. Desired state now requests `8Gi` and limits `10Gi`; the worker had
about `17Gi` free and no disk pressure when measured. The backup CronJob now
shares sync wave `0` with the Deployment so Argo applies it before waiting on
the long rollout.

[OpenClaw Runtime State](../operations/openclaw-runtime-state.md) records runtime storage and recovery
requirements; [OpenClaw bootstrap batching](../operations/openclaw-bootstrap-batching.md) tracks startup costs.

Claw's reviewed assistant bundle lives in
`clusters/homelab/apps/openclaw/assistant/`: the OpenRouter free router, managed
personality/tool/operating notes, quiet follow-through heartbeats, a Pacific
09:00 briefing, twice-hourly daytime health watch, and one bounded daily
improvement session. Stable automation declaration keys preserve history and
operator pauses. Reconciliation preserves unrelated security, memory, and
research routines.
The existing allowlisted owner supplies the Discord DM route;
ambiguous routing defers scheduling without breaking gateway startup. Verify
`assistant-reconciliation.json` reports `ready` as well as Pod readiness.
Bootstrap retains original files privately and
preserves personal memory. The Pod annotation hashes the full bundle so GitOps
changes take effect on restart. See the app README for validation and rollback;
configured `openrouter/free` is not proof of account access until a real turn
succeeds. The managed provider uses LiteLLM and its dedicated file-backed key;
Astra/Codex is not an active recovery route.

OpenClaw persists runtime state on the `openclaw` PVC under `/data/openclaw`.
The `operator-toolbox` init container installs the operator command set with
Nix, then shares both `/toolbox/profile` and `/nix` with the app and bootstrap
containers. Keep the copied Nix database and shared store as a matched unit:
copying only the profile runtime closure while copying the full database leaves
missing `.drv` entries, and fresh agent shells fail when `nix develop` evaluates
the homelab flake.

## Home Assistant egress

The [tokenless service account and egress policy](../../clusters/homelab/apps/home-assistant/kustomization.yaml)
allow CoreDNS as the verified Home Assistant dependency during policy audit. Its integrations are
configured on the retained private claim. Before enforcement, reconcile each
required MQTT or HTTPS destination and port with its integration owner and
verify the request under Cilium audit. UDP 1900 alone does not establish a
working SSDP route from a pod to the LAN. Verify that route and its required
scope before granting multicast.

Check the [frontend over a port-forward](../runbooks/home-assistant.md)
before and after an identity change. For configured instances, keep a fresh
native backup and its emergency kit off-node and verify recorder history.
Before onboarding, confirm the setup screen and incomplete steps remain intact
without creating an account. Use a [stopped full-claim copy](../guides/application-recovery.md#stopped-configuration-captures)
when native backups are unavailable. Keep the original claim and check the
new pod identity, readiness and the same bound claim after sync.
Leave Cilium in audit until configured integrations have been tested.

## Deluge gateway follow-up

The [Deluge HTTPRoute](../../clusters/homelab/apps/deluge/httproute.yaml)
uses [media administrator SSO](../guides/sso-media.md#media-administrator-access).
The dedicated Tailscale proxy initially timed out resolving the Kubernetes
API until its network policy was reconciled. Check the proxy and gateway
before investigating the Web password. Deluge uses port 8112 outside
ambient mTLS. The daemon RPC and VPN keep their existing credentials.


## Deluge VPN egress

[Deluge's Gluetun startup](../../clusters/homelab/apps/deluge/values.yaml)
loads WireGuard keys and the IPv4 tunnel address from the private profile.
The [egress policy](../../clusters/homelab/apps/deluge/wireguard-egress.yaml)
permits UDP 1637 to the complete public set of 255 IPv4 AirVPN WireGuard
peers. The [Gluetun provider](https://github.com/qdm12/gluetun/blob/v3.41.3/internal/provider/airvpn/connection.go)
chooses a peer at runtime. Keep the chosen address and private profile out of
Git. This limits the outer tunnel. Applications using the tunnel retain
dynamic internet access for torrent peers. The VPN firewall is still required.

```sh
jq -r '.airvpn.servers[] | select(.vpn == "wireguard") | .ips[] | select(contains(":") | not)' servers.json |
  LC_ALL=C sort -u | shasum -a 256
```

Stage additions before a reconnect and remove obsolete destinations after
verification. Hold automatic sync and reconcile only the policy. Check that
the current peer is covered in a private operator session, including after
reconnect. If coverage fails, stay in audit and revert the policy separately.
Keep the Gluetun firewall active and verify WireGuard handshake, VPN egress,
RPC, Prometheus metrics and the normal UI route before enforcement. Use the
[Deluge health checks](../operations/validation-gates.md#deluge-daemon-health).

## Zimaboard-0 Resource Envelope

A seven-day Prometheus review on 2026-08-26 found that scheduling requests did
not describe the work pinned to `zimaboard-0`. Deluge's `port-config` helper
used about `905m` CPU at p95 while retrying a console-output false negative
every two seconds, and `daemon-metrics` used about `296m` because every scrape
spawned `deluge-console`. The Deluge app itself measured `437m` CPU and `213Mi`
memory at p95. Prowlarr, Radarr, and Sonarr stayed below `24m` CPU p95 but each
needed roughly `134-171Mi` memory. OpenClaw measured about `995m` CPU and
`1.8Gi` memory at p95. Multiple app pod series exceeded `4Gi`, maxima approached
`6Gi`, and three containers terminated as OOMKilled.

Desired state now bounds every long-running container. Deluge verifies typed
`core.conf` values, backs failed startup reconciliation off to 60 seconds,
rechecks every five minutes, and refreshes cached health metrics once per
minute. OpenClaw caps init and app CPU bursts and cannot schedule on an Octelium
dataplane node. Its `4Gi` app limit deliberately trades an app OOM for worker
health after a 2026-08-28 rise to `5.36Gi` immediately preceded loss of the
8 GiB worker. The three Servarr apps have explicit requests and limits.
Re-measure after 48 hours of healthy runtime before raising a limit or relaxing
affinity.

Use [Workload Inventory](inventory.md) as the current cross-workload summary and read the named
source manifests before changing an application.

The September 6 [Deluge CPU Audit — 2026-09-05](../operations/deluge-cpu-audit-2026-09-05.md) isolates Gluetun's
sustained 300m use mostly to its main process while VPN and RPC health remain
good. The temporary profiler was retired before activation. Re-measure the
current load before changing the CPU cap.

## Prometheus

Prometheus owns the durable notification path from in-cluster alert rules to
Alertmanager and its native Discord receiver. It selects repo-owned `ServiceMonitor`
objects and repo-owned `PrometheusRule` objects in the `monitoring` namespace
without requiring Helm release labels, so cross-workload alert coverage can
live beside the responsible application manifests.

The [Prometheus server policy](../../clusters/homelab/apps/prometheus/server-policy.yaml)
selects the server StatefulSet's service account and operator label. Grafana,
Uptime Kuma, and Prometheus itself reach it through HBONE. The
[Istio authorization policy](../../clusters/homelab/apps/prometheus/authorizationpolicy.yaml)
limits each identity to its application listener. The server uses HBONE for
monitoring scrapes and alert delivery. It uses direct metrics ports for Argo CD,
Harbor, Istio system components, CoreDNS, and Deluge. Kubernetes discovery and
API metrics use the API server, and kubelet metrics use the node identities.
When changing a scrape or its transport, update the server allowlist and the
destination policy together. Compare healthy targets and Alertmanager delivery
before and after enforcement, and verify Grafana queries and the Uptime Kuma
check.

Argo CD application health and sync alerting has a Prometheus-native safety
net in `clusters/homelab/apps/prometheus/argocd-prometheusrules.yaml`. Keep
that rule file aligned with the Grafana-managed Argo CD alerts, but do not
depend on Grafana rule evaluation for the only Argo CD notification path. After
rollout, validate that the `argocd-application-health` `PrometheusRule` is
present and that Prometheus is receiving `argocd_app_info`.

Grafana persists provisioned alerts in its PVC-backed database. Retiring a
rule requires `deleteRules` in `clusters/homelab/apps/grafana/values.yaml` and
an alerting provisioning version bump; removing it from `groups` alone does
not delete the existing rule.

[Monitoring Resource Requests](../operations/monitoring-resource-requests.md) records the September 2026
memory measurements, explicit monitoring reservations, scheduling-fit model,
and required post-rollout checks. These requests protect scheduler accounting;
the cluster's remaining failover-capacity deficit remains open.

## Sonarr

The [Sonarr initializer](../../clusters/homelab/apps/sonarr/values.yaml)
sets and verifies `AuthenticationMethod=External` and
`AuthenticationRequired=Enabled`. Like Radarr, its init
containers normalize `config.xml` under the private QNAP `active/` directory,
which the app mounts at `/config`. The Sonarr backup CronJob writes archives
to the separate `sonarr-config` claim. The previous local claim is retained.
Follow the [config recovery procedure](../guides/storage-nfs.md#radarr-and-sonarr-configuration-recovery)
to restore the active configuration and verify integrations.

Sonarr requests `192Mi` and permits `512Mi` of memory. Two October 29 OOM
restarts at the former `256Mi` limit interrupted compatibility repairs; one
left a partial copy that native recovery completed from the preserved download.
The [import memory runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/sonarr/README.md#import-memory)
requires a single validated copy import after GitOps rollout, with memory,
restart and node-pressure checks every 30 seconds through completion plus two
minutes, bounded at ten minutes. Verify the replacement, retained source and
Plex catalog before resuming serialized repairs. Stop on another OOM, restart
or node memory-pressure event; keep source downloads for recovery.

## Prowlarr network policy

The [Prowlarr policies](../../clusters/homelab/apps/prowlarr/networkpolicy.yaml)
select the ambient Deployment. The Envoy gateway, Uptime Kuma, Radarr and
Sonarr reach TCP 9696 over HBONE using their own service accounts. Health
probes use loopback. Prowlarr reaches media PostgreSQL and the two Arr APIs
over HBONE.

Cilium observes CoreDNS answers on TCP and UDP 53 so it can allow TCP 443
to addresses learned for `iptorrents.com` (indexer), `indexers.prowlarr.com`
(definition updates) and `prowlarr.servarr.com` (time, notifications and
update checks). The DNS wildcard preserves existing lookups. It grants no
general HTTPS access.

[Radarr](../../clusters/homelab/apps/radarr/networkpolicy.yaml) and
[Sonarr](../../clusters/homelab/apps/sonarr/networkpolicy.yaml) need
`discord.com` in both the DNS and TCP 443 rules for webhook delivery.
Verify connectivity from each pod with a GET to
`https://discord.com/api/v10/gateway` without sending a message.
From Prowlarr, check `https://prowlarr.servarr.com/v1/time` and the
definition endpoint for the running version. Revert the corresponding
policy additions through GitOps to withdraw these permissions.

If Radarr reports unavailable indexers, check Prowlarr's failure history.
A 429 from Prowlarr can indicate local backoff after a connection timeout.
Verify DNS and TLS from Prowlarr, then check for a successful indexer query
after backoff expires. Confirm unrelated registry HTTPS remains blocked.
Revert the policy change through GitOps to remove the indexer grant.

## QNAP media playback policy

The [October 28 playback investigation](../guides/arr-playback-policy.md)
records a Roku session that buffered during software conversion on the
QNAP TS-451+. Keep that measurement separate from the current selection
policy. Sonarr and Radarr share a downloads claim but mount separate
libraries. Check import completion at `/tv` or `/movies` before testing
direct playback on the client.

## Bazarr

[Bazarr's runbook](https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/bazarr/README.md) owns the
historical English subtitle policy, Sonarr/Radarr bootstrap, provider setup,
and acceptance. Both media roots match their source applications, so no path
mapping is needed. The app runs on `zimaboard-0` with its retained local
Bazarr config claim. Its resource reservations need validation against live
library scans.

The first rollout on 2026-10-05 confirmed the same
[Talos subPath mount boundary](../operations/openclaw-runtime-state.md#direct-mount-identity)
seen with OpenClaw. Host and Arr pods had regular XML files, but kubelet's
isolated overlay exposed directories at the individual file mount paths. The
current configure init container mounts each Arr QNAP claim's `active`
directory read-only and reads `config.xml` within it. Source mounts are
limited to that init container. See the
[Bazarr values](../../clusters/homelab/apps/bazarr/values.yaml).

Use `https://bazarr.stinkyboi.com` on the private Traefik listener. Publish
the Bazarr image digest through the existing exact-main `harbor-mirror.yml`
`image_scope=bazarr` path before application registration, because Talos disables
upstream fallback. The PostSync initial-backup hook proves the first archive
after configuration; nightly backups follow at 04:45 Pacific. The separate
`finish-setup` command waits for import and search completion outside Argo's sync
timeout. Verify
an actual downloaded sidecar subtitle before treating a healthy pod as completed
subtitle setup.

Initial backup acceptance on 2026-10-05 found finalized archives followed by
`OSError` and leftover temporary directories on NFS. The helper's SQLite
transaction contexts left both connections open at directory cleanup, confirmed
by a regression test. Explicit connection closure now precedes archiving and
cleanup. Open-file NFS cleanup failure fits the live evidence; the original
errno was not retained. Require a successful hook with a verified archive
before considering backup acceptance complete.

## Agent runtime recovery

Standard OpenClaw runs one replica on zimaboard-1 with its proxy component and retained PVC.
Kagent resumes its controller, UI, assistant and original ephemeral PostgreSQL deployment.
The emptyDir starts fresh and loses data on pod replacement. The staged QNAP claims stay isolated.
AgentBox runs one runc box on acer with its original local claims. Only pilot A leaves
the zero-pod Cilium maintenance hold. Check actual memory pressure alongside requests.
For rollback, revert replica counts in Git before reverting automated sync.

OpenClaw resolves its pinned toolbox through GitHub and the Nix cache using
Cilium DNS tracking and named HTTPS destinations. Check the toolbox init logs
for download errors. Kagent retries transient Argo health evaluation failures
up to five times with one to five minutes between retries. The LiteLLM application reconciles the AgentBox inference
proxy in ai. The pilot identity and its egress policy remain in pilot A.

Kagent must finish migrations and manager initialization before serving HTTP.
The controller gets three minutes to open its existing /health endpoint after
the chart default restarted it during setup. Check controller logs and the
startup probe events if the endpoint remains unavailable.

The Kagent controller needs both its Cilium API egress and a matching
[control-plane ingress selector](../../clusters/homelab/platform/cilium/workload-policy/control-plane-host-ingress.yaml)
for TCP 6443. Repeated SYN packets without replies after database migrations
indicate a missing return path or host denial. Verify the controller identity
and manager startup before changing probes.

Terragrunt owns the Kagent Application registration. Reconcile that unit
if the Application disappears. Argo self-healing corrects drift in its
children while the registration exists. Pruning remains disabled.

## Renovate scheduling

The [hourly job](../../clusters/homelab/apps/renovate/cronjob.yaml) has a
55-minute deadline including time pending on the verified cache node.
A 28-minute wait left only 12 minutes of execution under the former deadline.
Compare the Job start time with the container start time when diagnosing
DeadlineExceeded. Keep Forbid concurrency and the cache lock. Check the next
scheduled completion and the Software Delivery heartbeat together.
