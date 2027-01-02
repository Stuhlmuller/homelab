locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../cert-manager/argocd", "../../istio/argocd", "../../platform-storage/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    images = [{
      # The migration and server share an image and require a fresh fenced checkpoint.
      paused           = true
      alias            = "affine"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/toeverything/affine:0.27.5"
      source_paths     = ["clusters/homelab/apps/affine/deployment.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-ghcr/toeverything/affine" }
      }, {
      alias            = "postgres"
      image_name       = "harbor.stinkyboi.com/proxy-dhi/pgvector:pg16-debian13"
      source_paths     = ["clusters/homelab/apps/affine/postgres.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dhi/pgvector" }
      }, {
      # A live queue transfer must precede replacement of this memory-only Pod.
      paused           = true
      alias            = "redis"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/library/redis:8.2.13-bookworm"
      source_paths     = ["clusters/homelab/apps/affine/redis.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dockerhub/library/redis" }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/affine"
      kustomize      = { namespace = "affine" }
    }]
    syncPolicy = {
      retry = {
        backoff = {
          maxDuration = "3m"
        }
      }
    }
    ignoreDifferences = [
      {
        group        = "apps"
        kind         = "StatefulSet"
        name         = "affine-postgres"
        namespace    = "affine"
        jsonPointers = ["/metadata/annotations", "/spec/volumeClaimTemplates"]
      },
      {
        group        = "apps"
        kind         = "StatefulSet"
        name         = "affine-redis"
        namespace    = "affine"
        jsonPointers = ["/metadata/annotations", "/spec/volumeClaimTemplates"]
      }
    ]
    info = [
      {
        name  = "url"
        value = "https://affine.stinkyboi.com"
      },
      {
        name  = "rollout"
        value = "automated after generated SSM secrets, External Secrets, pgvector PostgreSQL, Redis, NFS, and Istio are healthy"
      },
      {
        name  = "storage"
        value = "openwiki/guides/storage-nfs.md"
      }
    ]
  }
}
