---
type: runbook
title: "Shared public Cloudflare tunnel"
description: "Shared public Cloudflare tunnel in the homelab."
tags: [homelab, operations]
verified:
  - by: openwiki/0.7.0
    at: 2026-12-31T04:36:47.635Z
sources:
  - id: openwiki-source-f6c097fc7c1bcd916f1799e6
    resource: repo://clusters/homelab/apps/public-tunnel/configmap.yaml
generated: { by: "codex", at: "2026-12-31T04:36:47.635Z" }
---

# Shared public Cloudflare tunnel

This Application runs two replicas of the shared Cloudflare connector.
The `homelab-public` tunnel forwards only Mastodon federation paths and the
n8n and Policy Bot callback hosts to the Istio gateway. Other requests receive
404. OpenWiki uses [private ingress](../operations/wiki-maintenance.md#private-viewer).

## Connector policy

[Cilium](../../clusters/homelab/apps/public-tunnel/cilium-policy.yaml) permits DNS,
TLS to the gateway and Cloudflare transport. [Istio](../../clusters/homelab/apps/public-tunnel/authorizationpolicy.yaml)
requires strict mTLS and denies inbound workload traffic. The rewritten kubelet
source can reach the readiness probe on TCP 2000.

For the global IPv4 tunnel, allow only TCP and UDP 7844 to the
[Cloudflare region addresses](https://developers.cloudflare.com/tunnel/configuration/#firewall-rules).
Software self-update is disabled. No public HTTPS grant is needed.
Before changing region or IP family, compare both published sets with
`dig +short A region1.v2.argotunnel.com` and its region2 equivalent.
Review any change to the /32 list and its regression test together.

### Reconcile one workload at a time

1. Save the Application settings, image override and route results. Hold automated
   sync and retries before selective recovery. Stop on unexpected changes.
2. Check both connector replicas and their registered tunnel ID against the
   three proxied DNS targets. Never delete an active tunnel during handoff.
3. Test federation and both webhook routes. A rejected synthetic request proves
   routing only. Check signed deliveries separately. On failure restore the prior
   working configuration through protected delivery before releasing holds.

## Harbor Docker Hub reader

The [ExternalSecret](../../clusters/homelab/apps/public-tunnel/harbor-pull-secret.yaml) projects the existing
project-only `proxy-dockerhub` reader into this namespace. Its exact parameter,
name, target, Docker config type, and single-key mapping are allowed by the
scoped reader rule in [`policy/kubernetes.rego`](../../policy/kubernetes.rego).

[Cloudflared](../../clusters/homelab/apps/public-tunnel/deployment.yaml) uses the reader through `imagePullSecrets`.
Check that the ExternalSecret is Ready and the generated Secret has type
`kubernetes.io/dockerconfigjson` without printing its contents. Before a
rollout, run the intended image with `--version` in a disposable Pod. Use
the pull reader without mounting it or the tunnel credentials. Compare
the runtime digest with the reviewed image.

The Deployment keeps two replicas available and allows one surge Pod.
Check `kubectl -n public-tunnel rollout status deployment/cloudflared`,
both Pods for readiness and matching runtime digests. Verify the three routes and the 404 fallback. If the new
Pods cannot pull, keep the old connectors serving and repair the reader.
For a bad release, restore the previous verified image through Harbor.

## Cloudflared image updates

Native Image Updater follows the Docker Hub proxy's `latest` channel. Helm
renders the connector only after the Application supplies an immutable
`image.ref` from that repository. The original ConfigMap, credentials,
and network policies retain their identities.

Verify the [runtime digest and rollback path](../guides/argocd-image-updater.md#cloudflared-runtime-updates)
after a new release. Keep the previous immutable reference privately for
rollback. Leave the ConfigMap in place.

## Provision tunnel credentials

The [credential handoff](https://github.com/Stuhlmuller/homelab/pull/2330)
copied the existing tunnel identity to `/homelab/public-tunnel/` before
the [legacy connector was removed](https://github.com/Stuhlmuller/homelab/pull/2357).
The two destination SecureStrings use write-only version `1`. A version
bump writes the configured input, so provision externally managed values
through the operator's secret process.

For a fresh install, apply the shared SSM declarations to create the slots.
Provision `cloudflare-tunnel-credentials-json` and `cloudflare-tunnel-id`
under `/homelab/public-tunnel/` with a credential and matching tunnel UUID
from the same Cloudflare tunnel. Then register `public-tunnel` through
the protected `Terragrunt Apply` workflow. External Secrets refreshes the
pair every five minutes. Automatic sync installs the namespace, credentials
and pull reader. Check their Ready conditions without printing secret data.
The native updater supplies the first digest. If this stalls, use the
[manual recovery procedure](../guides/argocd-image-updater.md#cloudflared-runtime-updates)
with automatic sync and the updater paused.

After reconciliation, require both replicas Ready. Check
`cloudflared_tunnel_ha_connections` at `/metrics` on each replica and run
the public route probes. Verify the origin, SNI, allowed paths, and fallback
for each retained hostname. See the [native ingress and DNS retirement](traefik-cutover.md#octelium-native-ingress-retirement)
for DNS acceptance and previous handoff evidence.

[Cloudflare configuration update procedure](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/local-management/configuration-file/#update-a-configuration-file)
