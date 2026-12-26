locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = []
  image_update = {
    paused = false
    images = [{
      alias            = "controller"
      image_name       = "harbor.stinkyboi.com/proxy-quay/argoprojlabs/argocd-image-updater:stable-semver-v1.5.1"
      source_paths     = ["clusters/homelab/apps/argocd-image-updater/values.yaml"]
      use_proxy_reader = true
      helm = {
        name = "image.repository"
        tag  = "image.tag"
      }
      }, {
      alias            = "promotion"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/library/python:3.14.10-alpine3.23"
      source_paths     = ["clusters/homelab/apps/argocd-image-updater/values.yaml"]
      use_proxy_reader = true
      helm             = { spec = "initContainers[0].image" }
    }]
  }
  spec = {
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-ghcr/argoproj/argo-helm"
        chart          = "argocd-image-updater"
        path           = "."
        targetRevision = "1.5.4"
        helm = {
          releaseName = "argocd-image-updater"
          valueFiles  = ["$values/clusters/homelab/apps/argocd-image-updater/values.yaml"]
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
        path           = "clusters/homelab/apps/argocd-image-updater"
        targetRevision = local.shared.target_revision
      }
    ]
    destination = {
      namespace = "argocd"
    }
    syncPolicy = {
      automated = {
        allowEmpty = true
      }
    }
    info = [
      {
        name  = "purpose"
        value = "Digest updater with Argo CD write-back; workloads require explicit enrollment"
      }
    ]
  }
}
