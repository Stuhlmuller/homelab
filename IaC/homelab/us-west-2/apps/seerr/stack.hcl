locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../external-secrets/argocd",
    "../../cert-manager/argocd",
    "../../platform-storage/argocd",
    "../../istio/argocd",
    "../../traefik/argocd"
  ]
  spec = {
    project = "homelab-workloads"
    destination = {
      namespace = "media"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/mirror/helm"
        chart          = "app-template"
        path           = "."
        targetRevision = "4.4.0"
        helm = {
          releaseName = "seerr"
          valueFiles  = ["$values/clusters/homelab/apps/seerr/values.yaml"]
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
        path           = "clusters/homelab/apps/seerr"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "rollout"
        value = "automated; configure indexers and app integrations after first login, then verify NFS backup coverage"
      }
    ]
  }
}
