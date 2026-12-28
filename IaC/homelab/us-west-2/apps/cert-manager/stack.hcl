locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../argocd-image-updater/argocd", "../../external-secrets/argocd"]
  # The chart is v1.20.3, but all three runtime pins match v1.20.5.
  image_update = {
    images = [{
      alias            = "controller"
      image_name       = "harbor.stinkyboi.com/proxy-quay/jetstack/cert-manager-controller:v1.20.5"
      use_proxy_reader = true
      source_paths     = ["clusters/homelab/apps/cert-manager/values-v1.20.3.yaml"]
      helm             = { name = "image.repository", tag = "image.tag" }
      }, {
      alias            = "webhook"
      image_name       = "harbor.stinkyboi.com/proxy-quay/jetstack/cert-manager-webhook:v1.20.5"
      use_proxy_reader = true
      source_paths     = ["clusters/homelab/apps/cert-manager/values-v1.20.3.yaml"]
      helm             = { name = "webhook.image.repository", tag = "webhook.image.tag" }
      }, {
      alias            = "cainjector"
      image_name       = "harbor.stinkyboi.com/proxy-quay/jetstack/cert-manager-cainjector:v1.20.5"
      use_proxy_reader = true
      source_paths     = ["clusters/homelab/apps/cert-manager/values-v1.20.3.yaml"]
      helm             = { name = "cainjector.image.repository", tag = "cainjector.image.tag" }
      }, {
      alias            = "startupapicheck"
      image_name       = "harbor.stinkyboi.com/proxy-quay/jetstack/cert-manager-startupapicheck:v1.20.5"
      source_paths     = ["clusters/homelab/apps/cert-manager/values-v1.20.3.yaml"]
      use_proxy_reader = true
      force_update     = true
      helm             = { name = "startupapicheck.image.repository", tag = "startupapicheck.image.tag" }
    }]
  }
  spec = {
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-quay/jetstack/charts"
        chart          = "cert-manager"
        path           = "."
        targetRevision = "v1.20.3"
        helm = {
          releaseName = "cert-manager"
          valueFiles  = ["$values/clusters/homelab/apps/cert-manager/values-v1.20.3.yaml"]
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
        path           = "clusters/homelab/apps/cert-manager"
        targetRevision = local.shared.target_revision
      }
    ]
  }
}
