locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
  image  = "harbor.stinkyboi.com/proxy-ghcr/calibrain/shelfmark-lite"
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
    "../../prowlarr/argocd",
    "../../deluge/argocd",
  ]
  image_update = {
    paused = false
    images = [{
      alias      = "shelfmark"
      image_name = "${local.image}:stable-semver-v1.9.1"
      source_paths = [
        "clusters/homelab/apps/shelfmark/backup.yaml",
        "clusters/homelab/apps/shelfmark/deployment.yaml",
      ]
      use_proxy_reader = true
      kustomize        = { name = local.image }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/shelfmark"
      kustomize      = {}
    }]
    destination = {
      namespace = "media"
    }
  }
}
