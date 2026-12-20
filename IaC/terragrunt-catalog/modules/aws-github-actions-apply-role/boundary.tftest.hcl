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
  target = data.aws_iam_openid_connect_provider.github_actions
  values = { arn = "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com" }
}

variables {
  apply_role_name = "test-apply"
  policy_name     = "test-policy"
}

run "legacy_archive_role_session_outlives_job" {
  command = plan

  plan_options {
    refresh = false
  }

  assert {
    condition     = aws_iam_role.github_actions.max_session_duration == 25200
    error_message = "The legacy archive role session must outlive the protected six-hour job by one hour."
  }
}

run "operator_role_excludes_companion_renovate" {
  command = plan

  plan_options {
    refresh = false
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

run "preserve_attachment" {
  command = plan

  assert {
    condition     = aws_iam_role_policy_attachment.parameter_reader_administration.role == "test-apply" && aws_iam_role_policy_attachment.parameter_reader_administration.policy_arn == "arn:aws:iam::123456789012:policy/test-policy"
    error_message = "The existing role must retain its exact reader administration policy."
  }
}
