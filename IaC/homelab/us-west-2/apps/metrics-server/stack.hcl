locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = []
  spec = {
    destination = {
      namespace = "kube-system"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/mirror/helm"
        chart          = "metrics-server"
        targetRevision = "3.13.1"
        helm = {
          releaseName = "metrics-server"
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
            image = {
              pullPolicy = "IfNotPresent"
              repository = "harbor.stinkyboi.com/mirror/dhi.io/metrics-server"
              tag        = "0.9.2-debian13@sha256:c6ecd1ae023ada723daceee5b53a3a2f585d61959f1b595f4e69d60505048ac3"
            }
          }
        }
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
