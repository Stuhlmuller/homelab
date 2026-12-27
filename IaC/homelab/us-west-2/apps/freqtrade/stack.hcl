locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
  image  = "harbor.stinkyboi.com/proxy-dockerhub/freqtradeorg/freqtrade"
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../argocd-image-updater/argocd",
    "../../external-secrets/argocd",
    "../../cert-manager/argocd",
    "../../istio/argocd",
    "../../platform-dns/argocd",
    "../../platform-envoy-gateway/argocd",
    "../../tailscale/argocd",
  ]
  image_update = {
    paused = false
    images = [{
      alias      = "freqtrade"
      image_name = "${local.image}:stable"
      source_paths = [
        "clusters/homelab/apps/freqtrade/backup.yaml",
        "clusters/homelab/apps/freqtrade/deployment.yaml",
      ]
      use_proxy_reader = true
      kustomize        = { name = local.image }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/freqtrade"
      kustomize      = {}
    }]
    destination = {
      namespace = "automation"
    }
  }
}
