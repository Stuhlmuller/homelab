---
type: runbook
title: "Seerr"
description: "Envoy access, mesh authorization and paired SQLite and settings recovery."
tags: [media, seerr, restore]
sources:
  - id: openwiki-source-e1875510f9da66a0aa2597d2
    resource: repo://clusters/homelab/apps/homepage/access.json
  - id: openwiki-source-3b6af3eaae778163abccf7af
    resource: repo://clusters/homelab/apps/maintainerr/networkpolicy.yaml
  - id: openwiki-source-65960680fcfe19c7890857e0
    resource: repo://clusters/homelab/apps/prometheus/job-prometheusrules.yaml
  - id: openwiki-source-b0f5f10bed10ce59debb3f73
    resource: repo://clusters/homelab/apps/seerr/backup-cronjob.yaml
  - id: openwiki-source-8f11554fce30517c8b16736b
    resource: repo://clusters/homelab/apps/seerr/backup-monitor.yaml
  - id: openwiki-source-f73e0e790899320eafa53319
    resource: repo://clusters/homelab/apps/seerr/backup-pvc.yaml
  - id: openwiki-source-ff95f25900efd6e7c38f0c43
    resource: repo://clusters/homelab/apps/seerr/backup.mjs
  - id: openwiki-source-b705f2a3a43747a6c1922803
    resource: repo://clusters/homelab/apps/seerr/httproute.yaml
  - id: openwiki-source-e516abe2ec8923ba623a70a3
    resource: repo://clusters/homelab/apps/seerr/local-storage.yaml
  - id: openwiki-source-694e02de5212071ec30b5e9f
    resource: repo://clusters/homelab/apps/seerr/networkpolicy.yaml
  - id: openwiki-source-9dd0dab78c183536d3dad5c2
    resource: repo://clusters/homelab/apps/seerr/values.yaml
  - id: openwiki-source-15c2f9890debd09f0fa081ee
    resource: repo://IaC/homelab/us-west-2/apps/seerr/stack.hcl
  - id: openwiki-source-2920a01be3fb4c9b893d1acd
    resource: repo://scripts/pocket-id-clients.py
generated: { by: "codex", at: "2027-01-02T05:42:44.513Z" }
verified:
  - by: openwiki/0.7.0
    at: 2027-01-02T05:42:44.513Z
---

# Seerr

