locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = []
  image_update = {
    images = [{
      alias            = "metrics-server"
      image_name       = "harbor.stinkyboi.com/proxy-dhi/metrics-server:0-debian13"
      use_proxy_reader = true
      source_paths     = ["clusters/homelab/apps/metrics-server/values.yaml"]
      helm             = { name = "image.repository", tag = "image.tag" }
    }]
  }
  spec = {
    destination = {
      namespace = "kube-system"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/mirror/helm"
        chart          = "metrics-server"
        path           = "."
        targetRevision = "3.14.0"
        helm = {
          releaseName = "metrics-server"
          valueFiles  = ["$values/clusters/homelab/apps/metrics-server/values.yaml"]
          valuesObject = {
            podLabels = {
              "istio.io/dataplane-mode" = "ambient"
            }
            tls = {
              type = "cert-manager"
              certManager = {
                existingIssuer = {
                  enabled = true
                  kind    = "ClusterIssuer"
                  name    = "homelab-selfsigned"
                }
              }
            }
            apiService = {
              insecureSkipTLSVerify = false
              # Wait for the serving certificate and updated Deployment.
              annotations = {
                "argocd.argoproj.io/sync-wave" = "2"
              }
            }
          }
        }
      },
      {
        repoURL        = local.shared.repo_url
        ref            = "values"
        targetRevision = local.shared.target_revision
      },
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/apps/metrics-server"
        targetRevision = local.shared.target_revision
      }
    ]
    syncPolicy = {
      syncOptions = ["CreateNamespace=false", "ServerSideApply=true"]
    }
    info = [
      {
        name  = "purpose"
        value = "provides metrics.k8s.io for HPA and kubectl top"
      }
    ]
  }
}
