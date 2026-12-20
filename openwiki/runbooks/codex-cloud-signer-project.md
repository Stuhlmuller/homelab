---
type: runbook
title: "codex-cloud-signer"
description: "codex-cloud-signer in the homelab."
tags: [homelab, operations]
---

# codex-cloud-signer

Tailnet Lock signing webhook and its container startup code.

The [deployment](../../clusters/homelab/apps/codex-cloud-signer/kustomization.yaml) loads these files through the component.

Run the repository fixture from the root in the development shell.

```sh
python3 -I projects/codex-cloud-signer/codex-cloud-signer-test.py
```
