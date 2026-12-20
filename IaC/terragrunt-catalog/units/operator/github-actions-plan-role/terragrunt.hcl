include "root" {
  path = find_in_parent_folders("root.hcl")
}

locals {
  root_config = read_terragrunt_config(find_in_parent_folders("root.hcl"))
  aws_region  = local.root_config.locals.aws_region
}

terraform {
  source = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/modules/aws-github-actions-plan-role"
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
  tags = local.root_config.locals.default_tags
  plan_backend = {
    bucket        = local.root_config.remote_state.config.bucket
    region        = local.root_config.locals.state_region
    kms_alias     = local.root_config.locals.kms_key_id
    backup_bucket = read_terragrunt_config("${get_repo_root()}/IaC/homelab/us-west-2/operator/application-backup-storage.hcl").inputs.bucket
  }
}
