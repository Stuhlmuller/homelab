locals {
  image  = "harbor.stinkyboi.com/proxy-dockerhub/palantirtechnologies/bulldozer"
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../traefik/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    paused = false
    images = [{
      alias            = "bulldozer"
      image_name       = "${local.image}:stable-semver-1.19.3"
      source_paths     = ["clusters/homelab/apps/bulldozer/deployment.yaml"]
      use_proxy_reader = true
      force_update     = true
      kustomize        = { name = local.image }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/bulldozer"
      kustomize      = {}
    }]
    project = "homelab-workloads"
    destination = {
      namespace = "automation"
    }
  }
}
