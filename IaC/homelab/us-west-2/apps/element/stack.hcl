locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../argocd-image-updater/argocd",
    "../../external-secrets/argocd",
    "../../cert-manager/argocd",
    "../../platform-envoy-gateway/argocd",
    "../../platform-storage/argocd",
    "../../tailscale/argocd",
  ]
  image_update = {
    paused = false
    images = [{
      alias            = "element"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/vectorim/element-web:latest"
      source_paths     = ["clusters/homelab/apps/element/workload.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dockerhub/vectorim/element-web" }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/element"
      kustomize      = {}
    }]
    info = [{
      name  = "url"
      value = "https://element.stinkyboi.com"
    }]
  }
}
