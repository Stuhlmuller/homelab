---
type: runbook
title: "Media backup storage and workload identity"
description: "Media backup storage and workload identity in the homelab."
tags: [homelab, operations]
---

# Media backup storage and workload identity

The [media backup retirement](../guides/media-cloud-backup.md) covers the
former Restic repository and dedicated workload identity. The QNAP library
claims remain in use. Other backup credentials have independent owners.

## Image pulls during recovery

Media jobs use the same pinned digests as their workloads. Check that
`harbor-proxy-dockerhub-pull` and `harbor-proxy-ghcr-pull` are synced in
`media` before recovery. Seerr keeps its own GHCR reader. LinuxServer
images from `lscr.io` still require the dedicated mirror.
