---
type: runbook
title: "kagent-alert-adapter"
description: "kagent-alert-adapter in the homelab."
tags: [homelab, operations]
---

# kagent-alert-adapter

HTTP adapter that delivers Alertmanager alerts to Kagent.

The [deployment](../../clusters/homelab/apps/kagent/kustomization.yaml) loads these files through the component.

Run the repository fixture from the root in the development shell.

```sh
python3 -I projects/kagent-alert-adapter/kagent-alert-adapter-test.py
```
