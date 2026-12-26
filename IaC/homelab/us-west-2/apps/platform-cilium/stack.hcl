locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../platform-dns/argocd"]
  image_update = {
    images = [
      {
        alias        = "agent"
        image_name   = "harbor.stinkyboi.com/mirror/quay.io/cilium/cilium:v1.20.5"
        source_paths = ["clusters/homelab/platform/cilium/values-homelab.yaml"]
        helm         = { spec = "image.override" }
      },
      {
        alias        = "envoy"
        image_name   = "harbor.stinkyboi.com/mirror/quay.io/cilium/cilium-envoy:v1.39.6-1794557904-dee711ff0e84b106edd0abcdd71961af1b870359"
        source_paths = ["clusters/homelab/platform/cilium/values-homelab.yaml"]
        helm         = { spec = "envoy.image.override" }
      },
      {
        alias        = "operator"
        image_name   = "harbor.stinkyboi.com/mirror/quay.io/cilium/operator-generic:v1.20.5"
        source_paths = ["clusters/homelab/platform/cilium/values-homelab.yaml"]
        helm         = { spec = "operator.image.override" }
      }
    ]
  }
  spec = {
    destination = {
      namespace = "kube-system"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-quay/cilium/charts"
        chart          = "cilium"
        targetRevision = "1.20.5"
        helm = {
          releaseName = "cilium"
          valueFiles = [
            "$values/clusters/homelab/platform/cilium/values-homelab.yaml",
            "$values/clusters/homelab/platform/cilium/values-steady.yaml",
            "$values/clusters/homelab/platform/cilium/values-kube-proxy-replacement.yaml",
            "$values/clusters/homelab/platform/cilium/values-policy-audit.yaml",
            "$values/clusters/homelab/platform/cilium/values-policy-enforcement.yaml",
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
      automated = {
        enabled  = false
        prune    = false
        selfHeal = false
      }
      retry       = { limit = 0 }
      syncOptions = ["CreateNamespace=false", "ServerSideApply=true"]
    }
    info = [
      {
        name  = "activation"
        value = "manual shared policy activation only after LAN recovery checks and enforcement verified on every node"
      }
    ]
  }
}
