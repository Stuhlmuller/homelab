unit "bootstrap_argocd" {
  source                  = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/units/bootstrap/argocd"
  path                    = "argocd"
  no_dot_terragrunt_stack = true
  values = {
    dex_image = {
      repository = "harbor.stinkyboi.com/mirror/dhi.io/dex"
      tag        = "2.46.1-debian13@sha256:4363d89c66d7bf90282df086b093f2e71ce4741a8fce135b4309753ffd23d211"
    }
    redis_image = {
      repository = "harbor.stinkyboi.com/mirror/dhi.io/redis"
      tag        = "8.12.2-alpine3.24@sha256:3d918b0f1b549fa8ceb3da987d08bdbcc449a320e8a0943f887567de75f30db3"
    }
    registration_ref     = "refs/heads/main"
    registration_ref_url = "https://api.github.com/repos/Stuhlmuller/homelab/git/ref/heads/main"
  }
}
