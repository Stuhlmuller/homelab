---
type: guide
title: "SSO compatibility for the dashboard, productivity and AI"
description: "Live application identities, sign-in options and client exceptions for Pocket ID."
tags: [homelab, identity, applications]
---

# SSO compatibility for the dashboard, productivity and AI

This is a discovery snapshot against repository revision `55b2f9f9`.
The live Deployment replica counts and Pod image IDs distinguish serving
workloads from paused ones. Short hashes identify the first 12 characters of
a SHA-256 digest. A digest is the version reference where a release number
could not be established. A chart label alone cannot establish the binary
version. The observations do not establish a successful Pocket ID login.

The first column links to local configuration. The integration column links
to upstream capabilities. “Unverified” means no suitable contract or license
was established for this build. Keep its existing login. A gateway alone
cannot create a session inside an application that needs one.

## Serving applications

<!-- markdownlint-disable MD013 -->

| Application and observed version | Existing access | Native OIDC and licensing | Trusted user header | Gateway, seamless access and client constraints |
| --- | --- | --- | --- | --- |
| [Compass dashboard](../runbooks/homepage.md), Homepage 2.10.0, `4bc3722255a9` | Private Traefik. Native Pocket ID pilot through the private route. | [Included with this release](https://github.com/gethomepage/homepage/blob/v2.10.0/docs/installation/index.md). Automatic provider redirect available. | No documented user mapping. | Seamless native candidate. Envoy OIDC can instead gate the entire site, including widget APIs, if native configuration cannot be used. Keep Kubernetes discovery and health probes independent. Never require both login gates. |
| [AFFiNE](../../clusters/homelab/apps/affine/configmap.yaml) 0.27.0, `93e7a89e6bcc` | Local accounts. Signup and OAuth signup disabled. | [Built-in OIDC provider](https://github.com/toeverything/AFFiNE/blob/v0.27.0/packages/backend/server/src/plugins/oauth/config.ts) with configurable claims. No paid prerequisite identified in the schema. | Unverified. | Native candidate after existing-user binding and Desktop login tests. Avoid browser challenges for GraphQL, Socket.IO, blobs, MCP and sync. Verify the same workspace ID and ownership from desktop and web. |
| [Langfuse](../../clusters/homelab/apps/langfuse/values.yaml) 4.35.0, web `a5d8d2457702` | NextAuth email/password and bootstrap user. Project keys for ingestion. | [v4 custom OAuth provider](https://langfuse.com/self-hosting/security/authentication-and-sso) supports an issuer and OIDC scopes. No paid prerequisite listed for basic provider configuration. Verify enforcement entitlements separately. | Unverified. | Native candidate. Keep organization and project permissions. Do not enable automatic email linking globally. Preserve SDK, OTLP, API and LiteLLM ingestion paths with native keys. A blanket redirect breaks traces. |
| [LiteLLM](../../clusters/homelab/apps/litellm/values.yaml) `d8cd8c5b8bde` | Native administration and master key, per-caller inference keys. | [Admin UI OIDC requires Enterprise](https://docs.litellm.ai/docs/proxy/admin_ui_sso). License and binary version unconfirmed. | Unverified. | Retain native login. An additional UI gate still leaves a second login. Keep inference, streaming, API authorization and management permissions intact. Verify direct callers and Langfuse attribution independently. |
| [n8n](../../clusters/homelab/apps/n8n/) 3.6.8, `e58f2e66fe8f` | Native user management. Live public settings reported OIDC, LDAP and SAML login disabled and OIDC entitlement false. | [Self-hosted Enterprise](https://docs.n8n.io/user-management/oidc/) required for OIDC. | Unverified. | No seamless editor login with current features. Keep the editor session, push connection, API keys, OAuth callbacks, scheduled work and restricted self-API. Preserve [Funnel path controls](../runbooks/tailnet-ingress.md) and the blocked unsigned Emergency Bot path. |
| [Fleet](../runbooks/fleet-free-entra.md) `d275699e4c96` | Entra console SAML and separate recovery user in the site contract. Device identity and MDM enrollment are independent. | [Fleet console SSO](https://fleetdm.com/guides/sso) uses SAML, supported in Fleet Free. No verified direct Pocket ID OIDC binding. | Unverified. | Keep Entra and emergency login. Do not challenge enrollment, check-in, Desktop, API or public device traffic. Preserve first-admin setup denial. Mac login and console sign-in have different owners. |
| [openGym](../../clusters/homelab/apps/opengym/README.md) 1.4.7, API `8f66d869af24` | Local WebAuthn profiles and sessions behind dedicated Envoy. | [Upstream](https://github.com/DuarteSantos8/openGym) documents passkeys and optional passwords. Generic OIDC unverified. | Client IP trust does not authenticate users. | A browser gate can limit registration but cannot replace local passkeys. Keep the relying party and origin unchanged. Exercise mobile PWA login, offline sync, push and API retries before adding any challenge. |

<!-- markdownlint-enable MD013 -->

### Dashboard pilot decision

The existing `compass.stinkyboi.com` URL, Argo application and Service identify
Homepage. Preserve all three. The served version component identified 2.10.0.
The [native pilot](../../clusters/homelab/apps/homepage/templates/deployment.yaml)
uses the confidential `homelab-compass` client with PKCE and a separate
[session secret](../../clusters/homelab/apps/homepage/templates/compass-session.yaml).
The exact callback is
`https://compass.stinkyboi.com/api/auth/callback/homepage-oidc`.
Only members of `compass-pilot` can authorize the client. Initially only
the original owner belongs to that group. Open registration at the issuer
does not grant dashboard access. Keep discovery and `/api/healthcheck`
independent of browser authentication. Verify signed-out requests to
`/api/services` cannot read the dashboard. Use a fresh browser to verify
a member can reach the dashboard and a nonmember cannot. Group removal
does not revoke an existing Homepage session. To roll back, restore the
prior Deployment through GitOps while retaining the private Tailscale route.
That restores dashboard access to all previously admitted tailnet clients.
 Homepage accepts
every user authorized by its provider. A visible dashboard card grants no
rights on the linked site. Verify a denied user cannot load widget data.

The [current Istio allow list](../../clusters/homelab/apps/homepage/authorizationpolicy.yaml)
admits both Traefik and Istio ingress. A gateway-only pilot would still have
alternate paths until route ownership and the backend policies change together.
Match [Cilium](../../clusters/homelab/apps/homepage/cilium-networkpolicy.yaml)
and Istio to the dedicated proxy, keep probes narrow and test each old
ingress path without cookies. Confirm the original tailnet address still works.

## Paused, prospective and machine surfaces

<!-- markdownlint-disable MD013 -->

| Application and state | Current mechanism | Native OIDC, licensing and trusted headers | Gateway suitability and migration risk |
| --- | --- | --- | --- |
| [Sure](../runbooks/sure.md) 2026.12.9, zero replicas | Local Rails accounts, restricted signup and first administrator. | [OIDC included in versioned configuration](https://github.com/we-promise/sure/blob/v2026.12.9/.env.example). Header identity unverified. | Native candidate on resumption. Verify family membership, financial ownership, local recovery and mobile API sessions. Keep both signup blocks and provider callbacks. |
| [Mastodon](../../clusters/homelab/apps/mastodon/) 4.7.3, zero replicas | Local accounts, application OAuth, federated identities. | [Built-in OmniAuth OIDC](https://github.com/mastodon/mastodon/blob/v4.7.3/config/initializers/3_omniauth.rb). Header identity unverified. | Native candidate for humans. Preserve the local account, handle, moderation role and signed ActivityPub identity. Do not gate federation, WebFinger, media, streaming WebSockets, OAuth grants or mobile APIs. |
| [kagent](kagent.md) 0.10.6, zero replicas | Tailnet UI without a separate login. UI proxies controller API. | Native OIDC license and trusted identity contract unverified. | Gateway candidate for a tightly scoped administrator group when resumed. Include UI API and streams. All admitted users can administer agents. Keep alert adapter and PR automation isolated. |
| [NOFX](../apps/nofx.md) homelab `a4d5dc78247d`, zero replicas | Native login and bearer JWT. | No verified OIDC entitlement or trusted user header. | Keep native login. A UI gate cannot replace the JWT. Preserve authorization headers and streams. Do not resume trading to test sign-in. |
| [OpenClaw](../../clusters/homelab/apps/openclaw/values.yaml) 2026.9.5, zero replicas | Gateway token and device controls. | Native OIDC unverified. [Trusted proxy mode](https://docs.openclaw.ai/gateway/trusted-proxy-auth) documented upstream, exact build compatibility untested. | Potential operator-only header integration on resumption. Verify origin, WebSocket handshake, user allowlist and pairing semantics before any change. Keep CLI, Discord and service tokens independent. |
| [OpenClaw Enterprise](../../clusters/homelab/apps/openclaw-enterprise/) candidate | Bootstrap administrator, human sessions and service identities. | OIDC licensing and identity headers unverified. Forwarded address trust is insufficient. | No active UI observed. Keep human administrative checks and agent transport distinct. Do not activate for an SSO test. |
| [OpenWiki](../runbooks/openwiki-viewer-project.md) nginx `d7651a0bea49` | Read-only static content. Cloudflare connector authenticated by mesh policy. | No application user store or header mapping. | A private viewer could use gateway OIDC. Preserve the [public viewer contract](../operations/wiki-maintenance.md#public-viewer) without adding a route or changing publication. |
| [Nora](../../clusters/homelab/apps/nora/values.yaml) 1.4.15 | In-cluster anonymous reads under network restrictions and authenticated writes. | [Workload OIDC](https://getnora.dev/configuration/authentication/) covers CI publishers. Browser OIDC and trusted headers unverified. | No separate human route identified. Keep package clients, Renovate, token handling and registry requests free of browser redirects. |
| [DevLake](../../clusters/homelab/apps/devlake/deployment.yaml) 1.0.3 | Internal collector and restricted database reader. Grafana presents the data. | No separate browser sign-in or header integration in this deployment. | Apply human access at Grafana. Preserve scheduled collection and database credentials. |
| [Agentbox](agentbox-pilot.md) paused | Isolated runtime and inference companion. | No independent browser identity surface observed. | Keep runtime access and workload credentials separate from browser sessions. |

<!-- markdownlint-enable MD013 -->

For a fresh check compare the configured and running image references with
`kubectl get deployments -A` and
`kubectl get pods -A -o custom-columns='NAME:.metadata.name,IMAGES:.status.containerStatuses[*].imageID'`.
Check the application version in its UI where available. Recheck provider
capabilities after an image update. No paid identity feature, account link,
header trust or emergency access has been activated by this assessment.
