locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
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
    paused = true
    images = [{
      alias        = "postgres"
      image_name   = "harbor.stinkyboi.com/mirror/dhi.io/postgres:18-debian13"
      source_paths = ["clusters/homelab/apps/mastodon/postgres.yaml"]
      kustomize    = { name = "harbor.stinkyboi.com/mirror/dhi.io/postgres" }
      }, {
      alias        = "pgtools"
      image_name   = "harbor.stinkyboi.com/mirror/docker.io/library/postgres:18-bookworm"
      source_paths = ["clusters/homelab/apps/mastodon/backup-cronjob.yaml", "clusters/homelab/apps/mastodon/database-role-job.yaml", "clusters/homelab/apps/mastodon/restore-verification-cronjob.yaml"]
      kustomize    = { name = "harbor.stinkyboi.com/mirror/docker.io/library/postgres" }
      }, {
      alias        = "redis"
      image_name   = "harbor.stinkyboi.com/mirror/docker.io/library/redis:7.4.11-alpine"
      source_paths = ["clusters/homelab/apps/mastodon/redis.yaml"]
      kustomize    = { name = "harbor.stinkyboi.com/mirror/docker.io/library/redis" }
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
      retry = { limit = 0 }
    }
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
