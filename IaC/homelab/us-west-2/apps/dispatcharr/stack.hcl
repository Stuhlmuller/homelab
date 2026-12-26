locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../cert-manager/argocd", "../../istio/argocd", "../../platform-storage/argocd", "../../argocd-image-updater/argocd"]
  # The chart consumes postgres-statefulset.yaml as a second values file.
  # One full reference covers both the password check and the server.
  image_update = {
    paused = false
    images = [{
      alias            = "dispatcharr"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/dispatcharr/dispatcharr:latest"
      source_paths     = ["clusters/homelab/apps/dispatcharr/values.yaml"]
      force_update     = true
      use_proxy_reader = true
      helm = {
        name = "controllers.dispatcharr.defaultContainerOptions.image.repository"
        tag  = "controllers.dispatcharr.defaultContainerOptions.image.tag"
      }
      }, {
      alias        = "postgres"
      image_name   = "harbor.stinkyboi.com/mirror/dhi.io/postgres:17-debian13"
      source_paths = ["clusters/homelab/apps/dispatcharr/postgres-statefulset.yaml"]
      helm         = { spec = "postgresImage" }
    }]
  }
  spec = {
    project = "homelab-workloads"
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
          releaseName = "dispatcharr"
          valueFiles = [
            "$values/clusters/homelab/apps/dispatcharr/values.yaml",
            "$values/clusters/homelab/apps/dispatcharr/postgres-statefulset.yaml",
          ]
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
        path           = "clusters/homelab/apps/dispatcharr"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "rollout"
        value = "The application with in-pod Redis is paused for capacity. Dedicated PostgreSQL remains active. For first-run IPTV and admin setup after resumption, use https://dispatcharr.stinkyboi.com through private Traefik on Tailscale."
      }
    ]
  }
}
