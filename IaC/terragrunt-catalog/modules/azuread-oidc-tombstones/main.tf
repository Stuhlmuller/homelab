provider "aws" {
  region = var.aws_region
}

# The provider remains in scope to retire the application and password in state.
provider "azuread" {}

resource "aws_ssm_parameter" "sso" {
  for_each = var.sso_parameters

  region      = var.aws_region
  name        = each.key
  description = each.value.description
  type        = "SecureString"
  value       = "REPLACE_ME"
  key_id      = var.parameter_kms_key_id
  tier        = "Standard"
  tags        = var.parameter_tags

  lifecycle {
    ignore_changes = [value]
  }
}
