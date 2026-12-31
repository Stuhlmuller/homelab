---
type: runbook
title: "Homelab Bazel remote cache"
description: "Homelab Bazel remote cache for the homelab."
tags: [homelab, guides]
verified:
  - by: openwiki/0.7.0
    at: 2026-12-31T04:36:47.635Z
sources:
  - id: openwiki-source-f6c097fc7c1bcd916f1799e6
    resource: repo://clusters/homelab/apps/public-tunnel/configmap.yaml
generated: { by: "codex", at: "2026-12-31T04:36:47.635Z" }
---

# Homelab Bazel remote cache

The shared Bazel cache is retired. The [connector](../../clusters/homelab/apps/public-tunnel/configmap.yaml)
serves federation and webhook traffic only. Do not configure builds to use
the former hostname. Keep retained storage separate from workload removal.
