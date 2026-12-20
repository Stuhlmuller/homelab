---
type: runbook
title: "Media backup storage and workload identity"
description: "Media backup storage and workload identity in the homelab."
tags: [homelab, operations]
---

# Media backup storage and workload identity

The bucket declaration has been removed for retirement. The operator unit
still owns the dedicated IAM Roles Anywhere identity. Kubernetes workloads authenticate with rotating X.509 leaf
certificates; no IAM user or static AWS access key is created.

```hcl
module "media_backup" {
  source              = "../../modules/aws-media-backup"
  bucket_name         = "homelab-media-backups-123456789012-us-east-1"
  expected_account_id = "123456789012"
  aws_region          = "us-east-1"
  tags                = { Project = "homelab", Purpose = "media-backup" }
  providers = {
    aws         = aws
    aws.runtime = aws.runtime
    kubernetes  = kubernetes
  }
}
```

Supply configured AWS and Kubernetes providers and an existing `media`
namespace. The default AWS provider owns backups in `us-east-1`; the
`aws.runtime` alias must target the same account in `us-west-2`, where the
existing External Secrets store reads runtime secrets. The caller must use the
repository's encrypted OpenTofu state
configuration: state contains the dedicated CA private key and stable Restic
repository password. Never publish a plan/state or secret outputs. The module
does not configure its own backend or use credential environment variables as
desired-state inputs.

## Runtime contract

The module creates three protected Standard-tier SSM SecureString parameters
encrypted with `alias/aws/ssm`: `/homelab/media-backup/ca-certificate`,
`/homelab/media-backup/ca-private-key`, and
`/homelab/media-backup/repository-password`. GitOps-owned ExternalSecrets
materialize `homelab-media-backup-ca` (`tls.crt`, `tls.key`) and
`homelab-media-backup-repository` (`password`) in `media`. Grant the existing
External Secrets reader exactly these parameter names. This module creates no
Kubernetes Secret and no static AWS credentials. The runtime backup role
continues to authenticate with certificates and has no SSM permissions.

The module creates `homelab-media-backup-runtime` in `media`. The ConfigMap's
`repository` key is
usable with Restic `--repository-file`. Its `credentials` key is a shared AWS
profile containing only a native `credential_process` command. Point the SDK's
`AWS_SHARED_CREDENTIALS_FILE` variable at that mounted file; this upstream
credential-discovery pointer is not a desired-state input. The command expects
the official helper at `/usr/local/bin/aws_signing_helper` and a leaf certificate
and private key at `/identity/tls.crt` and `/identity/tls.key`.

The GitOps runtime owns a cert-manager CA Issuer referencing the CA Secret and
an end-entity Certificate with CN `media-restic`, digital-signature usage, and
short validity with early renewal. Mount only the leaf Secret into Restic,
mount its directory without `subPath`, and keep the CA private key out of app
containers. Restic 0.19.1's MinIO 7.1.0 provider reruns the credential process
before session expiration; each new process reads current certificate files.

The role requires this exact CA anchor, issuer CN, workload CN, and AWS account.
Its profile permits only this role and one-hour sessions. A matching permissions
boundary constrains future attached policies. Object deletes are permitted only
under `restic/locks/`; deletion of every object version is denied. `forget` and
`prune` are intentionally unsupported. Versioning preserves overwritten data;
it is not S3 Object Lock or protection against an account administrator.

The role can list names throughout this dedicated bucket, so S3 returns native
404 responses for missing repository objects and Restic can initialize an empty
repository. A prefix-conditioned `ListBucket` produces 403 instead for that
probe. Listing grants no object read access outside `restic/` and no access to
other buckets; never place unrelated data in this dedicated bucket.

## Storage and recovery

Uploads use the regional AWS-managed S3 KMS key with bucket keys, matching the
existing backup module. Restic also encrypts content with its repository
password. Only `restic/data/` transitions immediately to Intelligent-Tiering;
its automatic Infrequent and Archive Instant tiers retain online reads. No
optional offline archive tiers, current-object expiration, or version expiration
are configured. Tree packs also live under `data/`; other repository metadata
remains Standard. Reads can move packs back to Frequent Access. Small objects
are not automatically tiered. Abandoned multipart uploads are removed after
seven days.

Back up the encrypted state and its recovery key independently of this Restic
repository; restoring data requires the stable repository password. Preserve
the CA key when recovering the cluster. The CA lasts ten years and is protected
against replacement, with a 30-day renewal window: coordinated CA renewal or
rotation requires a reviewed lifecycle change, AWS trust-anchor update, and
leaf reissuance. cert-manager does not coordinate that trust-anchor change.
Do not remove lifecycle protection to perform routine backup maintenance.

## Validation

```sh
tofu init -backend=false
tofu test
```

Tests mock all providers and check exact trust, retained objects, encryption,
online lifecycle, runtime file contracts, and invalid owner/region/CN inputs,
including the separate runtime provider. Run `tofu validate` and the private
plan from the generated Terragrunt unit, which supplies the required AWS alias.
Live acceptance additionally needs a test backup/restore and certificate/session
rotation during a backup longer than one hour.

References: [Roles Anywhere trust](https://docs.aws.amazon.com/rolesanywhere/latest/userguide/trust-model.html),
[credential helper](https://docs.aws.amazon.com/rolesanywhere/latest/userguide/credential-helper.html),
[Intelligent-Tiering](https://docs.aws.amazon.com/AmazonS3/latest/userguide/intelligent-tiering-overview.html).

## Image pulls during recovery

Media jobs use the same pinned digests as their workloads. Check that
`harbor-proxy-dockerhub-pull` and `harbor-proxy-ghcr-pull` are synced in
`media` before recovery. Seerr keeps its own GHCR reader. LinuxServer
images from `lscr.io` still require the dedicated mirror.
