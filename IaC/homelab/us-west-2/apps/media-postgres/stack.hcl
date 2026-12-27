locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../argocd-image-updater/argocd", "../../external-secrets/argocd", "../../platform-storage/argocd"]
  image_update = {
    paused = true
    images = [{
      alias            = "postgres"
      image_name       = "harbor.stinkyboi.com/proxy-dhi/postgres:18-debian13"
      source_paths     = ["clusters/homelab/apps/media-postgres/statefulset.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dhi/postgres" }
      }, {
      alias            = "backup"
      force_update     = true
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/cloudnative-pg/postgresql:18.7-standard-trixie"
      source_paths     = ["clusters/homelab/apps/media-postgres/backup-cronjob.yaml", "clusters/homelab/apps/media-postgres/restore-verification-cronjob.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-ghcr/cloudnative-pg/postgresql" }
    }]
  }
  spec = {
    syncPolicy = { automated = { enabled = false } }
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/media-postgres"
      kustomize      = {}
    }]
    destination = {
      namespace = "media"
    }
    ignoreDifferences = [
      {
        group        = "apps"
        kind         = "StatefulSet"
        name         = "media-postgres"
        namespace    = "media"
        jsonPointers = ["/metadata/annotations", "/spec/volumeClaimTemplates"]
      }
    ]
    info = [
      {
        name  = "rollout"
        value = "automated; replace the SSM password placeholder and verify PostgreSQL readiness before syncing media apps"
      },
      {
        name  = "storage"
        value = "openwiki/guides/storage-nfs.md"
      }
    ]
  }
}
