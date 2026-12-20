terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
      version = "6.49.0"
    }
  }
}
provider "aws" {
  region = "us-east-1"
  access_key = "fixture"
  secret_key = "fixture"
  skip_credentials_validation = true
  skip_requesting_account_id = true
  skip_metadata_api_check = true
  skip_region_validation = true
}
variable "rotation" {
  type = bool
}
resource "aws_kms_key" "fixture" {
  enable_key_rotation = var.rotation
  deletion_window_in_days = 30
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = { AWS = "arn:aws:iam::123456789012:root" }
      Action = "kms:*"
      Resource = "*"
    }]
  })
}

terraform {
  encryption {
    key_provider "aws_kms" "main" {
      kms_key_id = "alias/homelab-opentofu"
      region     = "us-east-1"
      key_spec   = "AES_256"
    }
    method "aes_gcm" "main" {
      keys = key_provider.aws_kms.main
    }
    plan {
      method   = method.aes_gcm.main
      enforced = true
    }
  }
}
