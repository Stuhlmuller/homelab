---
type: runbook
title: "image-rewrite"
description: "image-rewrite in the homelab."
tags: [homelab, operations]
---

# image-rewrite

Admission webhook that maps workload images to reviewed mirror digests.

The [deployment](../../clusters/homelab/platform/image-policy/kustomization.yaml) loads these files through the component.

Run the repository fixture from the root in the development shell.

```sh
python3 -I scripts/ci/image-rewrite-check.py
```
