unit "azuread_applications_octelium" {
  source                  = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/units/live/azuread-applications/oidc"
  path                    = "azuread"
  no_dot_terragrunt_stack = true
  values                  = read_terragrunt_config("${get_terragrunt_dir()}/identity.hcl").inputs
}
