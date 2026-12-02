include "root" {
  path = find_in_parent_folders("root.hcl")
}

include "kubernetes_provider" {
  path = find_in_parent_folders("kubernetes-provider.hcl")
}

locals {
  root_config = read_terragrunt_config(find_in_parent_folders("root.hcl"))
  destination = read_terragrunt_config("${get_repo_root()}/IaC/homelab/us-west-2/operator/media-backup-storage.hcl").inputs
}

terraform {
  source = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/modules/aws-media-backup"
  before_hook "retire_media_repository" {
    commands = ["apply"]
    execute = concat(
      ["python3", "-I", "${get_repo_root()}/IaC/terragrunt-catalog/modules/aws-media-backup/before_apply.py"],
      get_terraform_cli_args()
    )
  }
}

generate "aws_provider" {
  path      = "aws-provider.tf"
  if_exists = "overwrite_terragrunt"
  contents  = <<EOF
provider "aws" {
  region              = "${local.destination.region}"
  allowed_account_ids = ["${local.destination.account_id}"]
}
provider "aws" {
  alias               = "runtime"
  region              = "us-west-2"
  allowed_account_ids = ["${local.destination.account_id}"]
}
EOF
}

inputs = {
  bucket_name         = local.destination.bucket
  expected_account_id = local.destination.account_id
  aws_region          = local.destination.region
  name                = local.destination.name
  namespace           = local.destination.namespace
  tags = merge(local.root_config.locals.default_tags, {
    Name    = local.destination.name
    Purpose = "media-offsite-backup"
  })
}
