locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../platform-dns/argocd"]
  spec = {
    destination = {
      namespace = "kube-system"
    }
    sources = [
      {
        repoURL        = "https://helm.cilium.io"
        chart          = "cilium"
        targetRevision = "1.20.5"
        helm = {
          releaseName = "cilium"
          valueFiles = [
            "$values/clusters/homelab/platform/cilium/values-migration.yaml",
            "$values/clusters/homelab/platform/cilium/values-homelab.yaml",
            "$values/clusters/homelab/platform/cilium/values-coexistence.yaml",
          ]
        }
      },
      {
        repoURL        = local.shared.repo_url
        targetRevision = local.shared.target_revision
        ref            = "values"
      }
    ]
    syncPolicy = {
      automated = {
        enabled  = false
        prune    = false
        selfHeal = false
      }
      retry       = { limit = 0 }
      syncOptions = ["CreateNamespace=false", "ServerSideApply=true"]
    }
    info = [
      {
        name  = "activation"
        value = "manual four-node coexistence only after AgentBox hold, restore, route and capacity acceptance; no primary CNI cutover"
      }
    ]
  }
}
