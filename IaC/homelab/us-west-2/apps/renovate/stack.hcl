locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../../shared/aws-ssm-parameters", "../../external-secrets/argocd", "../../platform-storage/argocd"]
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
