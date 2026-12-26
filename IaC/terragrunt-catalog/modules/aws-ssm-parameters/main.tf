data "aws_caller_identity" "current" {}

data "aws_kms_key" "existing" {
  key_id = var.kms_key_id
}

locals {
  # Keep the position of a retired grant so removing it never moves existing
  # permissions between managed policies. Reserved names cannot grant reads.
  reserved_reader_names = setunion(var.retired_reader_names, toset([
    for name, parameter in var.parameters : name if parameter.reserve_reader_slot
  ]))
  parameter_reader_names = setsubtract(setunion(toset([
    for name, parameter in var.parameters : name if parameter.reader_access
  ]), var.additional_parameter_reader_names), local.reserved_reader_names)
  reader_slots = chunklist(sort(tolist(setunion(local.parameter_reader_names, local.reserved_reader_names))), 25)
  reader_grants = [
    for names in local.reader_slots : [for name in names : name if contains(local.parameter_reader_names, name)]
  ]
  parameter_reader_policy_chunks = length(var.parameter_reader_iam_user_names) > 0 ? {
    for index, names in local.reader_grants : format("%02d", index) => names
    if length(names) > 0
  } : {}
  external_parameters = {
    for name, parameter in var.parameters :
    name => parameter
    if try(parameter.generated, null) == null
  }
  generated_parameters = {
    for name, parameter in var.parameters :
    name => parameter
    if try(parameter.generated, null) != null
  }
  random_generated_parameters = {
    for name, parameter in local.generated_parameters :
    name => parameter
    if try(parameter.generated.source_parameter, null) == null && try(parameter.generated.kind, "password") == "password"
  }
  hex_generated_parameters = {
    for name, parameter in local.generated_parameters :
    name => parameter
    if try(parameter.generated.source_parameter, null) == null && try(parameter.generated.kind, "password") == "hex"
  }
  private_key_generated_parameters = {
    for name, parameter in local.generated_parameters :
    name => parameter
    if try(parameter.generated.source_parameter, null) == null && contains(["ecdsa_private_key", "rsa_private_key"], try(parameter.generated.kind, "password"))
  }
  sourced_generated_parameters = {
    for name, parameter in local.generated_parameters :
    name => parameter
    if try(parameter.generated.source_parameter, null) != null
  }
  random_generated_values = {
    for name, parameter in local.random_generated_parameters :
    name => "${try(parameter.generated.prefix, "")}${random_password.generated[name].result}"
  }
  private_key_generated_values = {
    for name, parameter in local.private_key_generated_parameters :
    name => tls_private_key.generated[name].private_key_pem
  }
  hex_generated_values = {
    for name, parameter in local.hex_generated_parameters :
    name => random_id.generated[name].hex
  }
  direct_generated_values = merge(
    local.random_generated_values,
    local.private_key_generated_values,
    local.hex_generated_values,
  )
  generated_values = merge(
    local.direct_generated_values,
    {
      for name, parameter in local.sourced_generated_parameters :
      name => local.direct_generated_values[parameter.generated.source_parameter]
    }
  )
}

resource "random_password" "generated" {
  for_each = local.random_generated_parameters

  length           = each.value.generated.length
  lower            = each.value.generated.lower
  override_special = each.value.generated.override_special
  special          = each.value.generated.special
  upper            = each.value.generated.upper
}

resource "random_id" "generated" {
  for_each = local.hex_generated_parameters

  byte_length = each.value.generated.length
}

resource "tls_private_key" "generated" {
  for_each = local.private_key_generated_parameters

  algorithm   = each.value.generated.kind == "rsa_private_key" ? "RSA" : "ECDSA"
  ecdsa_curve = each.value.generated.kind == "rsa_private_key" ? null : "P256"
  rsa_bits    = each.value.generated.kind == "rsa_private_key" ? 2048 : null
}

ephemeral "aws_ssm_parameter" "transfer_source" {
  for_each = {
    for name, parameter in local.external_parameters : name => parameter.write_only.source_parameter
    if try(parameter.write_only.source_parameter, null) != null
  }

  arn             = "arn:aws:ssm:${var.aws_region}:${data.aws_caller_identity.current.account_id}:parameter/${trimprefix(each.value, "/")}"
  with_decryption = true

  lifecycle {
    postcondition {
      condition     = trimspace(self.value) != "" && trimspace(self.value) != "REPLACE_ME"
      error_message = "The SSM transfer source is empty or still set to the placeholder value."
    }
  }
}

resource "aws_ssm_parameter" "this" {
  for_each   = local.external_parameters
  depends_on = [aws_iam_group_policy.parameter_reader]

  region      = var.aws_region
  name        = each.key
  description = each.value.description
  type        = "SecureString"
  value       = each.value.write_only == null ? sensitive(each.value.initial_value) : null

  value_wo = each.value.write_only != null ? sensitive(
    try(ephemeral.aws_ssm_parameter.transfer_source[each.key].value, each.value.initial_value)
  ) : null
  value_wo_version = try(each.value.write_only.version, null)
  key_id           = var.kms_key_id
  tier             = each.value.tier
  tags             = var.tags

  lifecycle {
    create_before_destroy = true

    ignore_changes = [
      value,
    ]
  }
}

resource "aws_ssm_parameter" "generated" {
  for_each   = local.generated_parameters
  depends_on = [aws_iam_group_policy.parameter_reader]

  region      = var.aws_region
  name        = each.key
  description = each.value.description
  type        = "SecureString"
  value       = sensitive(local.generated_values[each.key])
  key_id      = var.kms_key_id
  tier        = each.value.tier
  tags        = var.tags

  lifecycle {
    create_before_destroy = true
  }
}
