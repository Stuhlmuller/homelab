---
type: runbook
title: "Kubernetes GitOps monorepo layout review"
description: "Kubernetes GitOps monorepo layout review for the homelab."
tags: [homelab, guides]
---

# Kubernetes GitOps monorepo layout review

Keep the existing single-cluster layout and Terragrunt deployment roots. The
useful change would be to classify shared controllers consistently under
`platform/`. Start with cert-manager and External Secrets because their
cluster-wide contracts are consumed by multiple workloads. Leave larger
moves, including Istio and ingress, for separate reviews of their dependencies.

## Target structure

Register a new workload under `IaC/homelab/us-west-2/apps/` and place its
runtime source under `clusters/homelab/apps/`. A shared controller can keep
the same registration convention and explicitly point to `platform/`.
The reviewed version on `main` is the deployment intent. Add another cluster
root only when there is another independently reconciled cluster. Extract
shared bases or charts when two targets actually need them.

## Paths a future move would change

| Surface | Required updates for the two proposed moves |
| --- | --- |
| Argo CD | Update both the Kustomize source path and Helm `$values` paths in the [cert-manager stack](../../IaC/homelab/us-west-2/apps/cert-manager/stack.hcl) and [External Secrets stack](../../IaC/homelab/us-west-2/apps/external-secrets/stack.hcl). Retain Application names, projects, destinations, source order and revisions. The [self-management Application](../../clusters/homelab/argocd/self-management/application.yaml) keeps its own source path. |

For a future implementation, compare generated Applications and rendered
resources before and after each move. Verify that CI renders the relocated
root and that no plan replaces a registration or changes its state key.
Switch the source paths on the same Applications so inventory ownership
stays continuous. This review proposes paths only.
