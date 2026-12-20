locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
  image  = "harbor.stinkyboi.com/proxy-dockerhub/library/nginx"
}

inputs = {
  defaults = local.shared.argocd_defaults
  metadata = { finalizers = ["resources-finalizer.argocd.argoproj.io"] }
  dependencies = [
    "../../octelium-public/argocd",
    "../../platform-image-policy/argocd",
    "../../argocd-image-updater/argocd",
  ]
  image_update = {
    paused = false
    images = [{
      alias            = "nginx"
      image_name       = "${local.image}:latest"
      source_paths     = ["clusters/homelab/apps/openwiki/deployment.yaml"]
      use_proxy_reader = true
      kustomize        = { name = local.image }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/openwiki"
      kustomize      = { namespace = "openwiki" }
    }]
  }
}
