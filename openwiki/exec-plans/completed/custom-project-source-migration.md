---
type: reference
title: "Custom project source migration"
description: "[PR #2398](https://github.com/Stuhlmuller/homelab/pull/2398) moved ten first-party"
tags: ['exec-plan', 'completed']
verified:
  - by: openwiki/0.7.0
    at: "2026-12-18T00:00:00.000Z"
---


# Custom project source migration

[PR #2398](https://github.com/Stuhlmuller/homelab/pull/2398) moved ten first-party
applications and services into [projects/](../../../projects/README.md). Keeping
executable code with its tests makes ownership clear while deployment manifests
stay with their Argo CD applications and image recipes stay under builds.

Kustomize components package the moved source into ConfigMaps with the existing
resource identities. Deluge metrics and the OpenClaw proxy run scripts mounted
from ConfigMaps. Pod template checksums make script updates trigger a rollout.
CI follows the moved paths, and image builds pull the new source paths into
their build contexts.

The migration compared six Kustomize renders byte for byte and checked both
Harbor render variants. Deluge chart checks verify the rendered commands,
ConfigMap data, mounts, and pod checksums. The OpenClaw proxy check verifies the
same wiring, and the image workflows exercise the Deluge VPN and OpenClaw
Enterprise operator images on Linux.

Use the PR checks for merge evidence and the linked issue for rollout evidence.
Verify Argo CD accepts the merged revision, the Deluge exporter serves metrics,
and the OpenClaw Deployment references the matching ConfigMap and checksum. A
scaled-down OpenClaw Deployment can confirm manifest reconciliation. The staged
Deluge VPN and dormant Enterprise operator require separate activation.

Revert the migration commit to restore code, build contexts, and deployment
references together.
