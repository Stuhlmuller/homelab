# Shared public Cloudflare tunnel

This Application stages a replacement for the legacy shared connector at zero
replicas. It uses the same Istio ingress gateway for the apex, Mastodon,
Fleet, Policy Bot callback, and n8n callback. Mastodon allows only the
federation paths in the Cloudflare configuration. Fleet setup and webhook
path restrictions remain in their owning Istio routes. The final ingress rule
rejects unrecognized hostnames.

## Activate the handoff

Apply the placeholder SSM contracts through the protected Terragrunt path.
The replacement needs the existing tunnel identity so published DNS names
keep their CNAME target. Provision the two new SSM values through a reviewed
credential transfer that copies the UUID and matching credentials JSON from
the legacy contracts without exposing either value. If External Secrets read
the placeholders, bump the ExternalSecret's credential-refresh annotation
through reviewed GitOps after transfer.

Verify the retained DNS and routes, finish retiring Bazel and OpenWiki, and
move remaining Octelium consumers before increasing the replica count. Compare
the origin, SNI, path, and fallback behavior for every retained public route.
Wait for the replacement replicas to connect and verify public behavior before
draining the legacy connector. Preserve the existing tunnel identity for
rollback. Cloudflare can drop in-flight long-lived connections when the old
connector stops.

[Cloudflare configuration update procedure](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/local-management/configuration-file/#update-a-configuration-file)
