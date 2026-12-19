---
type: reference
title: "Maintainerr"
description: "Maintainerr 3.33.0 runs in `media` alongside Sonarr and Radarr. This deployment"
tags: ['runbook', 'operations']
verified:
  - by: openwiki/0.7.0
    at: "2026-12-18T00:00:00.000Z"
---


# Maintainerr

Maintainerr 3.33.0 runs in `media` alongside Sonarr and Radarr. This deployment
preserves every media file. It creates no rules or collections, does not configure
a download client, and mounts no media directories. Useful library analysis
remains pending authenticated Plex access to the QNAP at `10.1.0.2:32400`.

## Access and setup

Maintainerr has no built-in login. Open <https://maintainerr.stinkyboi.com>
through the authenticated Tailscale network. Traefik serves this hostname only
on its private `websecure` entrypoint; no public Funnel route exists. Every
principal permitted to reach the homelab ingress by the tailnet policy can
administer Maintainerr, including authorized member devices and the explicitly
permitted CI/Codex workloads. There is no separate application login or SSO.
The ClusterIP service listens on port 6246; network policy permits the precise
Traefik peer, its reconciliation job and Uptime Kuma.

The PostSync reconciliation job reads Sonarr and Radarr API keys privately from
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
paths, or alter the existing Cleanuparr dry-run policy. Future rule creation must
retain Do Nothing and the preservation settings above.

## Storage and recovery

The retained 1 GiB local claim lives at `/var/lib/maintainerr` on `zimaboard-0`
and mounts at `/opt/data`. Declared capacity is descriptive rather than a quota.
The upstream entrypoint stages the UI into this writable directory; the rest of
the container filesystem is read-only. SQLite settings, rule state and stored
integration credentials reside in `maintainerr.sqlite`.

An initial PostSync backup and daily 05:56 America/Los_Angeles CronJob use
`better-sqlite3`'s online backup API, verify `PRAGMA integrity_check`, and atomically
publish a private SQLite snapshot to `maintainerr-config-backups` on QNAP NFS.
Only this application's snapshots older than 14 days are pruned. The upstream
HTTP database-download endpoint streams a changing database file, so this backup
path deliberately uses the online SQLite API instead. A QNAP backup is not by
itself an off-site copy; the separate Restic workflow owns off-site protection.
Both backup jobs join the shared exclusive-batch group and remain pinned to
`zimaboard-0` because the source config claim is local to that node. The nightly
schedule follows the Bazarr and CleanUpArr backup windows; an active exclusive
pod on the same host can delay either backup within its existing deadline.

To restore, stop the writer through reviewed GitOps, retain the damaged state,
verify the selected snapshot with `PRAGMA integrity_check`, and restore it as
`/opt/data/maintainerr.sqlite` with UID/GID 1000 and mode 0600. Do not restore stale
WAL/SHM files alongside the recovered snapshot. Resume through GitOps and verify
Do Nothing actions, disabled download-client deletion, connections and readiness.
A fresh installation can reconstruct Arr integrations but loses saved history
and requires Plex authentication again.

## Validation and delivery

The registration uses the shared app-template 4.4.0 and existing `homelab` project
because it owns a local StorageClass and PV. Registration dependencies are
platform-storage, Sonarr and Radarr. Runtime also needs healthy Traefik and
tailnet-dns applications for private authenticated access, the published Harbor
image, and the QNAP backup export.

The upstream image is `ghcr.io/maintainerr/maintainerr:3.33.0` at multiarchitecture
digest `sha256:124b53cfec9c17dae03a69243b0a2e7b6de740150112b5210b784ce8fa0a2852`,
verified against the official registry. Runtime references the published Harbor
mirror. Publish it through the protected image workflow before merging consumers.

```sh
nix develop --command node --test scripts/ci/maintainerr-bootstrap-test.mjs
nix develop --command kubectl kustomize clusters/homelab/apps/maintainerr
```

After protected delivery, verify Argo's exact revision, the Deployment,
`maintainerr-reconcile` and initial-backup hooks, `/api/health/ready`, and private
UI access. `/api/health/live` checks the process; `/api/health/ready` also checks
SQLite. Health does not establish Plex authentication or completed library setup.
Confirm both integrations exist and the backup hook logs a verified SQLite
snapshot; a successful Job with empty logs does not prove either operation ran.
The shared bootstrap uses Node's `import.meta.main` so its entrypoint also runs
through Kubernetes' projected ConfigMap symlinks. The regression test exercises
that projection layout with the repository's Node runtime.
