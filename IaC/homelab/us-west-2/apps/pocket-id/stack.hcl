locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
  image  = "harbor.stinkyboi.com/proxy-ghcr/pocket-id/pocket-id"
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../../shared/aws-ssm-parameters",
    "../../external-secrets/argocd",
    "../../cert-manager/argocd",
    "../../istio/argocd",
    "../../platform-storage/argocd",
    "../../platform-envoy-gateway/argocd",
    "../../argocd-image-updater/argocd",
  ]
  image_update = {
    paused = false
    images = [{
      alias            = "pocket-id"
      image_name       = "${local.image}:stable-semver-v3.3.0"
      source_paths     = ["clusters/homelab/apps/pocket-id/server.yaml"]
      use_proxy_reader = true
      kustomize        = { name = local.image }
      }, {
      alias            = "postgres"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/library/postgres:18.6-bookworm"
      source_paths     = ["clusters/homelab/apps/pocket-id/postgres.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dockerhub/library/postgres" }
      }, {
      alias = "backup"
      # Argo CD omits the backup image between scheduled Jobs.
      force_update     = true
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/cloudnative-pg/postgresql:18.7-standard-trixie"
      source_paths     = ["clusters/homelab/apps/pocket-id/backup.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-ghcr/cloudnative-pg/postgresql" }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/pocket-id"
      kustomize      = {}
    }]
  }
}
