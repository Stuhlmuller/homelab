---
type: runbook
title: "Kagent logical capture"
description: "Kagent logical capture in the homelab."
tags: [homelab, operations]
---

# Kagent logical capture

`capture.sh` is the native scheduled producer for the inactive
[Kagent backup component](../../clusters/homelab/apps/kagent/backup/kustomization.yaml).
It follows the existing media/Harbor PostgreSQL capture pattern. It makes no
application writes, uploads, restore attempts or retention deletions.

[PostgreSQL passfile rules](https://www.postgresql.org/docs/18/libpq-pgpass.html)
keep authentication out of command arguments. The existing database password
is mounted read-only. The command creates a private libpq passfile in ephemeral
memory-backed `/work`, escapes its reserved characters,
and removes it on exit. Detailed output stays in ephemeral private scratch;
Job status reports failure without publishing database diagnostics.

A complete UTC directory contains `globals.sql` without role passwords,
`kagent.dump` in custom format and `SHA256SUMS`. Archive-list and checksum checks
and filesystem sync precede publication. Failed partials and existing completed
sets are retained.
The destination must be an effective hard NFSv4.1 mount with remote locking.
No capture is an application restore test or a final stopped-writer checkpoint.

Run synthetic capture and rendered policy checks from the repository root:

```sh
nix develop --command python3 -I scripts/ci/kagent-postgres-backup-test.py
```

Tests cover failure before publication, corrupted verification, destination
collisions, retained earlier sets, private output, the existing offsite contract,
digest-bound Harbor image validation, tokenless file authentication and
scoped policy composition. They do not connect to a database, Kubernetes API,
S3 or QNAP.
See [activation and remaining gates](../guides/kagent.md#inactive-scheduled-logical-capture).

## Pull readers

The PostgreSQL writer and backup templates share the approved digest and
the `harbor-proxy-dockerhub-pull` reader. The controller, UI and agent
templates use `harbor-proxy-ghcr-pull`. Check both readers before an
authorized sync. Image migration leaves replica counts unchanged.
