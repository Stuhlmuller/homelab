locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
  image  = "harbor.stinkyboi.com/proxy-dockerhub/palantirtechnologies/policy-bot"
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../cert-manager/argocd", "../../istio/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    paused = true
    images = [{
      alias            = "policy-bot"
      image_name       = "${local.image}:latest"
      source_paths     = ["clusters/homelab/apps/policy-bot/values.yaml"]
      use_proxy_reader = true
      force_update     = true
      helm             = { spec = "image.ref" }
    }]
  }
  spec = {
    project = "homelab-workloads"
    sources = [
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/apps/policy-bot"
        targetRevision = local.shared.target_revision
        helm           = { releaseName = "policy-bot" }
      }
    ]
    syncPolicy = {
      automated = {
        enabled  = false
        prune    = false
        selfHeal = false
      }
      retry = { limit = 0 }
    }
    destination = {
      namespace = "automation"
    }
    info = [
      {
        name  = "public-webhook"
        value = "Policy Bot UI targets policy-bot.homelab via Octelium; /api/github/hook uses policy-bot-hook.stinkyboi.com through octelium-public"
      }
    ]
  }
}
