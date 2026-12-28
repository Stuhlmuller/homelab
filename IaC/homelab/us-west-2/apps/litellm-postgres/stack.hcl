locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../argocd-image-updater/argocd", "../../litellm/argocd"]
  metadata = {
    annotations = {
      "argocd.argoproj.io/compare-options" = "ServerSideDiff=true"
    }
  }
  image_update = {
    images = [{
      alias      = "postgres"
      image_name = "harbor.stinkyboi.com/proxy-dhi/postgres:18-debian13"
      source_paths = [
        "clusters/homelab/apps/litellm/database/kustomization.yaml",
        "clusters/homelab/apps/litellm/database/postgres-statefulset.yaml"
      ]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dhi/postgres" }
      }, {
      alias = "backup"
      # Keep discovery active when the CronJob has no running Pod.
      force_update     = true
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/cloudnative-pg/postgresql:18.7-standard-trixie"
      source_paths     = ["clusters/homelab/apps/litellm/database/backup/backup.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-ghcr/cloudnative-pg/postgresql" }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.repo_url
      targetRevision = local.shared.target_revision
      path           = "clusters/homelab/apps/litellm/database"
      kustomize      = {}
    }]
    destination = { namespace = "ai" }
    syncPolicy = {
      automated   = { enabled = true, prune = false, selfHeal = true }
      syncOptions = ["CreateNamespace=false", "ServerSideApply=true"]
    }
  }
}
