locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../cert-manager/argocd", "../../istio/argocd", "../../platform-storage/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    # Sync the workload independently while keeping the recovery image pinned.
    paused = true
    images = [{
      alias        = "deluge"
      image_name   = "harbor.stinkyboi.com/mirror/linuxserver/deluge:latest"
      source_paths = ["clusters/homelab/apps/deluge/values.yaml"]
      helm = {
        name = "controllers.deluge.defaultContainerOptions.image.repository"
        tag  = "controllers.deluge.defaultContainerOptions.image.tag"
      }
    }]
  }
  spec = {
    syncPolicy = {
      automated = {
        enabled = true
      }
    }
    destination = {
      namespace = "media"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-ghcr/bjw-s-labs/helm"
        chart          = "app-template"
        path           = "."
        targetRevision = "4.4.0"
        helm = {
          releaseName = "deluge"
          valueFiles  = ["$values/clusters/homelab/apps/deluge/values.yaml"]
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
        path           = "clusters/homelab/apps/deluge"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "rollout"
        value = "one writer on deluge-config-local; image updates and archive pruning paused; verify VPN, HTTP and RPC"
      }
    ]
  }
}
