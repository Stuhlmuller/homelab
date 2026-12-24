locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
  image  = "harbor.stinkyboi.com/proxy-dockerhub/cloudflare/cloudflared"
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../istio/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    paused = false
    images = [
      {
        alias            = "cloudflared"
        image_name       = "${local.image}:latest"
        source_paths     = ["clusters/homelab/apps/public-tunnel/values.yaml"]
        use_proxy_reader = true
        force_update     = true
        helm             = { spec = "image.ref" }
      },
      {
        alias      = "bazel-cache"
        image_name = "harbor.stinkyboi.com/proxy-quay/bazel-remote/bazel-remote:stable-semver-v2.6.4"
        source_paths = [
          "clusters/homelab/apps/public-tunnel/bazel-cache/deployment.yaml",
          "clusters/homelab/apps/public-tunnel/values.yaml",
        ]
        use_proxy_reader = true
        helm             = { name = "bazelCache.image.repository", tag = "bazelCache.image.tag" }
      },
    ]
  }
  spec = {
    sources = [
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/apps/public-tunnel"
        targetRevision = local.shared.target_revision
        helm           = { releaseName = "public-tunnel" }
      }
    ]
  }
}
