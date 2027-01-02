locals {
  image  = "harbor.stinkyboi.com/proxy-ghcr/immich-app/immich-server"
  shared = read_terragrunt_config(find_in_parent_folders("stack-defaults.hcl")).locals
}

inputs = {
  defaults = local.shared.argocd_defaults
  dependencies = [
    "../../../shared/aws-ssm-parameters",
    "../../external-secrets/argocd",
    "../../istio/argocd",
    "../../platform-storage/argocd",
    "../../traefik/argocd",
    "../../tailnet-dns/argocd",
    "../../argocd-image-updater/argocd",
  ]
  image_update = {
    images = [{
      alias            = "immich"
      image_name       = "${local.image}:release"
      source_paths     = ["clusters/homelab/apps/immich/server.yaml"]
      use_proxy_reader = true
      kustomize        = { name = local.image }
      }, {
      alias            = "postgres"
      image_name       = "harbor.stinkyboi.com/proxy-ghcr/immich-app/postgres:18-vectorchord1.1.1"
      source_paths     = ["clusters/homelab/apps/immich/backup.yaml", "clusters/homelab/apps/immich/postgres.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-ghcr/immich-app/postgres" }
      }, {
      # A live queue transfer must precede replacement of this memory-only Pod.
      paused           = true
      alias            = "valkey"
      image_name       = "harbor.stinkyboi.com/proxy-dockerhub/valkey/valkey:9"
      source_paths     = ["clusters/homelab/apps/immich/valkey.yaml"]
      use_proxy_reader = true
      kustomize        = { name = "harbor.stinkyboi.com/proxy-dockerhub/valkey/valkey" }
    }]
  }
  spec = {
    sources = [{
      repoURL        = local.shared.argocd_defaults.repo_url
      targetRevision = local.shared.argocd_defaults.target_revision
      path           = "${local.shared.argocd_defaults.source_root}/immich"
      kustomize      = { namespace = "immich" }
    }]
    info = [{
      name  = "url"
      value = "https://immich.stinkyboi.com"
    }]
  }
}
