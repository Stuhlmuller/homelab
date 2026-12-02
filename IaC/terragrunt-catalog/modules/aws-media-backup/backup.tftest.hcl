# All providers are mocked: these tests create no cloud or cluster resources.
mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = { account_id = "123456789012" }
  }
  mock_data "aws_region" {
    defaults = { region = "us-east-1" }
  }
}
mock_provider "aws" {
  alias = "runtime"
  mock_data "aws_caller_identity" {
    defaults = { account_id = "123456789012" }
  }
  mock_data "aws_region" {
    defaults = { region = "us-west-2" }
  }
}
mock_provider "kubernetes" {}
mock_provider "random" {}
mock_provider "tls" {}

override_resource {
  target = aws_rolesanywhere_trust_anchor.backup
  values = { arn = "arn:aws:rolesanywhere:us-east-1:123456789012:trust-anchor/test-anchor" }
}
override_resource {
  target = aws_iam_policy.boundary
  values = { arn = "arn:aws:iam::123456789012:policy/homelab-media-backup-boundary" }
}
override_resource {
  target = aws_iam_role.backup
  values = { arn = "arn:aws:iam::123456789012:role/homelab-media-backup" }
}
override_resource {
  target = aws_rolesanywhere_profile.backup
  values = { arn = "arn:aws:rolesanywhere:us-east-1:123456789012:profile/test-profile" }
}

variables {
  bucket_name         = "test-media-backups-123456789012-us-east-1"
  expected_account_id = "123456789012"
  tags                = { Project = "test" }
}

run "bounds_role_and_preserves_every_snapshot" {
  command = plan
  assert {
    condition = (
      aws_iam_role_policy.backup.policy == aws_iam_policy.boundary.policy &&
      [for s in jsondecode(aws_iam_policy.boundary.policy).Statement : s if s.Sid == "ReleaseRepositoryLocks"] == [{
        Sid      = "ReleaseRepositoryLocks", Effect = "Allow", Action = ["s3:DeleteObject"],
        Resource = "arn:aws:s3:::test-media-backups-123456789012-us-east-1/restic/locks/*"
      }] &&
      [for s in jsondecode(aws_iam_policy.boundary.policy).Statement : s if s.Sid == "DenyDeletingRetainedObjects"] == [{
        Sid         = "DenyDeletingRetainedObjects", Effect = "Deny", Action = ["s3:DeleteObject"],
        NotResource = "arn:aws:s3:::test-media-backups-123456789012-us-east-1/restic/locks/*"
      }] &&
      [for s in jsondecode(aws_iam_policy.boundary.policy).Statement : s if s.Sid == "DenyDeletingVersions"] == [{
        Sid = "DenyDeletingVersions", Effect = "Deny", Action = ["s3:DeleteObjectVersion"], Resource = "*"
      }]
    )
    error_message = "The permissions boundary must deny data deletion and all version deletion, allowing only lock removal."
  }
  assert {
    condition = alltrue([for s in jsondecode(aws_iam_policy.boundary.policy).Statement :
      s.Effect != "Allow" || alltrue([for action in s.Action : contains([
        "s3:GetBucketLocation", "s3:GetBucketVersioning", "s3:GetEncryptionConfiguration",
        "s3:ListBucket", "s3:ListBucketVersions", "s3:ListBucketMultipartUploads",
        "s3:GetObject", "s3:GetObjectVersion", "s3:AbortMultipartUpload", "s3:ListMultipartUploadParts",
        "s3:PutObject", "s3:DeleteObject", "kms:GenerateDataKey", "kms:Decrypt"
      ], action)])
    ])
    error_message = "The workload may not administer buckets, lifecycle, IAM, or KMS keys."
  }
  assert {
    condition = (
      [for s in jsondecode(aws_iam_policy.boundary.policy).Statement : s if s.Sid == "InspectBackupBucket"] == [{
        Sid      = "InspectBackupBucket"
        Effect   = "Allow"
        Action   = ["s3:ListBucket", "s3:GetBucketLocation", "s3:GetBucketVersioning", "s3:GetEncryptionConfiguration"]
        Resource = "arn:aws:s3:::test-media-backups-123456789012-us-east-1"
      }] &&
      length([for s in jsondecode(aws_iam_policy.boundary.policy).Statement : s if s.Effect == "Allow" && contains(s.Action, "s3:ListBucket")]) == 1 &&
      [for s in jsondecode(aws_iam_policy.boundary.policy).Statement : s if s.Sid == "ListRepository"][0].Condition.StringLike["s3:prefix"] == "restic/*" &&
      alltrue([for s in jsondecode(aws_iam_policy.boundary.policy).Statement :
        !contains(["ReadRepositoryAndManageUploads", "WriteEncryptedRepository"], s.Sid) ||
        try(s.Resource, "") == "arn:aws:s3:::test-media-backups-123456789012-us-east-1/restic/*"
      ])
    )
    error_message = "Object access must remain in the repository; unconditional listing is allowed only for its dedicated bucket, never another bucket."
  }
}

