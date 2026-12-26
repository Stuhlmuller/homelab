locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../platform-dns/argocd"]
  spec = {
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-ghcr/external-secrets/charts"
        chart          = "external-secrets"
        path           = "."
        targetRevision = "2.15.0"
        helm = {
          releaseName = "external-secrets"
          valueFiles  = ["$values/clusters/homelab/apps/external-secrets/values.yaml"]
        }
      },
      {
        repoURL        = local.shared.repo_url
        path           = "."
        targetRevision = local.shared.target_revision
        ref            = "values"
        directory = {
          include = ".argocd-values-ref-placeholder.yaml"
        }
      },
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/apps/external-secrets"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "secrets"
        value = "openwiki/guides/secrets-aws-ssm.md"
      }
    ]
  }
}
