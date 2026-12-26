terragrunt_version_constraint = ">= 1.2.2"

locals {
  # The hosted revision must belong to this repository. Local plans use the checkout.
  hosted_apply = get_env("GITHUB_ACTIONS", "false") == "true"
  apply_revision = local.hosted_apply ? (
    get_env("GITHUB_REPOSITORY", "") == "Stuhlmuller/homelab" ?
    regex("^[0-9a-f]{40}$", get_env("GITHUB_SHA", "")) : ""
  ) : "HEAD"

  project_name       = read_terragrunt_config(find_in_parent_folders("account.hcl", "${get_repo_root()}/IaC/homelab/account.hcl")).locals.account_name
  aws_region         = read_terragrunt_config(find_in_parent_folders("region.hcl", "${get_repo_root()}/IaC/homelab/us-west-2/region.hcl")).locals.aws_region
  state_region       = "us-east-1"
  kms_key_id         = "alias/homelab-opentofu"
  runtime_kms_key_id = "alias/aws/ssm"
  # Existing OpenTofu state encryption follows the current S3 backend region.
  kms_region             = local.state_region
  kms_key_spec           = "AES_256"
  kubernetes_config_path = "~/.kube/config"
  default_tags           = read_terragrunt_config(find_in_parent_folders("account.hcl", "${get_repo_root()}/IaC/homelab/account.hcl")).locals.default_tags

  # Remove each exception after the declared apply verifies an encrypted state write.
  legacy_state_units = [
    "homelab/us-west-2/apps/langfuse/blob-storage",
    "homelab/us-west-2/operator/application-backup-storage",
    "homelab/us-west-2/operator/entra-google-workspace-federation",
    "homelab/us-west-2/operator/etcd-backup-storage",
    "homelab/us-west-2/operator/github-actions-role-policy",
    "homelab/us-west-2/operator/state-bucket-encryption",
    "homelab/us-west-2/shared/kubernetes-secrets/external-secrets-aws-ssm-auth",
  ]

  unit_path            = path_relative_to_include()
  app_unit_prefix      = "homelab/us-west-2/apps/"
  shared_unit_prefix   = "homelab/us-west-2/shared/"
  regional_unit_prefix = "homelab/us-west-2/"
  legacy_app_state_paths = {
    "homelab/us-west-2/apps/fleet/azuread"         = "live/azuread-applications/fleet"
    "homelab/us-west-2/apps/fleet/pilot-user"      = "live/azuread-applications/fleet-pilot-user"
    "homelab/us-west-2/apps/grafana/azuread"       = "live/azuread-applications/grafana"
    "homelab/us-west-2/apps/octelium/azuread"      = "live/azuread-applications/octelium"
    "homelab/us-west-2/apps/langfuse/blob-storage" = "live/langfuse-blob-storage"
  }
  regional_state_path = replace(local.unit_path, local.regional_unit_prefix, "")
  non_app_state_path = (
    startswith(local.unit_path, local.shared_unit_prefix)
    ? "live/${replace(local.unit_path, local.shared_unit_prefix, "")}"
    : local.regional_state_path
  )
  unit_path_parts = split("/", local.unit_path)
  default_app_state_path = (
    length(local.unit_path_parts) == 5 && endswith(local.unit_path, "/argocd")
    ? "live/argocd-apps/${local.unit_path_parts[3]}"
    : local.unit_path
  )
  state_path = startswith(local.unit_path, local.app_unit_prefix) ? lookup(
    local.legacy_app_state_paths,
    local.unit_path,
    local.default_app_state_path
  ) : local.non_app_state_path
  state_key = "IaC/${lower(local.project_name)}/${local.state_path}/terraform.tfstate"
}

remote_state {
  backend = "s3"
  generate = {
    path      = "backend.tf"
    if_exists = "overwrite"
  }
  # Keep the persisted provider identity used by the former module policies.
  encryption = merge({
    key_provider             = "aws_kms"
    kms_key_id               = local.kms_key_id
    region                   = local.kms_region
    key_spec                 = local.kms_key_spec
    encrypted_metadata_alias = "key_provider.aws_kms.main"
    }, jsondecode(
    lower(local.project_name) == "homelab" && contains(local.legacy_state_units, path_relative_to_include()) ? jsonencode({
      fallback = { method = "unencrypted" }
    }) : jsonencode({ enforced = true })
  ))
  config = {
    bucket       = "rstuhlmuller-aws-s3-use1-datalake"
    key          = local.state_key
    region       = local.state_region
    encrypt      = true
    kms_key_id   = local.kms_key_id
    use_lockfile = true
  }
}

catalog {
  urls = [
    "${get_repo_root()}/IaC/terragrunt-catalog",
    "https://github.com/Stuhlmuller/terragrunt-catalog"
  ]
}

terraform {
  # Use the isolated worktree's FETCH_HEAD. Neither a stale checkout nor a
  # local descendant of main may apply. Run from the repo, never a module cache.
  before_hook "fetch_current_main" {
    commands = ["apply"]
    execute  = ["git", "-C", get_repo_root(), "fetch", "--no-tags", "--no-recurse-submodules", "https://github.com/Stuhlmuller/homelab.git", "refs/heads/main"]
  }

  before_hook "verify_current_main_before_apply" {
    commands = ["apply"]
    execute  = ["git", "-C", get_repo_root(), "merge-base", "--is-ancestor", "FETCH_HEAD", local.apply_revision]
  }

  before_hook "reject_unmerged_revision" {
    commands = ["apply"]
    execute  = ["git", "-C", get_repo_root(), "merge-base", "--is-ancestor", local.apply_revision, "FETCH_HEAD"]
  }

  before_hook "verify_reviewed_files" {
    commands = ["apply"]
    execute  = ["git", "-C", get_repo_root(), "diff-index", "--quiet", local.apply_revision, "--"]
  }
}

inputs = {}
