---
type: runbook
title: "kagent-alert-adapter"
description: "kagent-alert-adapter in the homelab."
tags: [homelab, operations]
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T06:36:40.477Z
sources:
  - id: openwiki-source-41738fe6f6e5509f8b21ebde
    resource: repo://clusters/homelab/platform/storage/kagent-postgres-nfs41/kustomization.yaml
generated: { by: "codex", at: "2026-12-26T06:36:40.477Z" }
---

# kagent-alert-adapter
> **Retired.** Preserve the two offline QNAP claims and existing backups. The procedures below describe the former deployment and require the archived revision. Do not resume writers.


HTTP adapter that delivers Alertmanager alerts to Kagent.

The [deployment](https://github.com/Stuhlmuller/homelab/blob/c72c83fcbd0dc7661fcc54a45ba5343f1abd1aa5/clusters/homelab/apps/kagent/kustomization.yaml) loads these files through the component.

Run the repository fixture from the root in the development shell.
