---
type: runbook
title: "Argo CD Bootstrap"
description: "Argo CD bootstrap, transfer to GitOps self-management, single-apply setup, and repository-owned emergency recovery."
tags: ["runbook", "argocd", "bootstrap"]
---

# Argo CD Bootstrap

Canonical runbook: [`openwiki/guides/argocd-bootstrap.md`](../guides/argocd-bootstrap.md)

Generate the Terragrunt unit from `IaC/homelab/us-west-2/bootstrap`.
One apply installs Argo CD and registers its root resources through a second
Helm release. Use the canonical runbook for validation, Dex SSO, and recovery.

See [GitOps Flow](../architecture/gitops-flow.md) and [Validation](validation.md).
