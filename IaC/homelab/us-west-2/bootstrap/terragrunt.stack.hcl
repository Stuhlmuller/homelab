unit "bootstrap_argocd" {
  source                  = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/units/bootstrap/argocd"
  path                    = "argocd"
  no_dot_terragrunt_stack = true
  values = {
    registration_ref     = "refs/heads/main"
    registration_ref_url = "https://api.github.com/repos/Stuhlmuller/homelab/git/ref/heads/main"
  }
}
