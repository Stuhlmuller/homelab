resource "aws_ecr_repository" "core" {
  name                 = "homelab-harbor-core"
  image_tag_mutability = "IMMUTABLE"
  force_delete         = false
  tags                 = var.tags

  encryption_configuration {
    encryption_type = "KMS"
  }

  image_scanning_configuration {
    scan_on_push = true
  }

  lifecycle {
    prevent_destroy = true
  }
}

locals {
  authorize_ecr = {
    Effect   = "Allow"
    Action   = ["ecr:GetAuthorizationToken"]
    Resource = "*"
  }
  pull_core_actions = [
    "ecr:BatchCheckLayerAvailability",
    "ecr:BatchGetImage",
    "ecr:GetDownloadUrlForLayer",
  ]
}

resource "aws_iam_role" "publisher" {
  name                 = "homelab-harbor-core-publisher"
  max_session_duration = 3600
  tags                 = var.tags
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = "arn:aws:iam::${var.account_id}:oidc-provider/token.actions.githubusercontent.com" }
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud"           = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub"           = "repo:Stuhlmuller/homelab:environment:homelab-production"
          "token.actions.githubusercontent.com:repository_id" = "973476220"
          "token.actions.githubusercontent.com:workflow"      = "Harbor Core Images"
          "token.actions.githubusercontent.com:ref"           = "refs/heads/main"
        }
      }
    }]
  })
}

resource "aws_iam_role_policy" "publisher" {
  name = "publish-harbor-core"
  role = aws_iam_role.publisher.name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      local.authorize_ecr,
      {
        Effect = "Allow"
        Action = concat(local.pull_core_actions, [
          "ecr:CompleteLayerUpload",
          "ecr:InitiateLayerUpload",
          "ecr:PutImage",
          "ecr:UploadLayerPart",
        ])
        Resource = aws_ecr_repository.core.arn
      },
    ]
  })
}

resource "aws_iam_user" "pull" {
  # checkov:skip=CKV_AWS_273: Non-human ECR reader with no console login; Talos has no AWS workload federation.
  name = "homelab-harbor-core-pull"
  path = "/homelab/"
  tags = var.tags
}

resource "aws_iam_user_policy" "pull" {
  # checkov:skip=CKV_AWS_40: The dedicated non-human identity can pull only from the bootstrap repository.
  name = "pull-harbor-core"
  user = aws_iam_user.pull.name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      local.authorize_ecr,
      {
        Effect   = "Allow"
        Action   = local.pull_core_actions
        Resource = aws_ecr_repository.core.arn
      },
    ]
  })
}

resource "aws_iam_access_key" "pull" {
  user = aws_iam_user.pull.name
}

resource "aws_ssm_parameter" "pull_access_key_id" {
  name        = "/homelab/harbor/ecr-pull/access-key-id"
  description = "Harbor Core bootstrap ECR pull access key ID."
  type        = "SecureString"
  key_id      = var.parameter_kms_key_id
  value       = sensitive(aws_iam_access_key.pull.id)
  tags        = var.tags
}

resource "aws_ssm_parameter" "pull_secret_access_key" {
  name        = "/homelab/harbor/ecr-pull/secret-access-key"
  description = "Harbor Core bootstrap ECR pull secret access key."
  type        = "SecureString"
  key_id      = var.parameter_kms_key_id
  value       = sensitive(aws_iam_access_key.pull.secret)
  tags        = var.tags
}
