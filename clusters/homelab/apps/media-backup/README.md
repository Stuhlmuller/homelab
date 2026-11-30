# Media cloud backup

See the [deployment and recovery runbook](../../../../docs/media-cloud-backup.md).
This overlay owns rotating workload certificates, repository initialization,
a restore probe, and daily read-only Restic backups. Terraform owns S3, IAM
Roles Anywhere, the CA and the repository encryption password.
