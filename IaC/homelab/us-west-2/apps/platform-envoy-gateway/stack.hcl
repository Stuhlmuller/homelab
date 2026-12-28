locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../argocd-image-updater/argocd", "../../istio/argocd", "../../cert-manager/argocd", "../../platform-gateway-api-crds/argocd"]
  metadata = {
    annotations = {
      "argocd.argoproj.io/compare-options" = "ServerSideDiff=true"
    }
  }
  image_update = {
    images = [
      {
        alias            = "gateway"
        image_name       = "harbor.stinkyboi.com/proxy-dockerhub/envoyproxy/gateway:v1.9.2"
        use_proxy_reader = true
        source_paths     = ["clusters/homelab/platform/envoy-gateway/values.yaml"]
        helm             = { spec = "global.images.envoyGateway.image" }
      },
      {
        alias            = "envoy"
        image_name       = "harbor.stinkyboi.com/proxy-dockerhub/envoyproxy/envoy:distroless-v1.39.3"
        use_proxy_reader = true
        source_paths     = ["clusters/homelab/platform/envoy-gateway/values.yaml"]
        helm             = { spec = "global.images.envoyProxy.image" }
      }
    ]
  }
  spec = {
    destination = {
      namespace = "envoy-gateway-system"
    }
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/proxy-dockerhub/envoyproxy"
        chart          = "gateway-helm"
        path           = "."
        targetRevision = "v1.9.2"
        helm = {
          releaseName = "envoy-gateway"
          valueFiles  = ["$values/clusters/homelab/platform/envoy-gateway/values.yaml"]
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
        path           = "clusters/homelab/platform/envoy-gateway"
        targetRevision = local.shared.target_revision
      }
    ]
    syncPolicy = {
      automated = {
        enabled = false
        prune   = false
      }
      syncOptions = ["CreateNamespace=true", "ServerSideApply=true"]
    }
    info = [
      {
        name  = "activation"
        value = "disabled until published images, platform prerequisites, and private route qualification pass"
      },
    ]
  }
}
