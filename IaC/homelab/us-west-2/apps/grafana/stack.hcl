locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  metadata = {
    annotations = {
      "argocd.argoproj.io/refresh" = "hard"
    }
  }
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../argocd-image-updater/argocd", "../../external-secrets/argocd", "../../cert-manager/argocd", "../../istio/argocd", "../../prometheus/argocd", "../../platform-storage/argocd"]
  image_update = {
    images = [{
      alias            = "grafana"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/grafana/grafana:stable-semver-13.4.1"
      source_paths     = ["clusters/homelab/apps/grafana/values.yaml"]
      use_proxy_reader = true
      helm             = { tag = "image.tag" }
      }, {
      alias            = "dashboards"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/curlimages/curl:stable-semver-8.21.0"
      source_paths     = ["clusters/homelab/apps/grafana/values.yaml"]
      use_proxy_reader = true
      helm             = { tag = "downloadDashboardsImage.tag" }
    }]
  }
  spec = {
    destination = {
      namespace = "monitoring"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-ghcr/grafana-community/helm-charts"
        chart          = "grafana"
        path           = "."
        targetRevision = "12.11.2"
        helm = {
          releaseName = "grafana"
          valueFiles  = ["$values/clusters/homelab/apps/grafana/values.yaml"]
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
        path           = "clusters/homelab/apps/grafana"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "alerting-reconcile"
        value = "2026-05-30: tracking main again and bumped the pod annotation to reload alerting provisioning"
      },
      {
        name  = "rollout"
        value = "automated; verify Prometheus and NFS backup coverage before relying on dashboards"
      },
      {
        name  = "ingress"
        value = "Grafana is available at https://grafana.stinkyboi.com through private Traefik on Tailscale"
      }
    ]
  }
}
