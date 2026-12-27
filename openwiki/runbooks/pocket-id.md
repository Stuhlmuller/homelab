---
type: runbook
title: "Pocket ID enrollment and recovery"
description: "Private issuer bootstrap, application compatibility, restore checks and recovery."
tags: [identity, gateway, recovery]
sources:
  - id: openwiki-source-61e31f08eea2d6e9add6c728
    resource: repo://clusters/homelab/apps/calibre-web/kustomization.yaml
  - id: openwiki-source-f5556484826ba58dc9603a8e
    resource: repo://clusters/homelab/apps/maintainerr/values.yaml
  - id: openwiki-source-a6451704296b17755b79f5a7
    resource: repo://clusters/homelab/apps/pocket-id/backup.yaml
  - id: openwiki-source-fb09ae83b79d9ab1c8a2c162
    resource: repo://clusters/homelab/apps/pocket-id/storage.yaml
  - id: openwiki-source-1a87d5e6e475cb365af108da
    resource: repo://clusters/homelab/apps/uptime-kuma/status-pages/httproute.yaml
  - id: openwiki-source-2920a01be3fb4c9b893d1acd
    resource: repo://scripts/pocket-id-clients.py
generated: { by: "codex", at: "2026-12-26T23:29:10.300Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-12-27T18:21:14.848Z
---

# Pocket ID enrollment and recovery

[Application sources](../../clusters/homelab/apps/pocket-id/) and
[registration](../../IaC/homelab/us-west-2/apps/pocket-id/) use the
[upstream single-instance deployment](https://github.com/pocket-id/pocket-id/blob/v3.3.0/docker-compose.yml).
The [chart](https://github.com/pocket-id/pocket-id/blob/v3.3.0/charts/pocket-id/templates/deployment.yaml)
forces HA and lacks a dedicated service account setting. A single writer
keeps the network boundary small and incurs downtime on replacement.
PostgreSQL holds uploaded files as well as identity state. Istio STRICT
protects the database hop. Cilium permits the named Envoy identity to
reach the application over the ambient tunnel. Never challenge the issuer
with its own OIDC policy.

## First enrollment

The [first signup](https://github.com/pocket-id/pocket-id/blob/v3.3.0/backend/internal/usersignup/service.go)
creates an administrator. The enrolled issuer uses Pocket ID passkeys at
[the private hostname](https://id.stinkyboi.com/) over Tailscale. The
temporary password and UI route are retired. The main HTTPRoute passes
Authorization through for native clients. Keep the issuer private. Tailnet signup is open and automatic email
verification is disabled. Treat all new addresses as unverified.
Register a second independent passkey and verify both in fresh sessions
before relying on the issuer for other applications.

**Before starting with an empty database**, remove the entire
`matchExpressions` entry from the [Cilium deny](../../clusters/homelab/platform/envoy-gateway/pocket-id-listener-policy.yaml)
through GitOps and verify the private listener is unreachable. Restore
the [temporary enrollment manifests](https://github.com/Stuhlmuller/homelab/tree/431b22a8dd2789aecc7ce4cd22788aceb74de545/clusters/homelab/apps/pocket-id)
with a fresh expiry and the corresponding policy tests through a reviewed
change. Verify unauthenticated GET and POST to `/api/signup/setup` return
401 through a Gateway tunnel before restoring the dedicated proxy exception.
After registration, confirm authenticated GET returns 404, then remove
the temporary policy, generator, ExternalSecret, UI route and header
filter together. For rollback, close ingress first.

Compass links to the issuer. The [Grafana pilot](../../clusters/homelab/apps/grafana/egress-policy.yaml)
uses [cluster DNS](../../clusters/homelab/platform/dns/coredns-configmap.yaml)
and the [dedicated listener](../../clusters/homelab/platform/envoy-gateway/pocket-id/kustomization.yaml).
Verify discovery from the actual Grafana pod before enabling login.

```sh
kubectl -n monitoring exec deploy/grafana -- curl -fsS https://id.stinkyboi.com/.well-known/openid-configuration
```

Expect the canonical HTTPS issuer. Revert the paired mesh rules to revoke
the pilot network path. Confirm authorized and
denied clients against actual grants. Tailscale still needs its independent
login. Keep Entra, Argo CD recovery, Harbor image pulls, AWS and External
Secrets outside any dependency on this issuer.

## Server updates

Image Updater tracks stable `vX.Y.Z` releases across majors through the
Harbor GHCR proxy. The [seven-day promotion window](../guides/argocd-image-updater.md#seven-day-promotion)
starts when the adapter verifies the release. Keep the numeric bootstrap
pin in `server.yaml`. PostgreSQL and the backup jobs upgrade separately.

After promotion, check the issuer discovery document and compare its
signing key IDs with the pre-upgrade set. If recovery is needed, pause
the registration and hold sync before restoring the previous digest.
Check schema compatibility before starting an older server.

## Backup and recovery

The [backup workload](../../clusters/homelab/apps/pocket-id/backup.yaml)
runs at 11:35 UTC and once on deployment of the credential restore Job.
New archives use `pocket-id-backup-nfs41` on retained QNAP NFSv4.1.
Keep `pocket-id-backup` for earlier archives. The Job restores a custom dump
into a socket-only scratch server and queries identity tables before
publishing the checksum and archive. The daily target is at most 24 hours
of lost changes. Retention is about two weeks. All three claims share
the QNAP failure domain. An encrypted independent copy and a successful
post-enrollment recovery rehearsal remain necessary for NAS loss.
Keep the [matching key](../architecture/secrets-and-identity.md#pocket-id-recovery-boundary)
and its recovery permissions separate from dumps.

```sh
kubectl -n pocket-id get job pocket-id-credential-restore
kubectl -n pocket-id get cronjob pocket-id-postgres-backup
kubectl -n pocket-id get prometheusrule pocket-id
```

Expect a complete Job with `Restored administrator with registered passkey: t` in its logs, recent daily success after the first schedule and
loaded availability and backup alerts. On failure inspect Job events and PVC capacity.
Compare the active client and restricted PKCE client counts with live
assignments, including groups and memberships. The old pilot query only
counted Grafana and Compass. Keep the archive even if authorization has
drifted and investigate the discrepancy before promoting a recovery.
Retain the last verified dump. A schema check alone cannot
prove that saved passkeys and signing keys work.

For recovery, close ingress, suspend backups and scale the issuer to zero
in Git. Preserve all three PVCs. Use a fresh isolated PostgreSQL 18 claim with
the same role initialization. Mount a verified archive read-only in a
recovery Job, verify `sha256sum -c SHA256SUMS` in its directory, then
run `pg_restore --exit-on-error --no-owner --no-privileges -U pocketid -d pocketid database.dump`
against the empty recovery database only. Attach the matching encryption
key version and original image. Test a passkey, client assignments, signing
key IDs and a token exchange through isolated HTTPS at the original origin.
Invalidate stale sessions and review revoked access since the backup.
Promote the recovered claim by PR only after comparison. Roll back by
stopping the replacement and restoring the preserved claim and image.
For application rollback restore its previous login and route first.
Avoid reverting a binary across an incompatible schema migration.

## Application rollout

Read the [dashboard and app matrix](../guides/sso-apps.md),
[media matrix](../guides/sso-media.md) and
[platform matrix](../guides/sso-platform.md). Preserve separate machine
routes, Funnel path controls and existing browser URLs. Test with a member
and a nonmember, expired and revoked sessions, issuer loss, native recovery,
a fresh browser and a second app. Check that the second app needs no new
passkey where consent and reauthentication policy permit. Compare account
IDs and ownership, try forged headers and direct Service access from an
untrusted workload, then repeat API, webhook, mobile and WebSocket tests.
Leave Argo CD and Harbor until these paths and recovery work.

## Enrollment checkpoint

[Registration](https://github.com/Stuhlmuller/homelab/pull/3232) applied
at `7c2bb835`. The initial restore Job completed and Prometheus evaluated
both rules. HTTPS discovery and initial setup responded through Envoy
over a loopback tunnel. The certificate and Gateway were ready. The
operator tunnel requires access to the Kubernetes API independent of
the issuer. An HTTP proxy may intercept curl even with --connect-to.
For a local TLS check with the tunnel open, use the exact server name.

```sh
printf 'GET /.well-known/openid-configuration HTTP/1.1\r\nHost: id.stinkyboi.com\r\nConnection: close\r\n\r\n' |
  openssl s_client -quiet -connect 127.0.0.1:8443 -servername id.stinkyboi.com \
    -verify_hostname id.stinkyboi.com -verify_return_error
```

The first archive predates administrator enrollment. The enrolled restore
Job checks for an administrator linked to a credential in the scratch
database. If that check fails, the Job retains the new dump, skips expiry
of earlier backups and fails. A failed daily run holds [issuer promotion](../guides/argocd-image-updater.md#application-backup-hold)
until a successful scheduled restore. The one-time Job cannot clear that hold.
Verify `GET /api/signup/setup` returns 404 and test independent passkeys
before enabling a client. See the
[client and policy examples](../guides/oidc-integration.md).
A restore to an empty user table reopens first signup, so reinstate
the enrollment deny before any disaster recovery.

## Enrollment observations

Before opening the dedicated proxy, HTTPS returned 401 for both
`/signup/setup` and `/api/signup/setup`. Authenticated requests returned
200 and 204 respectively. The [database probes](../../clusters/homelab/apps/pocket-id/postgres.yaml)
also reported intermittent one-second timeouts. The database had no
restarts, while the issuer had five previous restarts. Inspect previous
container logs and NAS latency before migrating dependent logins.

## Client registration

External Secrets generates a create-once password for the
[Grafana client](../../clusters/homelab/apps/grafana/grafana-oidc.yaml). Deleting its Secret generates a different value
and requires coordinated client rotation. Never print a value or commit it.

The steady state has no static API key. For disaster recovery, review the
[registration change](https://github.com/Stuhlmuller/homelab/pull/3311)
before restoring its temporary mount. During registration only, the issuer mounts a separate generated key via
`STATIC_API_KEY_FILE`. This grants administrative API scopes. Remove the
mount, file reference, generator and ExternalSecret together immediately
after registration or on failure. Confirm the issuer restarts without
that reference and the generated Secret disappears.

Run `python3 scripts/pocket-id-clients.py` during this window from an
authorized Kubernetes context. The [registration script](../../scripts/pocket-id-clients.py)
uses the initial setup audit event and two distinct credentials to identify
the owner. It requires existing managed groups containing only that owner and pins
callback URLs. It never changes membership. It stops on membership drift. Revoke the client in
Pocket ID before removing its credentials if rolling back.

## Local onboarding

Network access and application accounts are separate. A new user needs
access to the appropriate tailnet destinations. Pocket ID issues local
credentials for integrated applications. No Entra account or organization
invitation is needed for the Pocket ID login.

1. While self-registration is open, the user visits
   [Pocket ID signup](https://id.stinkyboi.com/signup), supplies a unique
   email and registers a passkey. Add a backup passkey under
   [Account](https://id.stinkyboi.com/settings/account).
2. The administrator confirms the person's identity and exact account
   before assigning any access. In [User Groups](https://id.stinkyboi.com/settings/admin/user-groups)
   add Grafana readers to `monitoring-users` and organization administrators
   to `monitoring-admins`. Keep the client
   group restriction enabled. Signup alone grants no Grafana access.
3. Open [Grafana](https://grafana.stinkyboi.com/login) to start Pocket ID automatically.
   The first authorization provisions the assigned role. Return users
   use the same Pocket ID subject. A browser with an active Pocket ID
   session can reuse it when consent and reauthentication allow.
4. An existing Entra or local user should continue with their existing
   method until account linking is verified. A matching email alone
   cannot establish ownership. Stop on a collision and check the original
   user ID, permissions and dashboard ownership before migrating.
5. To offboard, remove the group membership and revoke the application's
   active sessions. A group change alone does not invalidate issued cookies.

Compass and other dashboards already open on the tailnet keep their
existing access rules. A dashboard link grants no rights on the target.

The [Grafana configuration](../../clusters/homelab/apps/grafana/values.yaml)
uses PKCE, signed ID tokens and the client-specific group claim. Revert
the Generic OAuth section and matching mount together to roll back.
Verify a fresh browser reaches Pocket ID via `/login/generic_oauth`.
For recovery, the [provider chooser](https://grafana.stinkyboi.com/login?disableAutoLogin=true)
keeps Entra available to administrators. A recently active local Viewer
has no OAuth identity. Keep local access until the owner verifies its
replacement and any API callers have service tokens. Never merge accounts
on email alone. To restore the chooser as the default, set only Generic
OAuth `auto_login` to false.

### Grafana emergency login

Use the [local form](https://grafana.stinkyboi.com/login?disableAutoLogin=true)
with the credentials in the [SSM contract](../../clusters/homelab/apps/grafana/externalsecret.yaml).
The local server administrator is independent of Pocket ID. On 26 December
the stored login had drifted and the managed password failed for the
original account. After verifying the local administrator had no SSO
binding, the [Grafana CLI](https://grafana.com/docs/grafana/latest/cli/)
reset its password from stdin and the authenticated profile API restored
the managed login on the same ID. A fresh local session returned server
administrator ID 1 and could list users. Check both after a restore.
Changing the bootstrap Secret alone does not update an existing database.

Grafana accepts `monitoring-users` as Viewer and `monitoring-admins` as
organization Admin when assigned to its client. Admin takes precedence.
Keep server administration separate. The old Viewer group is no longer
accepted. For rollback, restore the previous Grafana mapping and verify
local login before changing the issuer binding.

## Additional native clients

The [registration script](../../scripts/pocket-id-clients.py) accepts
`--app immich --app affine --app langfuse --app home-assistant --app opengym` during the short provisioning
window. Each app owns its generated Secret and a dedicated restricted
client with explicit HTTPS callbacks and PKCE. The initial member is
the original enrolled owner. Subsequent assignments belong in the
corresponding Pocket ID group. Registration stops on empty groups or
other members and never changes group membership.
Remove the temporary key and confirm the issuer has restarted afterward.

Check discovery and JWKS from each web pod over the dedicated
[issuer gateway](../../clusters/homelab/platform/envoy-gateway/pocket-id/kustomization.yaml).
The Langfuse worker has no grant. A failed discovery check should be
diagnosed against the source egress rule and destination service identity.
To withdraw an integration, restore its previous application configuration
first, then disable its client and remove its credential and network grants.
Open dashboards retain their existing network access.

### Calibre-Web

Register Calibre-Web with `scripts/pocket-id-clients.py --calibre-web`
during the provisioning window. Its client accepts `media-admins` and
uses the private Gateway callback with S256 PKCE. The Gateway verifies
the client-scoped ID token, enforces the group claim, and sends the subject
as the Calibre-Web account identity. See [Calibre-Web operations](../../clusters/homelab/apps/calibre-web/README.md).

### Immich

The sole active administrator had a linked OAuth identity and an OAuth
session before [automatic login](https://github.com/immich-app/immich/blob/v3.4.2/docs/docs/administration/oauth.md#auto-launch)
was enabled. Restore `autoLaunch: false` in immich.json to undo the redirect.
For recovery or initial linking, open the
[local login](https://immich.stinkyboi.com/auth/login?autoLaunch=0).

Grant `photos-users` only to approved users. Sign in to the existing
Immich account with its password, open [User Settings](https://immich.stinkyboi.com/user-settings)
and link Pocket ID under OAuth. Verify in a private window with the
Pocket ID button. For a new member, provision their photo account first.
The [configuration](../../clusters/homelab/apps/immich/immich.json) requests
only `openid`. Immich [links by email](https://github.com/immich-app/immich/blob/v3.4.2/server/src/services/auth.service.ts)
even with automatic registration off, so do not add the email scope.
The HTTPS mobile redirect forwards to the native app. Keep password
login for recovery and verify the library and background uploads after
linking. The init container combines the config and generated secret in
memory. Restore the prior server and JSON together to roll back.

### openGym

The [API](../../clusters/homelab/apps/opengym/workload.yaml) uses
`homelab-opengym` with the sole callback
`https://gym.stinkyboi.com/api/oidc/callback`. Only the API container
receives the generated credential. The issuer restricts it to `gym-users`.

1. The original passkey profile opened after a fresh Pocket ID login.
   Keep both sign-in methods available. For another existing profile,
   sign in with its passkey and link from Settings → Account before
   using the provider button on the login screen. Verify the original
   history. Never match accounts by email.
2. For a new user, confirm identity and assign `gym-users`. Choose
   **Sign in with Pocket ID** at [openGym](https://gym.stinkyboi.com/)
   or open the [direct login](https://gym.stinkyboi.com/api/oidc/start).
   The [group rule](https://github.com/DuarteSantos8/openGym/blob/v1.4.7/api/oidc/accounts.js)
   acts as the invitation on first OIDC login. The app requests the
   groups claim and creates a standard profile. Keep role mapping off
   and first-user administration disabled. Local signup requires an
   invitation. Guest data stays on the device.
3. To offboard, remove `gym-users` and separately disable the app
   profile and revoke local credentials, sessions and paired devices.
   Group removal blocks new provider authorization but cannot invalidate
   a local passkey. The original profile is not an administrator.
   Arrange application administration before expanding membership if
   central revocation of local access is required.
4. To withdraw new OIDC enrollment, remove `OIDC_ALLOWED_GROUPS` while
   keeping `INVITE_ONLY=1` and enforcing the group at the issuer.
   For full rollback verify passkey access for each user first, remove
   the OIDC settings and restart the API before disabling the client.
   Preserve the profile database, session secret, RP ID and origin.

### Registration boundaries and linking

The [registration tests](../../scripts/ci/test-pocket-id-clients.py) reject
Compass and media apps in native client mode. Seerr 3.5.2
[has no generic OAuth callback](https://github.com/seerr-team/seerr/blob/v3.5.2/server/routes/auth.ts).
A generated Secret alone cannot implement sign-in. Keep Seerr on its
existing login until a supported provider is available. After adding the
owner to an empty group the script reads membership back before creating
the client.

For AFFiNE, the issuer currently has SMTP and automatic email verification
disabled. Independently verify control of the exact address before an
administrator records that verification in [Users](https://id.stinkyboi.com/settings/admin/users).
AFFiNE rejects an explicit false verification claim. Preserve that check.
The owner confirmed account control and authorized verification after
independent confirmation of the mailbox. Only that account was marked
verified. After the OIDC callback the original user retained both active
workspace ownerships. A second account still needs local access.

For Langfuse, [provider signup is enabled and password login is disabled](https://github.com/Stuhlmuller/homelab/pull/3439).
The enrolled Pocket ID user accepted an organization invitation as a
separate Owner. The original account remains distinct. Verify the exact
address and invited role before inviting others. Keep automatic email
linking off. Check the [application notes](../guides/sso-apps.md)
for recovery and test project access independently of authentication.

### Uptime Kuma

Use `--uptime-kuma` for the shared monitoring console. The [generated secret](../../clusters/homelab/apps/uptime-kuma/oidc.yaml)
belongs to the dedicated Envoy gateway. Verify the sole callback
`https://uptime-kuma.stinkyboi.com/oauth2/callback`, PKCE and the exact
`monitoring-admins` assignment. Members can change every monitor and
notification. Keep local authentication until the gateway protects the
root and Socket.IO and direct backend access is denied.

The [status route](../../clusters/homelab/apps/uptime-kuma/status-pages/httproute.yaml)
allows anyone on the tailnet to read published pages, their status data
and static assets with GET or HEAD. Test the pages in a signed-out browser
and verify that the dashboard and Socket.IO still challenge anonymous users.

Check that no external push monitors need this route. Confirm an authorized
callback and WebSocket upgrade. From the reconciler on loopback, authenticate
with the mounted administrator password. Read `getSettings` and send the
complete settings object with only `disableAuth` changed to true via
`setSettings`, supplying the password separately. Verify a fresh session,
monitor reconciliation and backup. Keep the stored password for automation.

Before removing the route policy, repeat with false and verify a fresh
session needs the local password. Restored SQLite backups can already have
automatic login enabled. Keep ingress closed during recovery until the
policy and direct access checks pass. The generated callback file checks
overlay consistency only.

## Initial group creation

Restore groups and assignments from the verified database backup. For new
access groups, use the Pocket ID group editor. Check for an existing group
first and preserve its membership and revocations. Create only the required
groups and verify their client bindings before assigning users. The registration
tool requires the original ownership marker in the group notes. Verify
ownership before restoring that marker on a fresh issuer.

## Grant and revoke application access

1. On the tailnet, sign in to [Users](https://id.stinkyboi.com/settings/admin/users)
   with an administrator passkey. Create a local user with a unique
   username, leave administrator off and confirm ownership of the address
   independently. For admin-created accounts, deliver a short-lived
   one-time sign-in link privately to the verified recipient. Have them
   enroll a passkey and an independent spare. Never put the link in Git
   or a support ticket. No Entra account is needed for Pocket ID.
2. In [Groups](https://id.stinkyboi.com/settings/admin/user-groups) add
   the user to the client group in the table. The previous pilot groups
   no longer grant access. Grant `media-admins` only
   to someone trusted to operate the shared media consoles, including Maintainerr.
   Grant `infrastructure-admins` only to trusted DNS administrators.
   It grants full AdGuard console and control API access.
   General membership, including `homelab-users` and `homelab-admins`,
   is not a wildcard grant. A proposed binding grants nothing yet.
   Keep `photos-users`, `productivity-users`, `monitoring-users` and
   `ai-users` separate from administrative roles. Never infer a client
   role from issuer administration.
3. Open the canonical app URL in a fresh session. Group changes apply
   at the next authorization. Follow the native linking steps above
   before relying on an existing account. Verify the same user ID and
   data. For a new Grafana Viewer, first authorization provisions the
   account. Immich needs a precreated user. Langfuse needs an existing
   organization invitation or account. Verify AFFiNE email ownership.
4. To revoke, remove all relevant groups, disable the issuer account
   for full departure, revoke Pocket ID sessions and grants, then
   revoke each application's sessions, personal tokens and mobile access.
   Transfer ownership before removing accounts. Envoy cookies may remain
   valid until expiry. For urgent containment close the affected route
   through GitOps until outstanding sessions expire or are invalidated.
   Test an existing browser and a clean login. Keep shared service keys
   separate and rotate any exposed to the departing user.

## Access checks after group creation

The initial access restore covered eight active confidential clients with restricted groups
and PKCE, plus the disabled Compass client. Each active callback was an
exact HTTPS URL. No native client forced reauthentication. First use
can still prompt for consent. All four media hosts challenged
anonymous requests on the UI and API. Direct Service requests from Grafana
timed out while issuer discovery succeeded. This covers one unrelated
source. Recheck other ingress paths and authorized automation independently.
Radarr logged a successful exchange followed by a reset and an expired
interaction. A fresh visit returned movie data and SignalR negotiation.
Verify the new disk capacity deadline with a real session.

The [restore rehearsal](https://github.com/Stuhlmuller/homelab/pull/3377)
completed with two original owner passkeys, eight active clients, eight
restricted PKCE clients with bindings, 22 groups and 22 memberships.
After the three additional registrations, a new dump restored on
26 December 2026 into socket-only PostgreSQL. It contained two owner
passkeys, eleven active clients, eleven restricted PKCE clients with
bindings, 22 groups and 22 memberships. The issuer restarted without
the temporary API key and automatic sync resumed. These counts do
not test recovered signing keys, passkey assertions or loss of the NAS.

Authenticated status requests from Prowlarr to both Radarr and Sonarr
and from Radarr to Prowlarr returned 200 with native API keys. Seerr
also received 200 from both configured Arr servers using its own settings. This does
not exercise scheduled synchronization. Keep internal API traffic off
the browser listener. Anonymous traffic to the exact disk capacity rule
still redirected after the timeout change.

## Inactive client settings

Keep these out of live overlays while paused. Use a separate generated
secret per client and bind only the group in the table. Refuse a client
without S256 support. Preserve native recovery and test the callback
against the pinned build before enabling it.

<!-- markdownlint-disable MD013 -->

| Application | Staged settings |
| --- | --- |
| Mastodon | `OIDC_ISSUER=https://id.stinkyboi.com`, `OIDC_DISCOVERY=true`, `OIDC_SCOPE=openid,profile,email`, `OIDC_UID_FIELD=sub`, `OIDC_USE_PKCE=true`, `OIDC_SECURITY_ASSUME_EMAIL_IS_VERIFIED=false`, `OIDC_REDIRECT_URI=https://mastodon.stinkyboi.com/auth/auth/openid_connect/callback` |
| NOFX | Keep local JWT issuance and trading disabled while paused. No safe OIDC mapping established. |

<!-- markdownlint-enable MD013 -->

## Browser access audit

Inventory from `7d7715a2` with follow-up checks through `363471a8` on 26 December 2026. Versions are live workload
image tags or 12-digit SHA-256 prefixes from Pod image IDs. For paused
workloads the version is the configured image or build revision.
“Ready” refers only to a web workload replica. Envoy counts describe the
dedicated proxy, which may coexist with another route. No row passed the
full authenticated acceptance tests. Recheck current routes before cutover.

[Fleet and Sure were retired](https://github.com/Stuhlmuller/homelab/pull/3416).
Neither has a live Argo CD Application. Leave their preserved data alone.

“Proposed” describes an assignment that grants no access today.
“Retain” means keep the previous mechanism. Individual identity means
the application distinguishes people. A shared backend cannot attribute
actions to Pocket ID users. The upstream links describe capabilities.
See the [media](../guides/sso-media.md), [platform](../guides/sso-platform.md)
and [application](../guides/sso-apps.md) guides for the machine paths.

<!-- markdownlint-disable MD013 -->

| Application and build | Previous login | New method or candidate | Pocket ID group | Individual identity | Local password | Seamless SSO | Live evidence | Remaining limitations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Grafana 13.4.1 | Entra and local | [Generic OAuth](https://grafana.com/docs/grafana/latest/setup-grafana/configure-access/configure-authentication/generic-oauth/) | monitoring-users or monitoring-admins | Yes | Retained | Automatic | Fresh Pocket ID login synced organization Admin on the existing ID. Local server admin passed after restart. | Preserve the separate Entra account and local Viewer until each replacement is verified. |
| Immich 3.4.2 | Local | [OIDC](https://docs.immich.app/administration/oauth/) | photos-users | Yes | Retained | Automatic for owner | Admin linked, OAuth session present, owner reported automatic access | Precreate and link with openid only. Check library ownership and mobile uploads. |
| AFFiNE 0.27.2 | Local | [OIDC](https://github.com/toeverything/AFFiNE/blob/v0.27.2/packages/backend/server/src/plugins/oauth/providers/oidc.ts) | productivity-users | Yes | Retained | Provider button | Owner opened the correct workspace. Both original workspace IDs and Owner roles matched. | Another active account has no linked provider. Check desktop sync before retiring local access. |
| Langfuse 4.105.0 | Local | [Custom OIDC](https://langfuse.com/self-hosting/security/authentication-and-sso) | ai-admins | Yes | Disabled | Provider button | OIDC account joined the existing organization as Owner with one project. | Distinct original owner. Verify ingestion and recovery. |
| Radarr 07d984c203ea | External | Envoy OIDC | media-admins | Shared | External | Partial | Owner callback and API 200 after retry | [Native OIDC](https://github.com/Radarr/Radarr/blob/v7.0.3.10918/src/Radarr.Http/Authentication/AuthenticationBuilderExtensions.cs) matches one owner. Test the timeout fix and revocation. |
| Sonarr cc6192b35a9e | External | Envoy OIDC | media-admins | Shared | External | Owner reported automatic access | No fresh exchange confirmed | [External mode](https://wiki.servarr.com/sonarr/faq-v4#forced-authentication) relies on isolation. Test SignalR and download clients. |
| Prowlarr 1aa1afd6c105 | Forms | Envoy OIDC | media-admins | Shared | External | Owner reported automatic access | No fresh exchange confirmed | [External](https://github.com/Prowlarr/Prowlarr/blob/v3.1.0.5799/src/NzbDrone.Core/Authentication/AuthenticationType.cs) is set on the live Deployment. Test direct access denial and indexer sync. |
| Deluge 9ec59d3d46e5 | Web password | Envoy OIDC plus Web login | media-admins | Shared | Retained | No | Owner still saw the Web password prompt | [Web sessions](https://github.com/deluge-torrent/deluge/blob/develop/deluge/ui/web/auth.py) require password validation. No verified proxy session adapter. Keep daemon RPC separate. |
| AdGuard Home bf07bd1fcdc4 | Local admin | Envoy OIDC | infrastructure-admins | Shared | Disabled in runtime | Automatic for owner | Owner confirmed automatic access. Envoy logged the callback and nine successful control requests. Anonymous HTTPS challenged. Direct requests from Grafana timed out. | [Recovery](../guides/sso-platform.md#adguard-browser-boundary) restores the local challenge from SSM. |
| Home Assistant 2026.12.3 | Local users | [OIDC component 1.4.0](home-assistant.md#pocket-id) | home-users | Yes | Recovery retained | Automatic redirect | Owner confirmed original dashboard. Second OIDC session on the same owner after disabling username matching. Local form available. | Verify Companion sessions. New subjects require explicit linking. |
| Uptime Kuma 2.5.13 | Local admin | Envoy OIDC | monitoring-admins | Shared | Retained pending verification | Pending | Anonymous dashboard and both Socket.IO transports challenged. Direct Service and pod probes timed out. Isolated automatic login, machine login and rollback passed | Verify the live [Socket.IO](https://github.com/louislam/uptime-kuma/wiki/Reverse-Proxy) session before switching the persistent setting. |
| n8n e58f2e66fe8f | Local users | Retain | automation-admins proposed | Yes | Retained | No | OIDC login disabled | [OIDC](https://docs.n8n.io/user-management/oidc/) requires Enterprise. [Disabling login](https://docs.n8n.io/hosting/configuration/user-management-self-hosted/) was removed in 1.0. Preserve webhook paths and scheduled jobs. |
| Seerr aadee014b40e | Plex and local | Retain | media-users proposed | Yes | Retained | No | Ready | [3.5.2 handlers](https://github.com/seerr-team/seerr/blob/v3.5.2/server/routes/auth.ts) have no generic callback. Turning off localLogin leaves Plex or Jellyfin authentication. Preserve accounts and requests until a mapped provider is supported. |
| LiteLLM 1.110.4 | Admin and keys | Retain | ai-admins proposed | Native roles | Retained | No | Nine counted users | [Free creation limit is five](../guides/sso-apps.md#litellm-identity-checks). Entitlement unverified. Preserve inference tokens and streams. |
| openGym 1.4.7 | Local passkeys | Native OIDC | gym-users | Yes | Password off, passkey retained | Provider button | Private Safari callback and original profile confirmed. No duplicate. | Revoke local credentials separately. Verify mobile pairing and new enrollment. |
| Policy Bot 952eca30549c | GitHub OAuth | Retain | None | GitHub | None | No | Ready | [Delegated GitHub permissions](https://github.com/palantir/policy-bot#configuration) cannot come from a gateway. Preserve signed webhooks. |
| Argo CD 3.4.14 | Dex Entra | [Dex OIDC](https://argo-cd.readthedocs.io/en/release-3.4/operator-manual/user-management/) candidate | infrastructure-admins proposed | Yes | Retain recovery | No | Server ready | Migrate last with explicit RBAC, CLI tests and independent recovery. |
| Harbor core 42bf419c8ade | Database | [OIDC](https://goharbor.io/docs/2.15.0/administration/configure-authentication/oidc-auth/) candidate | infrastructure-admins proposed | Yes | Retained | No | Core ready | Non-admin local accounts block supported mode change. Verify project ownership, robot pulls and recovery last. |
| Mastodon 4.7.3 | Local | [OmniAuth OIDC](https://github.com/mastodon/mastodon/blob/v4.7.3/config/initializers/3_omniauth.rb) candidate | social-users proposed | Yes | Retained | Untested | Paused | Preserve handles and federation. Exclude signed ActivityPub and mobile clients. |
| NOFX a4d5dc78247d | Local and JWT | Retain | trading-admins proposed | Native accounts | Retained | No | Paused | No verified provider for trading sessions. Keep trading stopped. |
| OpenClaw 2026.9.5 | Token and pairing | [Trusted proxy](https://docs.openclaw.ai/gateway/trusted-proxy-auth) candidate | ai-admins proposed | Verify mapping | Token | Untested | Paused | Verify allowlist, origin, WebSockets and pairing. Preserve CLI access. |
| Compass 4bc3722255a9 | Open on tailnet | Unchanged | None | Shared | None | N/A | Ready | Preserve dashboard access and independent checks on linked apps. |
| Maintainerr 89dc965ed21a | Open on tailnet | Unchanged | None | Shared | None | N/A | One replica requested | See the [Maintainerr runbook](../guides/maintainerr.md) for access and rollout verification. |

<!-- markdownlint-enable MD013 -->

Pocket ID 3.3.0 is the issuer and uses its own passkeys. Keep its ingress
independent. OpenWiki remains a public static viewer. Nora, DevLake,
the signer, Bulldozer and Agentbox have no separate human login identified
in this deployment. Keep registry, collector, webhook and workload credentials
out of browser redirects.

## Native access groups

Four clients moved from pilot groups after checking every source and
destination membership against the original enrolled owner. Grafana
uses both monitoring groups. Immich uses `photos-users`, AFFiNE uses
`productivity-users` and Langfuse uses `ai-admins`. Assignment to Langfuse
only permits authentication. Project rights still belong to Langfuse.
AdGuard has a separate infrastructure client. Home Assistant uses `home-users`. openGym uses `gym-users`. Uptime Kuma uses only `monitoring-admins`. All twelve active clients
are confidential, group restricted and PKCE enabled. An isolated restore after
Kuma registration verified both original passkeys, all twelve restricted
clients with group bindings, 22 groups and 22 memberships.

Both AFFiNE preflight and Langfuse sign-in generated S256 challenges with
the registered HTTPS callback. Check the provider session and application
identity separately. The AdGuard UI, login form and control API also
challenged anonymous requests. The primary and secondary DNS proxies
resolved the issuer through their Services over both UDP and TCP after
cutover. A direct administration request from Grafana timed out. Verify
nonmember rejection and existing clients before changing local passwords.
The issuer restarted without the provisioning key.

The owner reported automatic access to Immich, Sonarr and Prowlarr.
An existing application cookie can produce the same result. To verify
session reuse, clear cookies for the app alone, keep the issuer session
and confirm a new client authorization and successful data request
without a new passkey challenge. Repeat after revoking membership using
a separate test account. Never revoke the only administrator to test denial.

Home Assistant uses a separate [generated secret](../../clusters/homelab/apps/home-assistant/oidc.yaml).
The web process can reach the issuer through the dedicated gateway over
ambient mTLS. Check discovery and JWKS from the application container.
Use `--app home-assistant` during client registration. The sole allowed
callback is `https://home.stinkyboi.com/auth/oidc/callback`. Check that
`home-users` contains only the verified owner before first linking.

The owner independently confirmed both accounts and the original
dashboard after sign-in. A second sign-in after disabling username matching opened the same dashboard.
The sole owner has local and OIDC credentials.
The [community integration](https://github.com/christiaangoossens/hass-oidc-auth/blob/v1.4.0/docs/configuration.md)
uses the issuer and subject for returning logins. Keep username matching
disabled after linking because it can bypass local MFA.
Use the [Home Assistant recovery procedure](home-assistant.md#pocket-id)
when changing the provider.

For an existing migrated client, use the group administration UI.
The registration command verifies the current group bindings and rejects
membership drift. Keep the unused pilot groups for reversible cutover
until the first role and revocation tests are complete.

## Replace pilot assignments

Keep the one-time migration and rollback tool outside the checkout.
For an approved assignment window, extract the reviewed version and
inspect it before supplying temporary access.

```sh
private=$(mktemp -d)
git show c6820a8f9bb63c430b915aa86bf276d43d6c6866:scripts/pocket-id-pilot.py >"$private/assign.py"
python3 "$private/assign.py" --help
```

After Grafana accepts both sets of roles, change one client at a time.
For example, run `python3 "$private/assign.py" --migrate-groups immich`
and verify the assignment in Pocket ID. The same command accepts grafana, affine
and langfuse. It replaces only the allowed groups on the restricted client.
It requires both sides to contain only the original enrolled owner.
The helper leaves accounts, credentials and group memberships alone.

Use `--restore-pilot immich` to reverse that assignment while both
sides still have identical owner-only membership. Once new users join,
review access individually before changing a binding. Remove the
temporary Secret and mount after migration.
