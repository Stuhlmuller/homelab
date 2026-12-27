locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../cert-manager/argocd", "../../istio/argocd", "../../deluge/argocd", "../../media-postgres/argocd", "../../prowlarr/argocd", "../../platform-storage/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    paused = true
    images = [{
      alias            = "sonarr"
      use_proxy_reader = true
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/linuxserver/sonarr:latest"
      source_paths     = ["clusters/homelab/apps/sonarr/values.yaml"]
      helm = {
        name = "controllers.sonarr.defaultContainerOptions.image.repository"
        tag  = "controllers.sonarr.defaultContainerOptions.image.tag"
      }
      }, {
      alias            = "busybox"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/library/busybox:1.38.0"
      source_paths     = ["clusters/homelab/apps/sonarr/values.yaml"]
      use_proxy_reader = true
      helm = {
        name = "controllers.sonarr.initContainers.prepare-config.image.repository"
        tag  = "controllers.sonarr.initContainers.prepare-config.image.tag"
      }
    }]
  }
  spec = {
    syncPolicy = { automated = { enabled = false } }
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
          releaseName = "sonarr"
          valueFiles  = ["$values/clusters/homelab/apps/sonarr/values.yaml"]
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
        path           = "clusters/homelab/apps/sonarr"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "rollout"
        value = "automated; verify Deluge, Prowlarr, and NFS backup coverage before relying on media automation"
      }
    ]
  }
}
