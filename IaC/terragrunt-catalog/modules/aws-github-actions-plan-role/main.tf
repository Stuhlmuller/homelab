data "aws_caller_identity" "current" {}

data "aws_partition" "current" {}

data "aws_iam_openid_connect_provider" "github_actions" {
  url = "https://token.actions.githubusercontent.com"
}

variable "tags" {
  type = map(string)
}

# Locking requires writes to lock objects only. Keep all workload state,
# parameter values and backup contents outside the PR writer's permissions.
variable "plan_backend" {
  type = object({
    bucket        = string
    region        = string
    kms_alias     = string
    backup_bucket = string
  })
}

data "aws_kms_alias" "plan" {
  region = var.plan_backend.region
  name   = var.plan_backend.kms_alias
}

locals {
  recovery_publisher_boundary_arn = "arn:${data.aws_partition.current.partition}:iam::${data.aws_caller_identity.current.account_id}:policy/homelab-oce-recovery-publisher-boundary"
  recovery_publisher_role_arn     = "arn:${data.aws_partition.current.partition}:iam::${data.aws_caller_identity.current.account_id}:role/homelab-oce-recovery-publisher"
  state_bucket_arn                = "arn:${data.aws_partition.current.partition}:s3:::${var.plan_backend.bucket}"
  plan_states = [
    for path in [
      "bootstrap/argocd",
      "live/argocd-apps/*",
      "live/azuread-applications/fleet",
      "live/azuread-applications/fleet-pilot-user",
      "live/azuread-applications/grafana",
      "live/azuread-applications/octelium",
      "operator/application-backup-storage",
    ] : "${local.state_bucket_arn}/IaC/homelab/${path}/terraform.tfstate"
  ]
}

data "aws_iam_policy_document" "plan_trust" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [data.aws_iam_openid_connect_provider.github_actions.arn]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values   = ["repo:Stuhlmuller/homelab:environment:homelab-plan"]
    }
  }
}

resource "aws_iam_role" "plan" {
  name               = "homelab-terragrunt-plan"
  assume_role_policy = data.aws_iam_policy_document.plan_trust.json
  tags               = var.tags
}

data "aws_iam_policy_document" "plan" {
  statement {
    sid       = "ReadBackendMetadata"
    actions   = ["s3:GetBucketLocation", "s3:GetBucketVersioning", "s3:ListBucket"]
    resources = [local.state_bucket_arn]
  }
  statement {
    sid       = "ReadSelectedStates"
    actions   = ["s3:GetObject"]
    resources = local.plan_states
  }
  statement {
    sid       = "ManageOnlySelectedLocks"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = [for state in local.plan_states : "${state}.tflock"]
  }
  statement {
    sid       = "EncryptPlansAndReadState"
    actions   = ["kms:DescribeKey", "kms:Decrypt", "kms:GenerateDataKey"]
    resources = [data.aws_kms_alias.plan.target_key_arn]
  }
  statement {
    sid       = "InspectBackupBucketConfiguration"
    actions   = ["s3:GetBucket*", "s3:GetEncryptionConfiguration", "s3:GetLifecycleConfiguration", "s3:GetReplicationConfiguration", "s3:GetAccelerateConfiguration", "s3:ListBucket"]
    resources = ["arn:${data.aws_partition.current.partition}:s3:::${var.plan_backend.backup_bucket}"]
  }
  statement {
    sid       = "ReadPublisherBoundary"
    actions   = ["iam:GetPolicy", "iam:GetPolicyVersion", "iam:ListPolicyTags"]
    resources = [local.recovery_publisher_boundary_arn]
  }
  statement {
    sid       = "ReadPublisherRole"
    actions   = ["iam:GetRole", "iam:GetRolePolicy", "iam:ListAttachedRolePolicies", "iam:ListRolePolicies", "iam:ListRoleTags"]
    resources = [local.recovery_publisher_role_arn]
  }
}

resource "aws_iam_policy" "plan" {
  name   = "homelab-terragrunt-plan"
  policy = data.aws_iam_policy_document.plan.json
  tags   = var.tags
}

resource "aws_iam_role_policy_attachment" "plan" {
  role       = aws_iam_role.plan.name
  policy_arn = aws_iam_policy.plan.arn
}
