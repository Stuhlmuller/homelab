# Shared public Cloudflare tunnel

This Application runs two replicas of the shared Cloudflare connector.
It uses the same Istio ingress gateway for Mastodon, Fleet, Policy
Bot callback, and n8n callback. Mastodon allows only the federation paths in
the Cloudflare configuration. Fleet setup and webhook
path restrictions remain in their owning Istio routes. The final ingress rule
rejects unrecognized hostnames. The OpenWiki viewer retains its direct origin
configuration and its public DNS remains unpublished.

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
pair every five minutes. Verify its Ready condition without displaying
credential values.

After reconciliation, require both replicas Ready. Check
`cloudflared_tunnel_ha_connections` at `/metrics` on each replica and run
the public route probes. Verify the origin, SNI, allowed paths, and fallback
for each retained hostname. See the [native ingress and DNS retirement](../traefik/CUTOVER.md#octelium-native-ingress-retirement)
for DNS acceptance and previous handoff evidence.

[Cloudflare configuration update procedure](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/local-management/configuration-file/#update-a-configuration-file)
