locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../istio/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    images = [{
      alias        = "istiod"
      image_name   = "harbor.stinkyboi.com/mirror/docker.io/istio/pilot:stable-semver-1.27.3-distroless"
      source_paths = ["clusters/homelab/apps/istio/istiod.yaml"]
      helm         = { spec = "pilot.image" }
    }]
  }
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
      automated   = { enabled = true, prune = false, selfHeal = true }
      syncOptions = ["CreateNamespace=false", "ServerSideApply=true", "RespectIgnoreDifferences=true"]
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
