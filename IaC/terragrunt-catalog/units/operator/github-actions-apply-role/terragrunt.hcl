include "root" {
  path = find_in_parent_folders("root.hcl")
}

locals {
  root_config = read_terragrunt_config(find_in_parent_folders("root.hcl"))
  aws_region  = local.root_config.locals.aws_region
}

dependencies {
  paths = ["../github-actions-role-policy"]
}

terraform {
  source = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/modules/aws-github-actions-apply-role"
}

generate "aws_provider" {
  path      = "aws-provider.tf"
  if_exists = "overwrite_terragrunt"
  contents  = <<EOF
provider "aws" {
  region = "${local.aws_region}"
}
EOF
}

inputs = {
  tags            = local.root_config.locals.default_tags
  apply_role_name = "Github-TF-State"
  policy_name     = read_terragrunt_config("${get_terragrunt_dir()}/../github-actions-role-policy/terragrunt.hcl").inputs.policy_name
}
