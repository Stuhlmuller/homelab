locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../argocd-image-updater/argocd",
    "../../../shared/aws-ssm-parameters",
    "../../cert-manager/argocd",
    "../../external-secrets/argocd",
    "../../istio/argocd",
    "../../platform-envoy-gateway/argocd",
    "../../platform-storage/argocd",
    "../../tailscale/argocd",
  ]
  image_update = {
    # Resume after the off-QNAP database and attachment backup is verified.
    paused = true
    images = [{
      alias            = "dawarich"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/freikin/dawarich:stable-semver-1.26.4"
      source_paths     = ["clusters/homelab/apps/dawarich/server.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dockerhub/freikin/dawarich" }
      }, {
      alias            = "postgres"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/postgis/postgis:17-3.5"
      source_paths     = ["clusters/homelab/apps/dawarich/postgres.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dockerhub/postgis/postgis" }
      }, {
      alias            = "redis"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/library/redis:8-alpine"
      source_paths     = ["clusters/homelab/apps/dawarich/redis.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dockerhub/library/redis" }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/dawarich"
      kustomize      = {}
    }]
    info = [{
      name  = "url"
      value = "https://map.stinkyboi.com"
    }]
  }
}
