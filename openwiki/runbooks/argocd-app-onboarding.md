---
type: runbook
title: "Argo CD App Onboarding"
description: "Application registration through shared Terragrunt inputs, repository source ownership, and ordering versus runtime readiness."
tags: ["runbook", "argocd", "applications"]
sources:
  - id: openwiki-source-00d374aa17b82a33b8b28024
    resource: repo://clusters/homelab/apps/openclaw/runtime-backup.yaml
  - id: openwiki-source-b26876230e53fd853d7bcbea
    resource: repo://clusters/homelab/apps/openclaw/values.yaml
  - id: openwiki-source-0c00f6db8dd49d62511a3f75
    resource: repo://IaC/homelab/us-west-2/apps/openclaw/stack.hcl
  - id: openwiki-source-9c3fe2e8035c7eb9d09bfd26
    resource: repo://IaC/homelab/us-west-2/apps/platform-envoy-gateway/stack.hcl
generated: { by: "codex", at: "2026-12-26T17:28:59.724Z" }
verified:
  - by: openwiki/0.7.0
    at: 2026-12-26T17:28:59.724Z
---

# Argo CD App Onboarding

Canonical runbook: [`openwiki/guides/argocd-app-onboarding.md`](../guides/argocd-app-onboarding.md)

Register applications in `IaC/homelab/us-west-2/apps/<app>/terragrunt.stack.hcl` with the shared
`IaC/terragrunt-catalog/units/live/argocd-app` template. Put per-app inputs in
`IaC/homelab/us-west-2/apps/<app>/stack.hcl`, load common defaults from `IaC/stack-defaults.hcl`,
and keep runtime state under
`clusters/homelab/apps/<app>` or `clusters/homelab/platform/<service>`. Use
`main` for repository-backed sources and treat Terragrunt dependencies as
ordering only. Readiness still requires Argo CD `Synced` and `Healthy` status.
Use the [current application lookup](../guides/argocd-app-onboarding.md#inspect-an-application)
for the full dependency paths, destination, AppProject and desired sync policy,
then compare the registered Application before requesting a rollout.

Cilium enforces network policy. The former kube-router enforcer, canary and
cleanup registrations are retired.
The [Envoy controller](../../IaC/homelab/us-west-2/apps/platform-envoy-gateway/stack.hcl)
depends on Gateway API CRDs, Istio, cert-manager and Argo CD Image Updater.

The standard OpenClaw stack declares
one replica and a daily runtime backup. Its Argo CD registration enables automatic sync.
Image Updater tracks the app, proxy and init containers.

See [GitOps Flow](../architecture/gitops-flow.md), [Workload Inventory](../workloads/inventory.md), and
[New Application Pattern](../patterns/new-application.md).
