---
type: runbook
title: "Pocket ID enrollment and recovery"
description: "Private issuer bootstrap, application compatibility, restore checks and recovery."
tags: [identity, gateway, recovery]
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
Authorization through for native clients. Keep public signups disabled.
Register a second independent passkey and verify both in fresh sessions
before relying on the issuer for other applications.

**Before starting with an empty database**, remove the entire
`matchExpressions` entry from the [Cilium deny](../../clusters/homelab/platform/envoy-gateway/pocket-id-bootstrap.yaml)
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
runs at 11:35 UTC and once after enrollment. It restores a custom dump
into a socket-only scratch server and queries identity tables before
publishing the checksum and archive. The daily target is at most 24 hours
of lost changes. Retention is about two weeks. Both retained claims share
the QNAP failure domain. An encrypted independent copy and a successful
post-enrollment recovery rehearsal remain necessary for NAS loss.
Keep the [matching key](../architecture/secrets-and-identity.md#pocket-id-recovery-boundary)
and its recovery permissions separate from dumps.

```sh
kubectl -n pocket-id get job pocket-id-access-restore
kubectl -n pocket-id get cronjob pocket-id-postgres-backup
kubectl -n pocket-id get prometheusrule pocket-id
```

Expect a complete Job with `Restored administrator with registered passkey: t` in its logs, recent daily success after the first schedule and
loaded availability and backup alerts. On failure inspect Job events and
Compare the active client and restricted PKCE client counts with live
assignments, including groups and memberships. The old pilot query only
counted Grafana and Compass. Keep the archive even if authorization has
drifted and investigate the discrepancy before promoting a recovery.
PVC capacity. Retain the last verified dump. A schema check alone cannot
prove that saved passkeys and signing keys work.

For recovery, close ingress, suspend backups and scale the issuer to zero
in git. Preserve both PVCs. Use a fresh isolated PostgreSQL 18 claim with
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
database. A false result still preserves the backup for recovery.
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

## Pilot registration

External Secrets generates a create-once password for the
[Grafana client](../../clusters/homelab/apps/grafana/grafana-oidc.yaml). Deleting its Secret generates a different value
and requires coordinated client rotation. Never print a value or commit it.

The steady state has no static API key. For disaster recovery, review the
[registration change](https://github.com/Stuhlmuller/homelab/pull/3311)
before restoring its temporary mount. During registration only, the issuer mounts a separate generated key via
`STATIC_API_KEY_FILE`. This grants administrative API scopes. Remove the
mount, file reference, generator and ExternalSecret together immediately
after registration or on failure. Confirm the issuer restarts without
that reference and the generated Secret disappears. For the one-time retirement, run
`python3 scripts/pocket-id-pilot.py --retire-compass` after rolling back
the dashboard. This disables the managed client and revokes its secrets.

Run `python3 scripts/pocket-id-pilot.py` during this window from an
authorized Kubernetes context. The [registration script](../../scripts/pocket-id-pilot.py)
uses the initial setup audit event and two distinct credentials to identify
the owner. It creates restricted groups, pins callback URLs and excludes
all other accounts. It stops on membership drift. Revoke the client in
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
   add approved Grafana readers to `grafana-pilot`. Keep the client
   group restriction enabled. Signup alone grants no Grafana access.
3. Open [Grafana](https://grafana.stinkyboi.com/login) to start Pocket ID automatically.
   The first successful authorization creates a Viewer. Return users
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

The configured Grafana admin credential returned 401 for the users API
during initial discovery. Verify local recovery before removing Entra.

## Additional native clients

The [registration script](../../scripts/pocket-id-pilot.py) accepts
`--app immich --app affine --app langfuse` during the short provisioning
window. Each app owns its generated Secret and a dedicated restricted
client with explicit HTTPS callbacks and PKCE. The initial member is
the original enrolled owner. Subsequent assignments belong in the
corresponding Pocket ID group. The bootstrap script stops if it finds
other members and never replaces the membership list of a populated group.
Remove the temporary key and confirm the issuer has restarted afterward.

Check discovery and JWKS from each web pod over the dedicated
[issuer gateway](../../clusters/homelab/platform/envoy-gateway/pocket-id/kustomization.yaml).
The Langfuse worker has no grant. A failed discovery check should be
diagnosed against the source egress rule and destination service identity.
To withdraw an integration, restore its previous application configuration
first, then disable its client and remove its credential and network grants.
Open dashboards retain their existing network access.

### Immich

Grant `immich-pilot` only to approved users. Sign in to the existing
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

### Registration boundaries and linking

The [registration tests](../../scripts/ci/test-pocket-id-pilot.py) reject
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
For Langfuse, keep password signup closed. An existing user needs to
initiate OAuth while signed in to the original account and verify their
project memberships. Stop if the application signs them out or reports
a collision. Check the [application notes](../guides/sso-apps.md)
before assigning more users.

## Initial group creation

During the temporary provisioning window, run
`python3 scripts/pocket-id-pilot.py --bootstrap-groups` once. The helper
creates missing groups with the original enrolled administrator and
leaves existing memberships and client assignments alone. A group with
no client binding grants no application access. If interrupted between
creation and assignment, inspect the empty group in Users and Groups.
Retrying deliberately preserves empty groups and operator revocations.
Remove the generated key, mount and API setting immediately after use.
