locals {
  workload_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "InspectBackupBucket"
        Effect = "Allow"
        # S3 needs unconditional ListBucket on this dedicated bucket to return
        # 404 for absent objects. A prefix condition instead yields 403 when
        # Restic probes config, preventing native repository initialization.
        Action   = ["s3:ListBucket", "s3:GetBucketLocation", "s3:GetBucketVersioning", "s3:GetEncryptionConfiguration"]
        Resource = local.bucket_arn
      },
      {
        Sid       = "ListRepository"
        Effect    = "Allow"
        Action    = ["s3:ListBucketVersions", "s3:ListBucketMultipartUploads"]
        Resource  = local.bucket_arn
        Condition = { StringLike = { "s3:prefix" = "${local.object_prefix}*" } }
      },
      {
        Sid      = "ReadRepositoryAndManageUploads"
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:GetObjectVersion", "s3:AbortMultipartUpload", "s3:ListMultipartUploadParts"]
        Resource = "${local.bucket_arn}/${local.object_prefix}*"
      },
      {
        Sid       = "WriteEncryptedRepository"
        Effect    = "Allow"
        Action    = ["s3:PutObject"]
        Resource  = "${local.bucket_arn}/${local.object_prefix}*"
        Condition = { StringEqualsIfExists = { "s3:x-amz-server-side-encryption" = "aws:kms" } }
      },
      {
        Sid      = "ReleaseRepositoryLocks"
        Effect   = "Allow"
        Action   = ["s3:DeleteObject"]
        Resource = "${local.bucket_arn}/${local.object_prefix}locks/*"
      },
      {
        Sid         = "DenyDeletingRetainedObjects"
        Effect      = "Deny"
        Action      = ["s3:DeleteObject"]
        NotResource = "${local.bucket_arn}/${local.object_prefix}locks/*"
      },
      {
        Sid      = "DenyDeletingVersions"
        Effect   = "Deny"
        Action   = ["s3:DeleteObjectVersion"]
        Resource = "*"
      },
      {
        Sid      = "UseOnlyBackupBucketKey"
        Effect   = "Allow"
        Action   = ["kms:GenerateDataKey", "kms:Decrypt"]
        Resource = "arn:aws:kms:${var.aws_region}:${var.expected_account_id}:key/*"
        Condition = {
          "ForAnyValue:StringEquals" = { "kms:ResourceAliases" = "alias/aws/s3" }
          StringEquals = {
            "kms:ViaService"                   = "s3.${var.aws_region}.amazonaws.com"
            "kms:EncryptionContext:aws:s3:arn" = local.bucket_arn
          }
        }
      },
    ]
  })
}

resource "tls_private_key" "ca" {
  algorithm   = "ECDSA"
  ecdsa_curve = "P256"
  lifecycle {
    prevent_destroy = true
  }
}

resource "tls_self_signed_cert" "ca" {
  private_key_pem       = tls_private_key.ca.private_key_pem
  is_ca_certificate     = true
  validity_period_hours = 87600
  early_renewal_hours   = 720
  allowed_uses          = ["cert_signing", "crl_signing", "digital_signature"]
  subject {
    common_name = local.ca_common_name
  }
  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_rolesanywhere_trust_anchor" "backup" {
  name    = var.name
  enabled = true
  source {
    source_type = "CERTIFICATE_BUNDLE"
    source_data {
      x509_certificate_data = tls_self_signed_cert.ca.cert_pem
    }
  }
  tags = var.tags
  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_iam_policy" "boundary" {
  name        = "${var.name}-boundary"
  description = "Caps Restic access at its own repository and prohibits deleting retained backups."
  policy      = local.workload_policy
  tags        = var.tags
}

resource "aws_iam_role" "backup" {
  name                 = var.name
  max_session_duration = 3600
  permissions_boundary = aws_iam_policy.boundary.arn
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "rolesanywhere.amazonaws.com" }
      Action    = ["sts:AssumeRole", "sts:TagSession", "sts:SetSourceIdentity"]
      Condition = {
        ArnEquals = { "aws:SourceArn" = aws_rolesanywhere_trust_anchor.backup.arn }
        StringEquals = {
          "aws:SourceAccount"               = var.expected_account_id
          "aws:PrincipalTag/x509Subject/CN" = var.certificate_common_name
          "aws:PrincipalTag/x509Issuer/CN"  = local.ca_common_name
        }
      }
    }]
  })
  tags = var.tags
  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_iam_role_policy" "backup" {
  name   = "repository-backup"
  role   = aws_iam_role.backup.id
  policy = local.workload_policy
}

resource "aws_rolesanywhere_profile" "backup" {
  name                     = var.name
  enabled                  = true
  duration_seconds         = 3600
  accept_role_session_name = false
  role_arns                = [aws_iam_role.backup.arn]
  tags                     = var.tags
}
