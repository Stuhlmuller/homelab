unit "argocd_control_plane" {
  source                  = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/units/live/argocd-control-plane"
  path                    = "argocd"
  no_dot_terragrunt_stack = true
  values = {
    argocd_image = {
      repository      = "harbor.stinkyboi.com/mirror/dhi.io/argocd"
      imagePullPolicy = "IfNotPresent"
      tag             = "3.5-debian13@sha256:c5bd29cba0f381c5b043af4f2ebe075f004b762b92559f3067cf20876bad242d"
    }
    # All hosted Argo CD binaries share this scanned amd64 child while source_tag matches the recovery index.
    argocd_hosted_proxy = {
      source_tag = "3.5-debian13@sha256:c5bd29cba0f381c5b043af4f2ebe075f004b762b92559f3067cf20876bad242d"
      image = {
        repository = "harbor.stinkyboi.com/proxy-dhi/argocd"
        tag        = "3.5-debian13@sha256:7b731b2f8c55bcac068bd72a699c0142fe800829472fb2bed9160f6a8d7963c1"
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
