locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../platform-storage/argocd", "../../radarr/argocd", "../../sonarr/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    paused = false
    images = [{
      alias            = "maintainerr"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/maintainerr/maintainerr:latest"
      source_paths     = ["clusters/homelab/apps/maintainerr/values.yaml"]
      use_proxy_reader = true
      helm = {
        name = "controllers.maintainerr.containers.app.image.repository"
        tag  = "controllers.maintainerr.containers.app.image.tag"
      }
      }, {
      alias            = "busybox"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/library/busybox:1.38.0"
      source_paths     = ["clusters/homelab/apps/maintainerr/values.yaml"]
      use_proxy_reader = true
      helm = {
        name = "controllers.maintainerr.initContainers.prepare-config.image.repository"
        tag  = "controllers.maintainerr.initContainers.prepare-config.image.tag"
      }
    }]
  }
  spec = {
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
          releaseName = "maintainerr"
          valueFiles  = ["$values/clusters/homelab/apps/maintainerr/values.yaml"]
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
        path           = "clusters/homelab/apps/maintainerr"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "rollout"
        value = "preserve all media; Do Nothing collections only; Plex authentication required before library rule setup"
      }
    ]
  }
}
