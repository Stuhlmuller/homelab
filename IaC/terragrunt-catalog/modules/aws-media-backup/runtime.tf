# The caller must use the repository's encrypted-state backend. Neither the CA
# private key nor the stable repository encryption password is an output.
data "aws_caller_identity" "runtime" {
  provider = aws.runtime
}

data "aws_region" "runtime" {
  provider = aws.runtime
}

locals {
  # Runtime secret storage deliberately differs from the us-east-1 backup and
  # state regions. The existing External Secrets store reads only us-west-2.
  runtime_region = "us-west-2"
  ssm_parameter_names = {
    ca_certificate      = "/homelab/media-backup/ca-certificate"
    ca_private_key      = "/homelab/media-backup/ca-private-key"
    repository_password = "/homelab/media-backup/repository-password"
  }
  secret_values = {
    ca_certificate      = tls_self_signed_cert.ca.cert_pem
    ca_private_key      = tls_private_key.ca.private_key_pem
    repository_password = random_password.repository.result
  }
}

resource "random_password" "repository" {
  length  = 64
  special = false
  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_ssm_parameter" "runtime" {
  for_each = local.ssm_parameter_names
  provider = aws.runtime

  name        = each.value
  description = "Media backup ${replace(each.key, "_", " ")}; materialized by External Secrets."
  type        = "SecureString"
  tier        = "Standard"
  key_id      = "alias/aws/ssm"
  value       = sensitive(local.secret_values[each.key])
  tags        = var.tags

  lifecycle {
    prevent_destroy = true
    precondition {
      condition     = data.aws_caller_identity.runtime.account_id == var.expected_account_id
      error_message = "The runtime AWS provider must use the declared backup owner's account."
    }
    precondition {
      condition     = data.aws_region.runtime.region == local.runtime_region
      error_message = "The runtime AWS provider must use us-west-2, matching the External Secrets store."
    }
  }
}

resource "kubernetes_config_map_v1" "runtime" {
  metadata {
    name      = "${var.name}-runtime"
    namespace = var.namespace
  }
  data = {
    AWS_REGION              = var.aws_region
    RESTIC_REPOSITORY       = local.repository
    ROLE_ARN                = aws_iam_role.backup.arn
    TRUST_ANCHOR_ARN        = aws_rolesanywhere_trust_anchor.backup.arn
    PROFILE_ARN             = aws_rolesanywhere_profile.backup.arn
    CERTIFICATE_COMMON_NAME = var.certificate_common_name
    CA_COMMON_NAME          = local.ca_common_name
    repository              = local.repository
    credentials             = <<-EOT
      [default]
      region = ${var.aws_region}
      credential_process = /usr/local/bin/aws_signing_helper credential-process --certificate /identity/tls.crt --private-key /identity/tls.key --trust-anchor-arn ${aws_rolesanywhere_trust_anchor.backup.arn} --profile-arn ${aws_rolesanywhere_profile.backup.arn} --role-arn ${aws_iam_role.backup.arn} --session-duration 3600
    EOT
  }
}
