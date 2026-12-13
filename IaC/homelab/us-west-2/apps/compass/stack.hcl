locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../istio/argocd"]
  spec = {
    destination = {
      namespace = "monitoring"
    }
    sources = [
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/apps/homepage"
        targetRevision = local.shared.target_revision
      }
    ]
    syncPolicy = {
      syncOptions = ["CreateNamespace=true", "ServerSideApply=true", "PruneLast=true"]
    }
    info = [
      {
        name  = "ingress"
        value = "Compass is available at https://compass.stinkyboi.com through private Traefik on Tailscale"
      },
      {
        name  = "state"
        value = "Homepage stateless dashboard with Kubernetes Ingress discovery"
      }
    ]
  }
}
