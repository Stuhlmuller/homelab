# Media cloud backup

Restic 0.19.1 backs up the QNAP movies and TV libraries to a dedicated AWS S3
repository. Maintainerr remains observational: its bootstrap creates no rules
or collections and refuses existing destructive actions. A cloud backup does
not by itself reclaim NAS space. No media deletion or automatic backup pruning
is enabled.

```mermaid
flowchart LR
  Q[QNAP movies and TV] -->|read-only NFS| R[Restic CronJob]
  C[cert-manager: 24-hour certificate] --> H[AWS signing helper]
  H -->|IAM Roles Anywhere| T[Temporary AWS session]
  T --> R
  R -->|encrypted snapshots| S[S3: private versioned bucket]
  S --> D[data packs: Intelligent-Tiering]
  S --> M[metadata: Standard]
```

## Ownership and identity

The [operator unit](../IaC/homelab/us-west-2/operator/terragrunt.stack.hcl)
uses the [aws-media-backup module](../IaC/terragrunt-catalog/modules/aws-media-backup/README.md).
It creates `homelab-media-backups-716182248480-us-east-1`, a dedicated CA, the
Roles Anywhere trust anchor/profile and bounded role, plus encrypted SSM
parameters and a Kubernetes runtime ConfigMap. External Secrets materializes
the CA and repository-password Secrets. Its state uses the repository's
enforced OpenTofu KMS encryption.
The ordinary GitHub workload role cannot create IAM identities; deployment
checks the operator-created contract before registering the Application.

There are no IAM users or static AWS access keys. The helper exchanges a
short-lived certificate for a session lasting at most one hour. Restic's pinned
MinIO provider supports `credential_process`, honors its expiration and runs
the helper again when refreshing. cert-manager renews the certificate eight
hours before its 24-hour expiry, rotating its private key. The Secret mounts as
a directory, allowing running backups to observe renewal.

The one exported SDK variable, `AWS_SHARED_CREDENTIALS_FILE`, points to a
mounted configuration file containing the helper command. It carries neither
desired-state values nor secret credentials. Repository location and encryption
password are read with native file arguments. The root CA key is never mounted
in backup Pods. The workload can write/read its repository and remove locks;
its boundary denies deleting retained data and object versions.

Pinned static Restic and musl BusyBox binaries are copied by init containers
into a shared volume. The application runs them inside the official AWS helper
image, whose helper requires glibc. Application mounts are read-only except its
ephemeral cache. This avoids copying a dynamic helper into Alpine.

## Cost and retention

Only `restic/data/` transitions to Intelligent-Tiering. Inactive packs can move
to Infrequent Access after 30 days and Archive Instant Access after 90 days;
both remain immediately readable. Optional Archive Access and Deep Archive
Access are absent. Objects below 128 KB remain in the frequent tier without
monitoring charges. Metadata, indexes, snapshots, keys and locks stay Standard.

Storage, requests, tier monitoring, KMS and internet restore traffic can incur
AWS charges. Already compressed video usually compresses little. Deduplication
helps identical content; it cannot eliminate different encodes. Pack reads
reset tier inactivity, so monthly verification samples 1% rather than reading
the entire library. There are no lifecycle expiration rules or automatic
`forget`/`prune` jobs. Versioning also retains overwritten versions and lock
delete markers; reviewing their cost is separate from deleting media backups.

## Deploy

First merge and successfully publish the fixed `media-backup` Harbor image
scope. Merge consuming manifests only after that publication. The XERJ peer
corpus was unavailable on this executor; implementation references were the
pinned Restic/MinIO and AWS helper source plus official AWS documentation.

Use an administrator's existing federated AWS session for the operator unit;
do not give the workload CI role IAM administration. From reviewed current
`main`, with the normal private `~/.kube/config` present:

```sh
nix develop
terragrunt --working-dir IaC stack generate
umask 077
backup_plan_dir=$(mktemp -d /tmp/media-backup-plan.XXXXXX)
backup_unit=IaC/homelab/us-west-2/operator/media-backup-storage
terragrunt --working-dir "$backup_unit" init
terragrunt --working-dir "$backup_unit" plan -out "$backup_plan_dir/plan.out"
terragrunt --working-dir "$backup_unit" --log-disable show -json \
  "$backup_plan_dir/plan.out" > "$backup_plan_dir/plan.json"
conftest test --policy policy "$backup_plan_dir/plan.json"
# Review this private plan, then apply those exact bytes.
terragrunt --working-dir "$backup_unit" apply "$backup_plan_dir/plan.out"
rm -rf -- "$backup_plan_dir"
```

Keep plan/state output private: it can contain the CA and encryption password.
Then dispatch **Terragrunt Apply** for `maintainerr` and `media-backup`, each
bound to exact current `main`. Application initialization opens an existing
repository, or initializes only on Restic's specific missing-repository exit
code 10. It backs up a small receipt, restores it with verification and compares
the contents before enabling the scheduled workload.

