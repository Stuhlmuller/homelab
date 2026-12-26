locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../argocd-image-updater/argocd", "../../external-secrets/argocd"]
  image_update = {
    images = [
      {
        alias            = "operator"
        image_name       = "harbor.stinkyboi.com/proxy-dockerhub/tailscale/k8s-operator:v1.106.6"
        source_paths     = ["clusters/homelab/apps/tailscale/values.yaml"]
        use_proxy_reader = true
        helm             = { name = "operatorConfig.image.repository", tag = "operatorConfig.image.tag" }
      },
      {
        alias            = "proxy"
        image_name       = "harbor.stinkyboi.com/proxy-dockerhub/tailscale/tailscale:v1.106.6"
        source_paths     = ["clusters/homelab/apps/tailscale/values.yaml"]
        use_proxy_reader = true
        force_update     = true
        helm             = { name = "proxyConfig.image.repository", tag = "proxyConfig.image.tag" }
      }
    ]
  }
  spec = {
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/mirror/helm"
        chart          = "tailscale-operator"
        path           = "."
        targetRevision = "1.106.6"
        helm = {
          releaseName = "tailscale-operator"
          valueFiles  = ["$values/clusters/homelab/apps/tailscale/values.yaml"]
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
        path           = "clusters/homelab/apps/tailscale"
        targetRevision = local.shared.target_revision
      },
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/apps/tailscale/proxyclasses"
        targetRevision = local.shared.target_revision
        helm = {
          releaseName = "tailscale-proxyclasses"
          valueFiles  = ["$values/clusters/homelab/apps/tailscale/values.yaml"]
        }
      }
    ]
  }
}
