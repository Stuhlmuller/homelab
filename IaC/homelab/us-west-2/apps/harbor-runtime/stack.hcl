locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../argocd-image-updater/argocd", "../../harbor/argocd"]
  spec = {
    sources = [{
      repoURL        = local.shared.repo_url
      targetRevision = local.shared.target_revision
      path           = "clusters/homelab/apps/harbor/runtime"
      kustomize      = {}
    }]
    destination = { namespace = "harbor" }
    syncPolicy = {
      automated   = { enabled = false, prune = false, selfHeal = false }
      syncOptions = ["CreateNamespace=false", "ServerSideApply=true"]
    }
  }
}
