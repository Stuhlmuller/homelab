---
type: runbook
title: "Seerr"
description: "Private Seerr access, GHCR pull-through, and SQLite recovery."
tags: [media, seerr, restore]
---

# Seerr

Seerr provides media discovery and requests at
[seerr.stinkyboi.com](https://seerr.stinkyboi.com) from the homelab tailnet.
Traefik terminates HTTPS and forwards to the `media` namespace. The application
pulls the pinned upstream Seerr v3.5.2 image through Harbor's private
GHCR cache. External Secrets materializes the pull-only credential in
`media/seerr-harbor-pull` for the application and backup pods.

Use the setup wizard to authenticate the homelab Plex owner and select the
QNAP Plex server. Use its LAN address and port 32400 for the server connection.
The egress policy also permits that NAS's Tailscale hostname on TCP 32400.
Using that hostname requires tailnet DNS resolution and routing from the pod.
Configure Radarr at `http://radarr.media.svc.cluster.local:7878` and Sonarr at
`http://sonarr.media.svc.cluster.local:8989`. Enter each application's API key
in Seerr over private HTTPS and keep credentials out of Git.

## Discord notifications

The [Seerr egress policy](../../clusters/homelab/apps/seerr/networkpolicy.yaml)
allows the application to reach `discord.com` on TCP 443. Enter the webhook
URL under **Settings → Notifications → Discord**. Keep the URL private
because it contains the webhook token. After Argo CD syncs the policy, send
a test notification and confirm it appears in the intended channel.

## Private network policy and rollout

Traefik calls Seerr, Radarr and Sonarr over HBONE on TCP 15008. Seerr uses
the same transport to both Arr services. Istio checks the service accounts
and application ports. Radarr and Sonarr require strict mTLS. Their other
callers are Prowlarr and Uptime Kuma. They can call Prowlarr and the media
database over HBONE, Deluge outside the mesh on TCP 8112, CoreDNS, and the
metadata and artwork hosts in each app's Cilium policy over HTTPS.
Keep private indexer credentials and URLs out of Git.

Seerr requires strict mTLS on TCP 5055 and admits only the Traefik
service account. The closed Envoy pilot has no backend grant. Kubelet HTTP
probes use Istio's rewritten source `169.254.7.127/32` on TCP 5055.
When loopback returns 200 but startup times out, check the destination
endpoint for drops from that address. Verify all three probe paths and a
ready Service endpoint before resuming the rollout. If the pilot resumes,
qualify the proxy's mesh identity before granting backend access or
changing DNS.

1. Save the Argo settings and confirm a successful Seerr backup. Hold
   automatic sync and retries for the affected Applications before merging.
   Keep the Envoy Application manual. Verify the reviewed revisions, exact
   resource differences and absence of pending operations before each sync.
2. Sync the CoreDNS client grant. In the Envoy Application, sync certgen
   policy before running any chart hooks, then the proxy policies, then the
   controller policy. Verify the controller, API access and GatewayClass.
3. Sync Traefik egress, then Seerr policies and its single Recreate replica.
   The private URL can briefly fail between the transport changes. Verify
   the same config claim, one ready writer and the public settings endpoint.
4. Apply Radarr and Sonarr policies separately. For each, verify the private
   HTTPS `/ping`, service DNS, Seerr access, mTLS identity and an unrelated
   client denial. Inspect the realized Cilium policies before restoring
   the saved Argo settings.
5. On failure stop the sequence. Use a protected revert and reconcile only
   the affected resources in reverse order. Verify each original route and
   writer before continuing. Keep both Seerr claims and backup archives.

## Verification

After Terragrunt registers the Application, verify the currently reconciled
`main` revision and Deployment, then request the health endpoint from the tailnet.

Confirm the setup page opens. After owner setup, verify a Plex library and test
each active Arr integration in Seerr. The backup job reports when the database
snapshot and settings have been archived.

## State and recovery

One replica keeps `/app/config` on a retained local volume on `zimaboard-0`.
A nightly job at 06:15 Pacific validates `settings.json` and checks an online
SQLite snapshot before publishing them together on a dedicated retained NFS
claim. Invalid settings or a failed database check leave existing backups
intact. Archives older than 14 days are pruned after a successful publication.
Settings include account and integration secrets. Limit archive access to
authorized operators.

`SeerrBackupOverdue` fires when the active schedule goes more than 27 hours
without a successful backup, including a new schedule that never ran. Inspect
the CronJob's last success, recent Jobs, and backup claim. A missed schedule
can leave no Job to inspect.

Rehearse restores against a scratch volume before relying on the backup. Stop
the workload through its reviewed GitOps configuration before an actual
restore. Preserve the current config directory for recovery, then restore
`settings.json` and `db/db.sqlite3` from the same verified snapshot into a
clean config directory owned by UID and GID 10001. Resume Seerr through GitOps
and verify its setup state, account and library before re-enabling requests.
To remove the workload, withdraw the route and registration through the same
protected delivery path. Both claims are retained for operator recovery.

## Isolated restore and storage decision

The December 21 rehearsal found that the previous scheduled snapshot
opened successfully but predated account, media and settings changes.
Before a storage move, fence writes and capture a fresh pair from the
existing backup Job template. Compare both file hashes, parse the settings,
run SQLite integrity checks and compare counts for `user`, `media`,
`media_request` and `migrations`. Check the public settings endpoint's
initialization state, media server type and application title against the
same checkpoint. HTTP 200 alone did not detect the stale copy.

The fresh pair passed on another worker with memory-only scratch, no
production mounts and no network access. After an abrupt process stop,
a committed probe row survived and its uncommitted update rolled back.
After removing the disposable probe table, integrity, counts and public
settings matched again on restart. Never run the interruption test on the
live database. External integrations were deliberately unreachable.

The live database uses [SQLite WAL](https://www.sqlite.org/wal.html).
Keep the writer local. For portability, rehearse the
[Seerr PostgreSQL migration](https://docs.seerr.dev/extending-seerr/database-config/)
on a disposable copy before changing either production path. Verify the
loader version and column quoting, migrated records, settings persistence,
old-writer exclusion and recovery of any writes made after handoff.
