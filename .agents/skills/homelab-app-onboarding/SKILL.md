---
name: homelab-app-onboarding
description: Add a homelab workload or platform Application through the shared generated Terragrunt stack and existing Helm/Kustomize layout. Use for new app deployments or registration changes, not ordinary app source-code development.
---

# Homelab App Onboarding

Start with the relevant [inventory entry](../../../openwiki/workloads/inventory.md)
and [onboarding contract](../../../docs/argocd-app-onboarding.md). Read the nearest
workload runbook and only the storage, secret or ingress runbooks the app needs.
For a custom app, put new application source and tests under
[`projects/<project-name>/`](../../../projects/README.md).

## Minimal registration

Add runtime desired state under `clusters/homelab/apps/<app>` or the appropriate
platform directory. Register it in `IaC/homelab/us-west-2/apps/<app>/terragrunt.stack.hcl`
through the shared Application template:

```hcl
unit "argocd_apps_example" {
  source                  = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/units/live/argocd-app"
  path                    = "argocd"
  no_dot_terragrunt_stack = true

  values = read_terragrunt_config("${get_terragrunt_dir()}/stack.hcl").inputs
}
```

Create `IaC/homelab/us-west-2/apps/example/stack.hcl`; do not copy a generated live unit or a
full CRD:

```hcl
locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["external-secrets"]
  spec = {
    project = "homelab-workloads"
  }
}
```

`example` and its dependency are teaching placeholders; choose only the actual
dependencies and project permissions needed by the app. Common source, revision,
destination and sync behavior come from `IaC/stack-defaults.hcl`. Set `spec.destination`
only for differing destination fields and `spec.sources` for Helm or a platform
path. Source lists replace defaults in full; chart versions and all sources
must remain explicit. See [Terragrunt merge semantics](../terragrunt-workflows/SKILL.md).

## Complete the app boundary

- Select chart ownership from [chart organization](../../../openwiki/patterns/helm-chart-organization.md).
  Prefer upstream charts plus local values and existing shared chart patterns;
  do not vendor generated manifests or duplicate templates to add one workload.
- Define resource requests, probes, image digest pins, service and namespace
  ownership. Render before choosing `homelab-workloads`; apps requiring cluster
  resources need the reviewed broader AppProject permissions. Check the exact
  [workload AppProject](../../../clusters/homelab/argocd/self-management/workloads-appproject.yaml)
  namespace/source allowlists; add required permissions through reviewed code
  before registration, rather than assuming a new namespace is already allowed.
- Add only the required [secret contract](../homelab-secret-contracts/SKILL.md),
  storage/backup/restore and access rules. Default new user-facing apps to
  private HTTPS over Tailscale using the [shared Traefik and split DNS
  pattern](../../../openwiki/patterns/new-application.md#ingress-rule).
- Inventory and [publish required images](../homelab-harbor-images/SKILL.md)
  before a consuming reference reaches `main`.
- Keep Terragrunt registration dependencies separate from the app's runtime
  Synced/Healthy prerequisites, and document both in its runbook.

Generate the stack and inspect the resulting Application. OpenTofu initialization
creates ignored local `.terraform.lock.hcl` files; do not copy or commit them.
Exact provider versions live in module/template HCL; CI regenerates locks and
checksums during init. Run the affected gates from
[Terragrunt workflows](../terragrunt-workflows/SKILL.md). Update the workload
inventory and affected architecture notes in the same change. For authorized
delivery, finish [release verification](../homelab-release-verification/SKILL.md),
including the original user action after rollout.
