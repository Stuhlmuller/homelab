locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../argocd-image-updater/argocd", "../../istio/argocd", "../../platform-gateway-api-crds/argocd"]
  image_update = {
    images = [
      {
        alias        = "waypoint"
        image_name   = "harbor.stinkyboi.com/mirror/docker.io/istio/proxyv2:stable-semver-1.27.3-distroless"
        source_paths = ["clusters/homelab/platform/istio-egress/waypoint.yaml"]
        kustomize    = { name = "harbor.stinkyboi.com/mirror/docker.io/istio/proxyv2" }
      }
    ]
  }
  spec = {
    destination = {
      namespace = "istio-egress"
    }
    sources = [
      {
        repoURL        = local.shared.repo_url
        kustomize      = {}
        path           = "clusters/homelab/platform/istio-egress"
        targetRevision = local.shared.target_revision
      }
    ]
    syncPolicy = {
      automated = {
        enabled = true
        prune   = false
      }
      syncOptions = ["CreateNamespace=false", "ServerSideApply=true"]
    }
    info = [
      {
        name  = "activation"
        value = "LiteLLM uses DNS capture and the OpenRouter waypoint. Verify inference and upstream connections after changes."
      }
    ]
  }
}
