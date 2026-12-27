locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../cert-manager/argocd", "../../istio/argocd", "../../media-postgres/argocd", "../../platform-storage/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    paused = true
    images = [{
      alias            = "prowlarr"
      use_proxy_reader = true
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/linuxserver/prowlarr:latest"
      source_paths     = ["clusters/homelab/apps/prowlarr/values.yaml"]
      helm = {
        name = "controllers.prowlarr.defaultContainerOptions.image.repository"
        tag  = "controllers.prowlarr.defaultContainerOptions.image.tag"
      }
    }]
  }
  spec = {
    syncPolicy = { automated = { enabled = false } }
    project    = "homelab-workloads"
    destination = {
      namespace = "media"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-ghcr/bjw-s-labs/helm"
        chart          = "app-template"
        path           = "."
        targetRevision = "4.4.0"
        helm = {
          releaseName = "prowlarr"
          valueFiles  = ["$values/clusters/homelab/apps/prowlarr/values.yaml"]
        }
      },
      {
        repoURL        = local.shared.repo_url
        path           = "."
        targetRevision = local.shared.target_revision
        ref            = "values"
        directory = {
          include = ".argocd-values-ref-placeholder.yaml"
        }
      },
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/apps/prowlarr"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "rollout"
        value = "automated; configure indexers and app integrations after first login, then verify NFS backup coverage"
      }
    ]
  }
}
