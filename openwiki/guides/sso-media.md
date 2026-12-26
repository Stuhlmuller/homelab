---
type: guide
title: "Media sign-in compatibility"
description: "Live media authentication, client exceptions and candidates for Pocket ID."
tags: [homelab, identity, media]
---

# Media sign-in compatibility

The audit compared source at `55b2f9f9` with live Kubernetes resources. Five
web deployments had one ready replica each. The other five had zero desired replicas. Version evidence comes from
Kubernetes Deployment images, Servarr startup logs and Seerr's public status
API. An image digest identifies the configured image even when the registry
tag is `latest`. A backup Job can run a different image from the web app.

Argo CD reported Synced for all ten apps across `2309703f`, `55b2f9f9` and
`c415a69a`. Seerr health was Unknown even though its public settings API
responded. Maintainerr's paused Deployment image differed from the chart
values (`124b53cfec9c`). Compare the rendered Argo CD image and any image
overrides with the live Deployment before reactivating it.

The table links each deployment to its desired state and each integration to
upstream documentation or source. The native OIDC features identified below
ship in the upstream projects without a separate paid SSO tier. No verified
trusted-user header integration emerged outside Dispatcharr. Gateway SSO gives
each admitted user the same backend privileges on applications without users.

## Running applications

<!-- markdownlint-disable MD013 -->

