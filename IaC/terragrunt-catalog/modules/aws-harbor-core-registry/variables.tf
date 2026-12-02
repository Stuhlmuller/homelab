variable "account_id" {
  type        = string
  description = "AWS account authorized to own the Harbor Core repository and GitHub OIDC provider."

  validation {
    condition     = can(regex("^[0-9]{12}$", var.account_id))
    error_message = "The AWS account ID must be 12 digits."
  }
}

variable "parameter_kms_key_id" {
  type        = string
  description = "KMS key alias or ARN for the runtime pull credential in SSM."
}

variable "tags" {
  type        = map(string)
  description = "Repository ownership and purpose tags."
}
