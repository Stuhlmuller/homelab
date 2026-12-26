locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = ["../../argocd-image-updater/argocd",
    "../../../shared/aws-ssm-parameters",
    "../../external-secrets/argocd",
    "../../cert-manager/argocd",
    "../../istio/argocd",
    "../../platform-storage/argocd",
    "../blob-storage"
  ]
  # Only the first Helm source receives parameters. Keep the datastore
  # Deployments in the wrapper, including the ClickHouse quarantine init.
  image_update_handoff = {
    # Keep the current release during the PostgreSQL logical migration.
    paused = true
    images = [{
      alias            = "langfuse"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/langfuse/langfuse:4.105.0"
      source_paths     = ["clusters/homelab/apps/langfuse/values.yaml"]
      use_proxy_reader = true
      helm             = { name = "langfuse.langfuse.web.image.repository", tag = "langfuse.langfuse.web.image.tag" }
      }, {
      alias            = "langfuse-worker"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/langfuse/langfuse-worker:4.105.0"
      source_paths     = ["clusters/homelab/apps/langfuse/values.yaml"]
      use_proxy_reader = true
      helm             = { name = "langfuse.langfuse.worker.image.repository", tag = "langfuse.langfuse.worker.image.tag" }
      }, {
      alias            = "postgres"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/pgvector/pgvector:0.8.7-pg17-bookworm"
      source_paths     = ["clusters/homelab/apps/langfuse/values.yaml"]
      use_proxy_reader = true
      helm             = { spec = "datastoreImages.postgres" }
      }, {
      alias            = "valkey"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/valkey/valkey:8.0"
      source_paths     = ["clusters/homelab/apps/langfuse/values.yaml"]
      use_proxy_reader = true
      helm             = { spec = "datastoreImages.valkey" }
      }, {
      alias            = "clickhouse"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/clickhouse/clickhouse-server:26.4"
      source_paths     = ["clusters/homelab/apps/langfuse/values.yaml"]
      use_proxy_reader = true
      helm             = { spec = "datastoreImages.clickhouse" }
    }]
  }
  spec = {
    # Keep writers fenced during the PostgreSQL logical restore.
    syncPolicy = merge(local.shared.argocd_defaults.manifest.spec.syncPolicy, {
      automated = merge(local.shared.argocd_defaults.manifest.spec.syncPolicy.automated, { enabled = false })
    })
    sources = [
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/apps/langfuse/identity-chart"
        targetRevision = local.shared.target_revision
        helm = {
          releaseName = "langfuse"
          valueFiles  = ["../values.yaml"]
        }
      },
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/apps/langfuse"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "retention"
        value = "single-replica pilot; raw event bodies expire from S3 after 30 days"
      }
    ]
  }
}
