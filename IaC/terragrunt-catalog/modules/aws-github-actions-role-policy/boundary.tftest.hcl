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
  target = data.aws_kms_alias.runtime_secret
  values = { target_key_arn = "arn:aws:kms:us-west-2:123456789012:key/test" }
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
  plan_backend = {
    bucket        = "test-backend"
    region        = "us-east-1"
    kms_alias     = "alias/test"
    backup_bucket = "test-backup"
  }
  apply_role_name                       = "test-apply"
  aws_region                            = "us-west-2"
  external_secrets_boundary_policy_name = "test"
  external_secrets_user_name            = "test"
  kms_key_id                            = "alias/test"
  parameter_reader_group_name           = "test-readers"
  parameter_reader_policy_name_prefix   = "test-reader-"
  policy_name                           = "test-policy"
}

run "plan_identity_and_lock_scope" {
  command = plan

  plan_options {
    refresh = false
    target  = [aws_iam_role_policy_attachment.plan]
  }

  assert {
    condition = jsondecode(aws_iam_role.plan.assume_role_policy).Statement[0].Condition.StringEquals == {
      "token.actions.githubusercontent.com:sub" = "repo:Stuhlmuller/homelab:environment:homelab-plan"
      "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
    }
    error_message = "The plan role must only trust the homelab plan environment."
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

run "apply_role_reads_only_recovery_publisher_resources" {
  command = plan

  plan_options {
    refresh = false
    target  = [data.aws_iam_policy_document.parameter_reader_administration]
  }

  assert {
    condition = toset([
      for statement in jsondecode(data.aws_iam_policy_document.parameter_reader_administration.json).Statement : {
        Effect    = statement.Effect
        Actions   = toset(flatten([statement.Action]))
        Resources = toset(flatten([statement.Resource]))
      }
      if anytrue([for resource in flatten([statement.Resource]) : strcontains(resource, "recovery-publisher")])
      ]) == toset([{
        Effect    = "Allow"
        Actions   = toset(["iam:GetPolicy", "iam:GetPolicyVersion", "iam:ListPolicyTags"])
        Resources = toset(["arn:aws:iam::123456789012:policy/homelab-oce-recovery-publisher-boundary"])
        }, {
        Effect    = "Allow"
        Actions   = toset(["iam:GetRole", "iam:GetRolePolicy", "iam:ListRolePolicies", "iam:ListAttachedRolePolicies"])
        Resources = toset(["arn:aws:iam::123456789012:role/homelab-oce-recovery-publisher"])
    }])
    error_message = "Recovery refresh must allow only the exact policy and role metadata reads, without IAM mutation, assumption, pass-role, or wildcard resources."
  }
}

run "legacy_archive_role_session_outlives_job" {
  command = plan

  plan_options {
    refresh = false
    target  = [aws_iam_role.github_actions]
  }

  assert {
    condition     = aws_iam_role.github_actions.max_session_duration == 25200
    error_message = "The legacy archive role session must outlive the protected six-hour job by one hour."
  }
}

run "apply_role_describes_only_current_runtime_key" {
  command = plan

  plan_options {
    refresh = false
    target  = [data.aws_iam_policy_document.parameter_reader_administration]
  }

  assert {
    condition = [
      for statement in jsondecode(data.aws_iam_policy_document.parameter_reader_administration.json).Statement : statement
      if anytrue([for action in flatten([statement.Action]) : startswith(lower(action), "kms:") || action == "*"])
      ] == [{
        Sid      = "DescribeRuntimeSecretKey"
        Effect   = "Allow"
        Action   = "kms:DescribeKey"
        Resource = "arn:aws:kms:us-west-2:123456789012:key/test"
    }]
    error_message = "The apply role must gain only DescribeKey on the current runtime-secret key, with no cryptographic, administrative, or wildcard permissions."
  }
}

run "apply_role_reads_only_langfuse_blob_storage_identity" {
  command = plan

  plan_options {
    refresh = false
    target  = [data.aws_iam_policy_document.parameter_reader_administration]
  }

  assert {
    condition = [
      for statement in jsondecode(data.aws_iam_policy_document.parameter_reader_administration.json).Statement : {
        Sid       = statement.Sid
        Effect    = statement.Effect
        Actions   = toset(flatten([statement.Action]))
        Resources = toset(flatten([statement.Resource]))
      }
      if anytrue([
        for resource in flatten([statement.Resource]) :
        resource == "*" || strcontains(resource, ":user/")
      ])
      ] == [{
        Sid    = "ReadLangfuseBlobStorageIdentity"
        Effect = "Allow"
        Actions = toset([
          "iam:GetUser",
          "iam:GetUserPolicy",
          "iam:ListAccessKeys",
        ])
        Resources = toset([
          "arn:aws:iam::123456789012:user/homelab/homelab-langfuse-s3",
        ])
    }]
    error_message = "The apply role may read only the exact Langfuse S3 user's metadata; it must not gain wildcard or IAM write, tag, rotation, or other-user access."
  }
}

run "apply_role_reads_only_recovery_publisher_boundary" {
  command = plan

  plan_options {
    refresh = false
    target  = [data.aws_iam_policy_document.parameter_reader_administration]
  }

  assert {
    condition = [
      for statement in jsondecode(data.aws_iam_policy_document.parameter_reader_administration.json).Statement : {
        Sid       = statement.Sid
        Effect    = statement.Effect
        Actions   = toset(flatten([statement.Action]))
        Resources = toset(flatten([statement.Resource]))
      }
      if statement.Sid == "ReadRecoveryPublisherBoundary"
      ] == [{
        Sid    = "ReadRecoveryPublisherBoundary"
        Effect = "Allow"
        Actions = toset([
          "iam:GetPolicy",
          "iam:GetPolicyVersion",
          "iam:ListPolicyTags",
        ])
        Resources = toset(["arn:aws:iam::123456789012:policy/homelab-oce-recovery-publisher-boundary"])
    }]
    error_message = "The CI role may read only the exact recovery publisher boundary policy; no IAM writes or broader policy access."
  }
}

run "apply_role_reads_only_recovery_publisher_role" {
  command = plan

  plan_options {
    refresh = false
    target  = [data.aws_iam_policy_document.parameter_reader_administration]
  }

  assert {
    condition = [
      for statement in jsondecode(data.aws_iam_policy_document.parameter_reader_administration.json).Statement : {
        Sid       = statement.Sid
        Effect    = statement.Effect
        Actions   = toset(flatten([statement.Action]))
        Resources = toset(flatten([statement.Resource]))
      }
      if statement.Sid == "ReadRecoveryPublisherRole"
      ] == [{
        Sid    = "ReadRecoveryPublisherRole"
        Effect = "Allow"
        Actions = toset([
          "iam:GetRole",
          "iam:GetRolePolicy",
          "iam:ListAttachedRolePolicies",
          "iam:ListRolePolicies",
        ])
        Resources = toset(["arn:aws:iam::123456789012:role/homelab-oce-recovery-publisher"])
    }]
    error_message = "The CI role may read only the exact recovery publisher role; no IAM writes or broader role access."
  }
}

run "operator_role_excludes_companion_renovate" {
  command = plan

  plan_options {
    refresh = false
    target  = [data.aws_iam_policy_document.github_actions_assume_role]
  }

  assert {
    condition = toset(jsondecode(data.aws_iam_policy_document.github_actions_assume_role.json).Statement[0].Condition.StringEquals["token.actions.githubusercontent.com:sub"]) == toset([
      "repo:Stuhlmuller/github-iac:environment:github-iac-plan",
      "repo:Stuhlmuller/github-iac:environment:github-iac-production",
      "repo:Stuhlmuller/homelab:environment:homelab-plan",
      "repo:Stuhlmuller/homelab:environment:homelab-production",
    ])
    error_message = "The operator apply role must not trust the companion Renovate repository after credential transfer."
  }
}

run "temporary_credentials_and_forward_access_sessions" {
  command = plan

  plan_options {
    refresh = false
    target  = [data.aws_iam_policy_document.external_secrets_boundary]
  }

  assert {
    condition = alltrue([
      for context in [
        { temporary = false, forwarded = false, denied = false },
        { temporary = true, forwarded = false, denied = true },
        { temporary = false, forwarded = true, denied = false },
        { temporary = true, forwarded = true, denied = false },
        ] : (
        (!context.temporary == tobool(jsondecode(data.aws_iam_policy_document.external_secrets_boundary.json).Statement[0].Condition.Null["aws:TokenIssueTime"])) &&
        try(context.forwarded == tobool(jsondecode(data.aws_iam_policy_document.external_secrets_boundary.json).Statement[0].Condition.Bool["aws:ViaAWSService"]), true)
      ) == context.denied
    ])
    error_message = "Temporary direct requests must be denied; long-term credentials and AWS forward access sessions must not match the deny."
  }

  assert {
    condition     = jsondecode(data.aws_iam_policy_document.external_secrets_boundary.json).Statement[0].Effect == "Deny" && jsondecode(data.aws_iam_policy_document.external_secrets_boundary.json).Statement[0].Action == "*" && jsondecode(data.aws_iam_policy_document.external_secrets_boundary.json).Statement[0].Resource == "*"
    error_message = "The temporary-session restriction must remain an explicit deny covering every direct action and resource."
  }

  assert {
    condition = (
      jsondecode(data.aws_iam_policy_document.external_secrets_boundary.json).Statement[2].Effect == "Allow" &&
      toset(jsondecode(data.aws_iam_policy_document.external_secrets_boundary.json).Statement[2].Action) == toset(["kms:Decrypt", "kms:DescribeKey"]) &&
      jsondecode(data.aws_iam_policy_document.external_secrets_boundary.json).Statement[2].Resource == "arn:aws:kms:us-west-2:123456789012:key/test"
    )
    error_message = "Forwarded SSM decrypts must remain allowed only for the runtime-secret KMS key."
  }
}
