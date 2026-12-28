locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../argocd-image-updater/argocd", "../../tailscale/argocd"]
  image_update = {
    images = [{
      alias            = "api-proxy"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/tailscale/k8s-proxy:v1.106.6"
      source_paths     = ["clusters/homelab/apps/tailscale/ci-api-proxy/values.yaml"]
      use_proxy_reader = true
      helm             = { spec = "image.digest" }
    }]
  }
  spec = {
    project = "homelab"
    destination = {
      namespace = "tailscale"
    }
    source = {
      repoURL        = local.shared.repo_url
      path           = "clusters/homelab/apps/tailscale/ci-api-proxy"
      targetRevision = local.shared.target_revision
      helm = {
        releaseName = "homelab-ci-api-proxy"
        valueFiles  = ["values.yaml"]
      }
    }
    syncPolicy = {
      automated = {
        enabled  = false
        prune    = false
        selfHeal = false
      }
      syncOptions = ["ServerSideApply=true"]
      retry = {
        limit = 0
      }
    }
  }
}
