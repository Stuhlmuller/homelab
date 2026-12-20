---
type: runbook
title: "OpenClaw gateway proxy"
description: "OpenClaw gateway proxy in the homelab."
tags: [homelab, operations]
---

# OpenClaw gateway proxy

Forwards TCP connections from the OpenClaw pod's port 8080 to the gateway
on loopback port 18789. The [OpenClaw manifests](../../clusters/homelab/apps/openclaw/)
mount the script in the proxy container.

Run the repository fixture from the root in the development shell.

```sh
python3 -I scripts/ci/openclaw-config-check.py
```

Update the pod checksum in the Helm values when changing the proxy.
