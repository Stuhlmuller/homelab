locals {
  image  = "harbor.stinkyboi.com/mirror/renovatebot/renovate"
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../../shared/aws-ssm-parameters", "../../external-secrets/argocd", "../../platform-storage/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    paused = false
    images = [{
      alias        = "renovate"
      image_name   = "${local.image}:latest"
      source_paths = ["clusters/homelab/apps/renovate/cronjob.yaml", "clusters/homelab/apps/renovate/dhi-cronjob.yaml", "clusters/homelab/apps/renovate/acceptance-observer-cronjob.yaml", "clusters/homelab/apps/renovate/acceptance-pr-proof-cronjob.yaml"]
      kustomize    = { name = local.image }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/renovate"
      kustomize      = { namespace = "automation" }
    }]
    project = "homelab-workloads"
    destination = {
      namespace = "automation"
    }
  }
}
