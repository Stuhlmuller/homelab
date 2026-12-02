locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  metadata = {
    finalizers = ["resources-finalizer.argocd.argoproj.io"]
  }
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../external-secrets/argocd",
    "../../cert-manager/argocd",
    "../../external-secrets/argocd",
    "../../../shared/aws-ssm-parameters",
    "../../platform-storage/argocd",
    "../../radarr/argocd",
    "../../sonarr/argocd"
  ]
  spec = {
    project = "homelab-workloads"
    destination = {
      namespace = "media"
    }
    info = [
      {
        name  = "retention"
        value = "read-only media backups; no automatic repository expiration or prune"
      }
    ]
  }
}
