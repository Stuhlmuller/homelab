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
    paused = true
    images = [{
      alias      = "postgres"
      image_name = "harbor.stinkyboi.com/proxy-dockerhub/library/postgres:14.25-bookworm"
      source_paths = [
        "clusters/homelab/apps/litellm/database/kustomization.yaml",
        "clusters/homelab/apps/litellm/database/postgres-statefulset.yaml"
      ]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dockerhub/library/postgres" }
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
      automated   = { enabled = false, prune = false, selfHeal = true }
      syncOptions = ["CreateNamespace=false", "ServerSideApply=true"]
    }
  }
}
