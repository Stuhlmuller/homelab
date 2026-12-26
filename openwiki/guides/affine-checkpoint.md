---
type: runbook
title: "AFFiNE paired checkpoint"
description: "AFFiNE paired checkpoint for the homelab."
tags: [homelab, guides]
---

# AFFiNE paired checkpoint

Use this operator procedure before an AFFiNE upgrade that changes the database.
It captures PostgreSQL roles and the database, the blob PVC and the config PVC
under one writer fence. The signing key stays in its existing SSM parameter.
Rollback also requires the same signing key and the original application
revision. Redis stays online during the window.

1. With read-only access and the existing app healthy, record the SHA-256 of
   the three retained PVC/PV UID pairs. Verify the NFS paths, Retain
   policy and bindings for `affine-storage`, `affine-config` and
   `data-affine-postgres-0`. Record the serving revision, pinned image,
   ConfigMap revision and ExternalSecret references. Keep Image Updater
   paused. The former dispatch workflow and automated receipt check are
   absent. An online rehearsal alone cannot authorize migration.

2. To schedule downtime, add `components: [checkpoint]` to
   `clusters/homelab/apps/affine/kustomization.yaml` in a dedicated PR on the
   currently serving image. Render with
   `kustomize build clusters/homelab/apps/affine`. The component scales the
   server to zero, keeps PostgreSQL and Redis available, and starts one
   read-only, network-isolated volume reader after the server wave. Keep the
   upgrade PR separate so its migration cannot run before capture.

3. Verify the fenced revision is Synced and Healthy, with no server Pods,
   other PVC writers or application database sessions. Under the same fence,
   stream `pg_dumpall -U affine --roles-only --no-role-passwords` and
   `pg_dump -U affine -d affine -Fc` from the PostgreSQL container and
   `tar -C /source -cf - blobs config` from the reader into encrypted storage.
   Keep all dumps and output private. The server mounts the Git-managed
   `config.json` over the config PVC, so recover that overlay separately.
   Recheck the fence, revision and binding identities after capture.

4. Retain the encrypted set under a unique capture ID in the existing versioned
   backup bucket under `applications/affine/` with KMS, conditional writes and
   checksums. Retrieve the exact object versions and verify the checksums.
   Confirm a recovery operator can decrypt without a temporary rehearsal key.
   Never publish dumps or keys in Git, CI logs or artifacts.

5. Restore roles, create the database owned by `affine`, and run
   `pg_restore --exit-on-error` in an isolated PostgreSQL 16/pgvector instance
   with local sockets only, no production mounts and no network access.
   Run `pg_amcheck --install-missing`, compare workspace counts and verify
   `vector` and `pgcrypto`. For each completed, undeleted row in `blobs`,
   verify a regular file at `blobs/blobs/<workspace_id>/<key>` in the reader
   archive. Use the exact stored key for the filename, including any trailing
   `=`. Compare byte size and compute the unpadded base64url SHA-256 of the
   file. Accept only that digest or that digest followed by one `=` as the
   stored key.
   Reject unsafe paths and links. Verify the config archive too.

6. Record the capture ID, versioned recovery locator, checksums, binding
   digest, verified revision and restore results privately. Require review of
   a successful checkpoint on the exact fenced base within 30 hours before
   changing both migration and server images together. Refresh on base changes.
   For failed checks or a rehearsal, remove only the component and confirm
   the previous version returns to service. A resumed writer invalidates the
   checkpoint for a future migration. After a failed migration keep writers
   fenced and restore the paired set into replacement storage with the old
   image, Git configuration and existing secret references.

## Runtime image pulls

PostgreSQL and Redis use `harbor-proxy-dockerhub-pull`. The OIDC patch
uses the existing `harbor-proxy-ghcr-pull` for all AFFiNE containers.
The [0.27.0 to 0.27.2 comparison](https://github.com/toeverything/AFFiNE/compare/v0.27.0...v0.27.2)
has identical Git objects for the server schema, SQL migrations and
data migrations. Revert the Deployment and ConfigMap together to restore
the original mirror pin and local sign-in. Keep automatic updates paused
until paired recovery is verified for subsequent migrations.