Seerr handles media discovery and requests at
[seerr.stinkyboi.com](https://seerr.stinkyboi.com) on the tailnet.
A request crosses three boundaries. The gateway routes HTTPS to the app,
Seerr calls Sonarr or Radarr over the mesh, and a single SQLite writer
persists request state. Test each boundary separately. A healthy web page
cannot tell you whether an integration works or a restore is current.

The [Helm values](../../clusters/homelab/apps/seerr/values.yaml) pin the
OIDC preview by digest through Harbor's Docker Hub cache. The backup job
still uses the stable GHCR image. The [image updater](../../IaC/homelab/us-west-2/apps/seerr/stack.hcl)
tracks `preview-new-oidc` by digest. Before switching channels, verify the
target release supports linked accounts and test its migrations.

Register the confidential client with `scripts/pocket-id-clients.py --seerr --approved-user UUID`
using the [registration procedure](pocket-id.md#client-registration).
The [shared policy](../../clusters/homelab/apps/homepage/access.json) restricts the client to `media-admins` and `homelab-users`. With the writer stopped, set
`main.applicationUrl` to `https://seerr.stinkyboi.com` and enable
`main.oidcLogin` in the retained settings. Configure `oidc.providers` with
slug `pocket-id`, name `Pocket ID`, issuerUrl `https://id.stinkyboi.com`,
clientId `homelab-seerr` and clientSecret from the `password` key in
`media/seerr-oidc`. Keep `newUserLogin` false. Protect settings and backups
as credentials.

The [Gateway](../../clusters/homelab/apps/seerr/httproute.yaml) redirects plain
`GET /login` to `/login?provider=pocket-id`. It passes the provider request
and callbacks containing `code` or `error` through to Seerr. Use
[manual login](https://seerr.stinkyboi.com/login?manual=1) for recovery
or to sign in with the existing account and link Pocket ID
under **Profile → Settings → Linked Accounts** before testing a fresh login.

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

The [HTTPRoute](../../clusters/homelab/apps/seerr/httproute.yaml) binds
the Seerr Gateway's HTTPS listener to Service port 5055. The
[network policies](../../clusters/homelab/apps/seerr/networkpolicy.yaml)
allow the dedicated Envoy proxy over HBONE on TCP 15008. Istio requires
strict mTLS and authorizes the proxy's service account on TCP 5055.
The policies also allow the `media/maintainerr` service account to connect
over HBONE. In Maintainerr under **Settings → Services → Seerr**, use
`http://seerr.media.svc.cluster.local:5055` and the API key from Seerr's
settings. Test the connection before saving.
Seerr can reach Sonarr and Radarr over HBONE. Keep integration credentials
and private indexer URLs out of Git.

1. Before changing the route or policies, confirm a successful backup, save
   Argo settings and hold automatic sync and retries for affected apps.
   Check revisions, resource differences and pending operations before sync.
2. Check the Gateway listener, route acceptance, resolved backend references
   and the proxy identity against the Istio policy. Verify a ready Service
   endpoint and one writer using the expected config claim.
3. If loopback succeeds but startup times out, inspect Cilium drops from
   the rewritten kubelet probe source `169.254.7.127/32` on TCP 5055.
   Startup, readiness and liveness use `/api/v1/settings/public`.
4. Check private HTTPS from the tailnet and test each integration. Verify
   service DNS, mTLS identity and denial of an unrelated client before
   restoring the saved Argo settings.
5. On failure, stop and use a protected revert. Reconcile affected resources
   in reverse order, checking the original route and writer. Preserve both
   claims and backup archives.

## Verification

After Terragrunt registers the Application, verify the currently reconciled
`main` revision and Deployment, then request the health endpoint from the tailnet.

Confirm the setup page opens. After owner setup, verify a Plex library and test
each active Arr integration in Seerr. The backup job reports when the database
snapshot and settings have been archived.

## State and recovery

One replica keeps `/app/config` on a retained local volume on `zimaboard-0`.
The backup uses Docker Hardened Node with the shared `media` DHI pull reader.
Seerr maintainers own this digest through reviewed Git changes. Image Updater
writes to the first Helm source. The secondary Kustomize source manages the
backup reader, mTLS policy and generated script reference together. Moving
the job alone would break these bindings. Before advancing the pin, verify
the Harbor scan and run a synthetic SQLite WAL snapshot, readback and
missing-mount check with the scheduled security context.

The [daily job](../../clusters/homelab/apps/seerr/backup-cronjob.yaml)
runs at 06:15 Pacific. Its [backup procedure](../../clusters/homelab/apps/seerr/backup.mjs)
checks the settings JSON and runs both `PRAGMA integrity_check` and
[`PRAGMA foreign_key_check`](https://www.sqlite.org/pragma.html#pragma_foreign_key_check)
on the online SQLite snapshot in a 32 MiB memory volume. The job switches
the snapshot out of WAL mode and closes it before copying it to QNAP.
It requires a hard NFSv4.1 mount with remote locking, reads both files
back and rereads the live settings before publishing the pair to
`seerr-config-backups-nfs41`. If the live settings changed, wait for configuration
changes to finish and retry. A failed check leaves existing backups intact.
Archives older than 14 days are pruned on the new claim after a successful
publication. The [original claim](../../clusters/homelab/apps/seerr/backup-pvc.yaml)
`seerr-config-backups` stays available for recovery outside that rotation.
Settings include account and integration secrets. Limit archive access to
authorized operators.

`DailyRecoveryJobOverdue` uses the [Seerr deadline](../../clusters/homelab/apps/seerr/backup-monitor.yaml)
and fires when the active schedule goes more than 27 hours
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
protected delivery path. Retain the local configuration and both backup claims.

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
Keep the writer local until handoff and rollback are proven. During the
December 26 rehearsal, the previous backup lacked the live OIDC provider.
Capture a fresh pair after configuration changes and verify
`public.initialized`, `main.applicationUrl`, `main.oidcLogin` and the
Pocket ID provider. Compare the settings hash privately with the live file.

### PostgreSQL rehearsal

The deployed preview passed an isolated [PostgreSQL](https://docs.seerr.dev/extending-seerr/database-config/)
18 conversion and dump restore on memory-backed scratch. Repeat with
the exact candidate image and no external network access.

1. Mount only the paired archive read-only in the reader. Copy SQLite
   to scratch. Run Seerr's PostgreSQL migrations on an empty database
   over a Unix socket. Compare table names and case-sensitive columns.
2. Keep the destination migration history. Load application rows in
   foreign key order in a transaction. The rehearsal used PostgreSQL's
   `json_populate_recordset` with bound parameters. Preserve identifier
   case, nulls, timestamps in UTC and integer precision. Compare every
   typed field and reset each ID sequence before committing.
3. Run `pg_dump` and restore into another empty database. Check indexes
   with `pg_amcheck`, compare all restored records and test sequence
   advancement on the disposable restore. Use Seerr's ORM to verify
   no pending migrations and resolve linked accounts to their users.

Before cutover, also verify actual sign-in, settings persistence,
integration calls, old-writer exclusion and recovery of writes made
after handoff. Retain the source and the original paired archive.