run "requires_exact_certificate_and_anchor" {
  command = plan
  assert {
    condition = jsondecode(aws_iam_role.backup.assume_role_policy).Statement == [{
      Effect    = "Allow"
      Principal = { Service = "rolesanywhere.amazonaws.com" }
      Action    = ["sts:AssumeRole", "sts:TagSession", "sts:SetSourceIdentity"]
      Condition = {
        ArnEquals = { "aws:SourceArn" = "arn:aws:rolesanywhere:us-east-1:123456789012:trust-anchor/test-anchor" }
        StringEquals = {
          "aws:SourceAccount"               = "123456789012"
          "aws:PrincipalTag/x509Subject/CN" = "media-restic"
          "aws:PrincipalTag/x509Issuer/CN"  = "homelab-media-backup-ca"
        }
      }
    }]
    error_message = "Other accounts, anchors, certificate subjects, and issuers must not assume the role."
  }
  assert {
    condition = (
      aws_rolesanywhere_profile.backup.role_arns == toset(["arn:aws:iam::123456789012:role/homelab-media-backup"]) &&
      aws_rolesanywhere_profile.backup.duration_seconds == 3600 &&
      !aws_rolesanywhere_profile.backup.accept_role_session_name &&
      aws_iam_role.backup.max_session_duration == 3600 &&
      tls_self_signed_cert.ca.is_ca_certificate &&
      tls_private_key.ca.algorithm == "ECDSA"
    )
    error_message = "Only the backup role may receive one-hour sessions from the dedicated CA."
  }
  assert {
    condition = (
      kubernetes_config_map_v1.runtime.metadata[0].namespace == "media" &&
      aws_ssm_parameter.runtime["ca_certificate"].name == "/homelab/media-backup/ca-certificate" &&
      aws_ssm_parameter.runtime["ca_private_key"].name == "/homelab/media-backup/ca-private-key" &&
      aws_ssm_parameter.runtime["repository_password"].name == "/homelab/media-backup/repository-password" &&
      alltrue([for parameter in aws_ssm_parameter.runtime :
        parameter.type == "SecureString" && parameter.key_id == "alias/aws/ssm" && parameter.tier == "Standard"
      ]) &&
      random_password.repository.length == 64 &&
      kubernetes_config_map_v1.runtime.data.repository == "s3:s3.us-east-1.amazonaws.com/test-media-backups-123456789012-us-east-1/restic/" &&
      strcontains(kubernetes_config_map_v1.runtime.data.credentials, "credential_process = /usr/local/bin/aws_signing_helper credential-process") &&
      !strcontains(kubernetes_config_map_v1.runtime.data.credentials, "aws_access_key_id") &&
      !strcontains(kubernetes_config_map_v1.runtime.data.credentials, "aws_secret_access_key")
    )
    error_message = "Publish the declared file-based runtime contract without static AWS keys."
  }
}

run "rejects_wildcard_certificate" {
  command = plan
  variables {
    certificate_common_name = "media-*"
  }
  expect_failures = [var.certificate_common_name]
}

run "rejects_invalid_namespace" {
  command = plan
  variables {
    namespace = "media/other"
  }
  expect_failures = [var.namespace]
}

run "rejects_runtime_provider_wrong_account" {
  command = plan
  override_data {
    target = data.aws_caller_identity.runtime
    values = { account_id = "999999999999" }
  }
  expect_failures = [aws_ssm_parameter.runtime]
}

run "rejects_runtime_provider_wrong_region" {
  command = plan
  override_data {
    target = data.aws_region.runtime
    values = { region = "us-east-1" }
  }
  expect_failures = [aws_ssm_parameter.runtime]
}
