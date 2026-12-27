---
type: runbook
title: "Image Automation"
description: "Image Automation for the homelab."
tags: [homelab, guides]
---

# Image Automation

Compatibility and stateful migration decisions happen during normal pull-request
review.

## Workload images

Apply these defaults when adding or changing any Kubernetes workload image.

1. Use the matching [Harbor proxy project](../operations/harbor-oci.md) for
   upstream images and the approved Harbor publication repository for images
   built in this repo. Pin the bootstrap image by digest and keep its release
   tag where the renderer supports it. Reference the project-scoped pull
   Secret in the workload namespace for private pulls.
2. Render the Helm chart or Kustomize overlay and account for all image
   references, including init containers, sidecars, hooks, backup and restore
   jobs, and CronJobs. Use one override for containers that share a release
   and must advance together.
3. In the same PR, declare `inputs.image_update` in the app's Terragrunt stack
   for each eligible image. Use an exact Helm or Kustomize target, list its
   source paths, and use the scoped updater reader for private Harbor
   projects. Track a supported stable publisher channel, or use the
   [stable release selector](argocd-image-updater.md#stable-releases-without-a-publisher-channel)
   for versioned releases. The existing promotion window and
   recovery checks govern adoption.
4. Assign one update owner per image. For bootstrap images, pinned migrations,
   and images without a supported update path, record the reason for the pin,
   who updates it, and the replacement or review procedure. Use a paused
   registration when a supported channel is waiting for an existing rollout
   or recovery prerequisite.
5. Check the rendered image references and Terragrunt plan before merge.
   After apply, check the
   [updater reconciliation](argocd-image-updater.md#diagnose-an-empty-tag-list)
   and the running containers' Harbor image IDs. Check job templates for idle
   jobs. After a promotion, compare the resolved override to the running
   digest.

See the [ebook application registrations](argocd-image-updater.md#ebook-application-updates)
for a Kustomize example covering app, helper and backup containers.

## Renovate

The in-cluster runner is declared at
[Renovate runbook](renovate.md)
and registered through Terragrunt. It discovers Stuhlmuller-owned repositories
hourly and retains Renovate's replaceable package cache on a protected claim.
The [hourly UTC CronJob](../../clusters/homelab/apps/renovate/cronjob.yaml) is now
unsuspended in [full dry-run mode](../../clusters/homelab/apps/renovate/config.js).
The existing GitHub Actions runner remains the only writer until dry-run parity,
complete legacy workflow deletion, drainage of its unfinished runs, and guarded
retirement of its repository Actions private key are verified.
