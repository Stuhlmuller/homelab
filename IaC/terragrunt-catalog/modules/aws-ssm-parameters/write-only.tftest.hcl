mock_provider "aws" {}

variables {
  aws_region = "us-west-2"
  kms_key_id = "alias/homelab-test"
  tags       = {}
}

run "write_only_placeholder" {
  command = plan

  variables {
    parameters = {
      "/homelab/test/credential" = {
        description = "Test write-only credential."
        write_only  = { version = 1 }
      }
      "/homelab/test/legacy" = {
        description = "Test existing placeholder."
      }
    }
  }

  assert {
    condition = (
      aws_ssm_parameter.this["/homelab/test/credential"].value_wo_version == 1 &&
      aws_ssm_parameter.this["/homelab/test/legacy"].value_wo_version == null
    )
    error_message = "Only explicitly versioned parameters can use write-only values."
  }
}

run "reject_copy_onto_source" {
  command = plan

  variables {
    parameters = {
      "/homelab/test/credential" = {
        description = "Invalid self-transfer."
        write_only = {
          version          = 1
          source_parameter = "/homelab/test/credential"
        }
      }
    }
  }

  expect_failures = [var.parameters]
}
