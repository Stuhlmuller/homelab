locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../istio/argocd", "../../platform-storage/argocd"]
  spec = {
    destination = {
      namespace = "monitoring"
    }
  }
}
