---
type: runbook
title: "Shared public Cloudflare tunnel"
description: "Shared public Cloudflare tunnel in the homelab."
tags: [homelab, operations]
---

# Shared public Cloudflare tunnel

This Application runs two replicas of the shared Cloudflare connector.
It uses the same Istio ingress gateway for Mastodon, Fleet, Policy
Bot callback, and n8n callback. Mastodon allows only the federation paths in
the Cloudflare configuration. Fleet setup and webhook
path restrictions remain in their owning Istio routes. The final ingress rule
rejects unrecognized hostnames. The OpenWiki viewer retains its direct origin
configuration and its public DNS remains unpublished.

## Connector and cache policy

The connector, cache and viewer enroll in [ambient mode](https://istio.io/latest/docs/ambient/usage/add-workloads/)
by Pod label. The Kubernetes NetworkPolicies isolate both directions.
[Cilium](../../clusters/homelab/apps/public-tunnel/cilium-policy.yaml) permits CoreDNS, the existing TLS gateway and
the two named origins. Only the Cloudflared account with the connector
labels can reach the cache and [viewer](../../clusters/homelab/apps/openwiki/cilium-policy.yaml)
on HBONE TCP 15008. Both origins have no outbound grants.
[Istio](../../clusters/homelab/apps/public-tunnel/authorizationpolicy.yaml) requires strict mTLS, denies inbound
workload connections to the connector and authorizes its principal on
inner TCP 8080 at the cache and [viewer](../../clusters/homelab/apps/openwiki/authorizationpolicy.yaml).
Only the [rewritten kubelet source](https://istio.io/latest/docs/ambient/usage/networkpolicy/)
can use the cleartext probe ports, 2000 on the connector and 8080
on each origin. The application routes and public DNS stay unchanged.

For the global IPv4 tunnel, allow only TCP and UDP 7844 to the
[Cloudflare region addresses](https://developers.cloudflare.com/tunnel/configuration/#firewall-rules).
Software self-update is disabled. No public HTTPS grant is needed.
Before changing region or IP family, compare both published sets with
`dig +short A region1.v2.argotunnel.com` and its region2 equivalent.
Review any change to the /32 list and its regression test together.

### Reconcile one workload at a time

1. Save both Application specs, runtime image override, route results
   and current resource revisions. Hold automated sync and retries on
   both public-tunnel and openwiki before merging. Stop on any unexpected
   diff, image change or operation. Keep pruning off during selective sync.
2. At the signed merge, sync the connector peer and authorization rules,
   then its Cilium policy and Deployment. Check both Ready replicas,
   tunnel connections, DNS and gateway routes. The two direct origins
   can be unavailable until they also use HBONE.
3. Repeat for the cache alone. Check the public empty-object CAS read
   returns 200 and the status path returns 404. Then repeat for OpenWiki,
   checking the internal Service from a tokenless connector identity.
   Keep public DNS unpublished. For each origin require ambient capture,
   valid Cilium policy, authenticated connector traffic on inner 8080,
   denied unapproved traffic and healthy probes. Remove any test Pod
   by verified UID.
4. Recheck all routes and both Application revisions before restoring
   the saved sync settings. On failure keep both holds. Restore the
   previous signed resource versions in reverse workload order, keeping
   the same image override. Remove only newly introduced Istio resources
   after confirming ownership and withdrawal from ambient. Verify the
   original paths and reconcile a protected revert before releasing holds.

## Bazel cache backend

The cache route points to the `bazel-cache` Service in `public-tunnel`.
Its password inherits the same managed generator used during the handoff.
Check the Service, Deployment, and Secret before changing the cache route.

Image Updater tracks stable Bazel Remote releases through Harbor's Quay
proxy. The moving `latest` tag differed from the highest stable release at
enrollment. Keep the [bootstrap pin](../../clusters/homelab/apps/public-tunnel/bazel-cache/deployment.yaml)
until the [seven-day wait](../guides/argocd-image-updater.md#stable-releases-without-a-publisher-channel)
passes. Verify both images reconcile and only the cache Deployment changes
when `bazelCache.image.tag` advances. Require a ready cache, two ready
connectors, a successful empty CAS read and HTTP 404 on public `/status`.

For rollback, pause the shared updater and automated sync as described
in the [connector procedure](../guides/argocd-image-updater.md#cloudflared-runtime-updates).
Preserve `image.ref` and the cache claim. Restore the verified prior cache
tag and digest or remove only the two `bazelCache.image.*` overrides to
return to the reviewed bootstrap pin. Compare the render and sync only
the cache Deployment without pruning. Repeat the route checks before
resuming both controllers.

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
both Pods for readiness and matching runtime digests. Verify the public cache
serves the empty CAS object and returns 404 for `/status`. If the new
Pods cannot pull, keep the old connectors serving and repair the reader.
For a bad release, restore the previous verified image through Harbor.

## Cloudflared image updates

Native Image Updater follows the Docker Hub proxy's `latest` channel. Helm
renders the connector only after the Application supplies an immutable
`image.ref` from that repository. The original ConfigMap, credentials,
network policies and Bazel cache resources retain their identities.

Verify the [runtime digest and rollback path](../guides/argocd-image-updater.md#cloudflared-runtime-updates)
after a new release. Keep the previous immutable reference privately for
rollback. Leave the shared cache and ConfigMap in place.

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
