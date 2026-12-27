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
  image_update_handoff = {
    paused = true
    images = [{
      alias            = "checkpoint"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/library/busybox:1.38.0"
      source_paths     = ["clusters/homelab/apps/opengym/workload.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dockerhub/library/busybox" }
      }, {
      alias            = "api"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/duartesantos8/opengym-api:1.4.7"
      source_paths     = ["clusters/homelab/apps/opengym/workload.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-ghcr/duartesantos8/opengym-api" }
      }, {
      alias            = "web"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/duartesantos8/opengym-web:1.4.7"
      source_paths     = ["clusters/homelab/apps/opengym/workload.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-ghcr/duartesantos8/opengym-web" }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/opengym"
      kustomize      = {}
    }]
    info = [{
      name  = "url"
      value = "https://gym.stinkyboi.com"
    }]
  }
}
