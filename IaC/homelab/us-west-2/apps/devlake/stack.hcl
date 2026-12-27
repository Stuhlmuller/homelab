locals {
  image  = "harbor.stinkyboi.com/proxy-dockerhub/apache/devlake"
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../istio/argocd", "../../platform-storage/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    paused = false
    images = [{
      alias            = "devlake"
      image_name       = "${local.image}:latest"
      source_paths     = ["clusters/homelab/apps/devlake/deployment.yaml"]
      use_proxy_reader = true
      kustomize        = { name = local.image }
      }, {
      alias            = "python"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/library/python:bookworm"
      source_paths     = ["clusters/homelab/apps/devlake/deployment.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dockerhub/library/python" }
      }, {
      alias            = "mysql"
      image_name       = "harbor.stinkyboi.com/proxy-dhi/mysql:8.4-debian13"
      use_proxy_reader = true
      source_paths     = ["clusters/homelab/apps/devlake/deployment.yaml"]
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dhi/mysql" }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/devlake"
      kustomize      = {}
    }]
    destination = {
      namespace = "monitoring"
    }
  }
}
