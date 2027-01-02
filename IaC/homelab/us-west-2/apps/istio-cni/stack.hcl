locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../istio/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    images = [{
      alias        = "cni"
      image_name   = "docker.io/istio/install-cni:stable-semver-1.27.3-distroless"
      source_paths = ["clusters/homelab/apps/istio/cni.yaml"]
      helm         = { spec = "image" }
    }]
  }
  spec = {
    destination = { namespace = "istio-system" }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-ghcr/istio/release/charts"
        chart          = "cni"
        path           = "."
        targetRevision = "1.27.3"
        helm = {
          releaseName          = "istio-cni"
          skipSchemaValidation = true
          valueFiles = [
            "$values/clusters/homelab/apps/istio/values.yaml",
            "$values/clusters/homelab/apps/istio/cni.yaml"
          ]
        }
      },
      {
        repoURL        = local.shared.repo_url
        targetRevision = local.shared.target_revision
        ref            = "values"
      }
    ]
    syncPolicy = {
      automated   = { enabled = true, prune = false, selfHeal = true }
      syncOptions = ["CreateNamespace=false", "ServerSideApply=true"]
    }
  }
}
