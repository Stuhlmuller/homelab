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
        targetRevision = "f16d0c32389ea2a45d60d58a55f513f2d2b94915" # vertical-pod-autoscaler-1.7.3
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
