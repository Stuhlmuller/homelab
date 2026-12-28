include "root" {
  path   = find_in_parent_folders("root.hcl")
  expose = true
}

locals {
  root_config        = read_terragrunt_config(find_in_parent_folders("root.hcl"))
  aws_region         = local.root_config.locals.aws_region
  placeholder        = "REPLACE_ME"
  argocd_oidc_issuer = "https://login.microsoftonline.com/2aee152b-5281-40d0-8f4b-60faf40514ab/v2.0"
}

# The existing SSM state predates client-side encryption. Remove after an encrypted write.
remote_state = merge(include.root.remote_state, {
  encryption = jsondecode(
    lower(local.root_config.locals.project_name) == "homelab" && path_relative_to_include("root") == "homelab/us-west-2/shared/aws-ssm-parameters" ?
    jsonencode(merge(
      { for key, value in include.root.remote_state.encryption : key => value if key != "enforced" },
      { fallback = { method = "unencrypted" } }
    )) : jsonencode(include.root.remote_state.encryption)
  )
})

terraform {
  source = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/modules/aws-ssm-parameters"
}

generate "aws_provider" {
  path      = "aws-provider.tf"
  if_exists = "overwrite_terragrunt"
  contents  = <<EOF
provider "aws" {
  region = "${local.aws_region}"
}
EOF
}

