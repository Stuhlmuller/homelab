locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../external-secrets/argocd",
    "../../cert-manager/argocd",
    "../../istio/argocd",
    "../../platform-cilium/argocd",
    "../../platform-dns/argocd",
    "../../tailnet-dns/argocd",
    "../../platform-envoy-gateway/argocd",
    "../../platform-storage/argocd",
    "../../tailscale/argocd",
    "../../prowlarr/argocd",
    "../../deluge/argocd",
  ]
  spec = {
    destination = {
      namespace = "media"
    }
  }
}
