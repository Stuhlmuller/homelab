# Media cloud backup retirement

<!-- uptime-kuma-retired: media-backup -->

The former Restic repository was dedicated to copies of the QNAP movies and TV
libraries. Its AWS account was `716182248480`, its region was `us-east-1`,
and its bucket was `homelab-media-backups-716182248480-us-east-1`. Permanent
bucket deletion removes every recovery point held there.

The media Application and daily CronJob have been removed from desired state.
Run the protected **Terragrunt Apply** dispatch with `retire_argocd_app` set
to `media-backup` and `expected_sha` set to current main. The saved plan must
delete only the retired Application, with its cascading deletion finalizer
already present. The protected apply binds completed backup Jobs to their
CronJob and the leaf Secret to its Certificate using UID-checked owner
references. Kubernetes garbage collection removes those children. Verify the Application, CronJob, Issuer, Certificate and both
ExternalSecrets are absent. The operator unit owns the remaining cloud identity.
The [retirement issue](https://github.com/Stuhlmuller/homelab/issues/2160)
records revision-bound deployment and verification evidence.

## Retire the cloud identity

After Kubernetes finishes garbage collection, use the original encrypted
operator unit from clean current main. The Terragrunt apply hook checks the
bucket is absent, verifies the Application, Jobs and credentials are gone,
and validates the exact saved plan before removing the dedicated identity.

```sh
nix develop
umask 077
terragrunt --working-dir IaC/homelab/us-west-2/operator stack generate
unit=IaC/homelab/us-west-2/operator/media-backup-storage
plan_dir=$(mktemp -d)
terragrunt --working-dir "$unit" init
terragrunt --working-dir "$unit" plan -out "$plan_dir/identity.tfplan"
terragrunt --working-dir "$unit" apply "$plan_dir/identity.tfplan"
```

## Media and other backups

Radarr and Sonarr continue to mount the `media-movies` and `media-tv` claims.
Check both claims are Bound and sample readable files through the existing
application mounts. Maintainerr has its own deployment and SQLite backup.
Check unrelated backup schedules using their last successful Job times.
The [Maintainerr runbook](maintainerr.md) documents its backup and restore process.
