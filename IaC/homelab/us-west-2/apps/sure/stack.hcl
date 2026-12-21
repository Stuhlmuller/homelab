locals {
  image  = "harbor.stinkyboi.com/proxy-ghcr/we-promise/sure"
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../../shared/aws-ssm-parameters",
    "../../external-secrets/argocd",
    "../../istio/argocd",
    "../../platform-storage/argocd",
    "../../traefik/argocd",
    "../../tailnet-dns/argocd",
    "../../argocd-image-updater/argocd",
  ]
  image_update = {
    paused = false
    images = [{
      alias            = "sure"
      image_name       = "${local.image}:stable"
      source_paths     = ["clusters/homelab/apps/sure/server.yaml"]
      force_update     = true
      use_proxy_reader = true
      kustomize        = { name = local.image }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/sure"
      kustomize      = {}
    }]
    info = [{
      name  = "url"
      value = "https://sure.stinkyboi.com"
    }]
  }
}
