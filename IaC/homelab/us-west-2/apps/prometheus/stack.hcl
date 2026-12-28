locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../istio/argocd", "../../platform-storage/argocd"]
  image_update = {
    images = [{
      # Keep the runtime version aligned with prometheusSpec.version.
      alias            = "prometheus"
      image_name       = "harbor.stinkyboi.com/proxy-dhi/prometheus:3.17.0-debian13"
      use_proxy_reader = true
      source_paths     = ["clusters/homelab/apps/prometheus/values.yaml"]
      helm             = { tag = "prometheus.prometheusSpec.image.tag" }
      }, {
      alias            = "alertmanager"
      image_name       = "harbor.stinkyboi.com/proxy-dhi/alertmanager:0-debian13"
      use_proxy_reader = true
      source_paths     = ["clusters/homelab/apps/prometheus/values.yaml"]
      helm             = { tag = "alertmanager.alertmanagerSpec.image.tag" }
      }, {
      alias            = "kube-state-metrics"
      image_name       = "harbor.stinkyboi.com/proxy-dhi/kube-state-metrics:2-debian13"
      use_proxy_reader = true
      source_paths     = ["clusters/homelab/apps/prometheus/values.yaml"]
      helm             = { tag = "kube-state-metrics.image.tag" }
      }, {
      alias            = "prometheus-operator"
      image_name       = "harbor.stinkyboi.com/proxy-quay/prometheus-operator/prometheus-operator:v0.90.1"
      source_paths     = ["clusters/homelab/apps/prometheus/values.yaml"]
      use_proxy_reader = true
      helm             = { tag = "prometheusOperator.image.tag" }
      }, {
      alias            = "prometheus-config-reloader"
      image_name       = "harbor.stinkyboi.com/proxy-quay/prometheus-operator/prometheus-config-reloader:v0.90.1"
      source_paths     = ["clusters/homelab/apps/prometheus/values.yaml"]
      use_proxy_reader = true
      helm             = { tag = "prometheusOperator.prometheusConfigReloader.image.tag" }
      }, {
      alias            = "webhook-certgen"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/jkroepke/kube-webhook-certgen:1.8.2"
      source_paths     = ["clusters/homelab/apps/prometheus/values.yaml"]
      use_proxy_reader = true
      force_update     = true
      helm             = { tag = "prometheusOperator.admissionWebhooks.patch.image.tag" }
      }, {
      alias            = "thanos"
      image_name       = "harbor.stinkyboi.com/proxy-dhi/thanos:0-debian13"
      source_paths     = ["clusters/homelab/apps/prometheus/values.yaml"]
      use_proxy_reader = true
      force_update     = true
      helm             = { tag = "prometheusOperator.thanosImage.tag" }
    }]
  }
  spec = {
    destination = {
      namespace = "monitoring"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-ghcr/prometheus-community/charts"
        chart          = "kube-prometheus-stack"
        path           = "."
        targetRevision = "85.2.0"
        helm = {
          releaseName = "prometheus"
          valueFiles  = ["$values/clusters/homelab/apps/prometheus/values.yaml"]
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
        path           = "clusters/homelab/apps/prometheus"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "rollout"
        value = "automated; verify NFS backup coverage before relying on retained metrics"
      },
      {
        name  = "storage"
        value = "openwiki/guides/storage-nfs.md"
      }
    ]
  }
}
