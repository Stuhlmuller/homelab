locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../istio/argocd", "../../argocd-image-updater/argocd"]
  spec = {
    destination = { namespace = "istio-system" }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-ghcr/istio/release/charts"
        chart          = "istiod"
        path           = "."
        targetRevision = "1.27.3"
        helm = {
          releaseName          = "istiod"
          skipSchemaValidation = true
          valueFiles = [
            "$values/clusters/homelab/apps/istio/values.yaml",
            "$values/clusters/homelab/apps/istio/istiod.yaml"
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
      automated   = { enabled = false, prune = false, selfHeal = false }
      syncOptions = ["CreateNamespace=false", "ServerSideApply=true"]
    }
    ignoreDifferences = [
      {
        group             = "admissionregistration.k8s.io"
        kind              = "ValidatingWebhookConfiguration"
        jqPathExpressions = [".webhooks[]?.clientConfig.caBundle", ".webhooks[]?.failurePolicy"]
      },
    ]
  }
}
