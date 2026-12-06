mock_provider "aws" {}

variables {
  aws_region = "us-west-2"
  kms_key_id = "alias/test"
  parameters = {
    "/homelab/test/legacy-writer" = {
      description = "Legacy writer credential fixture."
      generated   = {}
    }
    "/homelab/test/shared-writer" = {
      description = "Shared writer credential fixture."
      generated = {
        source_parameter = "/homelab/test/legacy-writer"
      }
    }
  }
}

run "bootstrap_both_writer_parameters" {
  command = apply

  assert {
    condition = (
      length(random_password.generated) == 1 &&
      aws_ssm_parameter.generated["/homelab/test/shared-writer"].value ==
      aws_ssm_parameter.generated["/homelab/test/legacy-writer"].value
    )
    error_message = "Fresh installation must create both parameters from one generated writer password."
  }
}

run "rotate_writer_before_staging" {
  command = apply

  variables {
    parameters = {
      "/homelab/test/legacy-writer" = {
        description = "Legacy writer credential fixture."
        generated   = {}
      }
    }
  }

  plan_options {
    replace = [random_password.generated["/homelab/test/legacy-writer"]]
  }

  assert {
    condition     = toset(keys(aws_ssm_parameter.generated)) == toset(["/homelab/test/legacy-writer"])
    error_message = "The fixture must rotate only the legacy writer before staging."
  }
}

run "stage_existing_rotated_writer" {
  command = plan

  assert {
    condition = (
      length(random_password.generated) == 1 &&
      aws_ssm_parameter.generated["/homelab/test/shared-writer"].value ==
      aws_ssm_parameter.generated["/homelab/test/legacy-writer"].value
    )
    error_message = "Staging must use the already-known rotated writer without replacing its generator."
  }
}
