---
type: runbook
title: "AFFiNE paired checkpoint"
description: "AFFiNE paired checkpoint for the homelab."
tags: [homelab, guides]
---

# AFFiNE paired checkpoint

Use this protected workflow before an AFFiNE upgrade that changes the database.
It captures PostgreSQL roles and the database, the blob PVC and the config PVC
under one writer fence. The signing key stays in its existing SSM parameter.
Rollback also requires the same signing key and the original application
revision. Redis stays online during the window.

1. With read-only access and the existing app healthy, record the SHA-256 of
   the three retained PVC/PV UID pairs. The command checks the NFS claim names,
   paths, retention policy and bindings before printing the digest.

   ```sh
   python3 -I scripts/ci/affine-checkpoint.py inventory
   ```

2. To schedule downtime, add `components: [checkpoint]` to
   `clusters/homelab/apps/affine/kustomization.yaml` in a dedicated PR on the
   currently serving image. Render with
   `kustomize build clusters/homelab/apps/affine`. The component scales the
   server to zero, keeps PostgreSQL and Redis available, and starts one
   read-only, network-isolated volume reader after the server wave. Keep the
   upgrade PR separate so its migration cannot run before capture.

3. When Argo CD reports the fence revision Synced and Healthy, dispatch from
   current main using the digest from step 1. Keep main stable through the
   final fence check.

   ```sh
   gh workflow run affine-paired-checkpoint.yml --ref main \
     -f expected_sha="$(git ls-remote origin refs/heads/main | cut -f1)" \
     -f expected_bindings_sha256=INVENTORY_DIGEST
   ```

   The workflow checks source identities and zero writers before and after
   capture, publishes conditional, versioned objects under
   `applications/affine/` in the existing backup bucket and retrieves their
   checksummed versions. Its ephemeral PostgreSQL 16/pgvector container has
   no network or live database mounts. It restores roles and the database,
   checks workspace and extension presence and matches every live completed
   blob reference and byte count to a regular file in the restored archive.
   A successful final step records the capture ID, marker version and exact
   main revision in the job summary. A failed step yields no migration receipt.

4. On success, remove the component and update both server and migration init
   images in the same reviewed GitOps change. Add the successful workflow run
   ID as the string Deployment annotation
   `homelab.stuhlmuller.dev/affine-checkpoint-run`. The required `repo` check
   renders base and candidate images and verifies a protected checkpoint of
   the exact fenced base with a successful recovery locator, within 30 hours.
   If main advances, refresh the PR base and checkpoint. On failure, remove only the
   component and verify Argo restores the previous serving image. After a
   migration has started, keep the writers fenced during recovery, retrieve
   the verified set by capture ID, confirm its marker version against the
   workflow receipt, and restore both volumes and the database into replacement
   storage using the previous image and existing secret references.

The deployment role must permit versioned reads, conditional puts and S3 KMS
operations under the AFFiNE prefix. The workflow narrows its own AWS session to
that scope. It uses the existing Octelium CI connection for read and Pod exec
access. The 5 GiB publication limit covers the complete set, including tar
headers. A larger set fails the existing publication contract. Runner scratch,
database dumps and raw output stay private and are removed after the run.

## Runtime image pulls

PostgreSQL and Redis use `harbor-proxy-dockerhub-pull`. Keep dedicated
replication for the AFFiNE server and migration image until the protected
checkpoint gate is satisfied, including for a registry-only change.
