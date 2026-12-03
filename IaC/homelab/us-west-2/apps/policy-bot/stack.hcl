locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../cert-manager/argocd", "../../istio/argocd"]
  spec = {
    project = "homelab-workloads"
    destination = {
      namespace = "automation"
    }
    info = [
      {
        name  = "public-webhook"
        value = "Policy Bot UI uses private Traefik ingress and /api/github/hook uses the scoped Policy Bot callback routes"
      }
    ]
  }
}
