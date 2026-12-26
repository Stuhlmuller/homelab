---
type: guide
title: "Platform sign-on compatibility"
description: "Browser identity, machine access and recovery boundaries for the platform services."
tags: [homelab, guides, authentication]
generated: { by: "codex", at: "2026-12-26T05:38:31.103Z" }
sources:
  - id: openwiki-source-5ab9fc734a605a708901b1cd
    resource: repo://clusters/homelab/apps/uptime-kuma/httproute.yaml
  - id: openwiki-source-1a87d5e6e475cb365af108da
    resource: repo://clusters/homelab/apps/uptime-kuma/status-pages/httproute.yaml
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T07:08:18.012Z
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
| [AdGuard Home](../../clusters/homelab/apps/adguard/externalsecret.yaml) 1.0.2 | Local bcrypt admin | [Configuration](https://github.com/AdguardTeam/AdGuardHome/wiki/Configuration) defines users. OIDC and identity headers unverified. Trusted proxies convey client IP. | Pocket ID protects both the shared console and control API. Only the dedicated Envoy identity can reach port 3000 through the mesh. Keep both DNS machines and TCP/UDP 53 independent during outages. |
| [Home Assistant](../../clusters/homelab/apps/home-assistant/) 2026.11.2 | Native owner and users | [Core providers](https://www.home-assistant.io/docs/authentication/providers/) do not list OIDC or trusted user headers. Network trust would identify the proxy. | Keep native login. Browser redirects on the whole host break Companion app token exchange, long-lived tokens, webhooks and WebSocket auth. Check [owner recovery and API responses](../runbooks/home-assistant.md). |
| [Uptime Kuma](../../clusters/homelab/apps/uptime-kuma/reconcile.js) 2.5.13 | Shared administrator and monitor reconciler | Envoy OIDC with monitoring-admins and Kuma disableAuth after [cutover checks](../runbooks/pocket-id.md#uptime-kuma). | Allow tailnet reads of published status pages. Protect the dashboard and [WebSockets](https://github.com/louislam/uptime-kuma/wiki/Reverse-Proxy) together. Keep the password for machine login and rollback. |
| Fleet (retired) | Entra SAML console and local recovery | Historical Fleet Free SAML deployment; console OIDC and identity headers were unverified. | Fleet and its Entra registration are retired. Do not use the historical SAML or MDM procedures. |
| [Policy Bot](../../clusters/homelab/apps/policy-bot/externalsecret.yaml) 952eca30549c | GitHub App and [GitHub OAuth](https://github.com/palantir/policy-bot#configuration) | No verified Pocket ID provider or trusted user header. | Keep GitHub identity for repository access. An extra gate cannot supply delegated GitHub rights. Preserve OAuth return and signed deliveries separately. |
| [Argo CD](../../IaC/terragrunt-catalog/units/live/argocd-control-plane/terragrunt.hcl) 3.4.14, Dex 2.45.1 | Dex Entra connector keyed by oid. Default readonly and explicit admins. | [OIDC through Dex or directly](https://argo-cd.readthedocs.io/en/release-3.4/operator-manual/user-management/) in OSS. No trusted username header assumed. | Late native migration. Reuse Dex with a distinct connector and /api/dex/callback. Connector selection may remain. Preserve CLI SSO, gRPC, API tokens and independent local recovery. |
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

Compare the [Traefik routes](../../clusters/homelab/apps/traefik/route-config/routes.yaml)
with each dedicated Gateway. For example, [Uptime Kuma](../../clusters/homelab/apps/uptime-kuma/httproute.yaml)
uses its own Gateway and Service port 3001. Earlier overlap observations
included Fleet, which has since retired. Test any remaining listeners with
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

The [runtime initializer](../../clusters/homelab/apps/adguard/init-config.py)
validates the SSM-backed administrator hash, then clears users only in
the writable copy when the overlay supplies the exact policy callback.
[AdGuard 1.0.2](https://github.com/AdguardTeam/AdGuardHome/blob/v1.0.2/internal/home/authhttp.go)
skips local login with an empty user list. This includes the control
API. Treat the entire console as shared administrator access. Keep the
OIDC policy, dedicated listener, Cilium isolation and strict mesh identity
together. Local probes no longer require inbound port 3000 grants.

Open the [root](https://adguard.stinkyboi.com/) after consent. A bookmarked
login page can still show the old form. Anonymous requests to both the root
and `/control/status` must challenge at Pocket ID. Verify DNS through both
proxy Services on TCP and UDP 53 after a rollout. Both use one server
and will pause briefly during replacement.

For recovery, remove the initializer arguments and corresponding Kustomize
replacement in one change while retaining the route policy. Verify the
local challenge returns before changing any proxy grant. Use a protected
operator tunnel and the managed SSM password if the issuer is unavailable.
Never publish the userless server through a second listener.
