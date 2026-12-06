# Shared public Cloudflare tunnel

This Application runs two replicas of the shared Cloudflare connector.
It uses the same Istio ingress gateway for Mastodon, Fleet, Policy
Bot callback, and n8n callback. Mastodon allows only the federation paths in
the Cloudflare configuration. Fleet setup and webhook
path restrictions remain in their owning Istio routes. The final ingress rule
rejects unrecognized hostnames. The OpenWiki viewer retains its direct origin
configuration and its public DNS remains unpublished.

## Stage the Bazel backend

If the public Bazel cache still serves CI, stage the same cache in
`public-tunnel` before moving its Cloudflare route. Both SSM parameters use
the same managed password generator, including when that password rotates.
Check the new Service, Deployment, and Secret readiness before changing the
old connector's origin. Both connectors must use one cache Service before
their replicas overlap.

## Activate the handoff

Keep both connectors declared while staging the credential transfer. Verify
that the retained Cloudflare records point to the incumbent tunnel and that
the credentials JSON matches that tunnel UUID. Dispatch the protected
`Terragrunt Apply` workflow at the exact current main revision with
`argocd_app: public-tunnel`. The workflow checks the app's prerequisites
and applies the policy-checked shared SSM plan before registering the app.
OpenTofu reads the two legacy values ephemerally and supplies the new
SecureStrings through write-only attributes.
External Secrets refreshes the staged pair every five minutes. Verify the
new target matches the legacy identity without printing either credential.

Once the transfer and replacement are verified, remove the two
`source_parameter` references while keeping their write-only versions. Keep
the descriptions and encryption settings stable through that change. A
future write-only version bump replaces the parameter value with its configured
input. A fresh install supplies external tunnel credentials separately.

Before activating replicas, complete the [native ingress and DNS retirement](../traefik/CUTOVER.md#octelium-native-ingress-retirement).
Verify the five retired address records stay absent after the old maximum TTL
and the apex MX and TXT records are intact. Compare the origin, SNI, path, and
fallback behavior for each retained public route while the incumbent serves
traffic. Both connectors must use the same Bazel backend while that route is
retained.
Wait for both replacement replicas to become Ready. Check each replica's
`cloudflared_tunnel_ha_connections` at `/metrics` and confirm the replacements
proxy requests during the public route probes before draining the legacy
connector. Preserve the existing tunnel identity for rollback. Cloudflare can
drop in-flight long-lived connections when the old connector stops.

[Cloudflare configuration update procedure](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/local-management/configuration-file/#update-a-configuration-file)
