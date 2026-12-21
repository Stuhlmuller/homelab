locals {
  bucket_arn     = "arn:aws:s3:::${var.bucket_name}"
  object_prefix  = "restic/"
  ca_common_name = "${var.name}-ca"
  repository     = "s3:s3.${var.aws_region}.amazonaws.com/${var.bucket_name}/${local.object_prefix}"
}
