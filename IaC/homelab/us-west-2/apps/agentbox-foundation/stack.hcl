locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults = local.shared.argocd_defaults
  spec = {
    project = "agentbox-pilot"
    destination = {
      namespace = "agentbox-storage"
    }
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
        value = "staged pilot; manual sync only after owner-reviewed Kata, capacity, network and registry qualification"
      }
    ]
  }
}
