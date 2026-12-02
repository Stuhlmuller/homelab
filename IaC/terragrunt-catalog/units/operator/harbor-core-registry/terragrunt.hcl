include "root" {
  path   = find_in_parent_folders("root.hcl")
  expose = true
}

locals {
  account_id = "716182248480"
  region     = include.root.locals.aws_region
}

terraform {
  source = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/modules/aws-harbor-core-registry"
}

generate "aws_provider" {
  path      = "aws-provider.tf"
  if_exists = "overwrite_terragrunt"
  contents  = <<EOF
provider "aws" {
  region              = "${local.region}"
  allowed_account_ids = ["${local.account_id}"]
}
EOF
}

inputs = {
  account_id           = local.account_id
  parameter_kms_key_id = include.root.locals.runtime_kms_key_id
  tags                 = merge(include.root.locals.default_tags, { Purpose = "harbor-cold-bootstrap" })
}
