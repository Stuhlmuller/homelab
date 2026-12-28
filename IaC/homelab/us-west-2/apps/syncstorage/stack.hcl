locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../argocd-image-updater/argocd",
    "../../external-secrets/argocd",
    "../../cert-manager/argocd",
    "../../istio/argocd",
    "../../platform-dns/argocd",
    "../../platform-envoy-gateway/argocd",
    "../../platform-storage/argocd",
    "../../tailscale/argocd",
  ]
  image_update = {
    paused = false
    images = [{
      alias            = "postgres"
      image_name       = "harbor.stinkyboi.com/proxy-dhi/postgres:18-debian13"
      source_paths     = ["clusters/homelab/apps/syncstorage/statefulset.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dhi/postgres" }
      }, {
      alias = "backup"
      # Argo CD omits the backup image between scheduled Jobs.
      force_update     = true
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/cloudnative-pg/postgresql:18.7-standard-trixie"
      source_paths     = ["clusters/homelab/apps/syncstorage/backup.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-ghcr/cloudnative-pg/postgresql" }
      }, {
      alias            = "syncstorage"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/mozilla-services/syncstorage-rs/syncserver-postgres:stable-semver-0.26.0"
      source_paths     = ["clusters/homelab/apps/syncstorage/deployment.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-ghcr/mozilla-services/syncstorage-rs/syncserver-postgres" }
      }, {
      alias            = "restic"
      force_update     = true
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/restic/restic:stable-semver-0.20.0"
      source_paths     = ["clusters/homelab/apps/syncstorage/backup.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dockerhub/restic/restic" }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/syncstorage"
      kustomize      = {}
    }]
    destination = {
      namespace = "automation"
    }
  }
}
