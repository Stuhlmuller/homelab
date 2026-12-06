include "root" {
  path = find_in_parent_folders("root.hcl")
}
locals {
  root_config = read_terragrunt_config(find_in_parent_folders("root.hcl"))
  values      = jsondecode(read_tfvars_file("terragrunt.values.hcl"))
  module_name = try(local.values.retired_identity, false) ? "azuread-oidc-tombstones" : "azuread-oidc-application"
}
terraform {
  source = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/modules/${local.module_name}"
}
dependencies {
  paths = ["${dirname(find_in_parent_folders("root.hcl"))}/homelab/us-west-2/shared/aws-ssm-parameters"]
}
inputs = merge({ for name, value in local.values : name => value if name != "retired_identity" }, {
  aws_region           = local.root_config.locals.aws_region
  parameter_kms_key_id = local.root_config.locals.runtime_kms_key_id
  parameter_tags       = { for key, value in local.root_config.locals.default_tags : key => tostring(value) }
})
