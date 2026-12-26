locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../argocd-image-updater/argocd", "../../external-secrets/argocd", "../../cert-manager/argocd", "../../istio/argocd", "../../litellm/argocd", "../../platform-storage/argocd"]
  image_update = {
    images = [{
      alias            = "runtime-app"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/openclaw/openclaw:2026.11.4"
      source_paths     = ["clusters/homelab/apps/openclaw/values.yaml"]
      use_proxy_reader = true
      helm             = { name = "controllers.openclaw.containers.app.image.repository", tag = "controllers.openclaw.containers.app.image.tag" }
      }, {
      alias            = "runtime-proxy"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/openclaw/openclaw:2026.11.4"
      source_paths     = ["clusters/homelab/apps/openclaw/values.yaml"]
      use_proxy_reader = true
      helm             = { name = "controllers.openclaw.containers.proxy.image.repository", tag = "controllers.openclaw.containers.proxy.image.tag" }
      }, {
      # Keep 2.35.2 as the Nix floor. Promotion waits seven days after observing a new stable digest.
      alias            = "runtime-00-operator-toolbox"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/nixos/nix:stable-semver-2.35.2"
      source_paths     = ["clusters/homelab/apps/openclaw/values.yaml"]
      use_proxy_reader = true
      helm             = { name = "controllers.openclaw.initContainers.00-operator-toolbox.image.repository", tag = "controllers.openclaw.initContainers.00-operator-toolbox.image.tag" }
      }, {
      alias            = "runtime-01-runtime-storage"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/library/python:3.14.10-alpine3.23"
      source_paths     = ["clusters/homelab/apps/openclaw/values.yaml"]
      use_proxy_reader = true
      helm             = { name = "controllers.openclaw.initContainers.01-runtime-storage.image.repository", tag = "controllers.openclaw.initContainers.01-runtime-storage.image.tag" }
      }, {
      alias            = "runtime-bootstrap-config"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/openclaw/openclaw:2026.11.4"
      source_paths     = ["clusters/homelab/apps/openclaw/values.yaml"]
      use_proxy_reader = true
      helm             = { name = "controllers.openclaw.initContainers.bootstrap-config.image.repository", tag = "controllers.openclaw.initContainers.bootstrap-config.image.tag" }
    }]
  }
  spec = {
    syncPolicy = {
      automated = {
        enabled = true
      }
    }
    project = "homelab-workloads"
    destination = {
      namespace = "ai"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-ghcr/bjw-s-labs/helm"
        chart          = "app-template"
        path           = "."
        targetRevision = "4.4.0"
        helm = {
          releaseName = "openclaw"
          valueFiles  = ["$values/clusters/homelab/apps/openclaw/values.yaml"]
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
        path           = "clusters/homelab/apps/openclaw"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "rollout"
        value = "automated; verify LiteLLM and NFS backup coverage before relying on runtime state"
      }
    ]
  }
}
