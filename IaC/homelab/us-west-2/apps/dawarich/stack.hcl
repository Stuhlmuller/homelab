locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../../shared/aws-ssm-parameters",
    "../../cert-manager/argocd",
    "../../external-secrets/argocd",
    "../../istio/argocd",
    "../../platform-envoy-gateway/argocd",
    "../../platform-storage/argocd",
    "../../tailscale/argocd",
  ]
  spec = {
    info = [{
      name  = "url"
      value = "https://dawarich.stinkyboi.com"
    }]
  }
}
