locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../cert-manager/argocd"]
  spec = {
    destination = {
      namespace = "istio-system"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-ghcr/istio/release/charts"
        chart          = "base"
        path           = "."
        targetRevision = "1.27.3"
        helm = {
          releaseName          = "istio-base"
          valueFiles           = ["$values/clusters/homelab/apps/istio/values.yaml"]
          skipSchemaValidation = true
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
        path           = "clusters/homelab/apps/istio"
        targetRevision = local.shared.target_revision
      }
    ]
    syncPolicy = {
      syncOptions = ["CreateNamespace=true", "ServerSideApply=true", "RespectIgnoreDifferences=true"]
    }
    ignoreDifferences = [
      {
        group             = "admissionregistration.k8s.io"
        kind              = "ValidatingWebhookConfiguration"
        jqPathExpressions = [".webhooks[]?.clientConfig.caBundle", ".webhooks[]?.failurePolicy"]
      },
    ]
    info = [
      {
        name  = "ingress"
        value = "openwiki/guides/networking-tailnet-ingress.md"
      }
    ]
  }
}
