locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../prometheus/argocd"]
  image_update = {
    images = [{
      alias            = "descheduler"
      image_name       = "harbor.stinkyboi.com/proxy-dhi/descheduler:0.37-debian13"
      use_proxy_reader = true
      source_paths     = ["clusters/homelab/apps/descheduler/values.yaml"]
      helm             = { name = "image.repository", tag = "image.tag" }
    }]
  }
  spec = {
    destination = {
      namespace = "kube-system"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/mirror/helm"
        chart          = "descheduler"
        path           = "."
        targetRevision = "0.37.0"
        helm = {
          releaseName = "descheduler"
          valueFiles  = ["$values/clusters/homelab/apps/descheduler/values.yaml"]
          # Keep activation under Git control and reserve parameters for image overrides.
          valuesObject = { suspend = false }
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
