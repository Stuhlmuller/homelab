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
The projection leaves workloads, service accounts, routes and the shared
tunnel deployment unchanged.

After sync, confirm the ExternalSecret is Ready and verify target name and type
without reading Secret data. Test the credential with a short-lived Pod that
uses `imagePullSecrets` without mounting the Secret. Verify that pull before
migrating the connector.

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
