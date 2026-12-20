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
Add Sonarr and Radarr after their Deployments are active. Use the corresponding
Kubernetes Service address and the API key from that application. The paused
Deployments remain paused during Seerr setup. Enter credentials in Seerr over
private HTTPS and keep them out of Git.

## Verification

After Terragrunt registers the Application, verify the currently reconciled
`main` revision and Deployment, then request the health endpoint from the tailnet.

```sh
python3 scripts/verify-gitops.py --application seerr --expected-sha "$deployed_sha" --deployment media/seerr
curl --fail --silent --show-error https://seerr.stinkyboi.com/api/v1/settings/public
kubectl -n media get externalsecret seerr-harbor-pull
kubectl -n media get deployment seerr
kubectl -n media get pvc seerr-config-local seerr-config-backups
kubectl -n media get jobs -l app.kubernetes.io/name=seerr-backup
```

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
