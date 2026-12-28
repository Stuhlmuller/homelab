locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../argocd-image-updater/argocd",
    "../../../shared/aws-ssm-parameters",
    "../../cert-manager/argocd",
    "../../external-secrets/argocd",
    "../../istio/argocd",
    "../../platform-envoy-gateway/argocd",
    "../../platform-storage/argocd",
    "../../tailscale/argocd",
  ]
  image_update = {
    # Resume after the off-QNAP backup and restore have been verified.
    paused = true
    images = [{
      alias            = "rackula"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/rackulalives/rackula:persist"
      source_paths     = ["clusters/homelab/apps/rackula/server.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-ghcr/rackulalives/rackula" }
      }, {
      alias            = "api"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/rackulalives/rackula-api:latest"
      source_paths     = ["clusters/homelab/apps/rackula/server.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-ghcr/rackulalives/rackula-api" }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/rackula"
      kustomize      = {}
    }]
    info = [{
      name  = "url"
      value = "https://rackula.stinkyboi.com"
    }]
  }
}
