locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../argocd-image-updater/argocd", "../../tailscale/argocd", "../../traefik/argocd"]
  image_update_handoff = {
    paused = true
    images = [{
      alias            = "k8s-gateway"
      image_name       = "harbor.stinkyboi.com/proxy-codeberg/k8s-gateway/k8s_gateway:1.9.0"
      source_paths     = ["clusters/homelab/platform/tailnet-dns/values.yaml"]
      use_proxy_reader = true
      helm             = { name = "image.repository", tag = "image.tag" }
    }]
  }
  spec = {
    destination = {
      namespace = "tailnet-dns"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-codeberg/k8s-gateway/charts"
        chart          = "k8s-gateway"
        path           = "."
        targetRevision = "4.0.0"
        helm = {
          releaseName = "tailnet-dns"
          valueFiles  = ["$values/clusters/homelab/platform/tailnet-dns/values.yaml"]
        }
      },
      {
        repoURL        = local.shared.repo_url
        path           = "."
        targetRevision = local.shared.target_revision
        ref            = "values"
        directory = {
          include = ".argocd-values-ref-placeholder.yaml"
        }
      },
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/platform/tailnet-dns"
        targetRevision = local.shared.target_revision
      }
    ]
  }
}
