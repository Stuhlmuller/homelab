---
type: runbook
title: "Image Automation"
description: "Renovate image updates, mandatory digest pins, and reviewed Helm, Kustomize, and Kubernetes image changes."
tags: ["runbook", "renovate", "images"]
verified:
  - by: openwiki/0.7.0
    at: 2026-10-19T22:53:09.781Z
sources:
  - id: openwiki-source-c728e68797517895d00bd9f9
    resource: repo://clusters/homelab/apps/renovate/cronjob.yaml
  - id: openwiki-source-37ab85ec674316a7b7b7cf23
    resource: repo://openwiki/guides/image-automation.md
generated: { by: "codex", at: "2026-10-19T22:53:09.781Z" }
---

# Image Automation

Canonical runbook: [`openwiki/guides/image-automation.md`](../guides/image-automation.md)

Renovate is the only active repository image updater. Helm values, Kustomize,
and raw Kubernetes image references remain reviewed pull requests and every
committed image must include a digest.

The hourly in-cluster runner is unsuspended in full dry-run mode. The legacy
GitHub Action remains the only PR writer until the reviewed cutover.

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
