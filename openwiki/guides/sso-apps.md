---
type: guide
title: "SSO compatibility for the dashboard, productivity and AI"
description: "Live application identities, sign-in options and client exceptions for Pocket ID."
tags: [homelab, identity, applications]
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T06:36:40.477Z
sources:
  - id: openwiki-source-f59b72a4e58260613a6bc89f
    resource: repo://clusters/homelab/apps/uptime-kuma/monitors.json
generated: { by: "codex", at: "2026-12-26T06:36:40.477Z" }
---

# SSO compatibility for the dashboard, productivity and AI

Kagent is retired. Its workload monitor remains paused for historical records.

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
| [Compass dashboard](../runbooks/homepage.md), Homepage 2.10.0, `4bc3722255a9` | Private Traefik, open to existing tailnet clients | Native OIDC tested | No user mapping needed | Keep dashboard open. Each linked app controls its own login. |
| [AFFiNE](../../clusters/homelab/apps/affine/configmap.yaml) 0.27.2, `69c70101cc80` | Local accounts and restricted OAuth signup. | [Built-in OIDC provider](https://github.com/toeverything/AFFiNE/blob/v0.27.2/packages/backend/server/src/plugins/oauth/config.ts) with configurable claims. No paid prerequisite identified in the schema. | Unverified. | [Pocket ID](#local-workspace-sign-in) with verified email. Test existing-user binding and Desktop login. Avoid browser challenges for GraphQL, Socket.IO, blobs, MCP and sync. Verify the same workspace ID and ownership from desktop and web. |
| [Langfuse](../../clusters/homelab/apps/langfuse/values.yaml) 4.105.0, web `14eefe28e9c0` | Pocket ID only. Project keys for ingestion. | [v4 custom OAuth provider](https://langfuse.com/self-hosting/security/authentication-and-sso) supports an issuer and OIDC scopes. No paid prerequisite listed for basic provider configuration. Verify enforcement entitlements separately. | Unverified. | [Pocket ID](#local-workspace-sign-in) with SSO-only registration. Keep organization and project permissions. Do not enable automatic email linking globally. Preserve SDK, OTLP, API and LiteLLM ingestion paths with native keys. A blanket redirect breaks traces. |
| [LiteLLM](../../clusters/homelab/apps/litellm/values.yaml) `d8cd8c5b8bde` | Native administration and master key, per-caller inference keys. | [Generic SSO](https://docs.litellm.ai/docs/proxy/admin_ui_sso) in the deployed 1.110.4 build has a free user cap. See [identity checks](#litellm-identity-checks). | Unverified. | Retain native login. An additional UI gate still leaves a second login. Keep inference, streaming, API authorization and management permissions intact. Verify direct callers and Langfuse attribution independently. |
| [n8n](../../clusters/homelab/apps/n8n/) 3.6.8, `e58f2e66fe8f` | Native user management. Live public settings reported OIDC, LDAP and SAML login disabled and OIDC entitlement false. | [Self-hosted Enterprise](https://docs.n8n.io/user-management/oidc/) required for OIDC. | Unverified. | No seamless editor login with current features. Keep the editor session, push connection, API keys, OAuth callbacks, scheduled work and restricted self-API. Preserve [Funnel path controls](../runbooks/tailnet-ingress.md) and the blocked unsigned Emergency Bot path. |
| [Fleet](../runbooks/fleet-free-entra.md) `d275699e4c96` | Entra console SAML and separate recovery user in the site contract. Device identity and MDM enrollment are independent. | [Fleet console SSO](https://fleetdm.com/guides/sso) uses SAML, supported in Fleet Free. No verified direct Pocket ID OIDC binding. | Unverified. | Keep Entra and emergency login. Do not challenge enrollment, check-in, Desktop, API or public device traffic. Preserve first-admin setup denial. Mac login and console sign-in have different owners. |
| [openGym](../../clusters/homelab/apps/opengym/README.md) 1.4.7, API `8f66d869af24` | Native WebAuthn profiles | [OIDC with PKCE](https://github.com/DuarteSantos8/openGym/blob/v1.4.7/docs/SELF_HOSTING.md#sign-in-with-your-identity-provider-oidc-optional) | Preserve the existing relying party. | Restrict the issuer client to `gym-users`. Link through Settings → Account after proving passkey ownership. Do not match by email or grant roles. |

<!-- markdownlint-enable MD013 -->

### Dashboard pilot decision

The existing `compass.stinkyboi.com` URL, Argo application and Service identify
Homepage. Preserve all three. The served version component identified 2.10.0.
The [dashboard](../../clusters/homelab/apps/homepage/templates/deployment.yaml)
keeps its existing private network access without an additional sign-in.
The Pocket ID pilot verified native OIDC, then retired the client because
Compass had no prior login to replace. Verify that a fresh browser can load
the dashboard and `/api/services` without cookies. A visible card confers
no access to a linked application.

## Paused, prospective and machine surfaces

<!-- markdownlint-disable MD013 -->

| Application and state | Current mechanism | Native OIDC, licensing and trusted headers | Gateway suitability and migration risk |
| --- | --- | --- | --- |
| [Sure](../runbooks/sure.md) 2026.12.9, zero replicas | Local Rails accounts, restricted signup and first administrator. | [OIDC included in versioned configuration](https://github.com/we-promise/sure/blob/v2026.12.9/.env.example). Header identity unverified. | Native candidate on resumption. Verify family membership, financial ownership, local recovery and mobile API sessions. Keep both signup blocks and provider callbacks. |
| [Mastodon](../../clusters/homelab/apps/mastodon/) 4.7.3, zero replicas | Local accounts, application OAuth, federated identities. | [Built-in OmniAuth OIDC](https://github.com/mastodon/mastodon/blob/v4.7.3/config/initializers/3_omniauth.rb). Header identity unverified. | Native candidate for humans. Preserve the local account, handle, moderation role and signed ActivityPub identity. Do not gate federation, WebFinger, media, streaming WebSockets, OAuth grants or mobile APIs. |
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

## Local workspace sign-in

The [AFFiNE configuration](../../clusters/homelab/apps/affine/configmap.yaml)
uses the built-in OIDC provider. Version 0.27.0 unregistered the provider
after private discovery failed with `ssrf_blocked_error`. Version 0.27.2
scopes `allowPrivateNetwork` to the configured issuer origin. Check the
web sign-in page for OIDC after startup and verify the authorization
redirect has the exact HTTPS callback and an S256 challenge. Its [callback](https://github.com/toeverything/AFFiNE/blob/v0.27.2/packages/backend/server/src/plugins/oauth/providers/oidc.ts)
requires a verified email when the issuer supplies the verification flag.
Verify ownership of the address before granting `productivity-users`. Existing
users should check that their workspace and owner identity are unchanged.
OAuth registration is enabled for assigned identities. Password signup
remains closed. The startup container writes the client credential only
to the memory-backed configuration. Roll back the Deployment and ConfigMap
together.

The [Langfuse web Deployment](../../clusters/homelab/apps/langfuse/values.yaml)
uses the [custom provider](https://github.com/langfuse/langfuse/blob/v4.105.0/packages/shared/src/server/auth/customSsoProvider.ts)
and the `ai-admins` group. The worker receives no OAuth credentials.
Keep automatic email linking disabled. Leave signup enabled because
[Langfuse checks signup restrictions](https://github.com/langfuse/langfuse/blob/v4.105.0/web/src/server/auth.ts)
during OAuth user creation too. `AUTH_DISABLE_USERNAME_PASSWORD=true` blocks
password registration and login. Invite the Pocket ID email to the organization
with the intended role before first login. Preserve SDK ingestion and project keys.

Verify the exact callback, PKCE challenge and a completed user login
before depending on either provider. Confirm an unassigned account cannot
authorize. Existing application sessions may outlive group membership.

### Emergency Langfuse owner recovery

First restore Pocket ID and the original owner's `ai-admins` membership.
Verify a fresh sign-in and the **Owner** role in Homelab. If that fails
and urgent access is required, use a temporary local owner.

1. Confirm the existing organization ID is `homelab`. Check the database
   backup and ensure the recovery email is unique and operator-controlled.
   Keep automatic account linking off.
2. Generate a fresh SecureString through the [SSM catalog](../../IaC/terragrunt-catalog/units/live/aws-ssm-parameters/terragrunt.hcl).
   Wait for apply, then map it through the [ExternalSecret](../../clusters/homelab/apps/langfuse/externalsecret.yaml).
   Never reuse a retired password or put its value in Git or logs.
3. In one protected [values change](../../clusters/homelab/apps/langfuse/values.yaml),
   set `signUpDisabled: true` and `AUTH_DISABLE_USERNAME_PASSWORD` to
   `"false"`. Add web [initialization variables](https://langfuse.com/self-hosting/administration/headless-initialization)
   `LANGFUSE_INIT_USER_EMAIL`, `LANGFUSE_INIT_USER_NAME` and
   `LANGFUSE_INIT_USER_PASSWORD` (via `secretKeyRef`). Keep the existing
   organization, project and keys. After sync, verify the temporary owner
   can sign in over private HTTPS and public signup stays closed.
4. Repair Pocket ID. Verify the original owner in a fresh browser session.
   If a replacement identity is needed, invite its verified email as Owner
   and restore SSO-only registration before its first sign-in.
5. Remove all three user variables before deleting the temporary account.
   Restore SSO-only settings, remove the temporary secret mapping and
   retire its SSM parameter. Verify the original or replacement owner,
   absence of the temporary user after restart, password rejection and
   authenticated project API access.

### AFFiNE gateway health

The dedicated Gateway previously reported `AddressNotAssigned` and Envoy logged
xDS timeouts after the route was added. The Gateway is now programmed
after selective policy sync. The private VirtualService still
serves HTTPS. Reconcile the server and Service at wave 10 before the new
Gateway and HTTPRoute at wave 20. Check controller and proxy network
policies and Tailscale allocation before retiring the working route.
A successful OAuth preflight alone cannot qualify the new listener.

## LiteLLM identity checks

The installed 1.110.4 package has a
[five-user creation limit](https://github.com/BerriAI/litellm/blob/v1.110.4/litellm/repositories/user_repository.py#L192)
for free SSO. On 26 December the same count on the live database returned
nine. No user had an SSO ID or email. A new Pocket ID subject therefore
has no verified mapping to the existing administrator. Confirm entitlement
and a supported way to bind the original account before activating a
client. Preserve existing user records, spend history and API keys.

The [user lookup](https://github.com/BerriAI/litellm/blob/v1.110.4/litellm/proxy/auth/auth_checks.py#L2920)
falls back to a case-insensitive email match and can update the SSO ID.
Keep unverified email out of that flow. Use the immutable subject for
`GENERIC_USER_ID_ATTRIBUTE` and verify local recovery independently.
A browser challenge alone cannot establish a proxy administrator session.
