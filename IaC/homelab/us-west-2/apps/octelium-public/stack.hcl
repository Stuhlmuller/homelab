locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  metadata = {
    finalizers = ["resources-finalizer.argocd.argoproj.io"]
  }
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../istio/argocd", "../../octelium-cluster/argocd"]
}
