---
type: runbook
title: "Maintainerr"
description: "Private library review, collection safeguards and SQLite recovery."
tags: [homelab, guides]
sources:
  - id: openwiki-source-7644a3926ea60bd8d6fb8efb
    resource: repo://clusters/homelab/apps/maintainerr/kustomization.yaml
  - id: openwiki-source-c6e0f7c3022512add4072d25
    resource: repo://clusters/homelab/apps/maintainerr/reconcile_and_backup.mjs
  - id: openwiki-source-54a1f4ec1a8ac70dc052d4b6
    resource: repo://clusters/homelab/apps/maintainerr/reconcile-job.yaml
  - id: openwiki-source-f5556484826ba58dc9603a8e
    resource: repo://clusters/homelab/apps/maintainerr/values.yaml
verified:
  - by: openwiki/0.7.0
    at: 2026-12-27T00:01:52.709Z
generated: { by: "codex", at: "2026-12-26T23:59:11.195Z" }
---

# Maintainerr

Maintainerr reviews library metadata through APIs. The engineering constraint
is to keep review separate from deletion. The
[bootstrap](../../clusters/homelab/apps/maintainerr/reconcile_and_backup.mjs) checks
existing collections before connecting Sonarr, Radarr and Seerr. It creates no
rules or collections. The application mounts its own state, with no direct
mount of the media libraries.

The [Deployment values](../../clusters/homelab/apps/maintainerr/values.yaml)
request one replica on the node that owns the local SQLite volume. The
[Kustomization](../../clusters/homelab/apps/maintainerr/kustomization.yaml)
includes the private route, the PostSync reconciler and initial backup, and
the scheduled backup. Check the last usable snapshot before relying on
scheduled protection.

## Access and setup

Maintainerr has no built-in login. Its dedicated
[Tailscale HTTPS route](../../clusters/homelab/apps/maintainerr/httproute.yaml)
uses Envoy browser OIDC for both the dashboard and its API. Pocket ID admits
members of `media-admins` to the confidential `homelab-maintainerr` client.
The only callback is `https://maintainerr.stinkyboi.com/oauth2/callback`.
Use `/oauth2/logout` to sign out of the gateway session.

The [generated client credential](../../clusters/homelab/apps/maintainerr/oidc.yaml)
is retained for the life of the client. During a registration window,
`python3 scripts/pocket-id-clients.py --maintainerr` registers that credential
and verifies the exact callback, PKCE, group restriction and expected group
membership. Retire temporary provisioning access after registration.

The gateway forwards authenticated requests to port 6246. The PostSync job
and Kuma readiness monitor use the internal Service through their existing
workload identities. The browser gateway has no API or readiness exception.
Keep the former Traefik route retired during recovery.

The PostSync job tests Sonarr and Radarr and reconciles the named
`homelab-sonarr` and `homelab-radarr` integrations using API keys from their
read-only config claims. Its init container reads Seerr's API key from its
read-only config claim as the Seerr user and stages the key and the QNAP Plex
connection fields in memory.
The reconciler tests Seerr at `http://seerr.media.svc.cluster.local:5055`
before saving. It disables Arr exclusion tagging and download-client deletion.
Keep API response bodies, configuration contents and keys out of logs.

On a fresh installation, sign in to Plex through Maintainerr. Keep the token
out of Git, issues, chat and logs. The job uses the QNAP Plex HTTPS connection
from Seerr and preserves Maintainerr's account token and existing server
identity. It checks the Plex identity and reads Maintainerr's movie and show
library list, then reports any failure separately from Sonarr, Radarr and Seerr
reconciliation. If the QNAP responds but Plex is stopped, follow the
[QNAP Plex recovery procedure](../operations/plex-recovery-2026-10-05.md).

## Preservation policy

Every collection must explicitly use **Do Nothing** (`arrAction: 4`). Upstream
rule creation defaults an omitted action to DELETE (`0`), so never omit it.
Collections must stay inside Maintainerr (`keepInMaintainerrOnly: true`), with
leftover-folder cleanup, Seerr/Ombi forcing, Arr tagging and poster overlays off.
The reconciler rejects unsafe existing collections before granting additional
Arr connectivity. It never converts, deletes, or executes collections. Both the
upstream worker and individual collection handler skip Do Nothing actions.

This deployment intentionally starts with zero rules because a valid Plex
library ID and credentials are prerequisites. It does not classify unmatched
files as trash, remove completed downloads, reduce quality, change Sonarr/Radarr
paths. Future rule creation must
retain Do Nothing and the preservation settings above.

## Storage and recovery

The retained 1 GiB local claim lives at `/var/lib/maintainerr` on `zimaboard-0`
and mounts at `/opt/data`. Declared capacity is descriptive rather than a quota.
The upstream entrypoint stages the UI into this writable directory; the rest of
the container filesystem is read-only. SQLite settings, rule state and stored
integration credentials reside in `maintainerr.sqlite`.

The [backup job](../../clusters/homelab/apps/maintainerr/backup-job.yaml)
and [05:56 Pacific schedule](../../clusters/homelab/apps/maintainerr/backup-cronjob.yaml)
describe the recovery design. They use SQLite's online backup API, verify
`PRAGMA integrity_check` and publish a private snapshot to
`maintainerr-config-backups` on QNAP NFS. A raw HTTP download can capture
a changing database. Keep the writer and backup reader on the node with
the local volume. Check the 14-day retention window and allow for contention
with other exclusive batch jobs. A QNAP snapshot alone provides no off-site
protection.

To restore, stop the writer through reviewed GitOps, retain the damaged state,
verify the selected snapshot with `PRAGMA integrity_check`, and restore it as
`/opt/data/maintainerr.sqlite` with UID/GID 1000 and mode 0600. Do not restore stale
WAL/SHM files alongside the recovered snapshot. Resume through GitOps and verify
Do Nothing actions, disabled download-client deletion, connections and readiness.
A fresh installation can reconstruct Sonarr, Radarr and Seerr integrations
from their retained configuration. Restore a snapshot to recover saved history
and Plex authentication.

## Validation and delivery

The [registration](../../IaC/homelab/us-west-2/apps/maintainerr/stack.hcl)
uses the shared app-template and the `homelab` project. Before resuming,
review the rendered resources together. Confirm the image digest is
available through Harbor, the gateway can reach the backend, the network
policy matches the intended clients, and the backup export is writable.
Include the reconciliation job, its access grants, backup resources and
monitoring in the review. Raising the replica count alone leaves those
checks incomplete.

After protected delivery, verify Argo's exact revision, the Deployment,
`maintainerr-reconcile` and initial-backup hooks, and the dedicated gateway's
SecurityPolicy. From a fresh browser session, requests to both `/` and
`/api/health/ready` should redirect to Pocket ID. Sign in with a
`media-admins` passkey and confirm the dashboard loads and the same-origin
readiness API returns HTTP 200. An unassigned account should be denied.
Check Kuma's internal readiness and workload monitors independently.
`/api/health/live` checks the process, and `/api/health/ready` also checks SQLite.
Health does not establish Plex authentication or completed library setup.
Confirm all three reconciled integrations exist and the backup hook logs a
verified SQLite snapshot. Check both operations in the hook logs.
The shared bootstrap uses Node's `import.meta.main` so its entrypoint also runs
through Kubernetes' projected ConfigMap symlinks. The regression test exercises
that projection layout with the repository's Node runtime.
