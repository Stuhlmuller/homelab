---
type: runbook
title: "Image Automation"
description: "Renovate image updates, mandatory digest pins, and reviewed Helm, Kustomize, and Kubernetes image changes."
tags: ["runbook", "renovate", "images"]
sources:
  - id: openwiki-source-7489e4c31a2dbd7d22f84be3
    resource: repo://clusters/homelab/apps/image-updater-busybox-canary/deployment.yaml
  - id: openwiki-source-52536621afbfff1f8abeed59
    resource: repo://clusters/homelab/apps/renovate/config.js
  - id: openwiki-source-c728e68797517895d00bd9f9
    resource: repo://clusters/homelab/apps/renovate/cronjob.yaml
  - id: openwiki-source-5853974e93dfb2785dc9b96b
    resource: repo://IaC/homelab/us-west-2/apps/image-updater-busybox-canary/stack.hcl
  - id: openwiki-source-c0298bf2a9abe434d64356e2
    resource: repo://IaC/terragrunt-catalog/modules/argocd-application-kubernetes/main.tf
generated: { by: "codex", at: "2026-12-26T05:18:26.107Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T05:18:26.107Z
---

# Image Automation

Canonical runbook: [`openwiki/guides/image-automation.md`](../guides/image-automation.md)

Check Git changes separately from runtime overrides. The hourly
[Renovate job](../../clusters/homelab/apps/renovate/cronjob.yaml) uses
[full dry-run mode](../../clusters/homelab/apps/renovate/config.js).
A successful scan does not imply that a pull request was created.

[Argo CD Image Updater](../guides/argocd-image-updater.md) resolves mutable
tags for explicitly enrolled workloads and writes the digest to the Argo CD
Application. The legacy Git proposal workflow has been removed.
The retired workflow's promotion and Discord alert helpers have also been removed.

The [BusyBox canary](../guides/argocd-image-updater.md#disposable-busybox-canary)
uses a dedicated public mirror alias and two reviewed image digests. Its
separate Application starts at zero replicas with enrollment paused. Its
[staged overlay](../../clusters/homelab/apps/image-updater-busybox-canary-staged/kustomization.yaml)
renders a tokenless service account, Cilium default-deny ingress and egress
with no traffic grants, strict ambient mTLS and an empty ALLOW policy. The
kubelet pulls the canary image. Argo CD continues to reconcile the base at
zero replicas with image-updater enrollment paused.

After separate authorization, move the overlay's policy resources and
Deployment patch into the base, keep enrollment paused and verify that Argo
CD syncs the policies with zero replicas. Scale up and unpause only for the
authorized live proof after verifying the Harbor alias digest.

See [GitOps Flow](../architecture/gitops-flow.md), [Secrets And Identity](../architecture/secrets-and-identity.md),
and [Validation](validation.md).
