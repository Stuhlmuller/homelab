locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../cert-manager/argocd", "../../istio/argocd", "../../platform-storage/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    # Keep the serving pin until a paired database and PVC restore is verified.
    paused = true
    images = [{
      alias            = "affine"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/toeverything/affine:0.27.2"
      source_paths     = ["clusters/homelab/apps/affine/deployment.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-ghcr/toeverything/affine" }
      }, {
      alias            = "postgres"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/pgvector/pgvector:0.8.7-pg16-bookworm"
      source_paths     = ["clusters/homelab/apps/affine/postgres.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dockerhub/pgvector/pgvector" }
      }, {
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
