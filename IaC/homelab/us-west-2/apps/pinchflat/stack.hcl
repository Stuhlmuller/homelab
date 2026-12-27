locals {
  app    = "harbor.stinkyboi.com/proxy-ghcr/kieraneglin/pinchflat"
  python = "harbor.stinkyboi.com/proxy-dockerhub/library/python"
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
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
    "../../platform-storage/argocd",
    "../../tailscale/argocd",
  ]
  image_update = {
    paused = false
    images = [{
      alias            = "pinchflat"
      image_name       = "${local.app}:latest"
      source_paths     = ["clusters/homelab/apps/pinchflat/deployment.yaml"]
      use_proxy_reader = true
      kustomize        = { name = local.app }
      }, {
      alias      = "python"
      image_name = "${local.python}:3.14.10-alpine3.23"
      source_paths = [
        "clusters/homelab/apps/pinchflat/backup.yaml",
        "clusters/homelab/apps/pinchflat/deployment.yaml",
      ]
      use_proxy_reader = true
      kustomize        = { name = local.python }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/pinchflat"
      kustomize      = {}
    }]
    destination = {
      namespace = "media"
    }
  }
}
