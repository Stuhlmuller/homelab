locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../cert-manager/argocd", "../../istio/argocd", "../../tailscale/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    paused = false
    images = [{
      alias            = "traefik"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/library/traefik:latest"
      source_paths     = ["clusters/homelab/apps/traefik/values.yaml"]
      use_proxy_reader = true
      helm = {
        name = "controllers.traefik.containers.app.image.repository"
        tag  = "controllers.traefik.containers.app.image.tag"
      }
    }]
  }
  spec = {
    destination = {
      namespace = "traefik"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-ghcr/bjw-s-labs/helm"
        chart          = "app-template"
        path           = "."
        targetRevision = "4.4.0"
        helm = {
          releaseName = "traefik"
          valueFiles  = ["$values/clusters/homelab/apps/traefik/values.yaml"]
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
        path           = "clusters/homelab/apps/traefik"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "rollout"
        value = "Private Tailscale ingress and path-limited public Funnel callbacks; verify routes before DNS cutover"
      }
    ]
  }
}
