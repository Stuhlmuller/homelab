unit "argocd_control_plane" {
  source                  = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/units/live/argocd-control-plane"
  path                    = "argocd"
  no_dot_terragrunt_stack = true
  values = {
    argocd_image = {
      repository      = "harbor.stinkyboi.com/mirror/dhi.io/argocd"
      imagePullPolicy = "IfNotPresent"
      tag             = "3.6-debian13@sha256:8ad614d0192e48b91e2e04b5664c7934293bdf8c0f41f8f0328e6e82987d811e"
    }
    # All hosted Argo CD binaries share this scanned amd64 child while source_tag matches the recovery index.
    argocd_hosted_proxy = {
      source_tag = "3.6-debian13@sha256:8ad614d0192e48b91e2e04b5664c7934293bdf8c0f41f8f0328e6e82987d811e"
      image = {
        repository = "harbor.stinkyboi.com/proxy-dhi/argocd"
        tag        = "3.6-debian13@sha256:53adeea9cb13ae0d0c0de2813c6087f2596eee6ce2927f66cf34fe7211bea0b6"
      }
    }
    dex_image = {
      repository = "harbor.stinkyboi.com/mirror/dhi.io/dex"
      tag        = "2-debian13@sha256:ceb143cb54daf584b69ff183d1546c442d3372fada2a98d51e258f244902ab5a"
    }
    dex_hosted_proxy = {
      repository = "harbor.stinkyboi.com/proxy-dhi/dex"
      tag        = "2-debian13@sha256:ceb143cb54daf584b69ff183d1546c442d3372fada2a98d51e258f244902ab5a"
    }
    redis_image = {
      repository = "harbor.stinkyboi.com/mirror/dhi.io/redis"
      tag        = "8.12.2-alpine3.24@sha256:3d918b0f1b549fa8ceb3da987d08bdbcc449a320e8a0943f887567de75f30db3"
    }
    redis_hosted_proxy = {
      repository = "harbor.stinkyboi.com/proxy-dhi/redis"
      tag        = "8.12.2-alpine3.24@sha256:3d918b0f1b549fa8ceb3da987d08bdbcc449a320e8a0943f887567de75f30db3"
    }
    registration_ref     = "refs/heads/main"
    registration_ref_url = "https://api.github.com/repos/Stuhlmuller/homelab/git/ref/heads/main"
  }
}
