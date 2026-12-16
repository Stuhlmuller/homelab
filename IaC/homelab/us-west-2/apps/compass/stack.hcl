locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
  image  = "harbor.stinkyboi.com/proxy-ghcr/gethomepage/homepage"
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../istio/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    paused = false
    images = [{
      alias            = "homepage"
      image_name       = "${local.image}:latest"
      source_paths     = ["clusters/homelab/apps/homepage/values.yaml"]
      use_proxy_reader = true
      force_update     = true
      helm             = { spec = "image.ref" }
    }]
  }
  spec = {
    destination = {
      namespace = "monitoring"
    }
    sources = [
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/apps/homepage"
        targetRevision = local.shared.target_revision
        helm           = { releaseName = "compass" }
      }
    ]
    syncPolicy = {
      syncOptions = ["CreateNamespace=true", "ServerSideApply=true", "PruneLast=true"]
    }
    info = [
      {
        name  = "ingress"
        value = "Compass is available at https://compass.stinkyboi.com through private Traefik on Tailscale"
      },
      {
        name  = "state"
        value = "Homepage stateless dashboard with Kubernetes Ingress discovery"
      }
    ]
  }
}
