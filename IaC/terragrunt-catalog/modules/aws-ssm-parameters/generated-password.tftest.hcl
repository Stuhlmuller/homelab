mock_provider "aws" {
  mock_resource "aws_iam_policy" {
    defaults = {
      arn = "arn:aws:iam::000000000000:policy/reader-fixture"
    }
  }

  mock_data "aws_iam_policy_document" {
    defaults = {
      json = <<-JSON
        {
          "Version": "2012-10-17",
          "Statement": [{
            "Effect": "Allow",
            "Action": "ssm:GetParameter",
            "Resource": "arn:aws:ssm:us-west-2:000000000000:parameter/homelab/fixture"
          }]
        }
      JSON
    }
  }
}

variables {
  aws_region = "us-west-2"
  kms_key_id = "alias/test"
  parameters = {
    "/homelab/adguard/admin-password" = {
      description   = "AdGuard administrator credential fixture."
      reader_access = true
      generated = {
        length  = 32
        special = false
      }
    }
    "/homelab/test/code" = {
      description = "Numeric verification code."
      generated = {
        length  = 6
        lower   = false
        special = false
        upper   = false
      }
    }
    "/homelab/test/password" = {
      description = "Default password."
      generated   = {}
    }
  }
}

run "numeric_code_preserves_password_defaults" {
  command = plan

  assert {
    condition = (
      random_password.generated["/homelab/test/code"].length == 6 &&
      random_password.generated["/homelab/test/code"].numeric &&
      !random_password.generated["/homelab/test/code"].lower &&
      !random_password.generated["/homelab/test/code"].upper &&
      !random_password.generated["/homelab/test/code"].special
    )
    error_message = "Verification codes must contain exactly six digits."
  }

  assert {
    condition = (
      random_password.generated["/homelab/test/password"].length == 48 &&
      random_password.generated["/homelab/test/password"].numeric &&
      random_password.generated["/homelab/test/password"].lower &&
      random_password.generated["/homelab/test/password"].upper &&
      !random_password.generated["/homelab/test/password"].special
    )
    error_message = "Existing password character classes and length must remain unchanged."
  }
}

run "adguard_bcrypt_credential_and_exact_reader" {
  command = plan

  assert {
    condition = (
      random_password.generated["/homelab/adguard/admin-password"].length == 32 &&
      random_password.generated["/homelab/adguard/admin-password"].lower &&
      random_password.generated["/homelab/adguard/admin-password"].upper &&
      random_password.generated["/homelab/adguard/admin-password"].numeric &&
      !random_password.generated["/homelab/adguard/admin-password"].special &&
      var.parameters["/homelab/adguard/admin-password"].generated.prefix == "" &&
      aws_ssm_parameter.generated["/homelab/adguard/admin-password"].type == "SecureString"
    )
    error_message = "AdGuard requires a generated 32-byte ASCII credential below bcrypt's 72-byte limit, stored only as SecureString."
  }

  assert {
    condition = local.parameter_reader_names == toset([
      "/homelab/adguard/admin-password", "/homelab/test/code", "/homelab/test/password",
    ])
    error_message = "The reader grant must contain exact declared parameter names, with no wildcard or unrelated addition."
  }
}

run "reader_revocation_keeps_other_policy_membership" {
  command = plan

  variables {
    parameter_reader_iam_user_names   = ["reader-fixture"]
    additional_parameter_reader_names = ["/homelab/fixture/secret-04"]
    retired_reader_names              = ["/homelab/fixture/secret-05"]
    parameters = {
      for index in range(28) : format("/homelab/fixture/secret-%02d", index) => {
        description         = "Managed parameter fixture."
        reader_access       = index != 4
        reserve_reader_slot = index == 4
      } if index != 5
    }
  }

  assert {
    condition = local.parameter_reader_policy_chunks == tomap({
      "00" = [for index in range(25) : format("/homelab/fixture/secret-%02d", index) if !contains([4, 5], index)]
      "01" = [for index in range(25, 28) : format("/homelab/fixture/secret-%02d", index)]
    })
    error_message = "Revocation must remove only the retired grant while preserving every other grant in its original policy."
  }
}

run "reader_slot_requires_revoked_access" {
  command = plan

  variables {
    parameters = {
      "/homelab/fixture/active" = {
        description         = "This fixture still grants reads."
        reader_access       = true
        reserve_reader_slot = true
      }
    }
  }

  expect_failures = [var.parameters]
}
