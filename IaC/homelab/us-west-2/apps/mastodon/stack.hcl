locals {
  mastodon_version = "v4.7.10"
  shared           = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../argocd-image-updater/argocd",
    "../../../shared/aws-ssm-parameters",
    "../../external-secrets/argocd",
    "../../cert-manager/argocd",
    "../../istio/argocd",
    "../../platform-storage/argocd"
  ]
  image_update = {
    paused = false
    images = [{
      alias            = "mastodon"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/mastodon/mastodon:${local.mastodon_version}"
      use_proxy_reader = true
      force_update     = true
      source_paths = [
        "clusters/homelab/apps/mastodon/workloads.yaml",
        "clusters/homelab/apps/mastodon/prepare-database-job.yaml",
        "clusters/homelab/apps/mastodon/owner-job.yaml",
      ]
      kustomize = { name = "harbor.stinkyboi.com/proxy-ghcr/mastodon/mastodon" }
      }, {
      alias            = "streaming"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/mastodon/mastodon-streaming:${local.mastodon_version}"
      use_proxy_reader = true
      force_update     = true
      source_paths     = ["clusters/homelab/apps/mastodon/workloads.yaml"]
      kustomize        = { name = "harbor.stinkyboi.com/proxy-ghcr/mastodon/mastodon-streaming" }
      }, {
      alias            = "postgres"
      image_name       = "harbor.stinkyboi.com/proxy-dhi/postgres:18-debian13"
      use_proxy_reader = true
      source_paths     = ["clusters/homelab/apps/mastodon/backup-cronjob.yaml", "clusters/homelab/apps/mastodon/database-role-job.yaml", "clusters/homelab/apps/mastodon/postgres.yaml", "clusters/homelab/apps/mastodon/restore-verification-cronjob.yaml"]
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dhi/postgres" }
      }, {
      alias            = "redis"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/library/redis:7.4.11-alpine"
      use_proxy_reader = true
      source_paths     = ["clusters/homelab/apps/mastodon/redis.yaml"]
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dockerhub/library/redis" }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/mastodon"
      kustomize      = {}
    }]
    syncPolicy = {
      automated = {
        enabled  = false
        prune    = false
        selfHeal = false
      }
      retry       = { limit = 0 }
      syncOptions = ["CreateNamespace=true", "ServerSideApply=true", "RespectIgnoreDifferences=true"]
    }
    # Keep completed recovery receipts while new Jobs use the current scanned pin.
    ignoreDifferences = [for name in ["mastodon-initial-backup-v5", "mastodon-restore-verification-v5"] : {
      group     = "batch"
      kind      = "Job"
      namespace = "mastodon"
      name      = name
      jsonPointers = [
        "/spec/template/spec/containers/0/image",
        "/spec/template/spec/imagePullSecrets"
      ]
    }]
    info = [
      {
        name  = "url"
        value = "https://mastodon.stinkyboi.com"
      },
      {
        name  = "runbook"
        value = "https://github.com/Stuhlmuller/homelab/blob/3b2256219bcc0cb70596a94fc17e66491e284a9f/clusters/homelab/apps/mastodon/README.md"
      }
    ]
  }
}
