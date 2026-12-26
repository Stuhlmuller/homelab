locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../metrics-server/argocd"]
  spec = {
    destination = { namespace = "kube-system" }
    sources = [
      {
        repoURL        = "https://github.com/kubernetes/autoscaler.git"
        targetRevision = "de59752fd24e25cca63e8e779561b97c9240623a" # vertical-pod-autoscaler-1.8.1
        path           = "vertical-pod-autoscaler/deploy"
        directory      = { include = "vpa-v1-crd-gen.yaml" }
      },
      {
        repoURL        = local.shared.repo_url
        targetRevision = local.shared.target_revision
        path           = "clusters/homelab/apps/vpa"
      }
    ]
    syncPolicy = { syncOptions = ["ServerSideApply=true"] }
  }
}
