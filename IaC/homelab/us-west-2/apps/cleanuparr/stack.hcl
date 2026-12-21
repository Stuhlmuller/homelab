locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../platform-storage/argocd", "../../radarr/argocd", "../../sonarr/argocd", "../../deluge/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    paused = false
    images = [{
      alias            = "cleanuparr"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/cleanuparr/cleanuparr:latest"
      source_paths     = ["clusters/homelab/apps/cleanuparr/values.yaml"]
      use_proxy_reader = true
      force_update     = true
      helm = {
        name = "controllers.cleanuparr.containers.app.image.repository"
        tag  = "controllers.cleanuparr.containers.app.image.tag"
      }
    }]
  }
  spec = {
    destination = {
      namespace = "media"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/mirror/helm"
        chart          = "app-template"
        path           = "."
        targetRevision = "4.4.0"
        helm = {
          releaseName = "cleanuparr"
          valueFiles  = ["$values/clusters/homelab/apps/cleanuparr/values.yaml"]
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
        path           = "clusters/homelab/apps/cleanuparr"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "rollout"
        value = "automated dry-run only; verify integration tests and retained configuration backups before enabling deletion"
      }
    ]
  }
}
