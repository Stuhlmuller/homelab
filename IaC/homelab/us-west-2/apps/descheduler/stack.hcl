locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../prometheus/argocd"]
  spec = {
    destination = {
      namespace = "kube-system"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/mirror/helm"
        chart          = "descheduler"
        path           = "."
        targetRevision = "0.33.0"
        helm = {
          releaseName = "descheduler"
          valueFiles  = ["$values/clusters/homelab/apps/descheduler/values.yaml"]
          parameters = [
            {
              name  = "kind"
              value = "CronJob"
            },
            {
              name  = "suspend"
              value = "false"
            }
          ]
        }
      },
      {
        repoURL = local.shared.repo_url
        path    = "."
        # The protected Application apply owns activation. The values file defaults to suspended.
        targetRevision = "main"
        ref            = "values"
        directory = {
          include = ".argocd-values-ref-placeholder.yaml"
        }
      },
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/apps/descheduler"
        targetRevision = local.shared.target_revision
      }
    ]
    syncPolicy = {
      syncOptions = ["ServerSideApply=true"]
    }
  }
}
