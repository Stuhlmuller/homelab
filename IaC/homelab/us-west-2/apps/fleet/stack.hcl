locals {
  image  = "harbor.stinkyboi.com/proxy-dockerhub/fleetdm/fleet"
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../../shared/aws-ssm-parameters",
    "../../external-secrets/argocd",
    "../../cert-manager/argocd",
    "../../istio/argocd",
    "../../octelium-public/argocd",
    "../../platform-storage/argocd",
    "../../argocd-image-updater/argocd",
  ]
  image_update = {
    # Fleet 5 requires a successful migration on 4.95+ before the first write.
    paused = true
    images = [{
      alias            = "fleet"
      image_name       = "${local.image}:latest"
      source_paths     = ["clusters/homelab/apps/fleet/deployment.yaml"]
      use_proxy_reader = true
      kustomize        = { name = local.image }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/fleet"
      kustomize      = { namespace = "fleet" }
    }]
    syncPolicy = {
      retry = {
        backoff = {
          maxDuration = "3m"
        }
      }
    }
    info = [
      {
        name  = "url"
        value = "https://fleet.stinkyboi.com"
      },
      {
        name  = "rollout"
        value = "generated SSM secrets, External Secrets, MySQL, Redis, NFS, Istio, and public device ingress must be healthy before enrollment"
      },
      {
        name  = "storage"
        value = "https://github.com/Stuhlmuller/homelab/blob/main/openwiki/architecture/storage-and-state.md#durable-storage"
      }
    ]
  }
}
