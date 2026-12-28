locals {
  image  = "harbor.stinkyboi.com/proxy-dockerhub/library/python"
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../argocd-image-updater/argocd"]
  image_update = {
    paused = false
    images = [{
      alias            = "webhook"
      image_name       = "${local.image}:alpine"
      source_paths     = ["clusters/homelab/platform/image-policy/image-rewrite.yaml"]
      use_proxy_reader = true
      kustomize        = { name = local.image }
    }]
  }
  spec = {
    destination = {
      namespace = "kube-system"
    }
    sources = [
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/platform/image-policy"
        targetRevision = local.shared.target_revision
        kustomize      = {}
      }
    ]
    syncPolicy = {
      syncOptions = ["CreateNamespace=false", "ServerSideApply=true"]
    }
  }
}
