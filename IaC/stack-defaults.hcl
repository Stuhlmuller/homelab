# Shared Application defaults; application-specific inputs live in <app>/stack.hcl.
locals {
  repo_url        = "https://github.com/Stuhlmuller/homelab.git"
  target_revision = "main"
  argocd_defaults = {
    repo_url        = local.repo_url
    target_revision = local.target_revision
    source_root     = "clusters/homelab/apps"
    # Default image-update enrollment: every application is enrolled in the
    # argocd-image-updater controller with digest tracking and is unpaused by
    # default. The controller resolves images to the latest :stable tag
    # (including major bumps) and writes the resolved digest back to Argo CD.
    # Application stacks can override `image_update` in their stack.hcl to
    # pin a specific tag, or set `image_update = null` to opt out entirely.
    image_update = {
      paused = false
      images = [{
        alias            = "main"
        image_name       = "harbor.stinkyboi.com/homelab/app:stable"
        source_paths     = ["clusters/homelab/apps/app/deployment.yaml"]
        use_proxy_reader = true
        helm = {
          name = "app"
          tag = "latest"
        }
      }]
    }
    manifest = {
      apiVersion = "argoproj.io/v1alpha1"
      kind       = "Application"
      metadata = {
        namespace = "argocd"
        labels = {
          "app.kubernetes.io/managed-by" = "terragrunt"
          "app.kubernetes.io/part-of"    = "homelab"
        }
      }
      spec = {
        project = "homelab"
        destination = {
          name   = ""
          server = "https://kubernetes.default.svc"
        }
        syncPolicy = {
          automated = {
            allowEmpty = false
            enabled    = true
            prune      = true
            selfHeal   = true
          }
          syncOptions = ["CreateNamespace=true", "ServerSideApply=true"]
          retry = {
            limit = 5
            backoff = {
              duration    = "30s"
              factor      = 2
              maxDuration = "2m"
            }
          }
        }
      }
    }
  }
}
