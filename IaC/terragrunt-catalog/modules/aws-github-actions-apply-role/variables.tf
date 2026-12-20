variable "apply_role_name" {
  description = "Existing GitHub Actions role that runs trusted homelab Terragrunt plans and applies."
  type        = string

  validation {
    condition     = can(regex("^[A-Za-z0-9+=,.@_-]{1,64}$", var.apply_role_name))
    error_message = "apply_role_name must be a valid IAM role name."
  }
}

variable "policy_name" {
  description = "Name of the operator-managed policy attached to the GitHub Actions apply role."
  type        = string

  validation {
    condition     = can(regex("^[A-Za-z0-9+=,.@_-]{1,128}$", var.policy_name))
    error_message = "policy_name must be a valid IAM policy name."
  }
}

variable "tags" {
  description = "Tags applied to the operator-managed IAM policy."
  type        = map(string)
  default     = {}
}
