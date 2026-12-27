locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../argocd-image-updater/argocd", "../../external-secrets/argocd", "../../platform-storage/argocd"]
  image_update = {
    paused = true
    images = [{
      alias            = "postgres"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/library/postgres:18.6-bookworm"
      source_paths     = ["clusters/homelab/apps/n8n-postgres/statefulset.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dockerhub/library/postgres" }
      }, {
      alias = "backup"
      # Argo CD omits the backup image between scheduled Jobs.
      force_update     = true
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/cloudnative-pg/postgresql:18.7-standard-trixie"
      source_paths     = ["clusters/homelab/apps/n8n-postgres/backup.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-ghcr/cloudnative-pg/postgresql" }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/n8n-postgres"
      kustomize      = {}
    }]
    destination = {
      namespace = "automation"
    }
    syncPolicy = {
      automated = { enabled = false }
      managedNamespaceMetadata = {
        labels = {
          "app.kubernetes.io/name"                     = "automation"
          "app.kubernetes.io/part-of"                  = "homelab"
          "istio.io/dataplane-mode"                    = "ambient"
          "pod-security.kubernetes.io/audit"           = "restricted"
          "pod-security.kubernetes.io/audit-version"   = "latest"
          "pod-security.kubernetes.io/enforce"         = "baseline"
          "pod-security.kubernetes.io/enforce-version" = "latest"
          "pod-security.kubernetes.io/warn"            = "restricted"
          "pod-security.kubernetes.io/warn-version"    = "latest"
        }
        annotations = {}
      }
    }
    ignoreDifferences = [
      {
        group        = "apps"
        kind         = "StatefulSet"
        name         = "n8n-postgres"
        namespace    = "automation"
        jsonPointers = ["/metadata/annotations", "/spec/volumeClaimTemplates"]
      }
    ]
    info = [
      {
        name  = "rollout"
        value = "automated; verify PostgreSQL readiness before starting n8n"
      },
      {
        name  = "storage"
        value = "openwiki/guides/storage-nfs.md"
      }
    ]
  }
}
