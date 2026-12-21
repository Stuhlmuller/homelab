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

## Image rollout

The gateway uses the GHCR pull reader and PostgreSQL uses the Docker Hub
reader in `ai`. Registry changes retain the reviewed digest and must pass
the two-Pod capacity gate. If the gate fails, retain the deployed image
until the capacity check succeeds.

The native [Image Updater](../guides/argocd-image-updater.md) follows
`berriai/litellm-database:main-stable` through the GHCR proxy, including
major releases. Only the gateway Helm image moves. Keep the bootstrap digest
until the first override. Check database recovery, migration completion,
readiness and an authenticated inference request. For rollback, pause the
registration and hold sync before restoring the previous digest and any
required pre-migration database snapshot.
