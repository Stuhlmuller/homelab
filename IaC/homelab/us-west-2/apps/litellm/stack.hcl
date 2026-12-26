locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../cert-manager/argocd", "../../istio/argocd", "../../platform-storage/argocd", "../../langfuse/argocd", "../../argocd-image-updater/argocd"]
  metadata = {
    annotations = {
      "argocd.argoproj.io/compare-options" = "ServerSideDiff=true"
    }
  }
  image_update_handoff = {
    paused = true
    images = [{
      alias            = "litellm"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/berriai/litellm-database:main-stable"
      source_paths     = ["clusters/homelab/apps/litellm/values.yaml"]
      use_proxy_reader = true
      helm             = { name = "image.repository", tag = "image.tag" }
    }]
  }
  spec = {
    syncPolicy = { automated = { enabled = false } }
    destination = {
      namespace = "ai"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-ghcr/berriai"
        chart          = "litellm-helm"
        path           = "."
        targetRevision = "1.110.4"
        helm = {
          releaseName = "litellm"
          valueFiles  = ["$values/clusters/homelab/apps/litellm/values.yaml"]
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
        path           = "clusters/homelab/apps/litellm"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "rollout"
        value = "automated; verify provider secrets and NFS backup coverage before exposing the gateway"
      }
    ]
  }
}
