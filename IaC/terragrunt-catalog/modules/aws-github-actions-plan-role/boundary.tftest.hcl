# Evaluate the real provider-generated policy offline; never apply IAM resources.
provider "aws" {
  region                      = "us-west-2"
  access_key                  = "test"
  secret_key                  = "test"
  skip_credentials_validation = true
  skip_metadata_api_check     = true
  skip_requesting_account_id  = true
}

override_data {
  target = data.aws_caller_identity.current
  values = { account_id = "123456789012" }
}

override_data {
  target = data.aws_kms_alias.plan
  values = { target_key_arn = "arn:aws:kms:us-east-1:123456789012:key/state" }
}

override_data {
  target = data.aws_iam_openid_connect_provider.github_actions
  values = { arn = "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com" }
}

variables {
  tags = {}
  plan_backend = {
    bucket        = "test-backend"
    region        = "us-east-1"
    kms_alias     = "alias/test"
    backup_bucket = "test-backup"
  }
}

run "plan_identity_and_lock_scope" {
  command = plan

  plan_options {
    refresh = false
  }

  assert {
    condition = jsondecode(aws_iam_role.plan.assume_role_policy).Statement == [{
      Effect    = "Allow"
      Action    = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = data.aws_iam_openid_connect_provider.github_actions.arn }
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:sub" = "repo:Stuhlmuller/homelab:environment:homelab-plan"
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
        }
      }
    }]
    error_message = "Only the homelab plan environment may assume the plan role through GitHub OIDC for STS."
  }

  assert {
    condition = alltrue(flatten([
      for statement in jsondecode(aws_iam_policy.plan.policy).Statement : [
        for action in flatten([statement.Action]) :
        can(regex("^(s3|iam):(Get|List)", action)) ||
        (contains(["s3:PutObject", "s3:DeleteObject"], action) && toset(flatten([statement.Resource])) == toset([for state in local.plan_states : "${state}.tflock"])) ||
        (contains(["kms:Decrypt", "kms:GenerateDataKey", "kms:DescribeKey"], action) && statement.Resource == data.aws_kms_alias.plan.target_key_arn)
      ]
    ]))
    error_message = "Only the backend KMS key and scoped state locks permit operations beyond reads."
  }

  assert {
    condition     = alltrue([for state in local.plan_states : !can(regex("github-actions-role-policy|aws-ssm-parameters|blob-storage|kubernetes-secrets", state))])
    error_message = "Production and IAM state must not be exposed to PRs."
  }
}
