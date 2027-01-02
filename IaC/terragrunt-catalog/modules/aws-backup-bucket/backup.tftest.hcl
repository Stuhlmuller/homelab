# Plan-only tests use dummy credentials and override every identity read.
provider "aws" {
  region                      = "us-east-1"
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
  target = data.aws_region.current
  values = { region = "us-east-1" }
}

variables {
  bucket_name         = "test-etcd-backups-123456789012-us-east-1"
  expected_account_id = "123456789012"
  aws_region          = "us-east-1"
  tags                = { Project = "test" }
}

run "retains_completed_backups" {
  command = plan

  assert {
    condition = (
      !aws_s3_bucket.backup.force_destroy &&
      aws_s3_bucket_versioning.backup.versioning_configuration[0].status == "Enabled" &&
      length(aws_s3_bucket_lifecycle_configuration.backup.rule) == 1 &&
      alltrue([for rule in aws_s3_bucket_lifecycle_configuration.backup.rule :
        length(rule.expiration) == 0 &&
        length(rule.noncurrent_version_expiration) == 0 &&
        length(rule.transition) == 0 &&
        length(rule.noncurrent_version_transition) == 0 &&
        rule.abort_incomplete_multipart_upload[0].days_after_initiation == 7
      ])
    )
    error_message = "Completed backup versions must survive; only incomplete multipart uploads may expire."
  }

  assert {
    condition = (
      aws_s3_bucket_ownership_controls.backup.rule[0].object_ownership == "BucketOwnerEnforced" &&
      aws_s3_bucket_public_access_block.backup.block_public_acls &&
      aws_s3_bucket_public_access_block.backup.block_public_policy &&
      aws_s3_bucket_public_access_block.backup.ignore_public_acls &&
      aws_s3_bucket_public_access_block.backup.restrict_public_buckets &&
      alltrue([for rule in aws_s3_bucket_server_side_encryption_configuration.backup.rule :
        rule.apply_server_side_encryption_by_default[0].sse_algorithm == "aws:kms" &&
        rule.apply_server_side_encryption_by_default[0].kms_master_key_id == "arn:aws:kms:us-east-1:123456789012:alias/aws/s3" &&
        rule.bucket_key_enabled
      ])
    )
    error_message = "The bucket must remain private, owner-enforced, and encrypted with the declared account's regional S3 key."
  }

  assert {
    condition = jsondecode(aws_s3_bucket_policy.backup.policy) == {
      Version = "2012-10-17"
      Statement = [{
        Sid       = "DenyInsecureTransport"
        Effect    = "Deny"
        Principal = "*"
        Action    = "s3:*"
        Resource  = ["arn:aws:s3:::test-etcd-backups-123456789012-us-east-1", "arn:aws:s3:::test-etcd-backups-123456789012-us-east-1/*"]
        Condition = { Bool = { "aws:SecureTransport" = "false" } }
        }, {
        Sid       = "DenyBackupUploads"
        Effect    = "Deny"
        Principal = "*"
        Action    = ["s3:PutObject", "s3:ReplicateObject"]
        Resource  = "arn:aws:s3:::test-etcd-backups-123456789012-us-east-1/*"
      }]
    }
    error_message = "Deny insecure transport and all direct and replicated backup uploads."
  }
}

run "rejects_wrong_identity" {
  command = plan
  override_data {
    target = data.aws_caller_identity.current
    values = { account_id = "999999999999" }
  }
  expect_failures = [aws_s3_bucket.backup]
}

run "rejects_wrong_provider_region" {
  command = plan
  override_data {
    target = data.aws_region.current
    values = { region = "us-west-2" }
  }
  expect_failures = [aws_s3_bucket.backup]
}

run "rejects_shared_bucket_name" {
  command = plan
  variables {
    bucket_name = "existing-shared-state-bucket"
  }
  expect_failures = [aws_s3_bucket.backup]
}

run "instant_retrieval_preserves_versions" {
  command = plan
  variables {
    tier_application_archives = true
  }
  assert {
    condition = (
      length(aws_s3_bucket_lifecycle_configuration.backup.rule) == 3 &&
      toset([for r in aws_s3_bucket_lifecycle_configuration.backup.rule :
        r.filter[0].and[0].prefix if length(r.transition) > 0
      ]) == toset(["openclaw-enterprise/legacy/", "applications/prometheus-tsdb/"]) &&
      alltrue([for r in aws_s3_bucket_lifecycle_configuration.backup.rule :
        length(r.expiration) == 0 && length(r.noncurrent_version_expiration) == 0 &&
        length(r.noncurrent_version_transition) == 0 &&
        (length(r.transition) == 0 ? r.abort_incomplete_multipart_upload[0].days_after_initiation == 7 : (
          r.filter[0].and[0].object_size_greater_than == 104857600 &&
          one(r.transition).days == 30 && one(r.transition).storage_class == "GLACIER_IR"
        ))
      ])
    )
    error_message = "Tier only large cold archives and retain every completed version."
  }
}

run "scoped_recovery_uploads" {
  override_data {
    target = data.aws_kms_key.recovery
    values = { arn = "arn:aws:kms:us-east-1:123456789012:key/12345678-1234-1234-1234-123456789012" }
  }

  command = plan

  variables {
    bucket_name       = "test-application-backups-123456789012-us-east-1"
    recovery_role_arn = "arn:aws:iam::123456789012:role/recovery"
  }

  assert {
    condition = (
      length(jsondecode(aws_s3_bucket_policy.backup.policy).Statement) == 7 &&
      alltrue([for s in jsondecode(aws_s3_bucket_policy.backup.policy).Statement : s.Effect == "Deny" && s.Principal == "*"]) &&
      jsondecode(aws_s3_bucket_policy.backup.policy).Statement[1].Action == ["s3:ReplicateObject"] &&
      jsondecode(aws_s3_bucket_policy.backup.policy).Statement[2].NotResource == [
        "arn:aws:s3:::test-application-backups-123456789012-us-east-1/applications/affine/*.gpg",
        "arn:aws:s3:::test-application-backups-123456789012-us-east-1/applications/immich-valkey/*.gpg"
      ] &&
      jsondecode(aws_s3_bucket_policy.backup.policy).Statement[3].Condition.Null["s3:if-none-match"] == "true" &&
      merge([for s in slice(jsondecode(aws_s3_bucket_policy.backup.policy).Statement, 4, 7) : s.Condition.StringNotEquals]...) == {
        "aws:PrincipalArn"                               = var.recovery_role_arn
        "s3:x-amz-server-side-encryption"                = "aws:kms"
        "s3:x-amz-server-side-encryption-aws-kms-key-id" = "arn:aws:kms:us-east-1:123456789012:key/12345678-1234-1234-1234-123456789012"
      }
    )
    error_message = "Only the operator can create encrypted recovery objects in the two approved paths."
  }
}
