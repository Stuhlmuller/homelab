locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../cert-manager/argocd", "../../istio/argocd", "../../deluge/argocd", "../../media-postgres/argocd", "../../prowlarr/argocd", "../../platform-storage/argocd", "../../argocd-image-updater/argocd"]
  image_update_handoff = {
    paused = true
    images = [{
      alias        = "radarr"
      image_name   = "harbor.stinkyboi.com/mirror/linuxserver/radarr:latest"
      source_paths = ["clusters/homelab/apps/radarr/values.yaml"]
      helm = {
        name = "controllers.radarr.defaultContainerOptions.image.repository"
        tag  = "controllers.radarr.defaultContainerOptions.image.tag"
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
          releaseName = "radarr"
          valueFiles  = ["$values/clusters/homelab/apps/radarr/values.yaml"]
        }
      },
      {
        repoURL        = local.shared.repo_url
        path           = "."
        targetRevision = local.shared.target_revision
        ref            = "values"
        directory = {
          include = ".argocd-values-ref-placeholder.yaml"
          jsonnet = {}
        }
      },
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/apps/radarr"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "rollout"
        value = "Argo CD Image Updater follows stable Radarr 7 releases. Verify Radarr config and media PostgreSQL recovery plus Deluge and Prowlarr health."
      }
    ]
  }
}
