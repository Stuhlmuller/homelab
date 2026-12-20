---
type: runbook
title: "openwiki-viewer"
description: "openwiki-viewer in the homelab."
tags: [homelab, operations]
---

# openwiki-viewer

Static OpenWiki graph viewer and its repository navigation patch. The viewer
shows all pages in the index and graph. The patch removes inactive filter
callbacks from the upstream visualizer to keep node painting lightweight.

The [deployment](../../clusters/homelab/apps/openwiki/kustomization.yaml) loads these files through the component.

Run the repository fixture from the root in the development shell.

```sh
node --test projects/openwiki-viewer/openwiki-viewer-navigation-test.mjs
```

Refresh the tracked site with `python3 -I scripts/export-openwiki-site.py`.

Argo CD applies the generated site ConfigMap server-side to avoid the
256 KiB limit on client-side apply annotations. Keep the Deployment image
pinned to a Harbor digest to satisfy the live admission policy.
