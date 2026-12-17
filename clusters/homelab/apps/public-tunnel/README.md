# Shared public Cloudflare tunnel

This Application runs two replicas of the shared Cloudflare connector.
It uses the same Istio ingress gateway for Mastodon, Fleet, Policy
Bot callback, and n8n callback. Mastodon allows only the federation paths in
the Cloudflare configuration. Fleet setup and webhook
path restrictions remain in their owning Istio routes. The final ingress rule
rejects unrecognized hostnames. The OpenWiki viewer retains its direct origin
configuration and its public DNS remains unpublished.

## Connector and cache policy

Keep both Kubernetes NetworkPolicies as ingress and egress isolation.
The [Cilium rules](cilium-policy.yaml) allow the connector to contact
CoreDNS, the Istio gateway over TLS and the two configured HTTP origins
by namespace, ServiceAccount and workload label. Only the connector
can call the cache from a Pod. Cache egress stays closed. Both workloads
use local kubelet probes. Neither is enrolled in ambient mTLS.

For the global IPv4 tunnel, allow only TCP and UDP 7844 to the
[Cloudflare region addresses](https://developers.cloudflare.com/tunnel/configuration/#firewall-rules).
Software self-update is disabled. No public HTTPS grant is needed.
Before changing region or IP family, compare both published sets with
`dig +short A region1.v2.argotunnel.com` and its region2 equivalent.
Review any change to the /32 list and its regression test together.

Hold automatic sync before merging. Selectively sync the cache Cilium
policy before narrowing its Kubernetes policy. Check the empty CAS
object and blocked status path below. Repeat in that order for the
connector, verifying both replicas, Fleet health, the cache and webhook
routing before restoring automatic sync. Check policy counters for
each origin in use and both tunnel replicas. Cilium audit forwards
unmatched traffic, so check effective grants separately from reachability.
On failure stop, restore the previous affected policy from the reviewed
revision and verify the same paths before reconciling a revert.

## Bazel cache backend

The cache route points to the `bazel-cache` Service in `public-tunnel`.
Its password inherits the same managed generator used during the handoff.
Check the Service, Deployment, and Secret before changing the cache route.

## Harbor Docker Hub reader

The [ExternalSecret](harbor-pull-secret.yaml) projects the existing
project-only `proxy-dockerhub` reader into this namespace. Its exact parameter,
name, target, Docker config type, and single-key mapping are allowed by the
scoped reader rule in [`policy/kubernetes.rego`](../../../../policy/kubernetes.rego).

[Cloudflared](deployment.yaml) uses the reader through `imagePullSecrets`.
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

Follow the [held renderer handoff](../../../../docs/argocd-image-updater.md#cloudflared-runtime-updates)
to protect the running connector and ConfigMap, seed the first digest,
verify both replacements and public routes, and restore normal reconciliation.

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
pair every five minutes. With the updater and automatic sync held, manually
sync the unseeded chart to install the namespace and supporting resources.
Check that the connector credentials and pull reader are Ready without
displaying their contents. Then follow the digest seed and selective
Deployment sync in the [Cloudflared handoff](../../../../docs/argocd-image-updater.md#cloudflared-runtime-updates).

After reconciliation, require both replicas Ready. Check
`cloudflared_tunnel_ha_connections` at `/metrics` on each replica and run
the public route probes. Verify the origin, SNI, allowed paths, and fallback
for each retained hostname. See the [native ingress and DNS retirement](../traefik/CUTOVER.md#octelium-native-ingress-retirement)
for DNS acceptance and previous handoff evidence.

[Cloudflare configuration update procedure](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/local-management/configuration-file/#update-a-configuration-file)
