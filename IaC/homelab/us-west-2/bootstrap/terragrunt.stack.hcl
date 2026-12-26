unit "argocd_control_plane" {
  source                  = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/units/live/argocd-control-plane"
  path                    = "argocd"
  no_dot_terragrunt_stack = true
  values = {
    argocd_image = {
      repository      = "harbor.stinkyboi.com/mirror/dhi.io/argocd"
      imagePullPolicy = "IfNotPresent"
      tag             = "3.4-debian13@sha256:d914a19bb30a7e430a483cde19b6a76a34faf1bcf9a76fb08f1c1c5674afad87"
    }
    dex_image = {
      repository = "harbor.stinkyboi.com/mirror/dhi.io/dex"
      tag        = "2-debian13@sha256:ceb143cb54daf584b69ff183d1546c442d3372fada2a98d51e258f244902ab5a"
    }
    redis_image = {
      repository = "harbor.stinkyboi.com/mirror/dhi.io/redis"
      tag        = "8.12.2-alpine3.24@sha256:3d918b0f1b549fa8ceb3da987d08bdbcc449a320e8a0943f887567de75f30db3"
    }
    registration_ref     = "refs/heads/main"
    registration_ref_url = "https://api.github.com/repos/Stuhlmuller/homelab/git/ref/heads/main"
  }
}
