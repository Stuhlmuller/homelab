---
type: runbook
title: "litellm-gateway"
description: "litellm-gateway in the homelab."
tags: [homelab, operations]
---

# litellm-gateway

LiteLLM launcher, caller attribution, and native service-key import.

The [deployment](../../clusters/homelab/apps/litellm/kustomization.yaml) loads these files through the component.

Run the repository fixture from the root in the development shell.

```sh
python3 -I scripts/ci/litellm-attribution-check.py
```

## Image rollout

The gateway uses the GHCR pull reader and PostgreSQL uses the Docker Hub
reader in `ai`. Registry changes retain the reviewed digest and must pass
the two-Pod capacity gate. If the gate fails, retain the deployed image
until the capacity check succeeds.
