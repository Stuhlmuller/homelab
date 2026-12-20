locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
  image  = "harbor.stinkyboi.com/proxy-dockerhub/adguard/adguardhome"
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../external-secrets/argocd",
    "../../tailscale/argocd",
    "../../traefik/argocd",
    "../../tailnet-dns/argocd",
    "../../platform-storage/argocd",
    "../../platform-image-policy/argocd",
    "../../argocd-image-updater/argocd",
  ]
  image_update = {
    paused = false
    images = [{
      alias            = "adguard"
      image_name       = "${local.image}:latest"
      source_paths     = ["clusters/homelab/apps/adguard/deployment.yaml"]
      use_proxy_reader = true
      kustomize        = { name = local.image }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/adguard"
      kustomize      = { namespace = "automation" }
    }]
    # Hold rollout until the first stable digest passes DNS recovery checks.
    syncPolicy = { automated = { enabled = false } }
    project    = "homelab-workloads"
    destination = {
      namespace = "automation"
    }
  }
}
