locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../argocd-image-updater/argocd", "../../metrics-server/argocd"]
  image_update = {
    images = [{
      alias            = "recommender"
      image_name       = "harbor.stinkyboi.com/proxy-dhi/vpa-recommender:1-debian13"
      source_paths     = ["clusters/homelab/apps/vpa/recommender.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dhi/vpa-recommender" }
    }]
  }
  spec = {
    destination = { namespace = "kube-system" }
    sources = [
      {
        repoURL        = local.shared.repo_url
        targetRevision = local.shared.target_revision
        path           = "clusters/homelab/apps/vpa"
        kustomize      = {}
      },
      {
        repoURL        = "https://github.com/kubernetes/autoscaler.git"
        targetRevision = "de59752fd24e25cca63e8e779561b97c9240623a" # vertical-pod-autoscaler-1.8.1
        path           = "vertical-pod-autoscaler/deploy"
        directory      = { include = "vpa-v1-crd-gen.yaml" }
      }
    ]
    syncPolicy = { syncOptions = ["ServerSideApply=true"] }
  }
}