inputs = {
  tags       = local.root_config.locals.default_tags
  aws_region = local.aws_region
  kms_key_id = local.root_config.locals.runtime_kms_key_id
  parameter_reader_iam_user_names = [
    "external-secrets_aws-ssm-auth",
  ]
  additional_parameter_reader_names = [
    "/homelab/tailscale/codex-cloud-signer/auth-key",
    "/homelab/tailscale/codex-cloud-signer/oauth-client-id",
    "/homelab/tailscale/codex-cloud-signer/oauth-client-secret",
    "/homelab/tailscale/codex-cloud-signer/webhook-secret",

    "/homelab/grafana/azuread/client-id",
    "/homelab/grafana/azuread/client-secret",
    "/homelab/grafana/azuread/auth-url",
    "/homelab/grafana/azuread/token-url",
    "/homelab/grafana/azuread/allowed-organizations",
    "/homelab/langfuse/s3-access-key-id",
    "/homelab/langfuse/s3-secret-access-key",
    "/homelab/harbor/dhi-pull-token",
    "/homelab/harbor/ecr-pull/access-key-id",
    "/homelab/harbor/ecr-pull/secret-access-key",
    "/homelab/litellm/bedrock-credentials",
    "/homelab/syncstorage/master-password",
    "/homelab/syncstorage/postgres-admin-password",
    "/homelab/syncstorage/postgres-app-password",
    "/homelab/syncstorage/restic-password",
  ]

  parameters = merge(values.identity_parameters, {
    "/homelab/adguard/admin-password" = {
      description   = "AdGuard Home administrator password; reconstruct config from Git and this retained credential."
      reader_access = true
      generated = {
        length  = 32
        special = false
      }
    }
    "/homelab/fleet/google-oauth" = {
      description   = "Dedicated Google OAuth Web client JSON for Fleet-managed XCreds Mac login; operator-only."
      initial_value = local.placeholder
      reader_access = false
    }
    "/homelab/mastodon/admin-password" = {
      description = "Mastodon initial owner password; bootstrap only, never overwrite an existing account."
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/mastodon/secret-key-base" = {
      description = "Mastodon stable secret-key-base; retain with database backups and never regenerate during restore."
      generated = {
        kind    = "hex"
        length  = 64
        special = false
      }
    }
    "/homelab/mastodon/encryption-primary-key" = {
      description = "Mastodon stable encryption-primary-key; retain with database backups and never regenerate during restore."
      generated = {
        kind    = "password"
        length  = 32
        special = false
      }
    }
    "/homelab/mastodon/encryption-deterministic-key" = {
      description = "Mastodon stable encryption-deterministic-key; retain with database backups and never regenerate during restore."
      generated = {
        kind    = "password"
        length  = 32
        special = false
      }
    }
    "/homelab/mastodon/encryption-salt" = {
      description = "Mastodon stable encryption-salt; retain with database backups and never regenerate during restore."
      generated = {
        kind    = "password"
        length  = 32
        special = false
      }
    }
    "/homelab/mastodon/vapid-private-key" = {
      description = "Mastodon stable vapid-private-key; retain with database backups and never regenerate during restore."
      generated = {
        kind    = "ecdsa_private_key"
        length  = 32
        special = false
      }
    }
    "/homelab/mastodon/smtp-password" = {
      description   = "Mastodon outbound email provider credential; inject through CI before activation."
      initial_value = local.placeholder
    }
    "/homelab/mastodon/postgres-password" = {
      description = "Mastodon PostgreSQL bootstrap administrator password; not an application credential."
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/mastodon/postgres-app-password" = {
      description = "Mastodon limited PostgreSQL application role password."
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/mastodon/redis-password" = {
      description = "Mastodon dedicated redis password."
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/fleet/mysql-password" = {
      description = "Fleet dedicated MySQL application password."
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/fleet/mysql-root-password" = {
      description = "Fleet MySQL administrator password, restricted to database initialization and recovery."
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/fleet/redis-password" = {
      description = "Fleet dedicated Redis authentication password."
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/fleet/server-private-key" = {
      description = "Fleet stable 32-byte server encryption key; retain with MySQL backups."
      generated = {
        length  = 32
        special = false
      }
    }
    "/homelab/fleet/admin-password" = {
      description = "Initial Fleet administrator password for first-run setup."
      generated = {
        length  = 40
        special = false
        prefix  = "Aa1!"
      }
    }
    "/homelab/harbor/admin-password" = {
      description = "Initial Harbor administrator password."
      generated = {
        length  = 32
        special = false
        prefix  = "Aa1"
      }
    }
    "/homelab/harbor/secret-key" = {
      description = "Harbor database credential encryption key; retain with database backups."
      generated = {
        length  = 16
        special = false
      }
    }
    "/homelab/harbor/core-secret" = {
      description = "Harbor core service authentication secret."
      generated = {
        length  = 16
        special = false
      }
    }
    "/homelab/harbor/xsrf-key" = {
      description = "Harbor core CSRF signing key."
      generated = {
        length  = 32
        special = false
      }
    }
    "/homelab/harbor/jobservice-secret" = {
      description = "Harbor jobservice authentication secret."
      generated = {
        length  = 16
        special = false
      }
    }
    "/homelab/harbor/registry-http-secret" = {
      description = "Harbor registry upload signing secret."
      generated = {
        length  = 16
        special = false
      }
    }
    "/homelab/harbor/registry-password" = {
      description = "Harbor internal registry controller credential."
      generated = {
        length  = 32
        special = false
      }
    }
    "/homelab/harbor/database-password" = {
      description = "Harbor dedicated PostgreSQL password."
      generated = {
        length  = 32
        special = false
      }
    }
    "/homelab/harbor/robot-pull-password" = {
      description = "Harbor homelab project read-only robot credential."
      generated = {
        length  = 32
        special = false
        prefix  = "Aa1"
      }
    }
    "/homelab/harbor/robot-push-password" = {
      description = "Harbor homelab project publisher robot credential."
      generated = {
        length  = 32
        special = false
        prefix  = "Aa1"
      }
    }
    "/homelab/harbor/robot-scan-password" = {
      description = "Harbor homelab project artifact-scan reader credential."
      generated = {
        length  = 32
        special = false
        prefix  = "Aa1"
      }
    }
    "/homelab/harbor/mirror-robot-pull-password" = {
      description = "Harbor mirror project read-only robot credential."
      generated = {
        length  = 32
        special = false
        prefix  = "Aa1"
      }
    }
    "/homelab/harbor/mirror-robot-push-password" = {
      description = "Harbor public mirror project publisher credential, independent of private images."
      generated = {
        length  = 32
        special = false
        prefix  = "Aa1"
      }
    }
    "/homelab/harbor/agentbox-robot-pull-password" = {
      description = "Read-only robot credential for the private AgentBox project; no access to other Harbor projects."
      generated = {
        length  = 32
        special = false
        prefix  = "Aa1"
      }
    }
    "/homelab/harbor/agentbox-robot-push-password" = {
      description = "Publisher robot credential restricted to the private AgentBox project."
      generated = {
        length  = 32
        special = false
        prefix  = "Aa1"
      }
    }
    "/homelab/harbor/proxy-dockerhub-pull-password" = {
      description = "Read-only Harbor robot credential for the private Docker Hub proxy cache."
      generated = {
        length  = 32
        special = false
        prefix  = "Aa1"
      }
    }
    "/homelab/harbor/proxy-ghcr-pull-password" = {
      description = "Read-only Harbor robot credential for the private GHCR proxy cache."
      generated = {
        length  = 32
        special = false
        prefix  = "Aa1"
      }
    }
    "/homelab/harbor/proxy-quay-pull-password" = {
      description = "Read-only Harbor robot credential for the private Quay proxy cache."
      generated = {
        length  = 32
        special = false
        prefix  = "Aa1"
      }
    }
    "/homelab/nofx/harbor-pull-password" = {
      description = "Namespace-scoped copy of the read-only Harbor homelab project robot credential."
      generated = {
        source_parameter = "/homelab/harbor/robot-pull-password"
      }
    }
    "/homelab/argocd/oidc/issuer" = {
      description   = "Argo CD OIDC issuer URL used for provider discovery."
      initial_value = local.argocd_oidc_issuer
    }
    "/homelab/argocd/oidc/client-id" = {
      description   = "Argo CD OIDC client ID issued by the IdP."
      initial_value = local.placeholder
    }
    "/homelab/argocd/oidc/client-secret" = {
      description   = "Argo CD OIDC client secret."
      initial_value = local.placeholder
    }
    "/homelab/entra/google-workspace-federation-metadata" = {
      description   = "Google Workspace SAML metadata for the operator-owned Entra domain federation."
      initial_value = local.placeholder
      reader_access = false
    }
    "/homelab/argocd-image-updater/github-app/id" = {
      description   = "Retired Image Updater GitHub App ID retained as an IaC state tombstone; no workload consumes it."
      initial_value = local.placeholder
      reader_access = false
    }
    "/homelab/argocd-image-updater/github-app/installation-id" = {
      description   = "Retired Image Updater GitHub App installation ID retained as an IaC state tombstone; no workload consumes it."
      initial_value = local.placeholder
      reader_access = false
    }
    "/homelab/argocd-image-updater/github-app/private-key" = {
      description   = "Retired Image Updater GitHub App private key retained as an IaC state tombstone; no workload consumes it."
      initial_value = local.placeholder
      reader_access = false
    }
    "/homelab/affine/postgres-password" = {
      description = "AFFiNE dedicated PostgreSQL application password."
      generated = {
        length  = 40
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/affine/redis-password" = {
      description = "AFFiNE dedicated Redis authentication password."
      generated = {
        length  = 40
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/affine/private-key" = {
      description = "AFFiNE P-256 ECDSA private key used for signing tokens and encrypting application data."
      generated = {
        kind = "ecdsa_private_key"
      }
      initial_value = local.placeholder
    }
    "/homelab/public-tunnel/cloudflare-tunnel-credentials-json" = {
      description   = "Cloudflare Tunnel credentials JSON for the shared public connector."
      initial_value = local.placeholder
      write_only    = { version = 1 }
    }
    "/homelab/public-tunnel/bazel-cache-writer-password" = {
      description = "Writer password for the shared Bazel remote cache."
      generated = {
        source_parameter = "/homelab/octelium/bazel-cache-writer-password"
      }
    }
    "/homelab/public-tunnel/cloudflare-tunnel-id" = {
      description   = "Cloudflare Tunnel UUID for the shared public connector."
      initial_value = local.placeholder
      write_only    = { version = 1 }
    }
    "/homelab/cert-manager/cloudflare-api-token" = {
      description   = "Cloudflare API token used by cert-manager for DNS-01 challenges."
      initial_value = local.placeholder
    }
    "/homelab/cordium-runners/github-app-private-key" = {
      description   = "Private key of the repository-scoped Cordium runner GitHub App."
      initial_value = local.placeholder
    }
    "/homelab/cordium-runners/auth-token" = {
      description   = "Policy-bound authentication token of the dedicated Cordium runner manager."
      initial_value = local.placeholder
    }
    "/homelab/cordium/agent-auth-token" = {
      description         = "Retired Cordium cluster configuration token. Retain as a state tombstone."
      reader_access       = false
      reserve_reader_slot = true
      initial_value       = local.placeholder
    }
    "/homelab/renovate/github-app/issuer-id" = {
      description   = "Existing Renovate GitHub App client ID used as the JWT issuer; transfer from the companion repository before activation."
      initial_value = local.placeholder
    }
    "/homelab/renovate/github-app/private-key" = {
      description   = "Existing Renovate GitHub App private key; transfer from the companion repository before activation."
      initial_value = local.placeholder
    }
    "/homelab/renovate/acceptance/github-app/issuer-id" = {
      description   = "Read-only GitHub App issuer for the temporary Renovate acceptance Jobs."
      initial_value = local.placeholder
    }
    "/homelab/renovate/acceptance/github-app/private-key" = {
      description   = "Read-only GitHub App private key for the temporary Renovate acceptance Jobs."
      initial_value = local.placeholder
    }
    "/homelab/external-secrets/aws-ssm/access-key-id" = {
      description   = "AWS access key ID used by External Secrets to read homelab SSM parameters."
      initial_value = local.placeholder
      reader_access = false
    }
    "/homelab/external-secrets/aws-ssm/secret-access-key" = {
      description   = "AWS secret access key used by External Secrets to read homelab SSM parameters."
      initial_value = local.placeholder
      reader_access = false
    }
    "/homelab/github-actions-runner/registration-token" = {
      description   = "Retired GitHub Actions runner token retained as an IaC state tombstone; no workload consumes it."
      initial_value = local.placeholder
      reader_access = false
    }
    "/homelab/tailscale/oauth-client-id" = {
      description   = "Tailscale Kubernetes operator OAuth client ID."
      initial_value = local.placeholder
    }
    "/homelab/tailscale/oauth-client-secret" = {
      description   = "Tailscale Kubernetes operator OAuth client secret."
      initial_value = local.placeholder
    }
    "/homelab/octelium/client-auth-token" = {
      description         = "Retired Octelium connector token. Retain as a state tombstone."
      reader_access       = false
      reserve_reader_slot = true
      initial_value       = local.placeholder
    }
    "/homelab/octelium/bazel-cache-writer-password" = {
      description = "Writer password for the Homelab Bazel remote cache."
      generated = {
        length = 48
      }
    }
    "/homelab/octelium/cloudflare-tunnel-credentials-json" = {
      description   = "Cloudflare Tunnel credentials JSON for the public Octelium control-plane connector."
      initial_value = local.placeholder
    }
    "/homelab/octelium/cloudflare-tunnel-id" = {
      description   = "Cloudflare Tunnel UUID for the public Octelium control-plane connector."
      initial_value = local.placeholder
    }
    "/homelab/octelium/cloudflare-zone-settings-token" = {
      description   = "Legacy Cloudflare zone-settings token placeholder with no runtime consumer; retained pending separate retirement review."
      initial_value = local.placeholder
      reader_access = false
    }
    "/homelab/octelium/postgres-password" = {
      description         = "Retained Octelium PostgreSQL recovery password. Operator access only."
      reader_access       = false
      reserve_reader_slot = true
      generated = {
        length  = 40
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/octelium/redis-password" = {
      description         = "Retained Octelium Redis recovery password. Operator access only."
      reader_access       = false
      reserve_reader_slot = true
      generated = {
        length  = 40
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/grafana/admin-user" = {
      description   = "Grafana admin username."
      initial_value = local.placeholder
    }
    "/homelab/grafana/admin-password" = {
      description   = "Grafana admin password."
      initial_value = local.placeholder
    }
    "/homelab/grafana/discord-webhook-url" = {
      description   = "Discord incoming webhook URL used by Grafana alert notifications."
      initial_value = local.placeholder
    }
    "/homelab/grafana/openclaw-alert-hook-token" = {
      description = "Shared bearer token used by Grafana to send alert webhooks directly to OpenClaw hooks."
      generated = {
        length  = 64
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/litellm/master-key" = {
      description = "LiteLLM master key."
      generated = {
        length  = 48
        prefix  = "sk-"
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/litellm/postgres-admin-password" = {
      description = "LiteLLM dedicated PostgreSQL administrator password."
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/litellm/postgres-app-password" = {
      description = "LiteLLM PostgreSQL database owner password."
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/litellm/openai-api-key" = {
      description   = "LiteLLM OpenAI provider API key."
      initial_value = local.placeholder
    }
    "/homelab/kagent-pr-resolver/github-app/issuer-id" = {
      description   = "GitHub App issuer for the homelab PR conflict publisher."
      initial_value = local.placeholder
    }
    "/homelab/kagent-pr-resolver/github-app/private-key" = {
      description   = "GitHub App signing key for the homelab PR conflict publisher."
      initial_value = local.placeholder
    }
    "/homelab/kagent/litellm-token" = {
      description = "kagent inference-only LiteLLM key with app attribution."
      generated = {
        length  = 48
        prefix  = "sk-"
        special = false
      }
    }
    "/homelab/kagent/postgres-password" = {
      description = "kagent PostgreSQL database password."
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/nofx/litellm-token" = {
      description = "NOFX inference-only LiteLLM key with app attribution."
      generated = {
        length  = 48
        prefix  = "sk-"
        special = false
      }
    }
    "/homelab/multica/litellm-token" = {
      description = "Multica inference-only LiteLLM key with app attribution."
      generated = {
        length  = 48
        prefix  = "sk-"
        special = false
      }
    }
    "/homelab/langfuse/salt" = {
      description = "Langfuse application salt."
      generated = {
        length  = 64
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/langfuse/encryption-key" = {
      description = "Langfuse 64-character hexadecimal encryption key."
      generated = {
        kind   = "hex"
        length = 32
      }
      initial_value = local.placeholder
    }
    "/homelab/langfuse/nextauth-secret" = {
      description = "Langfuse web-session signing secret."
      generated = {
        length  = 64
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/langfuse/postgres-password" = {
      description = "Langfuse PostgreSQL password."
      generated = {
        length  = 40
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/langfuse/redis-password" = {
      description = "Langfuse Valkey password."
      generated = {
        length  = 40
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/langfuse/clickhouse-password" = {
      description = "Langfuse ClickHouse password."
      generated = {
        length  = 40
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/langfuse/project-public-key" = {
      description = "Langfuse Homelab project public ingestion key."
      generated = {
        length  = 48
        prefix  = "pk-lf-"
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/langfuse/project-secret-key" = {
      description = "Langfuse Homelab project secret ingestion key."
      generated = {
        length  = 48
        prefix  = "sk-lf-"
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/langfuse/init-user-password" = {
      description         = "Retired Langfuse bootstrap credential. Unused state tombstone without workload access."
      reader_access       = false
      reserve_reader_slot = true
      # Replace the former 40-character password without deleting the protected parameter.
      generated = {
        length  = 48
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/deluge/vpn/wireguard-private-key" = {
      description   = "Deluge AirVPN WireGuard private key."
      initial_value = local.placeholder
      reader_access = false
    }
    "/homelab/deluge/vpn/wireguard-config" = {
      description   = "Deluge AirVPN WireGuard wg0.conf profile."
      initial_value = local.placeholder
    }
    "/homelab/deluge/harbor-pull-password" = {
      description = "Namespace-scoped copy of the read-only Harbor homelab project robot credential for Deluge VPN."
      generated = {
        source_parameter = "/homelab/harbor/robot-pull-password"
      }
    }
    "/homelab/deluge/vpn/a/airvpn-profile" = {
      description   = "Deluge AirVPN WireGuard profile for active path A."
      initial_value = local.placeholder
    }
    "/homelab/deluge/vpn/a/gateway-transit" = {
      description   = "Deluge WireGuard transit gateway keys for active path A."
      initial_value = local.placeholder
    }
    "/homelab/deluge/vpn/a/client-transit" = {
      description   = "Deluge WireGuard transit client keys for active path A."
      initial_value = local.placeholder
    }
    "/homelab/deluge/vpn/b/airvpn-profile" = {
      description   = "Deluge AirVPN WireGuard profile for active path B."
      initial_value = local.placeholder
    }
    "/homelab/deluge/vpn/b/gateway-transit" = {
      description   = "Deluge WireGuard transit gateway keys for active path B."
      initial_value = local.placeholder
    }
    "/homelab/deluge/vpn/b/client-transit" = {
      description   = "Deluge WireGuard transit client keys for active path B."
      initial_value = local.placeholder
    }
    "/homelab/deluge/vpn/wireguard-preshared-key" = {
      description   = "Deluge AirVPN WireGuard pre-shared key."
      initial_value = local.placeholder
      reader_access = false
    }
    "/homelab/deluge/vpn/wireguard-public-key" = {
      description   = "Deluge AirVPN WireGuard peer public key from the selected profile."
      initial_value = local.placeholder
      reader_access = false
    }
    "/homelab/deluge/vpn/wireguard-addresses" = {
      description   = "Deluge AirVPN WireGuard interface address CIDR."
      initial_value = local.placeholder
      reader_access = false
    }
    "/homelab/deluge/vpn/wireguard-endpoint-ip" = {
      description   = "Deluge AirVPN WireGuard endpoint IP from the selected profile."
      initial_value = local.placeholder
      reader_access = false
    }
    "/homelab/deluge/vpn/wireguard-endpoint-port" = {
      description   = "Deluge AirVPN WireGuard endpoint port from the selected profile."
      initial_value = local.placeholder
      reader_access = false
    }
    "/homelab/media-postgres/app-password" = {
      description = "Shared PostgreSQL password for Sonarr, Radarr, and Prowlarr."
      generated = {
        length  = 40
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/media-postgres/dispatcharr-app-password" = {
      description         = "Retired Dispatcharr credential retained only for recovery."
      reader_access       = false
      reserve_reader_slot = true
      generated = {
        length  = 40
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/openclaw-enterprise/postgres-admin-password" = {
      description         = "Retired Enterprise credential retained only as an SSM state tombstone."
      reader_access       = false
      reserve_reader_slot = true
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/openclaw-enterprise/postgres-migrator-password" = {
      description         = "Retired Enterprise credential retained only as an SSM state tombstone."
      reader_access       = false
      reserve_reader_slot = true
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/openclaw-enterprise/postgres-app-password" = {
      description         = "Retired Enterprise credential retained only as an SSM state tombstone."
      reader_access       = false
      reserve_reader_slot = true
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/openclaw-enterprise/postgres-backup-password" = {
      description         = "Retired Enterprise credential retained only as an SSM state tombstone."
      reader_access       = false
      reserve_reader_slot = true
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/openclaw-enterprise/session-auth-secret" = {
      description         = "Retired Enterprise credential retained only as an SSM state tombstone."
      reader_access       = false
      reserve_reader_slot = true
      generated = {
        kind   = "hex"
        length = 32
      }
    }
    "/homelab/openclaw-enterprise/gateway-api-key" = {
      description         = "Retired Enterprise credential retained only as an SSM state tombstone."
      reader_access       = false
      reserve_reader_slot = true
      generated = {
        length  = 48
        special = false
      }
    }
    "/homelab/openclaw-enterprise/model-api-key" = {
      description         = "Retired Enterprise credential retained only as an SSM state tombstone."
      reader_access       = false
      reserve_reader_slot = true
      initial_value       = local.placeholder
    }
    "/homelab/nofx/ghcr-read-token" = {
      description   = "Dedicated classic GitHub PAT with read:packages only for private NOFX image pulls."
      initial_value = local.placeholder
    }
    "/homelab/nofx/jwt-secret" = {
      description = "NOFX JWT signing secret."
      generated = {
        length  = 64
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/nofx/data-encryption-key" = {
      description = "NOFX data encryption key for encrypted application secrets."
      generated = {
        length  = 44
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/nofx/rsa-private-key" = {
      description = "NOFX RSA private key used for browser-to-server transport encryption."
      generated = {
        kind = "rsa_private_key"
      }
      initial_value = local.placeholder
    }
    "/homelab/openclaw/app-secret" = {
      description = "OpenClaw application secret."
      generated = {
        length  = 64
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/openclaw/litellm-token" = {
      description = "OpenClaw token for LiteLLM access."
      generated = {
        source_parameter = "/homelab/litellm/master-key"
      }
      initial_value = local.placeholder
    }
    "/homelab/openclaw/litellm-app-token" = {
      description = "Staged OpenClaw inference-only LiteLLM key with app attribution."
      generated = {
        length  = 48
        prefix  = "sk-"
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/openclaw/discord-bot-token" = {
      description   = "OpenClaw Discord bot token used to configure the Discord channel account at startup."
      initial_value = local.placeholder
    }
    "/homelab/openclaw/grafana/username" = {
      description   = "Grafana username for Claw to inspect homelab dashboards and alerts."
      initial_value = local.placeholder
    }
    "/homelab/openclaw/grafana/password" = {
      description   = "Grafana password for Claw to inspect homelab dashboards and alerts."
      initial_value = local.placeholder
    }
    "/homelab/openclaw/github-app/id" = {
      description   = "OpenClaw GitHub App ID."
      initial_value = local.placeholder
    }
    "/homelab/openclaw/github-app/installation-id" = {
      description   = "OpenClaw GitHub App installation ID."
      initial_value = local.placeholder
    }
    "/homelab/openclaw/github-app/private-key" = {
      description   = "OpenClaw GitHub App private key PEM."
      initial_value = local.placeholder
    }
    "/homelab/multica/dev-verification-code" = {
      description = "Multica fixed email verification code; access remains gated by Octelium."
      generated = {
        length  = 6
        lower   = false
        special = false
        upper   = false
      }
    }
    "/homelab/multica/jwt-secret" = {
      description = "Multica JWT signing secret."
      generated = {
        length  = 64
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/multica/postgres-password" = {
      description = "Multica dedicated PostgreSQL password."
      generated = {
        length  = 40
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/sure/postgres-admin-password" = {
      description = "Sure PostgreSQL administrator password for initialization and logical backup."
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/sure/postgres-app-password" = {
      description = "Sure dedicated PostgreSQL database owner password."
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/sure/secret-key-base" = {
      description = "Sure Rails session and derived Active Record encryption key."
      generated = {
        length  = 128
        special = false
      }
    }
    "/homelab/adventurelog/postgres-password" = {
      description = "AdventureLog postgres password."
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/adventurelog/secret-key" = {
      description = "AdventureLog secret key."
      generated = {
        length  = 64
        special = false
      }
    }
    "/homelab/adventurelog/oidc-client-secret" = {
      description   = "AdventureLog confidential client secret issued by Pocket ID."
      initial_value = local.placeholder
    }
    "/homelab/rackula/session-secret" = {
      description = "Rackula session secret."
      generated = {
        length  = 64
        special = false
      }
    }
    "/homelab/rackula/oidc-client-secret" = {
      description   = "Rackula confidential client secret issued by Pocket ID."
      initial_value = local.placeholder
    }
    "/homelab/dawarich/oidc-client-secret" = {
      description   = "Dawarich confidential client secret issued by Pocket ID."
      initial_value = local.placeholder
    }
    "/homelab/dawarich/postgres-password" = {
      description = "Dawarich dedicated PostgreSQL password."
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/dawarich/secret-key-base" = {
      description = "Dawarich Rails session and application encryption key."
      generated = {
        length  = 128
        special = false
      }
    }
    "/homelab/immich/postgres-admin-password" = {
      description = "Immich dedicated PostgreSQL administrator password for initialization and logical backup."
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/immich/postgres-app-password" = {
      description = "Immich database owner password for the server role without PostgreSQL superuser permissions."
      generated = {
        length  = 40
        special = false
      }
    }
    "/homelab/uptime-kuma/admin-password" = {
      description = "Uptime Kuma native owner password; generated once and retained."
      generated = {
        length  = 48
        special = false
      }
    }
    "/homelab/n8n/encryption-key" = {
      description = "n8n instance encryption key for saved credentials and encrypted data."
      generated = {
        length  = 64
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/n8n/litellm-token" = {
      description = "n8n inference-only LiteLLM key with app attribution."
      generated = {
        length  = 48
        prefix  = "sk-"
        special = false
      }
    }
    "/homelab/n8n/postgres-admin-password" = {
      description = "n8n dedicated PostgreSQL admin password."
      generated = {
        length  = 40
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/n8n/postgres-app-password" = {
      description = "n8n dedicated PostgreSQL application user password."
      generated = {
        length  = 40
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/policy-bot/github-app/integration-id" = {
      description   = "Policy Bot GitHub App integration ID."
      initial_value = local.placeholder
    }
    "/homelab/bulldozer/github-app/integration-id" = {
      description   = "Bulldozer GitHub App ID."
      initial_value = local.placeholder
    }
    "/homelab/bulldozer/github-app/webhook-secret" = {
      description = "Bulldozer GitHub App webhook HMAC secret."
      generated = {
        length  = 64
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/bulldozer/github-app/private-key" = {
      description   = "Bulldozer GitHub App private key PEM."
      initial_value = local.placeholder
    }
    "/homelab/policy-bot/github-app/webhook-secret" = {
      description = "Policy Bot GitHub App webhook HMAC secret."
      generated = {
        length  = 64
        special = false
      }
      initial_value = local.placeholder
    }
    "/homelab/policy-bot/github-app/private-key" = {
      description   = "Policy Bot GitHub App private key PEM."
      initial_value = local.placeholder
    }
    "/homelab/policy-bot/oauth/client-id" = {
      description   = "Policy Bot GitHub App OAuth client ID."
      initial_value = local.placeholder
    }
    "/homelab/policy-bot/oauth/client-secret" = {
      description   = "Policy Bot GitHub App OAuth client secret."
      initial_value = local.placeholder
    }
    "/homelab/policy-bot/sessions-key" = {
      description = "Policy Bot session cookie signing key."
      generated = {
        length  = 64
        special = false
      }
      initial_value = local.placeholder
    }
  })
}
