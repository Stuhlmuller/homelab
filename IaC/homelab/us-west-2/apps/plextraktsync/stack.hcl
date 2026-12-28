locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
  image  = "harbor.stinkyboi.com/proxy-ghcr/taxel/plextraktsync"
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../argocd-image-updater/argocd",
    "../../platform-cilium/argocd",
    "../../platform-dns/argocd",
    "../../platform-storage/argocd",
  ]
  image_update = {
    paused = false
    images = [{
      alias = "plextraktsync"
      # Argo CD omits this image between hourly Jobs.
      force_update = true
      image_name   = "${local.image}:stable-semver-0.36.1"
      source_paths = [
        "clusters/homelab/apps/plextraktsync/cronjob.yaml",
      ]
      use_proxy_reader = true
      kustomize        = { name = local.image }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/plextraktsync"
      kustomize      = {}
    }]
    destination = {
      namespace = "media"
    }
  }
}
