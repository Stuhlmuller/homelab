locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../istio/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    images = [{
      alias        = "ztunnel"
      image_name   = "docker.io/istio/ztunnel:stable-semver-1.27.3-distroless"
      source_paths = ["clusters/homelab/apps/istio/ztunnel.yaml"]
      helm         = { spec = "image" }
    }]
  }
  spec = {
    destination = { namespace = "istio-system" }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-ghcr/istio/release/charts"
        chart          = "ztunnel"
        path           = "."
        targetRevision = "1.27.3"
        helm = {
          releaseName          = "ztunnel"
          skipSchemaValidation = true
          valueFiles = [
            "$values/clusters/homelab/apps/istio/values.yaml",
            "$values/clusters/homelab/apps/istio/ztunnel.yaml"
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
    ignoreDifferences = [
      {
        group     = "apps"
        kind      = "DaemonSet"
        name      = "ztunnel"
        namespace = "istio-system"
        jsonPointers = [
          "/metadata/annotations",
          "/spec/revisionHistoryLimit",
          "/spec/template/metadata/annotations",
          "/spec/template/spec/dnsPolicy",
          "/spec/template/spec/restartPolicy",
          "/spec/template/spec/schedulerName",
          "/spec/template/spec/securityContext",
          "/spec/template/spec/serviceAccount"
        ]
        jqPathExpressions = [
          ".spec.template.spec.containers[]?.env[]?.valueFrom.fieldRef.apiVersion",
          ".spec.template.spec.containers[]?.env[]?.valueFrom.resourceFieldRef.divisor",
          ".spec.template.spec.containers[]?.imagePullPolicy",
          ".spec.template.spec.containers[]?.readinessProbe.failureThreshold",
          ".spec.template.spec.containers[]?.readinessProbe.periodSeconds",
          ".spec.template.spec.containers[]?.readinessProbe.successThreshold",
          ".spec.template.spec.containers[]?.readinessProbe.timeoutSeconds",
          ".spec.template.spec.containers[]?.terminationMessagePath",
          ".spec.template.spec.containers[]?.terminationMessagePolicy",
          ".spec.template.spec.volumes[]?.configMap.defaultMode",
          ".spec.template.spec.volumes[]?.projected.defaultMode"
        ]
      }
    ]
  }
}
