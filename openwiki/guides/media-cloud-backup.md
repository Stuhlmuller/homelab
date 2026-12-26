---
type: runbook
title: "Media cloud backup retirement"
description: "Media cloud backup retirement for the homelab."
tags: [homelab, guides]
---

# Media cloud backup retirement

<!-- uptime-kuma-retired: media-backup -->

The former Restic repository was dedicated to copies of the QNAP movies and TV
libraries. Its AWS account was `716182248480`, its region was `us-east-1`,
and its bucket was `homelab-media-backups-716182248480-us-east-1`. Permanent
bucket deletion removes every recovery point held there.

The dedicated bucket is absent. The uploader, scheduled Jobs and operator
unit are retired. Do not use an earlier checkout to provision the old
identity or infer backup coverage from historical Job successes.
Verify the dedicated Roles Anywhere profile and trust anchor, IAM role,
three SSM parameters and runtime ConfigMap are absent before closing retirement.
Keep shared state history under its existing retention policy.

## Media and other backups

Radarr and Sonarr continue to mount the `media-movies` and `media-tv` claims.
Check both claims are Bound and sample readable files through the existing
application mounts. Maintainerr has its own deployment and SQLite backup.
Check unrelated backup schedules using their last successful Job times.
The [Maintainerr runbook](maintainerr.md) documents its backup and restore process.
