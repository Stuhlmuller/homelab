locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
  image  = "harbor.stinkyboi.com/proxy-ghcr/crocodilestick/calibre-web-automated"
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../argocd-image-updater/argocd",
    "../../external-secrets/argocd",
    "../../cert-manager/argocd",
    "../../istio/argocd",
    "../../platform-cilium/argocd",
    "../../platform-dns/argocd",
    "../../tailnet-dns/argocd",
    "../../platform-envoy-gateway/argocd",
    "../../platform-storage/argocd",
    "../../tailscale/argocd",
    "../../shelfmark/argocd",
  ]
  image_update = {
    paused = false
    images = [{
      alias            = "calibre-web"
      image_name       = "${local.image}:stable-semver-v4.0.8"
      source_paths     = ["clusters/homelab/apps/calibre-web/deployment.yaml"]
      use_proxy_reader = true
      kustomize        = { name = local.image }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/calibre-web"
      kustomize      = {}
    }]
    destination = {
      namespace = "media"
    }
  }
}
