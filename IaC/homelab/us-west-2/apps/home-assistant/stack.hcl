locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../external-secrets/argocd",
    "../../istio/argocd",
    "../../traefik/argocd",
    "../../tailnet-dns/argocd",
    "../../argocd-image-updater/argocd",
  ]
  image_update = {
    paused = false
    images = [{
      alias            = "home-assistant"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/home-assistant/home-assistant:stable"
      source_paths     = ["clusters/homelab/apps/home-assistant/values.yaml"]
      use_proxy_reader = true
      helm = {
        name = "controllers.home-assistant.defaultContainerOptions.image.repository"
        tag  = "controllers.home-assistant.defaultContainerOptions.image.tag"
      }
    }]
  }
  spec = {
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-ghcr/bjw-s-labs/helm"
        chart          = "app-template"
        path           = "."
        targetRevision = "4.4.0"
        helm = {
          releaseName = "home-assistant"
          valueFiles  = ["$values/clusters/homelab/apps/home-assistant/values.yaml"]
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
        path           = "clusters/homelab/apps/home-assistant"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [{
      name  = "rollout"
      value = "ClusterIP with authenticated Kubernetes port-forward; retained local SQLite"
    }]
  }
}
