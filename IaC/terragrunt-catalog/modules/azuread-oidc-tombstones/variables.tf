variable "aws_region" {
  type = string
}

variable "parameter_kms_key_id" {
  type = string
}

variable "parameter_tags" {
  type = map(string)
}

variable "sso_parameters" {
  type = map(object({
    description = string
  }))
}
