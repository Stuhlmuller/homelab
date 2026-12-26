locals {
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults     = local.shared.argocd_defaults
  dependencies = []
  image_update = {
    images = [{
      alias        = "coredns"
      image_name   = "harbor.stinkyboi.com/mirror/dhi.io/coredns:1-debian13"
      source_paths = ["clusters/homelab/platform/dns/coredns-deployment.yaml"]
      kustomize    = { name = "harbor.stinkyboi.com/mirror/dhi.io/coredns" }
    }]
  }
  spec = {
    destination = {
      namespace = "kube-system"
    }
    sources = [
      {
        repoURL        = local.shared.repo_url
        path           = "clusters/homelab/platform/dns"
        kustomize      = {}
        targetRevision = local.shared.target_revision
      }
    ]
    syncPolicy = {
      automated = {
        prune = false
      }
      syncOptions = ["CreateNamespace=false"]
    }
    info = [
      {
        name  = "dns"
        value = "https://github.com/Stuhlmuller/homelab/blob/main/openwiki/operations/coredns-gitops-ownership.md"
      },
      {
        name  = "prune"
        value = "disabled because this app adopts all six bootstrap CoreDNS resources"
      }
    ]
  }
}