| Application and version | Current access | Pocket ID compatibility and recommendation | Client contracts and risks |
| --- | --- | --- | --- |
| [Immich v3.4.2](../../clusters/homelab/apps/immich/server.yaml) | Dedicated Envoy route. Password login plus [explicit Pocket ID linking](../runbooks/pocket-id.md#immich). | [Native OIDC](https://docs.immich.app/administration/oauth/) supports web and mobile SSO. Link existing accounts through `/user-settings` before automatic login. Disable automatic signup during linking. Keep password recovery. | Use the registered HTTPS login, settings and mobile redirect URLs. Preserve background uploads, API keys, shared links, sockets and streams. Keep [operator-only paths](../../clusters/homelab/apps/immich/gateway.yaml) closed. |
| [Seerr 3.5.2](../../clusters/homelab/apps/seerr/httproute.yaml) | Dedicated Envoy route. Public settings showed initialized local and Plex sign-in. | [Login handlers](https://github.com/seerr-team/seerr/blob/v3.5.2/server/routes/auth.ts) support media-server and local accounts. Keep native sign-in. An Envoy challenge would still leave an app login. | Preserve owner, request approvals, linked Plex users, API keys, notification webhooks and Sonarr/Radarr calls. Test existing mobile and browser sessions before changing the route. |
| [Radarr 7.0.3.10918](../../clusters/homelab/apps/radarr/values.yaml) | External behind the dedicated Pocket ID gateway for `media-admins`. | [This release supports OIDC](https://github.com/Radarr/Radarr/blob/v7.0.3.10918/src/Radarr.Http/Authentication/AuthenticationBuilderExtensions.cs) despite the older [FAQ](https://wiki.servarr.com/radarr/faq). It compares one configured subject or verified email. Use native OIDC for one owner with a stable subject. Use a restricted gateway group for shared administration. | Remove the init and runtime External overrides together for native login. Test absence of a local-address exemption, issuer egress, API keys, SignalR, Seerr requests, Prowlarr sync, download clients and notification webhooks. |
| [Sonarr 4.0.20.3014](../../clusters/homelab/apps/sonarr/values.yaml) | External behind the dedicated Pocket ID gateway for `media-admins`. | [No native OIDC](https://github.com/Sonarr/Sonarr/blob/v4.0.20.3014/src/NzbDrone.Core/Authentication/AuthenticationType.cs). [External](https://wiki.servarr.com/sonarr/faq-v4#forced-authentication) disables the UI challenge. Use Envoy OIDC for seamless shared administration. | Preserve authenticated API clients, SignalR upgrades, Prowlarr, Seerr, Deluge and notifications. A gateway bypass gives direct control over the library. |
| [Prowlarr 3.1.0.5799](../../clusters/homelab/apps/prowlarr/values.yaml) | External behind the dedicated Pocket ID gateway for `media-admins`. | [Forms and External, no OIDC](https://github.com/Prowlarr/Prowlarr/blob/v3.1.0.5799/src/NzbDrone.Core/Authentication/AuthenticationType.cs). The gateway enforces group access for shared administration. | Keep indexer credentials private. Test Arr API keys, Torznab requests, indexer sync, SignalR and health checks. Review both Traefik and Istio ingress principals in the [client policy](../../clusters/homelab/apps/prowlarr/networkpolicy.yaml). |

<!-- markdownlint-enable MD013 -->

## Paused applications

These are deployment SHA-256 prefixes. No running web process was available
for version, stored account or session checks. Recheck the exact build at
reactivation. Upstream support alone cannot establish its presence in an
older image.

<!-- markdownlint-disable MD013 -->

| Deployment | Current contract | Integration and seamless access | Exceptions and risks |
| --- | --- | --- | --- |
| [Bazarr](../../clusters/homelab/apps/bazarr/values.yaml) `eadd15749fab` | [Bootstrap](../../clusters/homelab/apps/bazarr/reconcile_and_backup.py) sets UI auth to none and retains API keys. | [Native OIDC](https://wiki.bazarr.media/Additional-Configuration/OpenID-Connect/) requires PR 3739 in the build. Use PKCE S256 with `/auth/oidc/callback` and change bootstrap to preserve OIDC. Otherwise use Envoy. Both give full control. | Limit to subtitle administrators. Check Socket.IO, subtitle writes, API keys and Sonarr/Radarr sync. |
| [Cleanuparr](../../clusters/homelab/apps/cleanuparr/values.yaml) `cdfeff21366b` | [PostSync](../../clusters/homelab/apps/cleanuparr/reconcile_and_backup.py) needs a local account and noninteractive token login. | [2.11.3 implements OIDC](https://github.com/Cleanuparr/Cleanuparr/blob/v2.11.3/code/backend/Cleanuparr.Infrastructure/Features/Auth/OidcAuthService.cs). Verify owner binding and local fallback before enabling native SSO. | Preserve the setup-path denial, PostSync login, queue monitoring, Arr keys and Deluge credentials. Test in dry-run mode. |
| [Deluge](../../clusters/homelab/apps/deluge/values.yaml) `9ec59d3d46e5` | Pocket ID gateway plus Web password and separate daemon RPC credentials. | [Web session implementation](https://github.com/deluge-torrent/deluge/blob/develop/deluge/ui/web/auth.py) uses its own login. No verified native OIDC. A gateway challenge cannot supply the Web password. | Keep native Web JSON-RPC for download clients and authenticated daemon RPC for probes. Do not send protocol clients through interactive redirects. Preserve VPN isolation. |
| [Dispatcharr](../../clusters/homelab/apps/dispatcharr/values.yaml) `edc4167e5fc3` | Local users and API tokens. Separate NAS-only playback listener. | No verified OIDC. [Upstream proxy login tests](https://github.com/Dispatcharr/Dispatcharr/blob/main/apps/accounts/tests/test_reverse_proxy_auth.py) demonstrate optional trusted headers for existing users. Candidate for seamless proxy login after image verification. | Test browser token issuance, logout, refresh and `/ws/`. Preserve the NAS source, method, path and query restrictions on port 31991 for Plex playlists, guide, logos and streams. Keep [playback](https://dispatcharr.github.io/Dispatcharr-Docs/reverse-proxies/) separate from administration. |
| [Maintainerr](../../clusters/homelab/apps/maintainerr/values.yaml) `89dc965ed21a` | [No login or effective API authentication](https://docs.maintainerr.info/security/). | Preserve the existing tailnet boundary without adding a login. | Never exempt the API. Preserve outbound Plex, Arr and notification credentials. Verify real-time updates with deletion rules inactive. The [repository guide](maintainerr.md) describes Plex setup. |

<!-- markdownlint-enable MD013 -->

## Cutover boundaries

The four administrator hosts use dedicated Tailscale addresses. The
[Traefik configuration](../../clusters/homelab/apps/traefik/route-config/routes.yaml)
omits their routes and DNS names. Their former Istio VirtualServices
and backend grants to both shared ingress controllers are retired. Check Cilium sources and Istio
service accounts together, including [Sonarr's HBONE callers](../../clusters/homelab/apps/sonarr/networkpolicy.yaml).
A workload allowed to contact an entire application port may reach the UI too.
Prove least-privilege access for monitoring and API clients before relying on
gateway-only protection. Never exempt a whole API based on a header's presence.
No media Funnel callback was identified in these routes. Retain outbound
webhooks and inventory mobile API clients before redirecting any browser path.

For Dispatcharr, first verify that Envoy can replace untrusted identity
headers with a verified claim and that the observed peer matches an explicitly
configured trusted proxy. Reject ambiguous or inactive accounts. Test denial
through a direct Service connection, an alternate ingress and the NAS listener.
Keep native login if the proxy chain cannot identify the authenticated peer.
Plex runs on the NAS and retains its own account system. Its authorization and
library ownership remain separate from access to these Kubernetes apps.

## Media administrator access

Radarr, Sonarr, Prowlarr and Deluge use the [browser OIDC component](../../clusters/homelab/components/browser-oidc/securitypolicy.yaml)
on their dedicated HTTPS routes. Each has a confidential client and an
exact `/oauth2/callback` on its own host. The [provisioner](../../scripts/pocket-id-clients.py)
uses `--media-admins` during temporary provisioning. It requires the original
enrolled owner as the only member and never changes membership.
Remove the bootstrap key immediately after provisioning. Assign additional
administrators through Pocket ID. Revoke existing sessions on removal.

Membership grants shared administrative access. Deluge retains its Web
password. Automation uses internal Services, API keys and daemon credentials.
Check the unauthenticated redirect,
PKCE, group restriction and retirement of direct ingress before declaring
cutover. If a gateway fails, keep access closed while repairing it.

Deluge Web 2.2.0 checks the password in `auth.login` before creating
the session cookie used by `auth.check_session`. The [upstream implementation](https://github.com/deluge-torrent/deluge/blob/develop/deluge/ui/web/auth.py)
also lacks a trusted identity header or OIDC exchange. The owner still
saw a password prompt. No maintained adapter was verified. Keep the
Web login until a supported integration can issue and revoke browser
sessions independently of the download clients. Never replay a Sonarr
credential into browser sessions or inject it into the page.

Verify each hostname from the tailnet with a fresh browser session.
Expect a redirect to Pocket ID, then test an assigned and an unassigned
identity. A direct request through the former ingress must never serve
the app. For rollback, withdraw the affected DNS advertisement before
restoring a previous working protected route. Reinstating a direct route
would expose shared controls to everyone who can reach it.

### Radarr after consent

Open the [application root](https://radarr.stinkyboi.com/) in a new tab
if Back returns to an expired Pocket ID interaction. The authorization
code is single-use. Check Envoy for `oauth.logged_in` and then actual
upstream responses. A 504 after 15 seconds on the disk capacity query
was a separate failure. The [route](../../clusters/homelab/apps/radarr/httproute.yaml)
allows 60 seconds for that GET under the same SecurityPolicy. Check NAS
latency if it persists. Keep SignalR and write requests on the original
rule. Remove the exact match to restore the previous deadline.
