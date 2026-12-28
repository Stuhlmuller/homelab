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
    ignoreDifferences = [{
      group     = "argoproj.io"
      kind      = "Application"
      name      = "agentbox-local-path-provisioner"
      namespace = "argocd"
      jqPathExpressions = [
        ".spec.source.helm.parameters[]? | select(.name == \"image.repository\" or .name == \"image.tag\")",
        ".spec.source.helm.parameters[]? | select(.name == \"helperImage.repository\" or .name == \"helperImage.tag\")"
      ]
    }]
    syncPolicy = {
      automated = {
        enabled  = true
        prune    = false
        selfHeal = false
      }
      syncOptions = ["CreateNamespace=false", "ServerSideApply=true", "RespectIgnoreDifferences=true"]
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
