---
type: runbook
title: "Maintainerr"
description: "Paused library review, collection safeguards and SQLite recovery."
tags: [homelab, guides]
sources:
  - id: openwiki-source-7644a3926ea60bd8d6fb8efb
    resource: repo://clusters/homelab/apps/maintainerr/kustomization.yaml
  - id: openwiki-source-c6e0f7c3022512add4072d25
    resource: repo://clusters/homelab/apps/maintainerr/reconcile_and_backup.mjs
  - id: openwiki-source-f5556484826ba58dc9603a8e
    resource: repo://clusters/homelab/apps/maintainerr/values.yaml
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T06:34:41.285Z
generated: { by: "codex", at: "2026-12-26T06:34:41.285Z" }
---

# Maintainerr

Maintainerr reviews library metadata through APIs. The engineering constraint
is to keep review separate from deletion. The
[bootstrap](../../clusters/homelab/apps/maintainerr/reconcile_and_backup.mjs) checks
existing collections before connecting Sonarr and Radarr. It creates no
rules or collections. The application mounts its own state, with no direct
mount of the media libraries.

The [Deployment values](../../clusters/homelab/apps/maintainerr/values.yaml)
request zero replicas. The [Kustomization](../../clusters/homelab/apps/maintainerr/kustomization.yaml)
includes storage and routing but omits the reconciliation and backup jobs.
The procedures below describe the requirements for resuming service.
Check the last usable snapshot before relying on any scheduled protection.

## Access and setup

Maintainerr has no built-in login. Treat access to its UI as administrator
access. Before resuming, verify that the
[private route](../../clusters/homelab/apps/maintainerr/httproute.yaml)
restricts access to intended administrators and forwards to port 6246.
Test denial from an unauthorized client. A private hostname alone does
not establish who can use the application.

When included, the PostSync job reads Sonarr and Radarr API keys from
their existing config claims, tests both connections, and upserts the named
`homelab-sonarr` and `homelab-radarr` integrations. Only the job mounts those
claims, read-only. It disables Arr exclusion tagging and download-client deletion.
No API response bodies, configuration contents, or keys are printed to logs.

Plex's `/identity` endpoint was reachable, but `/library/sections` required
authentication during November 30 inspection. This workspace had no NAS SSH login
identity, authorized Plex token, or existing Arr Plex integration to reuse.
Complete Plex authentication through the authenticated Maintainerr UI, then
select the QNAP server or configure `10.1.0.2:32400` there. The bootstrap leaves
Plex connection fields untouched: saving them before authentication can be
rejected by upstream and must not block independent Arr setup. Keep the
token out of Git, issues, chat and logs. A selected media-server type is not proof
that its credentials or library access work; verify its connection and actual
library list before creating a rule.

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
A fresh installation can reconstruct Arr integrations but loses saved history
and requires Plex authentication again.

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
`maintainerr-reconcile` and initial-backup hooks, `/api/health/ready`, and private
UI access. `/api/health/live` checks the process; `/api/health/ready` also checks
SQLite. Health does not establish Plex authentication or completed library setup.
Confirm both integrations exist and the backup hook logs a verified SQLite
snapshot; a successful Job with empty logs does not prove either operation ran.
The shared bootstrap uses Node's `import.meta.main` so its entrypoint also runs
through Kubernetes' projected ConfigMap symlinks. The regression test exercises
that projection layout with the repository's Node runtime.
