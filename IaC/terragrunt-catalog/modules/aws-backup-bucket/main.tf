data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

data "aws_kms_key" "recovery" {
  count  = var.recovery_role_arn == null ? 0 : 1
  key_id = local.kms_alias
}

locals {
  bucket_arn = "arn:aws:s3:::${var.bucket_name}"
  kms_alias  = "arn:aws:kms:${var.aws_region}:${var.expected_account_id}:alias/aws/s3"
}

resource "aws_s3_bucket" "backup" {
  # checkov:skip=CKV_AWS_18:Access logging needs a separately owned log destination; none is declared in this change.
  # checkov:skip=CKV_AWS_144:This dedicated offsite copy has no second replication region or destination selected.
  # checkov:skip=CKV2_AWS_62:No event consumer is declared; publication and verification remain a separate operator workflow.
  bucket        = var.bucket_name
  force_destroy = false
  tags          = var.tags

  lifecycle {
    prevent_destroy = true

    precondition {
      condition     = data.aws_caller_identity.current.account_id == var.expected_account_id
      error_message = "The active AWS credentials do not belong to the declared backup owner."
    }

    precondition {
      condition     = data.aws_region.current.region == var.aws_region
      error_message = "The AWS provider region differs from the declared backup region."
    }

    precondition {
      condition     = endswith(var.bucket_name, "-${var.expected_account_id}-${var.aws_region}")
      error_message = "The dedicated bucket name must end with its declared account and region."
    }
  }
}

resource "aws_s3_bucket_ownership_controls" "backup" {
  bucket = aws_s3_bucket.backup.id
  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

resource "aws_s3_bucket_public_access_block" "backup" {
  bucket                  = aws_s3_bucket.backup.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "backup" {
  bucket                = aws_s3_bucket.backup.id
  expected_bucket_owner = var.expected_account_id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "backup" {
  bucket                = aws_s3_bucket.backup.id
  expected_bucket_owner = var.expected_account_id
  rule {
    blocked_encryption_types = ["SSE-C"]
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = local.kms_alias
    }
    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_policy" "backup" {
  bucket = aws_s3_bucket.backup.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = concat([{
      Sid       = "DenyInsecureTransport"
      Effect    = "Deny"
      Principal = "*"
      Action    = "s3:*"
      Resource  = [local.bucket_arn, "${local.bucket_arn}/*"]
      Condition = { Bool = { "aws:SecureTransport" = "false" } }
      }, {
      Sid       = "DenyBackupUploads"
      Effect    = "Deny"
      Principal = "*"
      Action    = var.recovery_role_arn == null ? ["s3:PutObject", "s3:ReplicateObject"] : ["s3:ReplicateObject"]
      Resource  = "${local.bucket_arn}/*"
      }], [for statement in [{
        Sid         = "DenyOtherUploads"
        Effect      = "Deny"
        Principal   = "*"
        Action      = "s3:PutObject"
        NotResource = [for app in ["affine", "immich-valkey"] : "${local.bucket_arn}/applications/${app}/*.gpg"]
        }, {
        Sid       = "DenyUnconditionalWrites"
        Effect    = "Deny"
        Principal = "*"
        Action    = "s3:PutObject"
        Resource  = "${local.bucket_arn}/*"
        Condition = { Null = { "s3:if-none-match" = "true" } }
      }] : statement if var.recovery_role_arn != null], [for key, value in {
      "aws:PrincipalArn"                               = var.recovery_role_arn
      "s3:x-amz-server-side-encryption"                = "aws:kms"
      "s3:x-amz-server-side-encryption-aws-kms-key-id" = one(data.aws_kms_key.recovery[*].arn)
      } : {
      Effect    = "Deny"
      Principal = "*"
      Action    = "s3:PutObject"
      Resource  = "${local.bucket_arn}/*"
      Condition = { StringNotEquals = { (key) = value } }
    } if var.recovery_role_arn != null])
  })
  depends_on = [aws_s3_bucket_public_access_block.backup]
}

resource "aws_s3_bucket_lifecycle_configuration" "backup" {
  bucket                = aws_s3_bucket.backup.id
  expected_bucket_owner = var.expected_account_id
  rule {
    id     = "abort-incomplete-multipart-uploads"
    status = "Enabled"
    filter {}
    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }
  dynamic "rule" {
    for_each = var.tier_application_archives ? toset(["openclaw-enterprise/legacy/", "applications/prometheus-tsdb/"]) : toset([])
    content {
      id     = "instant-retrieval-${replace(trimsuffix(rule.value, "/"), "/", "-")}"
      status = "Enabled"
      filter {
        and {
          prefix                   = rule.value
          object_size_greater_than = 104857600
        }
      }
      transition {
        days          = 30
        storage_class = "GLACIER_IR"
      }
    }
  }
  depends_on = [aws_s3_bucket_versioning.backup]
}
