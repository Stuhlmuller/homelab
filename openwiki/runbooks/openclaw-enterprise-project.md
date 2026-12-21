---
type: runbook
title: "OpenClaw Enterprise reconciler"
description: "OpenClaw Enterprise reconciler in the homelab."
tags: [homelab, operations]
---

# OpenClaw Enterprise reconciler

## Registry readers

The foundation creates `harbor-proxy-dockerhub-pull` in `openclaw-system`
with the namespace. Confirm it is Ready before activating PostgreSQL,
the restore drill or the quiesce hook. Keep the shared Envoy images
replicated for the independent gateway controller.
