locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../platform-dns/argocd"]
  image_update = {
    paused = false
    images = [{
      alias        = "operator"
      image_name   = "harbor.stinkyboi.com/mirror/dhi.io/external-secrets:2-debian13"
      source_paths = ["clusters/homelab/apps/external-secrets/values.yaml"]
      helm = {
        name = "image.repository"
        tag  = "image.tag"
      }
      }, {
      alias        = "webhook"
      image_name   = "harbor.stinkyboi.com/mirror/dhi.io/external-secrets:2-debian13"
      source_paths = ["clusters/homelab/apps/external-secrets/values.yaml"]
      helm = {
        name = "webhook.image.repository"
        tag  = "webhook.image.tag"
      }
      }, {
      alias        = "cert"
      image_name   = "harbor.stinkyboi.com/mirror/dhi.io/external-secrets:2-debian13"
      source_paths = ["clusters/homelab/apps/external-secrets/values.yaml"]
      helm = {
        name = "certController.image.repository"
        tag  = "certController.image.tag"
      }
    }]
  }
  spec = {
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-ghcr/external-secrets/charts"
        chart          = "external-secrets"
        path           = "."
        targetRevision = "2.15.0"
        helm = {
          releaseName = "external-secrets"
          valueFiles  = ["$values/clusters/homelab/apps/external-secrets/values.yaml"]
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
        path           = "clusters/homelab/apps/external-secrets"
        targetRevision = local.shared.target_revision
      }
    ]
    info = [
      {
        name  = "secrets"
        value = "openwiki/guides/secrets-aws-ssm.md"
      }
    ]
  }
}
