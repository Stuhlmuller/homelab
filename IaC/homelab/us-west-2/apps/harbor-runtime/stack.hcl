locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../argocd-image-updater/argocd", "../../harbor/argocd"]
  image_update = {
    images = [{
      alias            = "postgres"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/library/postgres:18.6-bookworm"
      source_paths     = ["clusters/homelab/apps/harbor/runtime/postgres.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dockerhub/library/postgres" }
      }, {
      alias = "backup"
      # Argo CD omits the backup image between scheduled Jobs.
      force_update     = true
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/cloudnative-pg/postgresql:18.7-standard-trixie"
      source_paths     = ["clusters/homelab/apps/harbor/runtime/backup-cronjob.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-ghcr/cloudnative-pg/postgresql" }
      }, {
      alias      = "python"
      image_name = "harbor.stinkyboi.com/proxy-dockerhub/library/python:3.14.10-alpine3.23"
      source_paths = [
        "clusters/homelab/apps/harbor/runtime/dhi-sync-cronjob.yaml",
        "clusters/homelab/apps/harbor/runtime/registry-reconciliation-job.yaml",
        "clusters/homelab/apps/harbor/runtime/scan-backfill-cronjob.yaml",
        "clusters/homelab/apps/harbor/runtime/vulnerability-exporter.yaml"
      ]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dockerhub/library/python" }
      }, {
      alias            = "flux-mirror"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/fluxcd/flux-mirror:stable-semver-v0.17.0"
      source_paths     = ["clusters/homelab/apps/harbor/runtime/chart-mirror-cronjob.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-ghcr/fluxcd/flux-mirror" }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.repo_url
      targetRevision = local.shared.target_revision
      path           = "clusters/homelab/apps/harbor/runtime"
      kustomize      = {}
    }]
    destination = { namespace = "harbor" }
    syncPolicy = {
      automated   = { enabled = true, prune = false, selfHeal = true }
      syncOptions = ["CreateNamespace=false", "ServerSideApply=true"]
    }
  }
}
