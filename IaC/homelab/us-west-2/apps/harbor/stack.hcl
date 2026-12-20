locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../cert-manager/argocd", "../../istio/argocd", "../../platform-storage/argocd", "../../prometheus/argocd", "../../argocd-image-updater/argocd"]
  spec = {
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/mirror/helm"
        chart          = "harbor"
        path           = "."
        targetRevision = "1.19.2"
        helm = {
          releaseName = "harbor"
          valueFiles  = ["$values/clusters/homelab/apps/harbor/values.yaml"]
        }
      },
      {
        repoURL        = local.shared.repo_url
        targetRevision = local.shared.target_revision
        ref            = "values"
      },
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/apps/harbor"
        targetRevision = local.shared.target_revision
      }
    ]
    syncPolicy = {
      retry = {
        limit = 5
        backoff = {
          factor      = 2
          maxDuration = "3m"
        }
      }
    }
    info = [
      {
        name  = "url"
        value = "https://harbor.stinkyboi.com"
      },
      {
        name  = "runbook"
        value = "https://github.com/Stuhlmuller/homelab/blob/main/openwiki/operations/harbor-oci.md#ownership-and-access"
      }
    ]
  }
  image_update = {
    paused = false
    images = [{
      alias        = "core"
      image_name   = "harbor.stinkyboi.com/homelab/homelab-harbor-core:stable"
      source_paths = ["clusters/homelab/apps/harbor/values.yaml"]
      helm         = { name = "core.image.repository", tag = "core.image.tag" }
    }]
  }
}
