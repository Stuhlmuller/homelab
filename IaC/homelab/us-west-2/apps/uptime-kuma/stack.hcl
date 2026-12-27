locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../cert-manager/argocd", "../../istio/argocd", "../../platform-storage/argocd", "../../prometheus/argocd", "../../traefik/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    paused = false
    images = [{
      alias            = "uptime-kuma"
      image_name       = "harbor.stinkyboi.com/proxy-dhi/uptime-kuma:2-debian13"
      use_proxy_reader = true
      source_paths     = ["clusters/homelab/apps/uptime-kuma/values.yaml"]
      helm = {
        name = "controllers.uptime-kuma.defaultContainerOptions.image.repository"
        tag  = "controllers.uptime-kuma.defaultContainerOptions.image.tag"
      }
      }, {
      alias            = "busybox"
      image_name       = "harbor.stinkyboi.com/proxy-dhi/busybox:1-alpine3.24"
      use_proxy_reader = true
      source_paths     = ["clusters/homelab/apps/uptime-kuma/values.yaml"]
      helm             = { name = "controllers.uptime-kuma.initContainers.01-ownership.image.repository", tag = "controllers.uptime-kuma.initContainers.01-ownership.image.tag" }
    }]
  }
  spec = {
    destination = {
      namespace = "monitoring"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-ghcr/bjw-s-labs/helm"
        chart          = "app-template"
        path           = "."
        targetRevision = "4.4.0"
        helm = {
          releaseName = "uptime-kuma"
          valueFiles  = ["$values/clusters/homelab/apps/uptime-kuma/values.yaml"]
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
        path           = "clusters/homelab/apps/uptime-kuma"
        targetRevision = local.shared.target_revision
      }
    ]
    syncPolicy = {
      syncOptions = ["CreateNamespace=true", "ServerSideApply=true", "RespectIgnoreDifferences=true"]
    }
    # Keep completed recovery receipts when changing the image source for new Jobs.
    ignoreDifferences = [for name in ["uptime-kuma-first-backup-v1", "uptime-kuma-restore-verification-v1"] : {
      group     = "batch"
      kind      = "Job"
      namespace = "monitoring"
      name      = name
      jsonPointers = [
        "/spec/template/spec/containers/0/image",
        "/spec/template/spec/imagePullSecrets"
      ]
    }]
    info = [{
      name  = "rollout"
      value = "Private uptime monitoring uses local SQLite and NFS backups. Verify a fenced restore before changing the DHI runtime. Keep the Python backup image independently pinned."
    }]
  }
}
