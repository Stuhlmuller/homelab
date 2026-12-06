mock_provider "aws" {}

override_resource {
  target = aws_ecr_repository.core
  values = {
    arn = "arn:aws:ecr:us-west-2:123456789012:repository/homelab-harbor-core"
  }
}

variables {
  account_id           = "123456789012"
  parameter_kms_key_id = "alias/aws/ssm"
  tags                 = { Project = "homelab" }
}

run "private_immutable_registry_with_scoped_identities" {
  command = plan

  assert {
    condition = (
      aws_ecr_repository.core.name == "homelab-harbor-core" &&
      aws_ecr_repository.core.image_tag_mutability == "IMMUTABLE" &&
      !aws_ecr_repository.core.force_delete &&
      one(aws_ecr_repository.core.encryption_configuration).encryption_type == "KMS" &&
      one(aws_ecr_repository.core.image_scanning_configuration).scan_on_push
    )
    error_message = "The bootstrap repository must retain immutable KMS-encrypted core images and scan them on push."
  }

  assert {
    condition = jsondecode(aws_iam_role.publisher.assume_role_policy).Statement == [{
      Effect    = "Allow"
      Action    = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com" }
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
    error_message = "Only Harbor Core Images on reviewed homelab main in the production environment may assume the publisher role."
  }

  assert {
    condition = (
      jsondecode(aws_iam_role_policy.publisher.policy).Statement == [
        {
          Effect   = "Allow"
          Action   = ["ecr:GetAuthorizationToken"]
          Resource = "*"
        },
        {
          Effect = "Allow"
          Action = [
            "ecr:BatchCheckLayerAvailability",
            "ecr:BatchGetImage",
            "ecr:GetDownloadUrlForLayer",
            "ecr:CompleteLayerUpload",
            "ecr:InitiateLayerUpload",
            "ecr:PutImage",
            "ecr:UploadLayerPart",
          ]
          Resource = "arn:aws:ecr:us-west-2:123456789012:repository/homelab-harbor-core"
        },
      ]
    )
    error_message = "The publisher may push and verify images only in the bootstrap repository and may not delete images."
  }

  assert {
    condition = jsondecode(aws_iam_user_policy.pull.policy).Statement == [
      {
        Effect   = "Allow"
        Action   = ["ecr:GetAuthorizationToken"]
        Resource = "*"
      },
      {
        Effect   = "Allow"
        Action   = ["ecr:BatchCheckLayerAvailability", "ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]
        Resource = "arn:aws:ecr:us-west-2:123456789012:repository/homelab-harbor-core"
      },
    ]
    error_message = "The cluster credential must be read-only and scoped to the bootstrap repository."
  }

  assert {
    condition = (
      aws_ssm_parameter.pull_access_key_id.name == "/homelab/harbor/ecr-pull/access-key-id" &&
      aws_ssm_parameter.pull_secret_access_key.name == "/homelab/harbor/ecr-pull/secret-access-key" &&
      aws_ssm_parameter.pull_access_key_id.type == "SecureString" &&
      aws_ssm_parameter.pull_secret_access_key.type == "SecureString" &&
      aws_ssm_parameter.pull_access_key_id.key_id == "alias/aws/ssm" &&
      aws_ssm_parameter.pull_secret_access_key.key_id == "alias/aws/ssm"
    )
    error_message = "The generated ECR reader keys must use the two declared encrypted SSM parameters."
  }
}
