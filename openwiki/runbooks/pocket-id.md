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
creates an administrator. The dedicated Gateway publishes private DNS for
`id.stinkyboi.com`. The [temporary Envoy policy](../../clusters/homelab/apps/pocket-id/enrollment.yaml)
requires HTTP Basic authentication on the catch-all route, including all
writes and the setup API. The [UI route](../../clusters/homelab/apps/pocket-id/enrollment-ui/route.yaml)
lets tailnet clients load the setup shell, assets, public configuration
and session probe with GET. Pocket ID still checks its session cookie.
This keeps a signed-out session probe from triggering Basic prompts on
each asset. The [Cilium exception](../../clusters/homelab/platform/envoy-gateway/pocket-id-bootstrap.yaml)
permits the dedicated proxy after the Basic challenge is verified.
Remove the entire matchExpressions entry and sync the policy to deny
all Tailscale sources again. Before reopening after recovery, expect 200 on the setup
page and 401 on unauthenticated GET and POST to `/api/signup/setup`.
Use an empty JSON object for the negative POST test.

On an authorized Mac connected to Tailscale, copy the temporary password
directly to the clipboard. Use a private browser window for
[setup](https://id.stinkyboi.com/signup/setup) and enter `enroll` in the
browser prompt. Paste the password, then clear the clipboard.

```sh
kubectl -n pocket-id get secret enrollment -o jsonpath='{.data.password}' | base64 -D | pbcopy
```

The generator replaces the password every 15 minutes. If prompted again,
copy the current value. The first successful refresh at or after 17:40 UTC
on 2026-12-25 replaces the verifier and clears the readable password.
If the controller stops, the previous verifier persists. Check the
ExternalSecret refresh time and policy status before assuming expiry.

Create the owner account, enroll two independent passkeys and verify
setup closes. Before retiring temporary authentication, confirm the
authenticated setup API returns 404, test both keys and disable public
signup. Remove the enrollment resources, enrollment-ui component and Authorization header removal
together through GitOps. For rollback, restore the Cilium deny first.
Enable the Compass card after recovery testing. Confirm authorized and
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
runs at 11:35 UTC and once after initialization. It restores a custom dump
into a socket-only scratch server and queries identity tables before
publishing the checksum and archive. The daily target is at most 24 hours
of lost changes. Retention is about two weeks. Both retained claims share
the QNAP failure domain. An encrypted independent copy and a successful
post-enrollment recovery rehearsal remain necessary for NAS loss.
Keep the [matching key](../architecture/secrets-and-identity.md#pocket-id-recovery-boundary)
and its recovery permissions separate from dumps.

```sh
kubectl -n pocket-id get job pocket-id-first-restore
kubectl -n pocket-id get cronjob pocket-id-postgres-backup
kubectl -n pocket-id get prometheusrule pocket-id
```

Expect a complete Job, recent daily success after the first schedule and
loaded availability and backup alerts. On failure inspect Job events and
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

The first archive predates administrator enrollment. It does not test
passkey recovery. After the owner confirms independent keys, verify
`GET /api/signup/setup` returns 404. Repeat recovery against populated
state before enabling a client. See the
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
