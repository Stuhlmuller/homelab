locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../cert-manager/argocd", "../../istio/argocd", "../../platform-storage/argocd", "../../n8n-postgres/argocd", "../../argocd-image-updater/argocd"]
  image_update_handoff = {
    paused = true
    images = [{
      alias            = "n8n"
      use_proxy_reader = true
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/n8n-io/n8n:stable"
      source_paths     = ["clusters/homelab/apps/n8n/values.yaml"]
      helm = {
        name = "controllers.n8n.containers.app.image.repository"
        tag  = "controllers.n8n.containers.app.image.tag"
      }
      }, {
      alias            = "postgres"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/library/postgres:18-alpine"
      source_paths     = ["clusters/homelab/apps/n8n/values.yaml"]
      use_proxy_reader = true
      helm = {
        name = "controllers.n8n.initContainers.wait-for-postgres.image.repository"
        tag  = "controllers.n8n.initContainers.wait-for-postgres.image.tag"
      }
    }]
  }
  spec = {
    syncPolicy = { automated = { enabled = false } }
    destination = {
      namespace = "automation"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-ghcr/bjw-s-labs/helm"
        chart          = "app-template"
        path           = "."
        targetRevision = "4.4.0"
        helm = {
          releaseName = "n8n"
          valueFiles  = ["$values/clusters/homelab/apps/n8n/values.yaml", "$values/clusters/homelab/apps/n8n/maintenance-fence.values.yaml"]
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
        path           = "clusters/homelab/apps/n8n"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "rollout"
        value = "automated; preserve the instance encryption key on the n8n PVC and verify n8n-postgres plus NFS backup coverage before relying on automation history"
      }
    ]
  }
}
