locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../agentbox-foundation/argocd"]
  spec = {
    project = "agentbox-workspaces"
    destination = {
      namespace = "agentbox-storage"
    }
    sources = [
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/platform/agentbox-kata"
        targetRevision = local.shared.target_revision
      }
    ]
    syncPolicy = {
      automated = {
        enabled  = false
        prune    = false
        selfHeal = false
      }
      syncOptions = ["CreateNamespace=false", "ServerSideApply=true"]
      retry = {
        limit = 0
      }
    }
    info = [
      {
        name  = "activation"
        value = "disabled until a worker, matching Talos Kata extension, storage and network are qualified; no node is upgraded or labeled by this Application"
      }
    ]
  }
}