The December 1 recovery attempt uses the 22:45 Pacific tick and its existing
one-hour start window. Restore the daily schedule after Kubernetes records
the attempt, or if the window expires without a Job. The native concurrency
guard continues to track any running upload through the schedule change.

Full backups normally start through the native daily schedule at 05:30
America/Los_Angeles, with overlapping scheduled jobs forbidden. The first full
upload may take days; its maximum duration is seven
days. Only completed snapshots protect the captured files. Missing/empty media
mounts, unreadable files and credential failures fail the job. On the first UTC
day of each month, the completed backup is followed by sampled data verification
and a fresh restore probe. The [operator helper](../scripts/media-cloud-backup.py)
can check read-only media access and an encrypted restore with a short `probe`
job, or run cloud-only sampled verification with `verify`, through the reviewed
CronJob template. For example, from the clean reviewed checkout:

```sh
python3 -I scripts/media-cloud-backup.py probe
python3 -I scripts/media-cloud-backup.py probe --execute --expected-sha FULL_MAIN_SHA
```

The preview is read-only. Execution refuses a stale/dirty checkout or an active
backup Job. Kubernetes does not add manually created Jobs to the CronJob's
active list, so `Forbid` cannot prevent their overlap with a scheduled upload.
The helper therefore refuses manual full backups unless the schedule was
explicitly suspended through GitOps. Leave it suspended until that manual upload
finishes. Normal initial uploads use the daily schedule. Probe and verification
jobs do not advance backup freshness; the source probe checks a readable sample
from each media mount and restores a small receipt, not a full media snapshot.
Restic repository locks also prevent unsafe concurrent operations.
Its retained Kubernetes logs contain outcomes, not keys.

Kuma tracks successful daily snapshots with a 36-hour freshness threshold. It
will report the initial upload as pending/unhealthy until it completes. An
initialized repository or green restore probe is not proof of a completed
library backup.

## Diagnose a failed scheduled backup

Inspect the native CronJob's scheduled timestamp and its owned Job. The retained
Job records a matched Pod disruption or the container name and nonzero exit
code in its failure condition. The scheduled media workload tolerates the
`not-ready` and `unreachable` NoExecute taints for 30 minutes. This gives an
in-flight upload time to survive a short worker reachability interruption.
The scheduler still respects NoSchedule taints and prolonged disruptions
still interrupt the Job. The policy gives disruption precedence and
keeps the existing zero retries. An unmatched failure can still report
`BackoffLimitExceeded`; that is the retry outcome.

While the Pod exists, record its owner, node, deletion timestamp, Pod conditions,
init and Restic termination reasons and exit codes. Check the earliest error
from the failing container and nearby Events in the private operational
context. Keep only the timestamp, failure category, and numeric code in any
shared receipt. Strip repository URLs, paths, credentials, and filenames. If
the Pod disappears, compare Job conditions with retained container metrics.
A failed Job and transferred bytes do not establish a completed snapshot.
Wait for the next native schedule to collect missing diagnostics.

## Recovery and rotation

Preserve independent access to the encrypted operator state and its KMS key.
It retains the Restic password and CA private key. The repository password
cannot be recovered from S3 backup objects themselves. Do not replace the
password or run `init` to fix an authentication error.

On a recovery machine with Restic and an authorized temporary AWS session,
retrieve the password privately into a mode-0600 file and use:

```sh
restic --repository-file /private/repository \
  --password-file /private/password snapshots
restic --repository-file /private/repository \
  --password-file /private/password restore SNAPSHOT_ID \
  --target /separate/restore-directory --verify
```

Restore to a separate destination and inspect the media before moving files
into the live library. Keep the bucket, operator state and secrets when
disabling the CronJob or removing the Argo Application. `prevent_destroy` guards
the bucket and stable secret material. Normal operation never removes sources.

External Secrets uses `OnChange`: a reviewed manifest revision must accompany
any CA/password delivery change. Leaf renewal is automatic; root CA rotation is
a coordinated operator change.
cert-manager does not automatically update AWS trust anchors when its CA
changes. Follow the module's overlapping-anchor/reissue/verification procedure
before retiring the old anchor. Validate a wrong certificate identity is denied
and verify a long backup crosses a temporary-session refresh before calling the
federated runtime fully exercised.

References: [AWS helper](https://docs.aws.amazon.com/rolesanywhere/latest/userguide/credential-helper.html),
[trust restrictions](https://docs.aws.amazon.com/rolesanywhere/latest/userguide/trust-model.html),
[Intelligent-Tiering](https://docs.aws.amazon.com/AmazonS3/latest/userguide/intelligent-tiering-overview.html),
[Restic exit handling](https://github.com/restic/restic/blob/v0.19.1/cmd/restic/main.go),
[MinIO process refresh](https://github.com/minio/minio-go/blob/v7.1.0/pkg/credentials/file_aws_credentials.go).
