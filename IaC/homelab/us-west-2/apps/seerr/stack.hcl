locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../platform-storage/argocd", "../../external-secrets/argocd", "../../harbor/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    paused = false
    images = [{
      alias            = "seerr"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/seerr/seerr:preview-new-oidc"
      source_paths     = ["clusters/homelab/apps/seerr/values.yaml"]
      use_proxy_reader = true
      helm = {
        name = "controllers.seerr.containers.app.image.repository"
        tag  = "controllers.seerr.containers.app.image.tag"
      }
      }, {
      alias            = "busybox"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/library/busybox:1.38.0"
      source_paths     = ["clusters/homelab/apps/seerr/values.yaml"]
      use_proxy_reader = true
      helm = {
        name = "controllers.seerr.initContainers.prepare-config.image.repository"
        tag  = "controllers.seerr.initContainers.prepare-config.image.tag"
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
          releaseName = "seerr"
          valueFiles  = ["$values/clusters/homelab/apps/seerr/values.yaml"]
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
        path           = "clusters/homelab/apps/seerr"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "rollout"
        value = "private Traefik access; complete media-server setup in Seerr"
      }
    ]
  }
}
