locals {
  image  = "harbor.stinkyboi.com/proxy-dockerhub/library/python"
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../argocd-image-updater/argocd"]
  image_update = {
    paused = false
    images = [{
      alias            = "canary"
      image_name       = "${local.image}:alpine"
      source_paths     = ["clusters/homelab/platform/storage/qnap-pvc-canary.yaml"]
      use_proxy_reader = true
      kustomize        = { name = local.image }
    }]
  }
  spec = {
    destination = {
      namespace = "kube-system"
    }
    sources = [
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/platform/storage"
        targetRevision = local.shared.target_revision
        kustomize      = {}
      }
    ]
    # Only the local provisioner launches helper Pods.
    ignoreDifferences = [for child in ["cordium-local-path-provisioner", "nfs-subdir-external-provisioner"] : {
      group     = "argoproj.io"
      kind      = "Application"
      name      = child
      namespace = "argocd"
      jqPathExpressions = concat([
        ".spec.source.helm.parameters[]? | select(.name == \"image.repository\" or .name == \"image.tag\")"
        ], child == "cordium-local-path-provisioner" ? [
        ".spec.source.helm.parameters[]? | select(.name == \"helperImage.repository\" or .name == \"helperImage.tag\")"
      ] : [])
    }]
    syncPolicy = {
      syncOptions = ["CreateNamespace=false", "RespectIgnoreDifferences=true"]
    }
    info = [
      {
        name  = "rollout"
        value = "automated; verify existing NFS provisioner and backup coverage before relying on PVCs"
      },
      {
        name  = "storage"
        value = "openwiki/guides/storage-nfs.md"
      }
    ]
  }
}
