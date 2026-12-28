locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../argocd-image-updater/argocd",
    "../../../shared/aws-ssm-parameters",
    "../../cert-manager/argocd",
    "../../external-secrets/argocd",
    "../../istio/argocd",
    "../../platform-envoy-gateway/argocd",
    "../../platform-storage/argocd",
    "../../tailscale/argocd",
  ]
  image_update = {
    # Resume after the off-QNAP backup and restore have been verified.
    paused = true
    images = [{
      alias            = "adventurelog"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/seanmorley15/adventurelog:stable-semver-v0.14.0"
      source_paths     = ["clusters/homelab/apps/adventurelog/countries.yaml", "clusters/homelab/apps/adventurelog/server.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-ghcr/seanmorley15/adventurelog" }
      }, {
      alias            = "postgres"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/postgis/postgis:17-3.5"
      source_paths     = ["clusters/homelab/apps/adventurelog/postgres.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dockerhub/postgis/postgis" }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/adventurelog"
      kustomize      = {}
    }]
    # A completed import has an immutable pod template. New Jobs use the current pin.
    syncPolicy = {
      syncOptions = concat(local.shared.argocd_defaults.manifest.spec.syncPolicy.syncOptions, ["RespectIgnoreDifferences=true"])
    }
    ignoreDifferences = [{
      group        = "batch"
      kind         = "Job"
      namespace    = "adventurelog"
      name         = "adventurelog-countries-v1"
      jsonPointers = ["/spec/template/spec/containers/0/image"]
    }]
    info = [{
      name  = "url"
      value = "https://adventurelog.stinkyboi.com"
    }]
  }
}
