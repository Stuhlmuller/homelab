locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../cert-manager/argocd", "../../istio/argocd", "../../platform-storage/argocd", "../../prometheus/argocd", "../../argocd-image-updater/argocd"]
  spec = {
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/mirror/helm"
        chart          = "harbor"
        path           = "."
        targetRevision = "1.20.0"
        helm = {
          releaseName = "harbor"
          valueFiles  = ["$values/clusters/homelab/apps/harbor/values.yaml"]
        }
      },
      {
        repoURL        = local.shared.repo_url
        targetRevision = local.shared.target_revision
        ref            = "values"
      },
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/apps/harbor"
        targetRevision = local.shared.target_revision
      }
    ]
    syncPolicy = {
      retry = {
        limit = 5
        backoff = {
          factor      = 2
          maxDuration = "3m"
        }
      }
    }
    info = [
      {
        name  = "url"
        value = "https://harbor.stinkyboi.com"
      },
      {
        name  = "runbook"
        value = "https://github.com/Stuhlmuller/homelab/blob/main/openwiki/operations/harbor-oci.md#ownership-and-access"
      },
      {
        name  = "chart handoff"
        value = "https://github.com/Stuhlmuller/homelab/blob/main/openwiki/guides/argocd-image-updater.md#change-selectors-pause-and-edit-sources"
      }
    ]
  }
  # Before changing the chart, reconcile the pause in both saved and live state.
  # The Core digest lives in the Application source list owned by Image Updater.
  image_update = {
    paused = false
    images = [{
      alias        = "core"
      image_name   = "harbor.stinkyboi.com/homelab/homelab-harbor-core:stable"
      source_paths = ["clusters/homelab/apps/harbor/values.yaml"]
      helm         = { name = "core.image.repository", tag = "core.image.tag" }
      }, {
      alias            = "nginx"
      use_proxy_reader = true
      image_name       = "harbor.stinkyboi.com/proxy-dhi/nginx:1-debian13"
      source_paths     = ["clusters/homelab/apps/harbor/values.yaml"]
      helm             = { name = "nginx.image.repository", tag = "nginx.image.tag" }
      }, {
      alias            = "harbor-portal"
      use_proxy_reader = true
      image_name       = "harbor.stinkyboi.com/proxy-dhi/harbor-portal:2-debian13"
      source_paths     = ["clusters/homelab/apps/harbor/values.yaml"]
      helm             = { name = "portal.image.repository", tag = "portal.image.tag" }
      }, {
      alias            = "harbor-jobservice"
      use_proxy_reader = true
      image_name       = "harbor.stinkyboi.com/proxy-dhi/harbor-jobservice:2-debian13"
      source_paths     = ["clusters/homelab/apps/harbor/values.yaml"]
      helm             = { name = "jobservice.image.repository", tag = "jobservice.image.tag" }
      }, {
      alias            = "harbor-registry"
      use_proxy_reader = true
      image_name       = "harbor.stinkyboi.com/proxy-dhi/harbor-registry:2-debian13"
      source_paths     = ["clusters/homelab/apps/harbor/values.yaml"]
      helm             = { name = "registry.registry.image.repository", tag = "registry.registry.image.tag" }
      }, {
      alias            = "harbor-registryctl"
      use_proxy_reader = true
      image_name       = "harbor.stinkyboi.com/proxy-dhi/harbor-registryctl:2-debian13"
      source_paths     = ["clusters/homelab/apps/harbor/values.yaml"]
      helm             = { name = "registry.controller.image.repository", tag = "registry.controller.image.tag" }
      }, {
      alias            = "harbor-redis"
      use_proxy_reader = true
      image_name       = "harbor.stinkyboi.com/proxy-dhi/harbor-redis:2-debian13"
      source_paths     = ["clusters/homelab/apps/harbor/values.yaml"]
      helm             = { name = "redis.internal.image.repository", tag = "redis.internal.image.tag" }
      }, {
      alias            = "harbor-trivy-adapter"
      use_proxy_reader = true
      image_name       = "harbor.stinkyboi.com/proxy-dhi/harbor-trivy-adapter:2-debian13"
      source_paths     = ["clusters/homelab/apps/harbor/values.yaml"]
      helm             = { name = "trivy.image.repository", tag = "trivy.image.tag" }
      }, {
      alias            = "harbor-exporter"
      use_proxy_reader = true
      image_name       = "harbor.stinkyboi.com/proxy-dhi/harbor-exporter:2-debian13"
      source_paths     = ["clusters/homelab/apps/harbor/values.yaml"]
      helm             = { name = "exporter.image.repository", tag = "exporter.image.tag" }
    }]
  }
}
