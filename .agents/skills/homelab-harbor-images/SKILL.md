---
name: homelab-harbor-images
description: Publish or verify homelab Harbor images and prepare image/chart updates that require mirrored digests. Use for image inventory, publication failures, or Talos mirror rollout; ordinary manifest edits do not require a registry migration.
---

# Homelab Harbor Images

The protected publisher and GitHub protections own publication conditions.
Run the authorized workflow and fix failed checks. Runbook wording does not
add signing, installation, or dispatch approvals to the user's existing scope.

Read [image delivery and coverage](../../../openwiki/guides/harbor-image-mirroring.md).
For private custom builds, also read the workload's image runbook, such as
[NOFX private images](../../../openwiki/guides/nofx-private-images.md).

## New image or chart version

1. Inventory declared, rendered and dynamically created images, including init
   containers and hooks. Use [the inventory helper](../../../scripts/harbor-image-inventory.py)
   and [coverage check](../../../scripts/ci/harbor-images-check.py); inspect their
   supported arguments before running. Resolve immutable manifest digests,
   retaining all required architectures.
2. Use the configured Harbor proxy project for Docker Hub, GHCR, and Quay
   images. Keep upstream provenance and digest pins in workload manifests.
   Custom images use their existing protected build and publication workflows.
3. Before merging the consumer, verify complete authenticated pulls by digest
   from the configured Harbor project for every required architecture. Use
   the approved import path for sources that still require the normal mirror
   project.
   Verify deployed digests and the original app action afterward.

For publication failures, preserve fail-closed missing-content detection in
[the publisher](../../../scripts/ci/harbor-publish.sh). Generic 404, auth,
transport, and hash mismatch errors do not mean an artifact is safely absent.
Reinspect the actual run before retrying; do not restart solely because a poll
timed out.

## Talos mirror changes only

Use [the repository operator helper](../../../scripts/talos-harbor-mirrors.py)
and the runbook's validated worker-first, control-plane-last sequence when the
user authorized node configuration rollout. Preserve the direct-upstream
bootstrap/rollback path. Verify registry configuration, node readiness and a
previously uncached pull with correlated Harbor requests. Cached success and
unchanged Pod image strings cannot prove live transport. Do not delete caches
or mutate Pods to manufacture that evidence.
