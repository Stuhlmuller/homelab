# Retired Restic media backup

<!-- uptime-kuma-retired: media-backup -->

The dedicated Restic destination for QNAP movies and TV was
`s3://homelab-media-backups-716182248480-us-east-1/restic/` in AWS account
`716182248480`, region `us-east-1`. Its retirement permanently removes the
off-site snapshots. The QNAP movies and TV shares remain the source libraries.
Maintainerr keeps its own [SQLite backup](maintainerr.md).

[Issue #2160](https://github.com/Stuhlmuller/homelab/issues/2160) records the
protected changes and live acceptance evidence. The procedure suspended the
CronJob and checked every associated Job and Pod. The operator unit validated
the bucket owner, region and saved plan before emptying versions, delete
markers and multipart uploads. Argo CD's application finalizer pruned managed
resources. The operator then retired its dedicated IAM and Roles Anywhere
identity, leaf certificate, CA and repository password references.

## Verify retirement

Use the same authorized AWS account and region. An owner-scoped
`get-bucket-location` should report `NoSuchBucket`. An access error leaves
bucket absence unverified. Check the cluster using read-only commands:

```sh
kubectl -n argocd get application media-backup --ignore-not-found -o name
kubectl -n media get cronjob media-cloud-backup --ignore-not-found -o name
kubectl -n media get jobs,pods -l app.kubernetes.io/name=media-backup
kubectl -n media get certificate/media-restic issuer/media-backup --ignore-not-found -o name
kubectl -n media get secret media-restic homelab-media-backup-ca homelab-media-backup-repository --ignore-not-found -o name
kubectl -n media get pvc media-movies media-tv
kubectl -n media get deployment maintainerr
```

The dedicated resources should be absent. Verify both PVCs are Bound, sample
library files through Radarr and Sonarr, and check Maintainerr's availability.
Check unrelated backup Jobs against their own schedules. The shared KMS keys,
encrypted infrastructure state backend, and the unrelated backup repositories
retain their existing owners.
