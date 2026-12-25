include "root" {
  path = find_in_parent_folders("root.hcl")
}

include "kubernetes_provider" {
  path = find_in_parent_folders("kubernetes-provider.hcl")
}

# Explicit error rules replace Terragrunt's built-in retries.
errors {
  retry "defaults" {
    retryable_errors   = get_default_retryable_errors()
    max_attempts       = 3
    sleep_interval_sec = 5
  }

  # Argo CD temporarily populates operation.sync.sources while syncing.
  retry "argocd_sync_sources" {
    retryable_errors = get_terraform_command() == "plan" ? [
      "(?s)Failed to update proposed state from prior state.*AttributeName\\(\"sources\"\\): can't use.*tftypes\\.Tuple.*as.*tftypes\\.Tuple"
    ] : []
    max_attempts       = 3
    sleep_interval_sec = 30
  }
}

terraform {
  source = "${dirname(find_in_parent_folders("root.hcl"))}/terragrunt-catalog/modules/argocd-application-kubernetes"
}

locals {
  stack_values         = jsondecode(read_tfvars_file("terragrunt.values.hcl"))
  defaults             = local.stack_values.defaults
  name                 = basename(dirname(get_terragrunt_dir()))
  metadata             = try(local.stack_values.metadata, {})
  spec                 = try(local.stack_values.spec, {})
  sync_policy          = try(local.spec.syncPolicy, {})
  retry                = try(local.sync_policy.retry, {})
  # Use the app's explicit image_update when present; otherwise fall back to
  # the shared default from stack-defaults.hcl. An explicit null opts out.
  image_update         = try(local.stack_values.image_update, local.defaults.image_update)
  image_update_handoff = try(local.stack_values.image_update_handoff, null)

  # Merge the common CRD maps explicitly. Lists (sources, syncOptions, info,
  # ignoreDifferences) replace defaults; they must never be concatenated.
  manifest = merge(local.defaults.manifest, {
    metadata = merge(local.defaults.manifest.metadata, { name = local.name }, local.metadata, {
      labels = merge(local.defaults.manifest.metadata.labels, try(local.metadata.labels, {}))
    })
    spec = merge(local.defaults.manifest.spec, jsondecode(
      try(local.spec.source, null) != null || try(local.spec.sources, null) != null ? "{}" : jsonencode({
        sources = [{
          repoURL        = local.defaults.repo_url
          targetRevision = local.defaults.target_revision
          path           = "${local.defaults.source_root}/${local.name}"
        }]
      })), local.spec, {
      destination = merge(local.defaults.manifest.spec.destination, { namespace = local.name }, try(local.spec.destination, {}))
      syncPolicy = merge(local.defaults.manifest.spec.syncPolicy, local.sync_policy, {
        automated = merge(local.defaults.manifest.spec.syncPolicy.automated, try(local.sync_policy.automated, {}))
        retry = merge(local.defaults.manifest.spec.syncPolicy.retry, local.retry, {
          backoff = merge(local.defaults.manifest.spec.syncPolicy.retry.backoff, try(local.retry.backoff, {}))
        })
      })
    })
  })
}

dependencies {
  paths = [
    for dependency in try(local.stack_values.dependencies, []) :
    "${get_terragrunt_dir()}/${dependency}"
  ]
}

inputs = merge({
  manifest = local.manifest
  }, local.image_update == null ? {} : { image_update = local.image_update },
local.image_update_handoff == null ? {} : { image_update_handoff = local.image_update_handoff })
