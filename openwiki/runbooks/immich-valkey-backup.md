---
type: runbook
title: "Staged Immich Valkey backup"
description: "Staged Immich Valkey backup in the homelab."
tags: [homelab, operations]
---

# Staged Immich Valkey backup

The active Immich overlay omits this component. Its companion
[Helm chart](../../clusters/homelab/apps/immich/valkey-chart/Chart.yaml) renders no jobs by default.
When previewing the suspended CronJob, supply the verified queue image as
`image.ref` and set `backup.enabled=true`. The chart rejects missing,
unpinned and non-Harbor inputs. Keep the reference under the same runtime
owner as the queue when integrating it. The job uses the code, identity,
narrow access rule and separate PVC from this component. Verify the preview
with `python3 -I scripts/ci/immich-valkey-backup-test.py`.

The job requests a full sync through the Valkey Service. It never mounts the
queue claim. A separate retained 5 GiB NFSv4.1 claim holds timestamped RDB
copies. Each run checks the mount, validates the RDB, compares its temporary
copy byte for byte, then loads it in a TCP-disabled process. Only a successful
load, numeric database size, clean shutdown and checksum verification permit
publication. Check the job exit status and the dated `SHA256SUMS` and
`restore-check.txt` files. Treat hidden partial directories as incomplete.
The job does not prune backups.

Before activation, check free NAS space, source memory for the sync fork and
restore headroom for the dataset. The temporary copy uses RAM with a 256 MiB
cap. Test the deployed image and actual mount, then compare keys, values and
expiry times in a separate isolated restore. Keep an independent, versioned
S3 recovery point. The daily copy shares the NAS failure domain with the
planned queue volume.

If a run fails, suspend scheduling in Git. Preserve the claim and previous
copies. Check the failed stage, space, mount flags and source health before
retrying. Never seed a running queue or promote a partial directory.
