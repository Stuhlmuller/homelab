locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../argocd-image-updater/argocd"]
  image_update = {
    images = [{
      alias            = "crossplane"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/crossplane/crossplane:v2.5.0"
      source_paths     = ["clusters/homelab/platform/crossplane/values.yaml"]
      use_proxy_reader = true
      force_update     = true
      helm             = { name = "image.repository", tag = "image.tag" }
    }]
  }
  spec = {
    destination = {
      namespace = "crossplane-system"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/mirror/helm"
        chart          = "crossplane"
        path           = "."
        targetRevision = "2.5.0"
        helm = {
          releaseName = "crossplane"
          # No packages or compositions installed; retain CRDs/RBAC in standby.
          valuesObject = {
            replicas         = 0
            rbacManager      = { replicas = 0 }
            imagePullSecrets = ["harbor-proxy-ghcr-pull"]
          }
          valueFiles = ["$values/clusters/homelab/platform/crossplane/values.yaml"]
        }
      },
      {
        repoURL        = local.shared.repo_url
        targetRevision = local.shared.target_revision
        ref            = "values"
      }
    ]
    syncPolicy = {
      syncOptions = ["CreateNamespace=true", "ServerSideApply=true", "SkipDryRunOnMissingResource=true"]
    }
    info = [
      {
        name  = "rollout"
        value = "core standby; restore replicas before adding providers or compositions"
      },
      {
        name  = "docs"
        value = "https://github.com/Stuhlmuller/homelab/blob/main/openwiki/workloads/inventory.md#crossplane-standby"
      }
    ]
  }
}
