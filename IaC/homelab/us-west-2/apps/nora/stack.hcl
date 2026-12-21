locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../platform-dns/argocd", "../../platform-image-policy/argocd", "../../istio/argocd", "../../platform-storage/argocd", "../../harbor/argocd", "../../argocd-image-updater/argocd"]
  spec = {
    sources = [
      {
        repoURL        = "harbor.stinkyboi.com/mirror/helm"
        chart          = "nora"
        path           = "."
        targetRevision = "0.4.34"
        helm = {
          releaseName = "nora"
          skipTests   = true
          valueFiles  = ["$values/clusters/homelab/apps/nora/values.yaml"]
        }
      },
      {
        repoURL        = local.shared.repo_url
        targetRevision = local.shared.target_revision
        ref            = "values"
      },
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/apps/nora"
        targetRevision = local.shared.target_revision
      }
    ]
    syncPolicy = {
      retry = {
        limit   = 5
        backoff = { factor = 2 }
      }
    }
    info = [{
      name  = "runbook"
      value = "https://github.com/Stuhlmuller/homelab/blob/main/openwiki/operations/harbor-oci.md#non-oci-package-cache-qualification"
    }]
  }
  image_update = {
    # Upstream publishes latest for v* tags. Require stable-only promotion first.
    paused = true
    images = [{
      alias            = "nora"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/getnora-io/nora:latest"
      use_proxy_reader = true
      source_paths     = ["clusters/homelab/apps/nora/values.yaml"]
      helm             = { name = "image.repository", tag = "image.tag" }
    }]
  }
}
