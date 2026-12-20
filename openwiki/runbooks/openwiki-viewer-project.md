---
type: runbook
title: "openwiki-viewer"
description: "openwiki-viewer in the homelab."
tags: [homelab, operations]
---

# openwiki-viewer

Static OpenWiki graph viewer and its repository navigation patch.

The [deployment](../../clusters/homelab/apps/openwiki/kustomization.yaml) loads these files through the component.

Run the repository fixture from the root in the development shell.

```sh
node --test projects/openwiki-viewer/openwiki-viewer-navigation-test.mjs
```

Refresh the tracked site with `python3 -I scripts/export-openwiki-site.py`.
