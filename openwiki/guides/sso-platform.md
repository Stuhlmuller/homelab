---
type: guide
title: "Platform sign-on compatibility"
description: "Browser identity, machine access and recovery boundaries for the platform services."
tags: [homelab, guides, authentication]
---

# Platform sign-on compatibility

This discovery snapshot compares source at `55b2f9f9` with live Pod images,
Application revisions, HTTPRoutes and the installed SecurityPolicy schema.
Digest prefixes identify running builds when the tag floats. A digest does
not identify a semantic version. Grafana, AdGuard and Traefik reported
`OutOfSync` during discovery. Verify the actual serving revision before
cutover. The sign-in outcomes below are predictions, pending functional tests.

## Browser applications

“Unverified” means no supported integration was established for the installed
build. Keep its login intact. The links in the first column lead to application
configuration and the capability links describe upstream support.

<!-- markdownlint-disable MD013 -->

| Service and observed build | Current identity | Native OIDC, license and trusted headers | Gateway fit, seamless access and migration risks |
| --- | --- | --- | --- |
| [Grafana](../../clusters/homelab/apps/grafana/values.yaml) 13.4.1 | Pocket ID for assigned viewers, Entra app roles and local admin | [Generic OAuth](https://grafana.com/docs/grafana/v13.2/setup-grafana/configure-access/configure-authentication/generic-oauth/) in OSS. [Auth proxy](https://grafana.com/docs/grafana/latest/setup-grafana/configure-access/configure-authentication/auth-proxy/) supports a username header. Team Sync requires Enterprise or qualifying Cloud. | Browser login starts Pocket ID automatically. Use the [recovery chooser](../runbooks/pocket-id.md#local-onboarding) for Entra or local recovery. Preserve existing account identities. Keep Grafana Live WebSockets, service tokens, API and data sources on native auth. Retain local and Entra login during the pilot. |
| [AdGuard Home](../../clusters/homelab/apps/adguard/externalsecret.yaml) 1.0.2 | Local bcrypt admin | [Configuration](https://github.com/AdguardTeam/AdGuardHome/wiki/Configuration) defines users. OIDC and identity headers unverified. Trusted proxies convey client IP. | Extra gate only on admin UI, still requires local login. Preserve authenticated control API and monitoring. Keep both DNS machines and TCP/UDP 53 independent during outages. |
| [Home Assistant](../../clusters/homelab/apps/home-assistant/) 2026.11.2 | Native owner and users | [Core providers](https://www.home-assistant.io/docs/authentication/providers/) do not list OIDC or trusted user headers. Network trust would identify the proxy. | Keep native login. Browser redirects on the whole host break Companion app token exchange, long-lived tokens, webhooks and WebSocket auth. Check [owner recovery and API responses](../runbooks/home-assistant.md). |
| [Uptime Kuma](../../clusters/homelab/apps/uptime-kuma/reconcile.js) next d4cc60d8f4f2 | Local admin and monitor reconciler | OIDC and identity headers unverified in this build. [Reverse proxy support](https://github.com/louislam/uptime-kuma/wiki/Reverse-Proxy) covers WebSockets. | An extra browser gate cannot provide seamless access with local login enabled. Preserve Socket.IO polling, upgrades, password-based automation and any push endpoints. Keep outage diagnosis independent. |
| [Fleet](../runbooks/fleet-free-entra.md) d275699e4c96 | Entra SAML console and local recovery | [SAML](https://fleetdm.com/docs/deploy/single-sign-on-sso) in [Free](https://fleetdm.com/pricing). Console OIDC and identity headers unverified. | Keep SAML. A gateway session cannot supply SAML NameID. Preserve precreated accounts, agent enrollment, API keys, MDM, Google Mac login and [setup denial](../../clusters/homelab/apps/fleet/httproute.yaml). |
| [Policy Bot](../../clusters/homelab/apps/policy-bot/externalsecret.yaml) 952eca30549c | GitHub App and [GitHub OAuth](https://github.com/palantir/policy-bot#configuration) | No verified Pocket ID provider or trusted user header. | Keep GitHub identity for repository access. An extra gate cannot supply delegated GitHub rights. Preserve OAuth return and signed deliveries separately. |
| [Argo CD](../../IaC/terragrunt-catalog/units/bootstrap/argocd/terragrunt.hcl) 3.4.14, Dex 2.45.1 | Dex Entra connector keyed by oid. Default readonly and explicit admins. | [OIDC through Dex or directly](https://argo-cd.readthedocs.io/en/release-3.4/operator-manual/user-management/) in OSS. No trusted username header assumed. | Late native migration. Reuse Dex with a distinct connector and /api/dex/callback. Connector selection may remain. Preserve CLI SSO, gRPC, API tokens and independent local recovery. |
| [Harbor](../../clusters/homelab/apps/harbor/values.yaml) 2.15.2 | db_auth, self-registration off, project robots | [Native OIDC](https://goharbor.io/docs/2.15.0/administration/configure-authentication/oidc-auth/) included. No verified identity header. | Last, conditional. Any non-admin local user prevents the supported mode change. Inventory users and project ownership without deleting accounts. Keep database auth if blocked. Preserve robots, scanner, OCI challenges, CLI secrets and node pulls. |

<!-- markdownlint-enable MD013 -->

For Grafana, register only
`https://grafana.stinkyboi.com/login/generic_oauth`. Restrict client assignment
to `monitoring-users` and `monitoring-admins`. Set `groups_attribute_path`
to `client_groups`. Use strict role
mapping without a catch-all Viewer assignment. Compare the pilot's existing
user ID, folder access and dashboard ownership before and after login. Stop if
a duplicate appears. Avoid email-only linking. Exercise the local form with
`?disableAutoLogin=true` before enabling automatic redirects.

Argo CD can reconcile the identity service and Harbor can supply its images.
Keep both recovery paths usable with Pocket ID down. Test a distinct
unprivileged subject before mapping administrators. Argo CD's readonly
default already grants access to authenticated users, so deny unassigned
users at the client. Preserve the original Entra mapping until independent
access works. Rehearse Harbor on an isolated restored database before any
mode change. Reverting Helm values alone may leave changed identities in SQL.

## Infrastructure and non-browser callers

- [Prometheus and Alertmanager](../../clusters/homelab/apps/prometheus/)
  3.11.3 and 0.32.1 stay internal. Preserve mesh policy, Grafana queries,
  rule evaluation, silences and notification webhooks. The documented
  [web configuration](https://prometheus.io/docs/prometheus/latest/configuration/https/)
  covers TLS and basic auth. No OIDC or user header is assumed. Use Grafana
  for browser SSO. [DevLake](../../clusters/homelab/apps/devlake/access.yaml)
  1.0.3 runs as a sidecar with a collector and MySQL. Its Grafana database
  access and internal API need no browser redirects or new published UI.
- [Bulldozer](https://github.com/palantir/bulldozer#configuration) 1.19.3
  and Policy Bot receive GitHub App deliveries on their separate Funnel
  hosts at `/api/github/hook`. Preserve signature checks. Keep the
  [enrollment signer](../../clusters/homelab/apps/codex-cloud-signer/)
  on its HMAC-verified POST path. These machine clients cannot complete
  browser authentication. Keep n8n's dedicated webhook routes separate.
- [Tailscale](../../clusters/homelab/apps/tailscale/) operator chart
  1.102.3 uses machine credentials. Keep tailnet enrollment, DNS, CI API
  proxy, Kubernetes RBAC, Talos certificates and recovery independent of
  the private issuer. Requiring the private issuer to join the network
  creates a cold-start loop. No Kiali or Octelium console appeared in the
  live Service or Deployment inventories or the current private routes.
  Historical console guidance does not justify republishing them.

## Verify the actual enforcement point

The [Traefik routes](../../clusters/homelab/apps/traefik/routes.yaml)
(build 1b619d8d1a5b) overlap Envoy HTTPRoutes for AdGuard, Fleet, Home
Assistant and Uptime Kuma. Test each hostname against both listeners with
the same TLS server name. Changing DNS alone leaves a possible alternate
path. Check the direct Service from an unrelated workload and verify that
Cilium and Istio allow only intended principals, ports and machine clients.
Retain the dedicated registry paths `/v2`, `/v2/*` and `/service/token`
with Authorization intact. Neither ingress controller needs an exposed UI.

[Envoy Gateway](../../clusters/homelab/platform/envoy-gateway/) v1.9.2
had zero SecurityPolicies at discovery. The installed schema supports
`oidc.forwardIDToken.header`, `forwardAccessToken`, refresh and logout.
Keep forwarding off unless a backend explicitly consumes the token.
[OIDC callbacks and logout](https://gateway.envoyproxy.io/v1.9/tasks/security/oidc/)
must match the protected route. Use host-only cookies. Verify local logout,
provider logout and a second application's session separately.
[JWT claim rules](https://gateway.envoyproxy.io/docs/tasks/security/jwt-claim-authorization/)
require a verified JWT principal. A successful OIDC redirect alone does
not establish one. Verify issuer, audience, token source and group array
before relying on claim rules. Reject spoofed headers and unassigned users
even with an existing provider session.

## AdGuard browser boundary

The [generated credential](../../clusters/homelab/apps/adguard/oidc.yaml)
belongs to the dedicated administration route. The browser client uses
`https://adguard.stinkyboi.com/oauth2/callback` and
`infrastructure-admins`. Its proxy can reach the issuer over ambient mTLS.
Staging the credential and identity grants leaves the local administrator
and API intact. Keep both DNS listeners independent of browser login.
Before removing the local challenge, test an authorized session and
revocation, inspect control API callers and verify the only route to
port 3000 is the dedicated Envoy identity. Revert the route policy before
retiring the client only while local authentication is enabled.

During the provisioning window, run
`python3 scripts/pocket-id-clients.py --adguard`. The helper expects only
the enrolled owner in the managed infrastructure group. It checks the
callback, PKCE and assigned group before installing the generated secret.
Keep the client isolated from DNS traffic and test the browser policy
before changing the application.

The [AdGuard overlay](../../clusters/homelab/apps/adguard/kustomization.yaml)
applies the browser policy to the sole administration HTTPRoute, including
`/control`. Expect an anonymous browser to reach Pocket ID. The local form
remains until the assigned and denied flows have been tested. Anyone using
the browser URL for scripted Basic authentication must keep a separate
authenticated machine path before relying on this cutover. Check the
primary and secondary DNS endpoints independently on TCP and UDP 53.
