locals {
  bucket_arn     = "arn:aws:s3:::${var.bucket_name}"
  kms_alias      = "arn:aws:kms:${var.aws_region}:${var.expected_account_id}:alias/aws/s3"
  object_prefix  = "restic/"
  ca_common_name = "${var.name}-ca"
  repository     = "s3:s3.${var.aws_region}.amazonaws.com/${var.bucket_name}/${local.object_prefix}"
}
