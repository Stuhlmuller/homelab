output "bucket_name" {
  description = "Dedicated private backup bucket."
  value       = aws_s3_bucket.backup.id
}

output "repository" {
  description = "Non-secret Restic repository URL."
  value       = local.repository
}

output "role_arn" {
  description = "Dedicated certificate-authenticated backup role."
  value       = aws_iam_role.backup.arn
}

output "trust_anchor_arn" {
  description = "Roles Anywhere trust anchor for the dedicated CA."
  value       = aws_rolesanywhere_trust_anchor.backup.arn
}

output "profile_arn" {
  description = "Roles Anywhere profile restricted to the backup role."
  value       = aws_rolesanywhere_profile.backup.arn
}

output "runtime_contract" {
  description = "Names and certificate identity consumed by GitOps-managed Restic and cert-manager."
  value = {
    namespace            = var.namespace
    ca_secret_name       = "${var.name}-ca"
    password_secret_name = "${var.name}-repository"
    # Kubernetes Secret data-key name, not a credential value.
    repository_data_key     = "password"
    config_map_name         = kubernetes_config_map_v1.runtime.metadata[0].name
    certificate_common_name = var.certificate_common_name
    ca_common_name          = local.ca_common_name
    ssm_region              = local.runtime_region
    ssm_parameter_names     = local.ssm_parameter_names
  }
}
