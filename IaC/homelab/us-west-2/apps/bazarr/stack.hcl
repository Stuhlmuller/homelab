locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../platform-storage/argocd", "../../radarr/argocd", "../../sonarr/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    paused = false
    images = [{
      alias            = "bazarr"
      use_proxy_reader = true
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/linuxserver/bazarr:latest"
      source_paths     = ["clusters/homelab/apps/bazarr/values.yaml"]
      force_update     = true
      helm = {
        name = "controllers.bazarr.defaultContainerOptions.image.repository"
        tag  = "controllers.bazarr.defaultContainerOptions.image.tag"
      }
      }, {
      alias            = "busybox"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/library/busybox:1.38.0"
      source_paths     = ["clusters/homelab/apps/bazarr/values.yaml"]
      use_proxy_reader = true
      helm = {
        name = "controllers.bazarr.initContainers.prepare-config.image.repository"
        tag  = "controllers.bazarr.initContainers.prepare-config.image.tag"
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
          releaseName = "bazarr"
          valueFiles  = ["$values/clusters/homelab/apps/bazarr/values.yaml"]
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
        path           = "clusters/homelab/apps/bazarr"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "rollout"
        value = "automated; verify Sonarr/Radarr sync, English subtitle downloads, and retained NFS backup coverage"
      }
    ]
  }
}
