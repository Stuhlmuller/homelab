locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../istio/argocd", "../../litellm/argocd", "../../platform-storage/argocd"]
  spec = {
    syncPolicy = {
      retry = {
        backoff = {
          maxDuration = "3m"
        }
      }
    }
    info = [
      {
        name  = "url"
        value = "https://nofx.stinkyboi.com"
      },
      {
        name  = "rollout"
        value = "Argo CD sync is automated. Verify generated SSM secrets, External Secrets, NFS, and Istio before accepting rollout. Check the private UI through Traefik on Tailscale."
      },
      {
        name  = "storage"
        value = "openwiki/guides/storage-nfs.md"
      }
    ]
  }
}
