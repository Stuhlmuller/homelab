locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
  image  = "harbor.stinkyboi.com/proxy-dockerhub/palantirtechnologies/policy-bot"
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = ["../../external-secrets/argocd", "../../cert-manager/argocd", "../../istio/argocd", "../../argocd-image-updater/argocd"]
  image_update = {
    paused = false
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
    destination = {
      namespace = "automation"
    }
    info = [
      {
        name  = "public-webhook"
        value = "Private UI on policy-bot.stinkyboi.com. GitHub deliveries use /api/github/hook on policy-bot-hook.stinkyboi.com."
      }
    ]
  }
}
