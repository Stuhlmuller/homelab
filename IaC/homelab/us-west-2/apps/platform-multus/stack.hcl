locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = []
  image_update = {
    images = [{
      alias        = "multus"
      image_name   = "ghcr.io/k8snetworkplumbingwg/multus-cni:stable-semver-v4.3.0-thick"
      source_paths = ["clusters/homelab/platform/multus/multus.yaml"]
      kustomize    = { name = "ghcr.io/k8snetworkplumbingwg/multus-cni" }
      }, {
      alias            = "plugins"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/rancher/hardened-cni-plugins:v1.10.0-build20261217"
      source_paths     = ["clusters/homelab/platform/multus/lan-dhcp.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dockerhub/rancher/hardened-cni-plugins" }
    }]
  }
  spec = {
    destination = {
      namespace = "kube-system"
    }
    sources = [
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/platform/multus"
        kustomize      = {}
        targetRevision = local.shared.target_revision
      }
    ]
    syncPolicy = {
      syncOptions = ["ServerSideApply=true"]
    }
    info = [
      {
        name  = "platform"
        value = "Talos-compatible thick Multus delegates the primary network to Flannel and supports optional secondary attachments"
      }
    ]
  }
}
