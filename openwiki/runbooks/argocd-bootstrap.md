---
type: runbook
title: "Argo CD Bootstrap"
description: "Argo CD bootstrap, transfer to GitOps self-management, single-apply setup, and repository-owned emergency recovery."
tags: ["runbook", "argocd", "bootstrap"]
---

# Argo CD Bootstrap

Canonical runbook: [`docs/argocd-bootstrap.md`](../../docs/argocd-bootstrap.md)

The unit at `IaC/homelab/us-west-2/bootstrap/argocd` installs Argo CD and its
CRDs, then installs the root registration Helm release from the manifests in
`clusters/homelab/argocd/self-management`. The existing Helm release state
address stays stable. Preserve
the documented single-apply path, generate the explicit stack from `IaC/`
before entering the generated unit, and keep OIDC secret material outside git.
Emergency recovery also requires validated repository-owned desired state
before mutation; live edits followed by backfilling are not supported.

See [GitOps Flow](../architecture/gitops-flow.md) and [Validation](validation.md).
