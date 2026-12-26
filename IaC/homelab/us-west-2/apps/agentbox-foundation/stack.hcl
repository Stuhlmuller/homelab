locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults = local.shared.argocd_defaults
  spec = {
    project = "agentbox-workspaces"
    destination = {
      namespace = "agentbox-storage"
    }
    syncPolicy = {
      automated = {
        enabled  = true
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
        value = "Single runc workspace on acer with retained local storage"
      }
    ]
  }
}
