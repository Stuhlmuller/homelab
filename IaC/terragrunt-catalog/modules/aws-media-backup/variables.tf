variable "bucket_name" {
  description = "Dedicated bucket, ending with the expected account and region."
  type        = string
  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", var.bucket_name))
    error_message = "Use a 3-63 character lowercase, hyphenated S3 bucket name."
  }
}

variable "expected_account_id" {
  description = "AWS account authorized to own the backup and workload identity."
  type        = string
  validation {
    condition     = can(regex("^[0-9]{12}$", var.expected_account_id))
    error_message = "The expected owner must be a 12-digit AWS account ID."
  }
}

variable "aws_region" {
  description = "Explicit region for the bucket, KMS key, and Roles Anywhere resources."
  type        = string
  default     = "us-east-1"
  validation {
    condition     = can(regex("^[a-z]{2}(-[a-z]+)+-[0-9]+$", var.aws_region))
    error_message = "Provide a regional AWS identifier."
  }
}

variable "name" {
  description = "Resource and Kubernetes object name prefix."
  type        = string
  default     = "homelab-media-backup"
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,39}$", var.name))
    error_message = "Use a 2-40 character lowercase resource name."
  }
}

variable "namespace" {
  description = "Existing Kubernetes namespace for runtime config and GitOps-managed ExternalSecret targets."
  type        = string
  default     = "media"
  validation {
    condition     = can(regex("^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$", var.namespace))
    error_message = "Provide a valid Kubernetes namespace name."
  }
}

variable "certificate_common_name" {
  description = "Exact dedicated workload certificate CN permitted to authenticate."
  type        = string
  default     = "media-restic"
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,62}$", var.certificate_common_name))
    error_message = "Use an exact 2-63 character workload CN without wildcards."
  }
}

variable "tags" {
  description = "Repository ownership and purpose tags."
  type        = map(string)
}
