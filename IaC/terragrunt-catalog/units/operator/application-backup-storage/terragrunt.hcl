include "root" {
  path   = find_in_parent_folders("root.hcl")
  expose = true
}

terraform {
  source = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/modules/aws-backup-bucket"
}

locals {
  destination = read_terragrunt_config("${get_repo_root()}/IaC/homelab/us-west-2/operator/application-backup-storage.hcl").inputs
}

generate "aws_provider" {
  path      = "aws-provider.tf"
  if_exists = "overwrite_terragrunt"
  contents  = <<EOF
provider "aws" {
  region              = "${local.destination.region}"
  allowed_account_ids = ["${local.destination.account_id}"]
}
EOF
}

inputs = {
  bucket_name               = local.destination.bucket
  expected_account_id       = local.destination.account_id
  aws_region                = local.destination.region
  tier_application_archives = true
  recovery_role_arn         = "arn:aws:iam::716182248480:role/aws-reserved/sso.amazonaws.com/AWSReservedSSO_SubAccountAdmin_9c48ebd106f58046"
  tags = merge(include.root.locals.default_tags, {
    Name    = "homelab-application-backups"
    Purpose = "application-offsite-backup"
  })
}
