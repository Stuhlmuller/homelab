unit "aws_ssm_parameters" {
  source                  = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/units/live/aws-ssm-parameters"
  path                    = "aws-ssm-parameters"
  no_dot_terragrunt_stack = true
  values = {
    identity_parameters = {
      "/homelab/openclaw/matrix-access-token" = {
        description   = "Non-admin Synapse device token for paired OpenClaw direct messages."
        initial_value = "REPLACE_ME"
      }
      "/homelab/openclaw/telegram-bot-token" = {
        description   = "BotFather token for paired OpenClaw direct messages."
        initial_value = "REPLACE_ME"
      }
      "/homelab/shelfmark/smtp-password" = {
        description   = "Shelfmark outbound mail credential for ebook delivery."
        initial_value = "REPLACE_ME"
      }
      "/homelab/shelfmark/backup-recipient" = {
        description   = "Public CMS encryption certificate for Shelfmark database snapshots."
        initial_value = "REPLACE_ME"
      }
      "/homelab/shelfmark/backup-signer" = {
        description   = "Dedicated CMS signing certificate and private key for Shelfmark database snapshots."
        initial_value = "REPLACE_ME"
      }
      "/homelab/shelfmark/prowlarr-api-key" = {
        description   = "Prowlarr API key for Shelfmark ebook searches."
        initial_value = "REPLACE_ME"
      }
      "/homelab/shelfmark/hardcover-api-token" = {
        description   = "Hardcover API token for Shelfmark metadata searches and EPUB requests."
        initial_value = "REPLACE_ME"
      }
      "/homelab/shelfmark/deluge-web-password" = {
        description   = "Deluge Web UI password for Shelfmark torrent submissions."
        initial_value = "REPLACE_ME"
      }
      "/homelab/harbor/proxy-dhi-scan-password" = {
        description = "Project-scoped Harbor DHI proxy artifact report read credential."
        generated = {
          length  = 32
          special = false
          prefix  = "Aa1"
        }
      }
      "/homelab/harbor/proxy-dhi-pull-password" = {
        description = "Project-scoped Harbor DHI proxy repository pull credential."
        generated = {
          length  = 32
          special = false
          prefix  = "Aa1"
        }
      }
      "/homelab/harbor/proxy-codeberg-pull-password" = {
        description = "Read-only Harbor robot credential for the private Codeberg proxy cache."
        generated = {
          length  = 32
          special = false
          prefix  = "Aa1"
        }
      }
      "/homelab/harbor/proxy-k8s-pull-password" = {
        description = "Read-only Harbor robot credential for the private Kubernetes registry proxy cache."
        generated = {
          length  = 32
          special = false
          prefix  = "Aa1"
        }
      }
      "/homelab/pocket-id/encryption-key" = {
        description = "Pocket ID persistent encryption key material. Retain with database recovery points."
        generated = {
          length  = 48
          special = false
        }
      }
      "/homelab/pocket-id/postgres-admin-password" = {
        description = "Pocket ID PostgreSQL bootstrap owner only."
        generated = {
          length  = 40
          special = false
        }
      }
      "/homelab/pocket-id/postgres-app-password" = {
        description = "Pocket ID dedicated PostgreSQL application role."
        generated = {
          length  = 40
          special = false
        }
      }
    }
  }
}

unit "kubernetes_node_labels" {
  source                  = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/units/live/kubernetes-node-labels"
  path                    = "kubernetes-node-labels"
  no_dot_terragrunt_stack = true
  # The protected change filter excludes catalog-only edits.
  values = {
    host_egress_workers       = ["zimaboard-0", "zimaboard-1", "zimaboard-2"]
    control_plane_host_egress = true
  }
}

unit "kubernetes_secrets_external_secrets_aws_ssm_auth" {
  source                  = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/units/live/kubernetes-secrets/external-secrets-aws-ssm-auth"
  path                    = "kubernetes-secrets/external-secrets-aws-ssm-auth"
  no_dot_terragrunt_stack = true
}
