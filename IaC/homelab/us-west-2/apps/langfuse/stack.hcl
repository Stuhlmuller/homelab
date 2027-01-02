locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../../shared/aws-ssm-parameters",
    "../../external-secrets/argocd",
    "../../cert-manager/argocd",
    "../../istio/argocd",
    "../../platform-storage/argocd",
    "../blob-storage"
  ]
  spec = {
    sources = [
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/apps/langfuse/identity-chart"
        targetRevision = local.shared.target_revision
        helm = {
          releaseName = "langfuse"
          valueFiles  = ["../values.yaml"]
        }
      },
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/apps/langfuse"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "retention"
        value = "Retired. Retain recovery volumes and keys. Raw S3 events expire after 30 days."
      }
    ]
  }
}
